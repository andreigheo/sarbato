package ro.sarbato.mobile

import android.net.Uri
import org.json.JSONObject
import java.time.Instant

internal fun JSONObject.importExpired() = optString("status") != "completed" &&
    (optString("status") == "expired" || planAt("expiresAt")?.let { it <= Instant.now() } == true)

internal fun WorkspaceFlow.importError(id: String, error: Throwable) {
    when {
        error is ApiError && error.status == 403 -> restricted()
        error is ApiError && error.status in listOf(404,410) ->
            confirm("Import indisponibil","Verifică ultimul import sau alege un fișier nou.","Înapoi") { importPage() }
        error is ApiError && error.status in listOf(409,412) ->
            confirm("Import modificat","Recitește starea importului înainte de a continua.","Recitește") { importStatus(id) }
        else -> confirm("Rezultat neconfirmat","Verifică ultima stare înainte de a relua operația.","Recitește") { importStatus(id) }
    }
}

// Only header assignments, never the picker URI or any row data. Reopen by ID
// after account revalidation and discard local edits if the server version moved.
internal class ImportColumns(
    val id: String, val version: Int, val remap: Boolean, val targets: Map<String, String?>
) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || !flow.peopleCan("guest.import")) return false
        flow.importPage()
        flow.retainDuringRestore(this)
        flow.importStatus(id, remap, this)
        return true
    }
}

internal fun WorkspaceFlow.mappingForm(data: JSONObject, sample: List<JSONObject>, remap: Boolean, draft: ImportColumns?) {
    val mapping = data.getJSONObject("mapping")
    val id = data.planId()
    val endpoint = path("/guest-imports/" + Uri.encode(id))
    val columns = sample.first().getJSONObject("rawDataRedacted").keys().asSequence().toList()
    val reviewed = data.optString("status") == "ready_for_review"
    text("Potrivește coloanele",true)
    if (columns.isEmpty()) {
        text("Lipsesc antetele coloanelor. Verifică primul rând și alege fișierul corectat.")
        return
    }
    val restored = draft?.takeIf { it.id == id && it.version == data.planVersion() && it.targets.keys == columns.toSet() }
    if (draft != null && restored == null) text("Importul s-a schimbat. Verifică potrivirea actuală a coloanelor.")
    val fields = columns.associateWith { column ->
        val target = if (restored != null) restored.targets[column]
            else importMappings.keys.firstOrNull { key -> mapping.planString(key) == column }
        mapColumn(column,target)
    }
    saveForm = {
        ImportColumns(id, data.planVersion(), remap, fields.mapValues { (_, field) ->
            importMappings.keys.elementAtOrNull(field.selectedItemPosition - 1)
        })
    }
    fun chosen(): JSONObject? {
        val next = JSONObject()
        for ((column,field) in fields) {
            val position = field.selectedItemPosition
            if (position <= 0) continue
            val key = importMappings.keys.elementAt(position - 1)
            if (column.isBlank() || column.length > 120) {
                message("Alege o coloană cu un antet de cel mult 120 de caractere sau corectează fișierul.")
                return null
            }
            if (next.has(key)) {
                message("Câmpul „" + importMappings[key] + "” a fost ales pentru „" + next.getString(key) + "” și „" +
                    column + "”. Alege o singură coloană.")
                return null
            }
            next.put(key,column)
        }
        if (!next.has("firstName") && !next.has("lastName")) {
            message("Alege o coloană pentru nume sau prenume.")
            return null
        }
        return next
    }
    fun save(next: JSONObject) {
        if (!peopleCan("guest.import") || event.id != data.planId("workspaceId")) return restricted()
        request(call = {
            val current = fetch(endpoint) as JSONObject
            check(current.planId("workspaceId") == event.id && current.planId() == id)
            if (current.planVersion() != data.planVersion() || current.importExpired() ||
                current.optString("status") !in setOf("ready_for_mapping","ready_for_review"))
                throw ApiError("VERSION_CONFLICT",412)
            val updated = fetch("$endpoint/mapping","PATCH",body("mapping" to next),data.planVersion()) as JSONObject
            val actual = updated.getJSONObject("mapping")
            check(updated.planId() == id && updated.planId("workspaceId") == event.id &&
                updated.planVersion() > data.planVersion() && updated.optString("status") == "ready_for_review" &&
                next.length() == actual.length() && next.keys().asSequence().all { next.get(it) == actual.opt(it) })
        },failure = { importError(id,it) }) { reviewImport(id) }
    }
    button("Verifică potrivirea",false) {
        val selected = chosen() ?: return@button
        val summary = selected.keys().asSequence().joinToString("\n") { key ->
            val column = selected.getString(key)
            val present = sample.count { it.getJSONObject("rawDataRedacted").planString(column) != null }
            column + " → " + importMappings[key] + " · " + present + "/" + sample.size
        }
        val ignored = columns.filterNot { selected.keys().asSequence().any { key -> selected.getString(key) == it } }
        val detail = if (ignored.isEmpty()) "" else "\n\nColoane omise\n" + ignored.joinToString(", ")
        message("Celule completate în primele " + sample.size + " rânduri\n\n" + summary + detail)
    }
    fun sameMapping(next: JSONObject) = next.length() == mapping.length() &&
        next.keys().asSequence().all { next.get(it) == mapping.opt(it) }
    if (!remap && reviewed && (mapping.has("firstName") || mapping.has("lastName")))
        button("Vezi verificarea curentă",false) {
            val next = chosen() ?: return@button
            if (sameMapping(next)) reviewImport(id)
            else confirm("Renunți la potrivirea nouă?", "Vei vedea verificarea salvată înainte de aceste modificări.",
                "Renunță la modificări") { reviewImport(id) }
        }
    if (remap && reviewed) button("Reverifică dublurile",false) {
        val next = chosen() ?: return@button
        confirm("Reverifici toate rândurile?",
            "Fișierul va fi comparat cu lista actuală. Deciziile luate pentru acest import se vor reseta.",
            "Reverifică") { save(next) }
    }
    peopleStretch()
    button("Verifică lista") {
        val next = chosen() ?: return@button
        if (sameMapping(next) && reviewed) reviewImport(id)
        else if (reviewed) confirm("Schimbi coloanele?",
            "Deciziile luate pentru rândurile acestui import se vor reseta.","Reverifică") { save(next) }
        else save(next)
    }
}
