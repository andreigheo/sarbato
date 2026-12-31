package ro.sarbato.mobile

import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import android.view.Gravity
import android.widget.LinearLayout
import android.widget.Spinner
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.security.MessageDigest
import java.util.UUID

private const val fileLimit = 5_242_880
private val WorkspaceFlow.importPrefs get() = activity.getSharedPreferences("people_import", Context.MODE_PRIVATE)
private val WorkspaceFlow.importScope get() = access.identity.userId + ":" + event.id
private class FileIssue(val explanation: String) : Exception()

// On return from DocumentsUI the flow is rebuilt after membership validation.
// A successful selection is delivered before this fallback for cancellation.
private object ImportPageDraft : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || !flow.peopleCan("guest.import")) return false
        flow.importPage()
        return true
    }
}

internal fun WorkspaceFlow.importActions() {
    button("Importă lista", false) { importPage() }
}

internal fun WorkspaceFlow.importPage() {
    if (!peopleCan("guest.import")) return restricted()
    sectionPage(if (peopleFamily) "Importă invitați" else "Importă participanți", { people() })
    saveForm = { ImportPageDraft }
    text("Alege un fișier CSV sau XLSX de cel mult 5 MiB. Verifică numele, grupul și datele de contact înainte de import.")
    text("Prima linie conține antete distincte. Pentru CSV, folosește UTF-8 și separă coloanele cu virgulă. Alege cel puțin o coloană cu prenume sau nume.")
    text("Fișierul selectat va fi încărcat în evenimentul „" + event.title + "”. Nicio persoană nu este adăugată înainte de confirmare.")
    button("Alege fișierul") {
        pickFile { uri ->
            if (!hasEvent || !peopleCan("guest.import")) return@pickFile restricted()
            importPage()
            uploadPeople(uri)
        }
    }
    importPrefs.getString(importScope, null)?.let { id ->
        button("Ultimul import", false) { importStatus(id) }
        val history = importPrefs.getString("$importScope:history", null).orEmpty().split(",")
            .filter { it != id && runCatching { UUID.fromString(it) }.isSuccess }
        if (history.isNotEmpty()) button("Importuri anterioare pe acest telefon", false) {
            val root = path("/guest-imports/")
            request(call = {
                history.mapNotNull { item ->
                    try {
                        (fetch(root + Uri.encode(item)) as JSONObject).also {
                            check(it.planId() == item && it.planId("workspaceId") == event.id)
                        }
                    } catch (error: ApiError) {
                        if (error.status !in listOf(404,410)) throw error
                        null
                    }
                }
            }) { rows ->
                sectionPage("Importuri anterioare", { importPage() })
                if (rows.isEmpty()) text("Fișierele nu mai sunt disponibile.")
                for (row in rows) {
                    val day = row.planAt("createdAt")?.atZone(java.time.ZoneId.systemDefault())?.toLocalDate()?.planDate()
                    val state = when (row.optString("status")) {
                        "completed" -> "Încheiat"
                        "expired" -> "Expirat"
                        "failed" -> "Eșuat"
                        "ready_for_review" -> "De verificat"
                        "ready_for_mapping" -> "Alege coloanele"
                        else -> "În lucru"
                    }
                    card(row.getString("sourceFileName"), listOfNotNull(day,state).joinToString(" · ")) {
                        importStatus(row.planId())
                    }
                }
            }
        }
    }
}

