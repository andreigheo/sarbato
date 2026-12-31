package ro.sarbato.mobile

import android.content.Context
import android.content.SharedPreferences
import org.json.JSONObject
import java.io.OutputStream
import java.security.DigestOutputStream
import java.security.MessageDigest
import java.time.Instant
import java.util.UUID

private enum class ClosingReport(val label: String, val grant: String, val session: Boolean = false) {
    RUN_SHEET("Program", "wedding_day.read"),
    CONTACT_SHEET("Contacte", "wedding_day.manage_contacts"),
    INCIDENTS("Incidente", "incident.read"),
    ATTENDANCE("Prezență", "check_in.read", true),
    CHECK_IN_MANIFEST("Listă de acces", "check_in.manage_sessions", true);

    val detail get() = when (this) {
        RUN_SHEET -> "Include toate momentele din program, inclusiv cele interne. Orele planificate și efective sunt în UTC."
        CONTACT_SHEET -> "Include și contactele interne, cu nume, rol, organizație, telefon și email."
        INCIDENTS -> "Include titlul, severitatea, starea, orele în UTC și identificatorul responsabilului. Descrierile private sunt excluse."
        ATTENDANCE -> "Include înregistrările sesiunii, cu numele, starea, sursa, stația și orele de intrare și ieșire în UTC. Numărul de rânduri poate diferi de numărul persoanelor prezente."
        CHECK_IN_MANIFEST -> "Include toți participanții activi ai evenimentului, grupul și marcajul pentru copii. Răspunsul și prezența se referă la momentul ales, inclusiv la alte sesiuni ale acestuia."
    }

    val required: Set<String> get() = buildSet {
        add("wedding_day.read")
        add(grant)
        if (session) add("check_in.read")
    }
}

private const val exportEvent = "wedding_day.export_requested.v1"
private const val excel = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
private val pendingReports = setOf("QUEUED", "RUNNING", "RETRYING")

// The job endpoints check ownership but don't re-evaluate the workspace role.
private fun SarbatoApi.checkClosingAccess(workspace: String, kind: ClosingReport) {
    val data = fetch("/workspaces/$workspace/bootstrap") as JSONObject
    val space = data.getJSONObject("workspace")
    val grants = data.getJSONObject("membership").getJSONArray("capabilities")
    if (space.planId() != workspace || kind.required.any { grant ->
            (space.state() != "ACTIVE" && !grant.endsWith(".read")) ||
                (0 until grants.length()).none { grants.optString(it) == grant }
        }) throw ApiError("",403)
}

private data class ClosingJob(val id: String, val artifact: String, val format: String) {
    val mime get() = if (format == "csv") "text/csv" else excel

    fun read(api: SarbatoApi, workspace: String) = (api.fetch("/jobs/$id") as JSONObject).also {
        check(it.planId() == id && it.planId("workspaceId") == workspace && it.getString("type") == exportEvent)
    }

    fun file(job: JSONObject, kind: ClosingReport): JSONObject? {
        if (job.state() != "COMPLETED") return null
        val file = job.optJSONObject("result")?.optJSONObject("artifact") ?: return null
        val prefix = kind.name.lowercase().replace('_','-')
        return file.takeIf {
            it.planString("id") == artifact && it.planString("mediaType")?.substringBefore(';') == mime &&
                it.planString("downloadUrl") == "/api/v1/jobs/$id/artifact" &&
                it.planString("fileName") == "weddingos-$prefix-$id.$format" &&
                it.optInt("rowCount",-1) >= 0 && it.optLong("sizeBytes",-1L) >= 0 &&
                runCatching { it.planAt("expiresAt") }.getOrNull() != null &&
                it.planString("sha256")?.matches(Regex("[a-f0-9]{64}")) == true
        }
    }
}

private fun SharedPreferences.lastClosingJob(scope: String, format: String): ClosingJob? {
    val value = getString("$scope:$format", null) ?: getString(scope, null) ?: return null
    return runCatching {
        val parts = value.split(':')
        require(parts.size == 3 && parts[2] == format)
        ClosingJob(UUID.fromString(parts[0]).toString(), UUID.fromString(parts[1]).toString(), format)
    }.getOrNull()
}

