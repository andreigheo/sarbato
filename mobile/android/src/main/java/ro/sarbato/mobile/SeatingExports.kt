package ro.sarbato.mobile

import org.json.JSONObject
import java.security.DigestOutputStream
import java.security.MessageDigest
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private enum class SeatingFile(val kind: String, val title: String, val fileStem: String, val detail: String) {
    TABLES("table_list", "Lista meselor", "mese", "Denumire, capacitate, locuri ocupate și zonă."),
    PEOPLE("guest_by_table", "Persoane pe mese", "persoane-pe-mese",
        "Include numele persoanelor și repartizarea lor. Păstrează fișierul într-un loc privat.")
}

private data class SeatingJob(val workspace: String, val plan: String, val file: SeatingFile,
                              val id: String, val artifact: String)

private fun WorkspaceFlow.canExportSeating(workspace: String) =
    hasEvent && event.id == workspace && "seating.read" in event.capabilities && peopleCan("seating.export")

private fun JSONObject.seatingConflicts() = peopleItems("issues").count {
    it.optString("severity") == "critical" && it.optString("status") in setOf("open", "acknowledged")
}

internal fun WorkspaceFlow.seatingExports(plan: JSONObject) {
    val workspace = plan.planId("workspaceId")
    if (!canExportSeating(workspace)) return restricted()
    val id = plan.planId()
    val count = plan.peopleItems("tables").size
    val assigned = plan.peopleItems("assignments").size
    sectionPage("Exportă planul meselor", { tables(id) })
    text(plan.operationName, true)
    text("Mese · $count    Persoane așezate · $assigned")
    if (count == 0) {
        text("Adaugă o masă înainte de export.")
        button("Înapoi la plan") { tables(id) }
        return
    }
    val draft = plan.optString("status") != "published" || plan.optBoolean("hasUnpublishedChanges")
    val scope = if (draft) "Fișierul va include schița curentă. Exportul nu publică planul."
        else "Exportul folosește planul curent."
    val conflicts = plan.seatingConflicts()
    val warning = if (conflicts > 0) " Conflicte critice nerezolvate · $conflicts." else ""
    text(scope + warning)
    for (file in SeatingFile.values()) {
        if (file == SeatingFile.PEOPLE && assigned == 0) {
            text("Pentru lista de persoane, așază mai întâi participanții la mese.")
            continue
        }
        card(file.title + " · CSV", file.detail) {
            confirm("Exporți „${file.title}”?", plan.operationName + "\n" + scope + warning + "\n" + file.detail,
                "Exportă") { startSeatingExport(plan, file) }
        }
    }
    text("Alte formate", true)
    text("Planul vizual SVG nu poate fi descărcat momentan. Cardurile de masă nu au încă un format pentru tipărire.")
    if ("seating.read_sensitive_summary" in event.capabilities)
        text("Sumarul pentru catering nu include încă meniurile sau alergiile. Consultă datele în aplicație.")
    else text("Pentru sumarul de catering ai nevoie de acces la datele alimentare protejate.")
}

private fun WorkspaceFlow.startSeatingExport(plan: JSONObject, file: SeatingFile) {
    val workspace = plan.planId("workspaceId")
    if (!canExportSeating(workspace)) return restricted()
    val id = plan.planId()
    val route = path("/seating-plans/$id")
    val payload = body("kind" to file.kind, "format" to "csv", "includeSensitive" to false)
    val version = plan.planVersion()
    val intent = EventEntryIntent(activity, access.identity.userId, "$route/exports:$version", payload)
    request<SeatingJob?>(call = {
        val current = fetch(route) as JSONObject
        check(current.planId("workspaceId") == workspace && current.planId() == id)
        if (current.planVersion() != version || current.seatingConflicts() != plan.seatingConflicts()
            || current.optString("status") != plan.optString("status")
            || current.optBoolean("hasUnpublishedChanges") != plan.optBoolean("hasUnpublishedChanges")
            || current.peopleItems("tables").size != plan.peopleItems("tables").size
            || current.peopleItems("assignments").size != plan.peopleItems("assignments").size) return@request null
        val response = fetch("$route/exports", "POST", payload, key = intent.key()) as JSONObject
        val job = response.getJSONObject("job")
        check(job.planId("workspaceId") == workspace && job.getString("type") == "seating.export_requested.v1")
        SeatingJob(workspace, id, file, job.planId(), response.planId("artifactId"))
    }) { job ->
        if (job == null) {
            confirm("Plan modificat", "Verifică ultima versiune înainte de export.", "Reîncarcă") { tables(id) }
        } else {
            intent.complete()
            seatingJob(job)
        }
    }
}

