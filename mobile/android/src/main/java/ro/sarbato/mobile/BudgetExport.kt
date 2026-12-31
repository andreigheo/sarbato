package ro.sarbato.mobile

import android.content.Intent
import android.net.Uri
import org.json.JSONObject
import java.io.OutputStream
import java.security.MessageDigest
import java.security.DigestInputStream
import java.time.LocalDate
import java.time.ZoneId
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

internal fun createOutput(name: String, mime: String) = Intent(Intent.ACTION_CREATE_DOCUMENT)
    .addCategory(Intent.CATEGORY_OPENABLE).setType(mime).putExtra(Intent.EXTRA_TITLE, name)

internal fun WorkspaceFlow.writeOutput(uri: Uri, writer: SarbatoApi.(OutputStream) -> Unit) {
    val sessionId = mediaApi.accountId ?: return restricted()
    val context = activity.applicationContext
    page("Descărcare", { home() }, event.title)
    request(call = {
        val temp = java.io.File.createTempFile("export-", ".part", context.cacheDir)
        try {
            temp.outputStream().use { writer(it) }
            check(accountId == sessionId && temp.length() > 0)
            requireNotNull(context.contentResolver.openOutputStream(uri, "wt")).use { output ->
                temp.inputStream().use { check(it.copyTo(output) == temp.length()) }
            }
        } finally { temp.delete() }
    }, failure = { error ->
        text((error as? ApiError)?.explanation ?: "Nu am putut salva fișierul. Verifică accesul și spațiul disponibil.")
        button("Înapoi acasă") { home() }
    }) {
        text("Fișierul a fost salvat.", true)
        button("Înapoi acasă") { home() }
    }
}

internal fun SarbatoApi.copyDocument(workspace: String, id: String, versionId: String, output: OutputStream) {
    val doc = readDocument(workspace, id)
    val version = doc.activeDocumentVersion()
    check(doc.getString("status") == "AVAILABLE" && version.planId() == versionId)
    val signed = fetch("/documents/$id/downloads?workspaceId=$workspace", "POST", JSONObject()) as JSONObject
    val download = signed.storageConnection()
    try {
        check(download.responseCode == 200)
        val digest = MessageDigest.getInstance("SHA-256")
        DigestInputStream(download.inputStream, digest).use { stream ->
            check(stream.copyTo(output) == version.getLong("sizeBytes"))
        }
        check(digest.digest().joinToString("") { "%02x".format(it) } == version.getString("contentHash"))
    } finally { download.disconnect() }
}

private fun String.safeFileName() = replace(Regex("""[\p{Cntrl}/\\:*?"<>|]"""), "_").trim('.', ' ').take(180)
    .ifEmpty { "Document" }

internal fun WorkspaceFlow.saveDocument(id: String, version: JSONObject) {
    val file = version.getString("fileNameSnapshot").safeFileName()
    val mime = version.getString("contentType")
    val versionId = version.planId()
    activity.workspaceResult(14213, createOutput(file, mime)) { uri ->
        if (!hasEvent || !event.capabilities.containsAll(listOf("document.read","document.download"))) return@workspaceResult restricted()
        val workspace = event.id
        writeOutput(uri) { output -> copyDocument(workspace, id, versionId, output) }
    }
}

internal const val DOCUMENT_ARCHIVE_DESTINATION = 14219
private data class DocumentSelection(val id: String, val version: String, val bucket: String, val title: String)

// Store only the scope, versions and filter state. Re-read titles and grants
// after the picker, and never select a replacement document automatically.
private data class ArchiveDraft(
    val versions: Map<String, String>, val selected: Set<String>, val expanded: Set<String>,
    val start: LocalDate?, val end: LocalDate?, val query: String
) : WorkspaceDraft {
    override val retryAfterAccessFailure = true
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.event.capabilities.containsAll(listOf("document.read", "document.download"))) {
            flow.restricted()
            return true
        }
        flow.sectionPage("Export", { flow.documents() })
        flow.saveForm = { this }
        flow.retainDuringRestore(this)
        flow.button("Încearcă din nou", false) { flow.retryPendingForm() }
        flow.prepareArchive(null, query, this)
        return true
    }
}

internal fun WorkspaceFlow.exportDocuments(available: List<JSONObject>, query: String = "") =
    prepareArchive(available, query, null)

