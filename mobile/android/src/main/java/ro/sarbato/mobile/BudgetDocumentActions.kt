package ro.sarbato.mobile

import android.content.Intent
import org.json.JSONArray
import org.json.JSONObject

internal fun WorkspaceFlow.documentActions(doc: JSONObject, reload: () -> Unit) {
    val id = doc.planId()
    val own = doc.planString("workspaceId") == event.id && doc.isNull("vendorOrganizationId")
    val versions = doc.planItems("versions")
    if (versions.size > 1) button("Istoricul documentului", false) {
        sectionPage("Istoricul documentului", reload)
        text(doc.getString("title"), true)
        for (row in versions) {
            val current = if (doc.planString("currentVersionId") == row.planId()) " · curentă" else ""
            card("Versiunea ${row.getInt("versionNumber")}$current", listOfNotNull(row.planString("fileNameSnapshot"),
                row.planAt("createdAt")?.officeDate(), "${row.getLong("sizeBytes")} octeți").joinToString("\n"))
        }
        text("Poți descărca versiunea curentă după verificarea fișierului.")
    }
    if (!own) {
        text("Document partajat. Permisiunile pentru acest fișier sunt stabilite de proprietar.")
        return
    }
    if ("document.view_access_log" in event.capabilities) button("Istoricul accesărilor", false) {
        request(call = {
            val list = fetch("/documents/$id/access-events?workspaceId=${event.id}") as JSONArray
            List(list.length(), list::getJSONObject).onEach {
                check(it.planId("workspaceId") == event.id && it.planId("documentId") == id)
            }
        }) { entries ->
            sectionPage("Istoricul accesărilor", reload)
            text(doc.getString("title"), true)
            if (entries.isEmpty()) text("Nu sunt înregistrate accesări.")
            if (entries.size == 200) text("Ultimele 200 de accesări.")
            for (record in entries) {
                val label = when (record.planString("action")) {
                    "DOWNLOAD" -> "Descărcare solicitată"
                    "VIEW" -> "Vizualizare"
                    else -> "Acces înregistrat"
                }
                val version = versions.firstOrNull { it.planId() == record.planString("documentVersionId") }
                card(label, listOfNotNull(record.planAt("occurredAt")?.officeDate(),
                    version?.let { "Versiunea ${it.getInt("versionNumber")}" }).joinToString(" · "))
            }
        }
    }
    if (!peopleCan("document.write")) return
    val status = doc.getString("status")
    button("Editează detaliile", false) {
        sectionPage("Detalii document", reload)
        val title = input("Titlu", doc.getString("title"), limit = 180)
        val description = officeNote("Descriere", doc.planString("description").orEmpty(), 2000)
        button("Salvează") {
            val name = title.requiredText(1) ?: return@button
            patchDocument(doc, body("title" to name, "description" to description.officeNullable()), reload)
        }
    }
    if (status == "AVAILABLE" && canUploadDocument() && doc.getString("documentType") in documentTypes.keys &&
        doc.planString("documentType") != "CONTRACT") {
        button("Încarcă o versiune nouă", false) {
            val version = doc.planVersion()
            val pdf = doc.getString("documentType") in setOf("CONTRACT_ATTACHMENT", "BOOKING_DOCUMENT")
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType(if (pdf) "application/pdf" else "*/*")
            if (!pdf) intent.putExtra(Intent.EXTRA_MIME_TYPES,
                arrayOf("application/pdf", "image/jpeg", "image/png", "image/webp"))
            activity.workspaceResult(14216, intent) { uri -> versionFile(id, version, uri) }
        }
    }
    if (status == "AVAILABLE" || status == "ARCHIVED") {
        val restore = status == "ARCHIVED"
        val action = if (restore) "Restaurează" else "Arhivează"
        button("$action documentul", false) {
            val detail = if (restore) "Fișierul va fi verificat din nou înainte de a deveni disponibil."
                else "Fișierul rămâne în arhivă și nu va fi disponibil pentru descărcare."
            confirm("$action documentul", doc.getString("title") + "\n" + detail, action) {
                patchDocument(doc, body("status" to if (restore) "AVAILABLE" else "ARCHIVED"), reload)
            }
        }
    }
}

private fun WorkspaceFlow.versionFile(id: String, expected: Int, uri: android.net.Uri) {
    if (!canUploadDocument()) return restricted()
    sectionPage("Versiune nouă", { documents() })
    button("Înapoi la documente", false) { documents() }
    request(call = { readDocument(event.id, id) }) { fresh ->
        if (fresh.planVersion() != expected || fresh.planString("workspaceId") != event.id ||
            !fresh.isNull("vendorOrganizationId") || fresh.planString("status") != "AVAILABLE")
            message("Documentul s-a modificat. Verifică versiunea curentă înainte de încărcare.")
        else newDocument(uri, null, null, false, fresh)
    }
}

private fun WorkspaceFlow.patchDocument(doc: JSONObject, data: JSONObject, reload: () -> Unit) {
    if (!peopleCan("document.write") || doc.planString("workspaceId") != event.id || !doc.isNull("vendorOrganizationId"))
        return restricted()
    val id = doc.planId()
    request(call = {
        val changed = fetch("/documents/$id?workspaceId=${event.id}", "PATCH", data, doc.planVersion()) as JSONObject
        val latest = readDocument(event.id, id)
        check(changed.planId() == id && changed.planVersion() > doc.planVersion() &&
            latest.planId("workspaceId") == event.id && latest.planVersion() == changed.planVersion() &&
            data.keys().asSequence().all { latest.opt(it) == data.opt(it) })
    }, failure = { error ->
        if (error is ApiError && error.status == 403) restricted()
        else confirm("Verifică documentul", "Rezultatul nu poate fi confirmat. Verifică starea și versiunea documentului.",
            "Reîncarcă") { reload() }
    }) { reload() }
}