private fun SarbatoApi.readSeatingJob(job: SeatingJob): JSONObject =
    (fetch("/jobs/${job.id}") as JSONObject).also {
        check(it.planId() == job.id && it.planId("workspaceId") == job.workspace &&
            it.getString("type") == "seating.export_requested.v1")
    }

private fun JSONObject.seatingArtifact(job: SeatingJob): JSONObject {
    check(getString("status") == "completed")
    return getJSONObject("result").getJSONObject("artifact").also {
        check(it.planId() == job.artifact && it.getString("mediaType").substringBefore(';') == "text/csv")
        check(it.getLong("sizeBytes") > 0 && it.getInt("rowCount") > 0)
        check(it.getString("sha256").matches(Regex("[0-9a-f]{64}")))
        requireNotNull(it.planAt("expiresAt"))
    }
}

private fun WorkspaceFlow.seatingJob(job: SeatingJob) {
    if (!canExportSeating(job.workspace)) return restricted()
    fun heading() {
        sectionPage(job.file.title, { tables(job.plan) })
        text(event.title)
    }
    request(call = {
        readSeatingJob(job).also { if (it.getString("status") == "completed") it.seatingArtifact(job) }
    }, failure = { error ->
        if (error is ApiError && error.status == 403) restricted() else {
            heading()
            text("Nu am putut verifica fișierul. Poți verifica din nou fără să pornești alt export.")
            button("Verifică starea") { seatingJob(job) }
        }
    }) { result ->
        heading()
        when (result.getString("status")) {
            "queued", "running", "retrying" -> {
                text("Pregătim fișierul CSV.")
                setupProgress(result.getInt("progress"))
                val refresh = button("Verifică starea") { seatingJob(job) }
                refresh.postDelayed({
                    if (refresh.isShown && refresh.hasWindowFocus()) seatingJob(job)
                }, 3000)
            }
            "completed" -> {
                val artifact = result.seatingArtifact(job)
                val expires = requireNotNull(artifact.planAt("expiresAt"))
                if (expires.isAfter(Instant.now())) {
                    val local = expires.atZone(ZoneId.systemDefault()).format(DateTimeFormatter.ofPattern("d MMM yyyy, HH:mm", planRo))
                    text("Rânduri · " + artifact.getInt("rowCount"), true)
                    text("Disponibil până la $local, ora telefonului.")
                    text(job.file.detail)
                    button("Descarcă CSV") { saveSeatingFile(job, artifact.getString("sha256")) }
                } else text("Fișierul a expirat. Revino la plan pentru un export nou.")
            }
            else -> text("Exportul nu s-a încheiat. Revino la plan pentru a încerca din nou.")
        }
        button("Înapoi la plan", false) { tables(job.plan) }
    }
}

private fun WorkspaceFlow.saveSeatingFile(job: SeatingJob, hash: String) {
    if (!canExportSeating(job.workspace)) return restricted()
    val output = createOutput("Sarbato-${job.file.fileStem}.csv", "text/csv")
    activity.workspaceResult(14215, output) { uri ->
        if (!canExportSeating(job.workspace)) return@workspaceResult restricted()
        writeOutput(uri) { target ->
            val artifact = readSeatingJob(job).seatingArtifact(job)
            check(artifact.getString("sha256") == hash && requireNotNull(artifact.planAt("expiresAt")).isAfter(Instant.now()))
            val digest = MessageDigest.getInstance("SHA-256")
            downloadArtifact(job.id, DigestOutputStream(target, digest))
            check(digest.digest().joinToString("") { "%02x".format(it) } == hash)
        }
    }
}