internal fun PlanSession.reportActions(source: JSONObject, format: () -> String, session: Boolean) {
    if (source.planString("workspaceId") != workspaceId) return
    val user = flow.access.identity.userId
    val target = source.planId()
    val name = source.getString("name")
    val interval = if (session) listOfNotNull(source.planAt("opensAt"), source.planAt("closesAt"))
        .joinToString(" – ") { date(it) } else ""
    if (interval.isNotBlank()) flow.text("$interval · $zone")
    // Jobs can be read individually, but there is no server-side listing. Keep only
    // opaque references per user, workspace, source, kind and file format.
    val prefs = flow.activity.getSharedPreferences("closing_reports", Context.MODE_PRIVATE)
    for (kind in ClosingReport.values()) {
        if (session != kind.session || !kind.required.all { can(it) }) continue
        val scope = "$user:$workspaceId:$target:${kind.name}"
        flow.button(kind.label, false) {
            val extension = format()
            val key = if (session) "sessionId" else "planId"
            val payload = body("type" to kind.name, "format" to extension, key to target)
            val path = flow.path("/event-day-exports")
            val intent = EventEntryIntent(flow.activity, user, path, payload)
            val context = if (interval.isBlank()) name else "$name\n$interval · $zone"
            val detail = "$context · ${source.stateLabel()}\n${kind.label} · ${extension.uppercase()}\n\n${kind.detail}" +
                "\n\nSalvează fișierul într-un loc sigur. Un export deja în curs va fi redeschis."
            flow.confirm("Generezi raportul?", detail, "Generează") {
                load({ base ->
                    checkClosingAccess(workspaceId,kind)
                    val previous = prefs.lastClosingJob(scope,extension)
                    if (previous != null) {
                        val existing = try {
                            previous.read(this,workspaceId)
                        } catch (e: ApiError) {
                            if (e.status != 404) throw e
                            null
                        }
                        if (existing != null && existing.state() in pendingReports) return@load previous
                    }
                    val list = fetch(base + (if (session) SESSIONS else DAY_PLANS)) as JSONObject
                    val current = list.planItems().singleOrNull { it.planString("workspaceId") == workspaceId &&
                        it.planId() == target && it.planString("weddingEventId") == source.planString("weddingEventId") }
                    if (current == null || current.planVersion() != source.planVersion() || current.state() != source.state())
                        throw ApiError("VERSION_CONFLICT",412)
                    val result = fetch(path, "POST", payload, key = intent.key()) as JSONObject
                    val job = result.getJSONObject("job")
                    check(job.planId("workspaceId") == workspaceId && job.getString("type") == exportEvent)
                    val ref = ClosingJob(job.planId(), result.planId("artifactId"), extension)
                    check(prefs.edit().putString("$scope:$extension", "${ref.id}:${ref.artifact}:$extension").commit())
                    intent.complete()
                    ref
                }) { reportStatus(it, kind, name) }
            }
        }
        for (extension in listOf("xlsx","csv")) {
            val previous = prefs.lastClosingJob(scope,extension) ?: continue
            flow.button("Ultimul raport · ${kind.label} · ${previous.format.uppercase()}", false) {
                reportStatus(previous, kind, name)
            }
        }
    }
}