private fun SarbatoApi.archiveAccess(workspace: String): JSONObject {
    val bootstrap = fetch("/workspaces/$workspace/bootstrap") as JSONObject
    val current = bootstrap.getJSONObject("workspace")
    check(current.planId() == workspace)
    val grants = bootstrap.getJSONObject("membership").getJSONArray("capabilities")
    val scopes = List(grants.length(), grants::getString)
    if (!scopes.containsAll(listOf("document.read", "document.download"))) throw ApiError("", 403)
    return current
}

private fun WorkspaceFlow.prepareArchive(available: List<JSONObject>?, query: String, draft: ArchiveDraft?) {
    if (!event.capabilities.containsAll(listOf("document.read","document.download"))) return restricted()
    val workspace = event.id
    request(call = {
        val current = archiveAccess(workspace)
        val suffix = if (query.isBlank()) "" else "&search=${Uri.encode(query)}"
        val documents = available ?: (fetch("/documents?workspaceId=$workspace$suffix") as JSONObject)
            .planItems().filter { it.planId() in requireNotNull(draft).versions }
        ZoneId.of(current.getString("timezone")) to documents
    },failure = { error ->
        if (error is ApiError && error.status == 403) restricted()
        else message("Nu s-au putut verifica accesul și fusul orar al evenimentului.")
    }) { (zone, documents) ->
        if (event.id == workspace) documentArchive(documents, zone, query, draft)
    }
}