internal fun WorkspaceFlow.mapColumn(source: String, target: String?): Spinner {
    val stacked = activity.resources.configuration.fontScale > 1.15f || ui.px(444) < ui.minTouch * 6
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        if (stacked) orientation = LinearLayout.VERTICAL
        background = ui.box(PAPER, ui.directoryRule, 14)
        setPadding(ui.gap(16), ui.gap(12), ui.gap(12), ui.gap(12))
    }
    val field = ui.text(source, 22, 630).apply { gravity = Gravity.START }
    if (stacked) row.addView(field, -1, -2) else {
        row.addView(field, LinearLayout.LayoutParams(0, -2, 1f))
        row.addView(ui.text("→", 24).apply {
            ui.glyph(this, 24)
            importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, ui.gap(36), -2)
    }
    val choices = listOf("Nu importa") + importMappings.values.map { if (peopleFamily && it == "Grup") "Familie" else it }
    val spinner = Spinner(activity).apply {
        id = android.view.View.generateViewId()
        field.labelFor = id
        adapter = ui.choiceAdapter(choices, wrapChoices = true) {
            val chevron = requireNotNull(activity.getDrawable(R.drawable.chevron)).mutate()
            chevron.setTint(ui.ink)
            chevron.setBounds(0, 0, ui.iconPx(29), ui.iconPx(29))
            setCompoundDrawablesRelative(null,null,chevron,null)
            compoundDrawablePadding = ui.gap(6)
            setTextColor(ui.ink)
            setPadding(ui.gap(12),ui.gap(7),ui.gap(10),ui.gap(7))
        }
        setSelection(importMappings.keys.indexOf(target) + 1)
        minimumHeight = ui.minTouch
        background = ui.formOutline()
        isSaveEnabled = false
    }
    row.addView(spinner, if (stacked) LinearLayout.LayoutParams(-1, -2).apply {
        topMargin = ui.gap(6)
    } else LinearLayout.LayoutParams(0, -2, 1.25f))
    add(row, 10)
    return spinner
}

private fun WorkspaceFlow.uploadPeople(uri: Uri) {
    if (!peopleCan("guest.import") || uri.scheme != "content") {
        message("Nu pot deschide fișierul în acest eveniment.")
        return
    }
    val endpoint = path("/guest-imports")
    val resolver = activity.contentResolver
    val workspace = event.id
    val scope = importScope
    // The local session ID and the server user ID are distinct identifiers.
    val sessionId = mediaApi.accountId ?: return restricted()
    val userId = access.identity.userId
    request(call = {
        val name = resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) it.getString(0) else null
        } ?: throw FileIssue("Fișierul nu are un nume.")
        if (name.substringAfterLast('.').lowercase() !in setOf("csv", "xlsx") || '.' !in name)
            throw FileIssue("Alege un fișier CSV sau XLSX.")
        val bytes = resolver.openInputStream(uri)?.use { stream ->
            val output = ByteArrayOutputStream()
            val block = ByteArray(16384)
            while (true) {
                val n = stream.read(block)
                if (n < 0) break
                if (output.size() + n > fileLimit) throw FileIssue("Fișierul depășește 5 MiB.")
                output.write(block, 0, n)
            }
            output.toByteArray()
        } ?: throw FileIssue("Fișierul nu mai este disponibil.")
        if (bytes.isEmpty()) throw FileIssue("Fișierul este gol.")
        val checksum = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
        val intent = EventEntryIntent(activity, userId, endpoint, body("sha256" to checksum, "name" to name))
        check(accountId == sessionId && access.identity.userId == userId &&
            hasEvent && event.id == workspace && peopleCan("guest.import"))
        val response = upload(endpoint, name, bytes, intent.key())
        val result = response.getJSONObject("import")
        check(result.planId("workspaceId") == workspace && accountId == sessionId && access.identity.userId == userId)
        val id = UUID.fromString(result.getString("id")).toString()
        val history = (listOfNotNull(id, importPrefs.getString(scope,null)) + importPrefs.getString("$scope:history",null).orEmpty().split(","))
            .filter { it.isNotBlank() }.distinct().take(6)
        importPrefs.edit().putString(scope, id).putString("$scope:history",history.joinToString(","))
            .putString("$scope:job", response.getJSONObject("job").getString("id")).apply()
        id
    }, failure = { error ->
        when (error) {
            is FileIssue -> message(error.explanation)
            is SecurityException -> message("Accesul la fișier nu mai este disponibil. Selectează-l din nou.")
            is ApiError -> if (error.status == 403) restricted() else message(error.explanation)
            else -> message("Încărcarea nu a fost confirmată. Realege același fișier pentru a verifica importul.")
        }
    }) { if (hasEvent && event.id == workspace && access.identity.userId == userId && mediaApi.accountId == sessionId) importStatus(it) }
}