private fun PlanSession.reportStatus(ref: ClosingJob, kind: ClosingReport, title: String) {
    val workspace = workspaceId
    val user = flow.access.identity.userId
    if (flow.event.id != workspace || !kind.required.all { can(it) }) return flow.restricted()
    flow.request(call = {
        ref.read(this,workspace).also { if (it.state() == "COMPLETED") checkClosingAccess(workspace,kind) }
    },failure = { error ->
        if (error is ApiError && error.status == 403) flow.restricted()
        else with(flow) {
            page("Export", { reports() },event.title)
            text("$title · ${kind.label} · ${ref.format.uppercase()}",true)
            if (error is ApiError && error.status in setOf(404,410))
                text("Raportul nu mai este disponibil. Revino la rapoarte și solicită unul nou.")
            else {
                text("Nu am putut verifica fișierul. Poți verifica starea fără să soliciți un alt raport.")
                button("Verifică starea") { reportStatus(ref,kind,title) }
            }
            button("Înapoi la rapoarte",false) { reports() }
        }
    }) { job ->
        with(flow) {
            page("Export", { reports() }, event.title)
            text(title, true)
            text("${kind.label} · ${ref.format.uppercase()} · ${date(job.planAt("createdAt"))}")
            when (job.state()) {
                "COMPLETED" -> {
                    val file = ref.file(job,kind)
                    if (file == null) text("Nu am putut verifica fișierul. Generează din nou raportul.")
                    else if (file.planAt("expiresAt")?.isAfter(Instant.now()) != true)
                        text("Fișierul a expirat. Generează din nou raportul.")
                    else if (file.getInt("rowCount") == 0) {
                        text("Rânduri · 0")
                        text(when (kind) {
                            ClosingReport.RUN_SHEET -> "Programul nu conținea momente la generare."
                            ClosingReport.ATTENDANCE -> "Sesiunea nu avea înregistrări de prezență la generare."
                            else -> "Nu existau date pentru acest raport la generare."
                        })
                    }
                    else if (file.getLong("sizeBytes") == 0L) text("Fișierul este gol. Generează din nou raportul.")
                    else {
                        text("Rânduri · ${file.getInt("rowCount")}")
                        text("Disponibil până la ${date(file.planAt("expiresAt"))} · $zone")
                        text(kind.detail)
                        val size = file.getLong("sizeBytes")
                        val hash = file.getString("sha256")
                        button("Descarcă ${ref.format.uppercase()}") {
                            if (file.planAt("expiresAt")?.isAfter(Instant.now()) != true)
                                return@button reportStatus(ref,kind,title)
                            val output = createOutput("Sarbato - ${kind.label}.${ref.format}", ref.mime)
                            activity.workspaceResult(18228, output) { uri ->
                                if (!hasEvent || event.id != workspace || access.identity.userId != user ||
                                    !event.capabilities.containsAll(kind.required) ||
                                    (event.status != "active" && !kind.grant.endsWith(".read")))
                                    return@workspaceResult restricted()
                                writeOutput(uri) { stream ->
                                    checkClosingAccess(workspace,kind)
                                    val latest = requireNotNull(ref.file(ref.read(this,workspace),kind))
                                    check(latest.planString("sha256") == hash && latest.getLong("sizeBytes") == size &&
                                        latest.planAt("expiresAt")?.isAfter(Instant.now()) == true)
                                    val digest = MessageDigest.getInstance("SHA-256")
                                    val bounded = ReportStream(stream,size)
                                    downloadArtifact(ref.id, DigestOutputStream(bounded, digest))
                                    check(bounded.remaining == 0L)
                                    check(digest.digest().joinToString("") { "%02x".format(it) } == hash)
                                }
                            }
                        }
                    }
                }
                in pendingReports -> {
                    setupProgress(job.getInt("progress").coerceIn(0, 100))
                    text(if (job.state() == "RETRYING") "Generarea se reia." else "Pregătim fișierul.")
                    text("Poți reveni la ultimul raport din Arhivă, pe acest telefon.")
                    val refresh = button("Verifică starea") { reportStatus(ref, kind, title) }
                    refresh.postDelayed({
                        if (refresh.isShown && refresh.hasWindowFocus()) reportStatus(ref, kind, title)
                    }, 3000)
                }
                "CANCELLED" -> text("Generarea raportului a fost anulată.")
                else -> text(when (job.optJSONObject("error")?.planString("code")) {
                    "EXPORT_ROW_LIMIT" -> "Raportul depășește limita de rânduri acceptată de serviciu."
                    "EXPORT_SIZE_LIMIT" -> "Raportul este prea mare. Încearcă celălalt format."
                    "WEDDING_DAY_EXPORT_SESSION_MISSING" -> "Sesiunea nu mai este disponibilă."
                    else -> "Generarea nu s-a încheiat. Revino la rapoarte pentru o nouă încercare."
                })
            }
            button("Înapoi la rapoarte", false) { reports() }
        }
    }
}

private class ReportStream(private val target: OutputStream, size: Long) : OutputStream() {
    var remaining = size
        private set

    override fun write(value: Int) {
        check(remaining > 0)
        target.write(value)
        remaining--
    }

    override fun write(bytes: ByteArray, offset: Int, length: Int) {
        check(length >= 0 && length <= remaining)
        target.write(bytes,offset,length)
        remaining -= length
    }
}