private fun WorkspaceFlow.documentArchive(available: List<JSONObject>, zone: ZoneId, query: String, draft: ArchiveDraft?) {
    val workspace = event.id
    val user = access.identity.userId
    val controls = PlanSession(this, workspace, zone, null, event.capabilities, event.status == "active")
    val eligible = available.filter { it.planString("status") == "AVAILABLE" && it.planString("currentVersionId") != null }
        .distinctBy { it.planId() }
    val versions = eligible.associate { it.planId() to it.planId("currentVersionId") }
    var start = draft?.start
    var end = draft?.end
    val selected = draft?.selected?.filterTo(mutableSetOf()) { id ->
        id in versions && versions[id] == draft.versions[id]
    } ?: mutableSetOf()
    val expanded = draft?.expanded.orEmpty().toMutableSet()
    fun visible() = eligible.filter { row ->
        val date = row.planAt("createdAt")?.atZone(zone)?.toLocalDate()
        val a = start
        val b = end
        a == null || b == null || date != null && date in a..b
    }
    fun icon(resource: Int): android.graphics.drawable.Drawable {
        val symbol = ui.inlineIcon(resource, 41).apply { setTint(ui.ink) }
        val size = ui.iconPx(78)
        val inset = (size - symbol.bounds.width()) / 2
        return android.graphics.drawable.LayerDrawable(arrayOf(ui.box(ui.directoryTint, radius = 14), symbol)).apply {
            setLayerInset(1, inset, inset, inset, inset)
            setBounds(0, 0, size, size)
        }
    }
    fun show() {
        sectionPage("Export",{ documents() })
        protectPrivateForm(blockCapture = false)
        saveForm = { ArchiveDraft(versions, selected.toSet(), expanded.toSet(), start, end, query) }
        val rows = visible()
        selected.retainAll(rows.map { it.planId() }.toSet())
        val period = if (start != null && end != null) start?.planDate() + " – " + end?.planDate() else "Toate datele"
        if (rows.isEmpty()) text("Nu există documente disponibile în intervalul ales.")
        val groups = rows.groupBy { it.getString("documentType") }
        val short = groups.size in 1..3 && ui.height >= ui.px(1000) &&
            activity.resources.configuration.fontScale <= 1.15f
        if (short) peopleStretch(.10f)
        val refresh = mutableListOf<() -> Unit>()
        var update: () -> Unit = {}
        for ((key, group) in groups) {
            val label = documentTypes[key] ?: "Alte documente"
            val folder = check(label + " · " + group.size, group.all { it.planId() in selected })
            folder.apply {
                gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
                val mark = buttonDrawable
                if (mark != null) {
                    buttonDrawable = null
                    mark.setTintList(buttonTintList)
                    mark.setBounds(0, 0, ui.iconPx(56), ui.iconPx(56))
                }
                setCompoundDrawablesRelative(icon(R.drawable.document_folder), null, mark, null)
                compoundDrawablePadding = ui.gap(24)
                minimumHeight = ui.controlHeight(90)
            }
            folder.setOnClickListener {
                for (doc in group) {
                    if (folder.isChecked) selected.add(doc.planId()) else selected.remove(doc.planId())
                }
                update()
            }
            refresh.add { folder.isChecked = group.all { it.planId() in selected } }
            val scope = if (key in expanded) "Ascunde" else "Alege individual"
            button("$scope · $label",false) {
                if (!expanded.add(key)) expanded.remove(key)
                show()
            }
            if (key in expanded) for (doc in group) {
                val day = doc.planAt("createdAt")?.atZone(zone)?.toLocalDate()?.planDate()
                val isShared = doc.planString("workspaceId") != workspace || !doc.isNull("vendorOrganizationId")
                val item = listOfNotNull(doc.getString("title"),day,if (isShared) "Partajat" else null).joinToString(" · ")
                val entry = check(item,doc.planId() in selected)
                entry.setOnClickListener {
                    if (entry.isChecked) selected.add(doc.planId()) else selected.remove(doc.planId())
                    update()
                }
                refresh.add { entry.isChecked = doc.planId() in selected }
            }
            directoryDivider()
        }
        if (short) peopleStretch(.22f)
        text("Perioadă",true)
        button(period,false) {
            controls.choose("Perioadă",listOf("Toate datele","Ultimele 30 de zile","Alege intervalul")) { choice ->
                when (choice) {
                    0 -> { start = null; end = null; show() }
                    1 -> { start = controls.today.minusDays(29); end = controls.today; show() }
                    else -> controls.pickDate(start ?: controls.today.minusDays(29)) { first ->
                        controls.pickDate(end?.takeIf { it >= first } ?: maxOf(first,controls.today)) { last ->
                            if (last < first) message("Data finală trebuie să fie cel puțin egală cu cea de început.")
                            else { start = first; end = last; show() }
                        }
                    }
                }
            }
        }.apply {
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            setCompoundDrawablesRelative(icon(R.drawable.calendar), null,
                ui.inlineIcon(R.drawable.people_directory_next, 30).apply { setTint(ui.ink) }, null)
            compoundDrawablePadding = ui.gap(24)
            minimumHeight = ui.controlHeight(100)
        }
        text("Data creării · " + zone.id)
        if (short) peopleStretch(.20f)
        text("Format",true)
        text("ZIP",true).apply {
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            setCompoundDrawablesRelative(icon(R.drawable.team_document), null, null, null)
            compoundDrawablePadding = ui.gap(24)
            minimumHeight = ui.controlHeight(88)
        }
        text("Doar versiunile disponibile din rezultatele curente. Limita este de 100 de documente.")
        peopleStretch(if (short) .48f else 1f)
        val status = text("",true).apply {
            accessibilityLiveRegion = android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE
            minimumHeight = ui.gap(40)
            gravity = android.view.Gravity.CENTER_VERTICAL or android.view.Gravity.START
        }
        val download = button("Descarcă arhiva") {
            val files = rows.filter { it.planId() in selected }.map {
                DocumentSelection(it.planId(),it.planId("currentVersionId"),it.getString("documentType"),it.getString("title"))
            }
            if (files.isEmpty()) return@button message("Alege cel puțin un document din perioada selectată.")
            val info = listOf(event.title,period,"Documente · " + files.size,
                "Arhiva conține fișiere private. Oricine are acces la locul ales poate deschide copiile.")
            confirm("Descarci arhiva?",info.joinToString("\n"),"Descarcă") {
                activity.workspaceResult(DOCUMENT_ARCHIVE_DESTINATION, createOutput("Documente.zip","application/zip")) { uri ->
                    saveDocumentArchive(workspace,user,files,query,uri)
                }
            }
        }
        centerIcon(download, ui.inlineIcon(R.drawable.document_download, 36).apply { setTintList(download.textColors) })
        update = {
            refresh.forEach { it() }
            val count = rows.count { it.planId() in selected }
            status.text = "Documente selectate · $count din " + rows.size
            download.isEnabled = count > 0
            download.alpha = if (download.isEnabled) 1f else .52f
        }
        update()
    }
    show()
    if (draft != null && !selected.containsAll(draft.selected)) {
        message("Unele documente s-au schimbat sau nu mai sunt disponibile. Verifică selecția înainte de descărcare.")
    }
}

