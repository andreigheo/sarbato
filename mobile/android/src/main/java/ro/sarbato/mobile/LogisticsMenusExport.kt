package ro.sarbato.mobile

import org.json.JSONObject
import java.security.DigestOutputStream
import java.security.MessageDigest
import java.time.Instant

private data class KitchenJob(val id: String, val workspace: String, val format: String, val sensitive: Boolean) {
    val mime get() = if (format == "csv") "text/csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
}

private fun WorkspaceFlow.canExportMeals(id: String, sensitive: Boolean): Boolean =
    hasEvent && event.id == id && "menu.read" in event.capabilities && peopleCan("menu.export") &&
        (!sensitive || peopleCan("menu.read_allergies"))

internal fun WorkspaceFlow.cateringExport(data: MenuOverview) {
    val workspace = event.id
    if (!canExportMeals(workspace,false)) return restricted()
    sectionPage("Export pentru bucătărie",{ kitchenMenus(data) })
    text(event.title,true)
    text("Fișierul include toate selecțiile active la generare, inclusiv cele fără confirmare. Conține numele, meniul, data selecției și sursa. Locurile la mese nu sunt incluse.")
    text("Selecții · ${data.choices.size}   Confirmări fără meniu · ${data.missing}")
    val allergy = if (canExportMeals(workspace,true)) check("Include alergiile active și severitatea") else null
    text("Păstrează fișierul într-un loc privat. Nu îl trimitem automat.")
    for (format in listOf("csv","xlsx")) button("Exportă " + format.uppercase(),format == "xlsx") {
        val sensitive = allergy?.isChecked == true
        if (!canExportMeals(workspace,sensitive)) return@button restricted()
        val detail = if (sensitive) "Fișierul conține date sensibile despre alergii." else "Fără date despre alergii."
        confirm("Pregătești lista pentru bucătărie?", "${event.title} · ${format.uppercase()}\nToate selecțiile active.\n$detail", "Exportă") {
            operationWrite("/catering-exports",body("format" to format,"includeAllergies" to sensitive)) { result ->
                val job = result.getJSONObject("job")
                if (job.planString("workspaceId") != workspace || job.planString("type") != "menu.export_requested.v1")
                    restricted()
                else kitchenStatus(KitchenJob(job.planId(),workspace,format,sensitive))
            }
        }
    }
}

private fun SarbatoApi.readKitchenJob(job: KitchenJob): JSONObject {
    val result = fetch("/jobs/${job.id}") as JSONObject
    require(result.planId() == job.id && result.planId("workspaceId") == job.workspace &&
        result.planString("type") == "menu.export_requested.v1")
    if (result.planString("status") == "completed") {
        val file = result.getJSONObject("result").getJSONObject("artifact")
        require(file.getString("mediaType").substringBefore(';') == job.mime && file.getInt("rowCount") >= 0 &&
            file.getLong("sizeBytes") >= 0 && file.getString("sha256").matches(Regex("[0-9a-f]{64}")))
        file.planId()
        requireNotNull(file.planAt("expiresAt"))
    }
    return result
}

private fun WorkspaceFlow.kitchenStatus(job: KitchenJob) {
    if (!canExportMeals(job.workspace,job.sensitive)) return restricted()
    fun heading() {
        sectionPage("Export pentru bucătărie",{ logisticsMenus() })
        text(event.title,true)
        text(if (job.sensitive) "Include alergiile active și severitatea." else "Fără date despre alergii.")
    }
    request(call = { readKitchenJob(job) },failure = { error ->
        if (error is ApiError && error.status == 403) restricted() else {
            heading()
            text("Nu am putut verifica fișierul.")
            button("Verifică din nou") { kitchenStatus(job) }
        }
    }) { result ->
        heading()
        when (result.getString("status")) {
            "queued","running","retrying" -> {
                text("Pregătim fișierul.")
                setupProgress(result.getInt("progress"))
                val refresh = button("Verifică starea") { kitchenStatus(job) }
                refresh.postDelayed({ if (refresh.isShown && refresh.hasWindowFocus()) kitchenStatus(job) },3000)
            }
            "completed" -> {
                val file = result.getJSONObject("result").getJSONObject("artifact")
                val expires = requireNotNull(file.planAt("expiresAt"))
                when {
                    !expires.isAfter(Instant.now()) -> text("Fișierul a expirat.")
                    file.getInt("rowCount") == 0 -> text("Nu mai există selecții active.")
                    else -> {
                        text("Selecții · " + file.getInt("rowCount"),true)
                        text("Disponibil până la " + expires.officeDate())
                        button("Descarcă " + job.format.uppercase()) { saveMeals(job,file.planId(),file.getString("sha256")) }
                    }
                }
            }
            else -> text("Exportul nu a fost finalizat.")
        }
        button("Înapoi la meniuri",false) { logisticsMenus() }
    }
}

private fun WorkspaceFlow.saveMeals(job: KitchenJob, artifact: String, hash: String) {
    if (!canExportMeals(job.workspace,job.sensitive)) return restricted()
    activity.workspaceResult(14217,createOutput("Sarbato-meniuri.${job.format}",job.mime)) { uri ->
        if (!canExportMeals(job.workspace,job.sensitive)) return@workspaceResult restricted()
        writeOutput(uri) { target ->
            val fresh = readKitchenJob(job)
            require(fresh.planString("status") == "completed")
            val file = fresh.getJSONObject("result").getJSONObject("artifact")
            check(file.planId() == artifact && file.getString("sha256") == hash &&
                requireNotNull(file.planAt("expiresAt")).isAfter(Instant.now()))
            val digest = MessageDigest.getInstance("SHA-256")
            downloadArtifact(job.id,DigestOutputStream(target,digest))
            check(digest.digest().joinToString("") { "%02x".format(it) } == hash)
        }
    }
}