internal val importMappings = linkedMapOf("firstName" to "Prenume", "lastName" to "Nume", "household" to "Grup",
    "email" to "Email", "phone" to "Telefon")

internal fun WorkspaceFlow.importStatus(id: String, remap: Boolean = false, draft: ImportColumns? = null) {
    if (!peopleCan("guest.import")) return restricted()
    val endpoint = path("/guest-imports/" + Uri.encode(id))
    val jobId = if (importPrefs.getString(importScope, null) == id)
        importPrefs.getString("$importScope:job", null)?.let { runCatching { UUID.fromString(it) }.getOrNull() }
        else null
    request(call = {
        val data = fetch(endpoint) as JSONObject
        check(data.getString("workspaceId") == event.id && data.getString("id") == id)
        val rows = if (!data.importExpired() && data.optString("status") in listOf("ready_for_mapping", "ready_for_review"))
            (fetch("$endpoint/rows") as JSONObject).peopleItems() else emptyList()
        val code = if (data.optString("status") == "failed" && jobId != null) {
            try {
                val job = fetch("/jobs/$jobId") as JSONObject
                check(job.planId("workspaceId") == event.id && job.planId() == jobId.toString())
                job.optJSONObject("error")?.planString("code")
            } catch (error: ApiError) {
                if (error.sessionExpired) throw error
                null
            }
        } else null
        Triple(data, rows, code)
    },failure = { importError(id,it) }) { (data, rows, code) ->
        sectionPage(if (peopleFamily) "Importă invitați" else "Importă participanți", { importPage() })
        card(data.getString("sourceFileName"), "Alege alt fișier") { importPage() }
        if (data.importExpired()) {
            text("Importul a expirat. Încarcă un fișier actualizat.")
            return@request
        }
        when (data.optString("status")) {
            "uploaded", "parsing", "committing" -> {
                text("Se prelucrează fișierul. Poți reveni la ultimul import din lista participanților.")
                button("Verifică progresul") { importStatus(id) }
            }
            "completed" -> {
                text("Import încheiat", true)
                text("Rânduri importate · " + data.getInt("committedRows"))
                button("Vezi participanții") { people() }
                button("Raportul importului",false) { reviewImport(id) }
            }
            "expired" -> text("Importul a expirat. Încarcă un fișier actualizat.")
            "failed" -> {
                text("Nu am putut procesa fișierul.", true)
                text(when (code) {
                    "ENOENT" -> "Serviciul de import nu a găsit fișierul încărcat. Lista de persoane a rămas neschimbată."
                    "GUEST_IMPORT_INVALID_CSV" -> "Închide ghilimelele din fișierul CSV și încarcă fișierul corectat."
                    "GUEST_IMPORT_EMPTY" -> "Fișierul nu conține foi de calcul. Alege un fișier cu antete și cel puțin un rând de date."
                    "GUEST_IMPORT_ROW_LIMIT" -> "Lista are prea multe rânduri. Împarte lista în fișiere mai mici."
                    else -> "Verifică formatul fișierului înainte de a încărca lista din nou."
                })
                button("Înapoi la import", false) { importPage() }
            }
            "ready_for_mapping", "ready_for_review" -> {
                val total = data.getInt("totalRows")
                text(if (total == 1) "Un rând" else "$total rânduri")
                if (rows.isEmpty()) {
                    text("Nu am găsit date sub antetul coloanelor.")
                    return@request
                }
                mappingForm(data,rows,remap,draft)
            }
            else -> text("Verificarea nu este încă disponibilă.")
        }
    }
}