private fun WorkspaceFlow.saveDocumentArchive(workspace: String, user: String, files: List<DocumentSelection>, query: String, uri: Uri) {
    if (!hasEvent || event.id != workspace || access.identity.userId != user ||
        !event.capabilities.containsAll(listOf("document.read","document.download"))) return restricted()
    val sessionId = mediaApi.accountId ?: return restricted()
    writeOutput(uri) { output ->
        ZipOutputStream(output.buffered()).use { archive ->
            for ((index,item) in files.withIndex()) {
                check(accountId == sessionId && access.identity.userId == user)
                val document = readDocument(workspace,item.id)
                check(document.planString("status") == "AVAILABLE" && document.planString("title") == item.title &&
                    document.getString("documentType") == item.bucket && document.planId("currentVersionId") == item.version)
                val name = document.activeDocumentVersion().getString("fileNameSnapshot").safeFileName()
                val folder = documentTypes[item.bucket] ?: "Alte documente"
                archive.putNextEntry(ZipEntry("$folder/" + (index + 1) + "-" + name))
                copyDocument(workspace,item.id,item.version,archive)
                archive.closeEntry()
            }
            check(accountId == sessionId && access.identity.userId == user)
        }
        // The signed transfer may have outlived membership. Keep the ZIP private
        // until the service confirms access again, before opening the destination.
        val suffix = if (query.isBlank()) "" else "&search=${Uri.encode(query)}"
        val visible = (fetch("/documents?workspaceId=$workspace$suffix") as JSONObject)
            .planItems().associateBy { it.planId() }
        for (item in files) {
            val current = visible[item.id] ?: throw ApiError("", 403)
            check(current.planString("status") == "AVAILABLE" && current.planString("title") == item.title &&
                current.planString("documentType") == item.bucket && current.planString("currentVersionId") == item.version)
        }
        archiveAccess(workspace)
        check(accountId == sessionId && access.identity.userId == user)
    }
}

internal fun WorkspaceFlow.budgetExport(type: String) {
    page("Export", { budget() }, if (type == "budget") "Buget" else "Scadențe")
    for (format in listOf("xlsx", "csv")) button("Exportă ${format.uppercase()}", format == "xlsx") {
        commercialFile(path("/commercial-exports"), body("type" to type, "format" to format), format)
    }
}

internal fun WorkspaceFlow.commercialFile(route: String, payload: JSONObject, format: String) {
    val intent = EventEntryIntent(activity, access.identity.userId, route, payload)
    request(call = {
        val result = fetch(route, "POST", payload, key = intent.key()) as JSONObject
        val id = result.getJSONObject("job").planId()
        intent.complete()
        id
    }) { exportJob(it, format) }
}

private fun WorkspaceFlow.exportJob(id: String, format: String) {
    request(call = {
        (fetch("/jobs/$id") as JSONObject).also { check(it.planId("workspaceId") == event.id && it.planId() == id) }
    }) { job ->
        page("Export", { home() }, event.title)
        when (job.getString("status")) {
            "completed" -> button("Descarcă ${format.uppercase()}") {
                val mime = when (format) {
                    "pdf" -> "application/pdf"
                    "csv" -> "text/csv"
                    else -> "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                }
                activity.workspaceResult(14214, createOutput("Sarbato.$format", mime)) { uri ->
                    val workspace = event.id
                    writeOutput(uri) { output ->
                        check((fetch("/jobs/$id") as JSONObject).planId("workspaceId") == workspace)
                        downloadArtifact(id, output)
                    }
                }
            }
            "queued", "running", "retrying" -> {
                setupProgress(job.getInt("progress"))
                text("Pregătim fișierul.")
                val refresh = button("Verifică starea") { exportJob(id, format) }
                refresh.postDelayed({
                    if (refresh.isShown && refresh.hasWindowFocus()) exportJob(id, format)
                }, 3000)
            }
            else -> text("Exportul nu s-a încheiat. Revino la document sau la buget pentru o nouă încercare.")
        }
        button("Înapoi acasă", false) { home() }
    }
}
