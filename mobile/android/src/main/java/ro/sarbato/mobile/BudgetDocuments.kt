package ro.sarbato.mobile

import android.content.ContentValues
import android.content.Intent
import android.net.Uri
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.widget.Button
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.time.Instant
import java.util.UUID
import java.util.concurrent.CompletableFuture
import java.util.concurrent.TimeUnit

internal val documentTypes = mapOf("CONTRACT" to "Contracte", "CONTRACT_ATTACHMENT" to "Anexe la contract",
    "EXPENSE_RECEIPT" to "Facturi și chitanțe", "PAYMENT_EVIDENCE" to "Dovezi de plată",
    "BOOKING_DOCUMENT" to "Rezervări", "OTHER" to "Alte documente")
internal val documentStates = mapOf("DRAFT" to "Schiță", "AVAILABLE" to "Disponibil", "PROCESSING" to "În verificare",
    "QUARANTINED" to "Fișier blocat", "ARCHIVED" to "Arhivat", "DELETED" to "Șters")
private val scopes = mapOf("BOOKING" to "BOOKING_DOCUMENT", "CONTRACT" to "CONTRACT_ATTACHMENT",
    "EXPENSE" to "EXPENSE_RECEIPT", "PAYMENT" to "PAYMENT_EVIDENCE")
private val purposes = mapOf("BOOKING" to "Rezervare", "CONTRACT" to "Contract",
    "EXPENSE" to "Cheltuială", "PAYMENT" to "Plată")
private val documentRoutes = mapOf("BOOKING" to "bookings", "CONTRACT" to "contracts",
    "EXPENSE" to "expenses", "PAYMENT" to "payments")

internal fun WorkspaceFlow.budgetFiles() {
    // Re-read the budget and capabilities when leaving Acte, including after switching lists.
    if ("contract.read" in event.capabilities) contracts(fromBudget = true) else documents(fromBudget = true)
}

internal fun WorkspaceFlow.canUploadDocument() = event.status == "active" &&
    event.capabilities.containsAll(listOf("document.read", "document.upload", "document.write"))

internal fun WorkspaceFlow.documents(fromBudget: Boolean = false) = documentList("", null, fromBudget)

internal fun WorkspaceFlow.discardScan() {
    // Drop the bitmap and the form checkpoint before waiting for a network read.
    sectionPage("Documente", { more() })
    button("Încearcă din nou", false) { documents() }
    DocumentListDraft("", null, false).restore(this)
}

private data class DocumentListDraft(val query: String, val kind: String?, val fromBudget: Boolean) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        flow.resumeReadOnReturn(this) { flow.documentList(query, kind, fromBudget) }
        return true
    }
}

private fun WorkspaceFlow.documentList(query: String, kind: String?, fromBudget: Boolean) {
    if ("document.read" !in event.capabilities) {
        restricted()
        return
    }
    val suffix = if (query.isBlank()) "" else "&search=${Uri.encode(query)}"
    request(call = {
        val result = fetch("/documents?workspaceId=${event.id}$suffix") as JSONObject
        result.planItems()
    }) { documents ->
        val origin = DocumentListDraft(query, kind, fromBudget)
        val upload = if (canUploadDocument()) "Încarcă document" to { chooseUpload(null, null, origin) } else null
        sectionPage(kind?.let { documentTypes[it] } ?: "Documente", {
            if (kind != null || query.isNotBlank()) documents(fromBudget)
            else if (fromBudget) budget() else more()
        }, create = upload, createBackground = ui.directoryTint, createIcon = R.drawable.document_upload)
        saveForm = { origin }
        add(directorySearch("Caută un document", query, fieldHeight = 67) {
            documentList(it, kind, fromBudget)
        }.row, if (ui.height >= ui.width * 2) 28 else 14)
        if ("contract.read" in event.capabilities) documentTabs(1, fromBudget)
        val visible = documents.filter { kind == null || it.getString("documentType") == kind }
        if (visible.isEmpty()) text("Nu am găsit documente.")
        if (documents.size == 100) text("Sunt afișate cele mai recente 100 de rezultate. Restrânge căutarea pentru restul.")
        if (kind == null && documents.isNotEmpty()) {
            text("Dosare", true)
            documents.groupBy { it.getString("documentType") }.forEach { (type, group) ->
                householdLink(R.drawable.document_folder, documentTypes[type] ?: "Alte documente",
                    if (group.size == 1) "1 document" else "${group.size} documente") {
                    documentList(query, type, fromBudget)
                }
            }
        }
        if (visible.isNotEmpty()) text("Recente", true)
        for (doc in visible) {
            householdLink(R.drawable.contract_sheet, doc.getString("title"),
                documentStates[doc.optString("status")] ?: "Verifică starea") {
                documentDetail(doc.planId()) { documentList(query, kind, fromBudget) }
            }
        }
        val available = visible.filter { it.optString("status") == "AVAILABLE" }
        if (available.isNotEmpty() && "document.download" in event.capabilities)
            budgetAction("Exportă documente", false) { exportDocuments(available, query) }
        if (upload != null) {
            peopleStretch()
            val scan = planAction("Scanează documentul", false) { scanDocument() }
            val image = planAction("Scanează dintr-o imagine", false) { scanFromImage() }
            val gap = ui.gap(12)
            val width = (ui.px(444) - gap) / 2
            if (listOf(scan, image).all { it.paint.measureText(it.text.toString()) + it.paddingLeft + it.paddingRight <= width }) {
                add(android.widget.LinearLayout(activity).apply {
                    addView(scan, width, -2)
                    addView(image, android.widget.LinearLayout.LayoutParams(width, -2).apply { marginStart = gap })
                }, 12)
            } else {
                add(scan, 12)
                add(image, 5)
            }
            val button = budgetAction(upload.first, click = upload.second)
            centerIcon(button, ui.inlineIcon(R.drawable.document_upload, 36).apply { setTint(button.currentTextColor) })
        }
    }
}

internal fun SarbatoApi.readDocument(workspace: String, id: String) =
    (fetch("/documents/${UUID.fromString(id)}?workspaceId=$workspace") as JSONObject).also {
        require(it.planId() == id)
    }

internal fun JSONObject.activeDocumentVersion() =
    planItems("versions").single { it.planId() == planId("currentVersionId") }

internal fun WorkspaceFlow.documentDetail(id: String, poll: Int = 0, returnTo: () -> Unit = { documents() }) {
    if ("document.read" !in event.capabilities) return restricted()
    request(call = { readDocument(event.id, id) }) { doc ->
        page(doc.getString("title"), returnTo, documentTypes[doc.optString("documentType")])
        val classification = when (doc.planString("classification")) {
            "WEDDING_PRIVATE" -> "Document privat al organizatorilor"
            "COMMERCIAL" -> "Document comercial"
            "CONTRACTUAL" -> "Document contractual"
            "FINANCIAL" -> "Document financiar"
            "SENSITIVE" -> "Document sensibil"
            "SHARED_PARTIES" -> "Document partajat între părți"
            else -> null
        }
        classification?.let { text(it) }
        val status = doc.getString("status")
        text(documentStates[status] ?: "Document indisponibil", true)
        doc.planString("description")?.let { text(it) }
        val version = doc.planItems("versions").firstOrNull { it.planId() == doc.planString("currentVersionId") }
        version?.let {
            budgetCard(it.getString("fileNameSnapshot"), "Versiunea ${it.getInt("versionNumber")} · ${it.getLong("sizeBytes")} octeți")
        }
        for (link in doc.planItems("links")) {
            val kind = link.getString("resourceType")
            if (link.planString("workspaceId") != event.id) continue
            val resource = link.planId("resourceId")
            when {
                kind == "CONTRACT" && "contract.read" in event.capabilities ->
                    budgetCard("Contract", "Deschide contractul") { budgetContract(resource) }
                kind == "BOOKING" && "booking.read" in event.capabilities ->
                    budgetCard("Rezervare", "Deschide rezervarea") { budgetBooking(resource) { documentDetail(id, returnTo = returnTo) } }
                kind == "PAYMENT" && event.capabilities.containsAll(listOf("budget.read", "payment.read")) ->
                    budgetCard("Plată", "Deschide plata") {
                        openBudget {
                            payments.singleOrNull { it.planId() == resource }?.let { paymentDetail(it) }
                                ?: flow.message("Plata nu mai este disponibilă.")
                        }
                    }
                kind == "EXPENSE" && event.capabilities.containsAll(listOf("budget.read", "expense.read")) ->
                    budgetCard("Cheltuială", "Deschide cheltuiala") {
                        openBudget {
                            val expense = expenses.singleOrNull { it.planId() == resource }
                            val line = items.singleOrNull { it.planId() == expense?.planString("budgetItemId") }
                            if (expense != null && line != null) expenseForm(line, expense)
                            else flow.message("Cheltuiala nu mai este disponibilă.")
                        }
                    }
                else -> purposes[kind]?.let { text("Legat de · $it") }
            }
        }
        if (status == "AVAILABLE" && version != null && "document.download" in event.capabilities) {
            savedPreview(id, version.planId(), version.getString("contentType"))
            budgetAction("Descarcă documentul") { saveDocument(id, version) }
        }
        if (status == "PROCESSING") text("Descărcarea devine disponibilă după verificarea fișierului.")
        if (status == "QUARANTINED") text("Fișierul a fost izolat la verificare. Previzualizarea, descărcarea și exportul sunt blocate.")
        val refresh = budgetAction("Verifică starea", false) { documentDetail(id, returnTo = returnTo) }
        if (status == "PROCESSING" && poll > 0) refresh.postDelayed({
            if (refresh.isShown && refresh.hasWindowFocus()) documentDetail(id, poll - 1, returnTo)
        },3500)
        documentActions(doc) { documentDetail(id, returnTo = returnTo) }
    }
}

internal fun WorkspaceFlow.documentAttachment(kind: String, id: String) {
    if (canUploadDocument()) button("Atașează document", false) { chooseUpload(kind, id) }
    if (canUploadDocument() && kind in documentRoutes.keys) {
        button("Scanează dovada", false) { scanDocument(kind, id) }
        button("Scanează dintr-o imagine", false) { scanFromImage(kind, id) }
    }
}

internal fun WorkspaceFlow.chooseUpload(kind: String?, id: String?, origin: WorkspaceDraft? = null) {
    if (!canUploadDocument()) {
        restricted()
        return
    }
    val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
        .setType("*/*").putExtra(Intent.EXTRA_MIME_TYPES, if (kind == "CONTRACT" || kind == "BOOKING")
            arrayOf("application/pdf") else arrayOf("application/pdf", "image/png", "image/jpeg", "image/webp"))
    activity.workspaceResult(14211, intent) { uri -> newDocument(uri, kind, id, false, origin = origin) }
}

internal fun WorkspaceFlow.scanDocument(kind: String? = null, id: String? = null) {
    if (!canUploadDocument() || kind != null && !peopleCan(kind.lowercase()+".read")) return restricted()
    val resolver = activity.contentResolver
    val output = runCatching {
        resolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, ContentValues().apply {
            put(MediaStore.Images.Media.DISPLAY_NAME, "Sarbato-${UUID.randomUUID()}.jpg")
            put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg")
            put(MediaStore.Images.Media.IS_PENDING, 1)
        })
    }.getOrNull()
    if (output == null) {
        message("Nu am putut pregăti captura. Poți alege un fișier existent.")
        return
    }
    val capture = Intent(activity, DocumentCameraActivity::class.java)
        .putExtra(MediaStore.EXTRA_OUTPUT, output)
        .putExtra(DocumentCameraActivity.THEME, access.theme)
    try {
        activity.workspaceResult(14212, capture, output) { uri -> reviewDocumentScan(uri,kind,id, cameraOutput = true) }
    } catch (_: SecurityException) {
        activity.fileSelection = null
        message("Camera nu este disponibilă. Poți alege un fișier existent.")
    }
    if (activity.fileSelection == null) runCatching { resolver.delete(output, null, null) }
}

// Keep the temporary URI or in-memory scan, the return destination and typed
// fields in the session-bound pending form, never in the saved Activity bundle.
internal class DocumentUploadDraft(
    val uri: Uri, val kind: String?, val id: String?, val captured: Boolean, val scan: DocumentScan?,
    val title: String, val description: String, val privateAccess: Boolean, val expanded: Boolean,
    val type: String, val link: String?, val target: String?, val folder: String?, val origin: WorkspaceDraft?
) : WorkspaceDraft {
    override val retryAfterAccessFailure = true

    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.canUploadDocument() || scan?.image?.isRecycled == true ||
            link != null && !flow.peopleCan(link.lowercase() + ".read")) {
            flow.restricted()
            return true
        }
        if (folder == null && link == null) {
            flow.newDocument(uri, kind, id, captured, scan = scan, origin = origin, draft = this)
        } else with(flow) {
            val workspace = event.id
            resumeReadOnReturn(this@DocumentUploadDraft) {
                request(call = {
                    val association = if (link != null) {
                        val rows = fetch("/workspaces/$workspace/${documentRoutes.getValue(link)}") as JSONObject
                        rows.planItems().single { it.planString("workspaceId") == workspace &&
                            it.planId() == target }.associationLabel(link)
                    } else null
                    val folderName = folder?.let { key ->
                        documentFolders(workspace).single { it.planId() == key }.getString("name")
                    }
                    association to folderName
                }, failure = { error ->
                    if (error.temporaryAccessFailure()) {
                        sectionPage("Verificăm accesul", { discardScan() })
                        retainDuringRestore(this@DocumentUploadDraft)
                        saveForm = { this@DocumentUploadDraft }
                        text("Nu am putut verifica dosarul sau legătura. Fișierul nu a fost încărcat.")
                        button("Încearcă din nou") { retryPendingForm() }
                        button(if (scan == null) "Renunță la fișier" else "Renunță la fotografie", false) { discardScan() }
                    } else restricted()
                }) { (association, folderName) ->
                    newDocument(uri, kind, id, captured, scan = scan, origin = origin, draft = this@DocumentUploadDraft,
                        linkLabel = association, folderLabel = folderName)
                }
            }
        }
        return true
    }
}

// The worker may finish after a rotation. Keep the outcome, never the upload
// callback or Activity, and do not replay a write when the screen is restored.
private class DocumentSave(private val draft: DocumentUploadDraft) : WorkspaceDraft {
    override val retryAfterAccessFailure = true
    private val outcome = CompletableFuture<Result<String>>()

    fun execute(upload: () -> String): String {
        val result = runCatching(upload)
        outcome.complete(result)
        return result.getOrThrow()
    }

    override fun restore(flow: WorkspaceFlow): Boolean {
        if ("document.read" !in flow.event.capabilities) return false
        with(flow) {
            sectionPage("Documente", { discardScan() })
            saveForm = { this@DocumentSave }
            retainDuringRestore(this@DocumentSave)
            text(if (draft.scan == null) "Verificăm salvarea documentului." else "Verificăm salvarea scanării.")
            button("Verifică starea", false) { retryPendingForm() }
            request(call = { outcome.get(60, TimeUnit.SECONDS).getOrThrow() }, failure = { error ->
                when {
                    !outcome.isDone -> message("Salvarea este în curs. Verifică din nou în câteva momente.")
                    error is ApiError && error.status == 403 -> restricted()
                    else -> {
                        sectionPage("Salvare neconfirmată", { discardScan() })
                        saveForm = { this@DocumentSave }
                        text("Verifică lista documentelor înainte de a salva din nou.")
                        button("Deschide documentele") { discardScan() }
                        if (canUploadDocument()) button(if (draft.scan == null) "Revino la document" else "Revino la scanare", false) {
                            retainDuringRestore(draft)
                            retryPendingForm()
                        }
                    }
                }
            }) { id -> documentDetail(id, 3) }
        }
        return true
    }
}

internal fun WorkspaceFlow.newDocument(uri: Uri, kind: String?, id: String?, captured: Boolean,
                                       replacing: JSONObject? = null, scan: DocumentScan? = null,
                                       origin: WorkspaceDraft? = null, draft: DocumentUploadDraft? = null,
                                       linkLabel: String? = null, folderLabel: String? = null) {
    val resolver = activity.contentResolver
    fun removeCapture() {
        if (captured && scan == null) runCatching { resolver.delete(uri, null, null) }
    }
    if (!canUploadDocument() || (kind != null && "${kind.lowercase()}.read" !in event.capabilities) ||
        (replacing != null && (replacing.planString("workspaceId") != event.id || replacing.planString("status") != "AVAILABLE"))) {
        removeCapture()
        restricted()
        return
    }
    sectionPage(if (replacing == null) "Document nou" else "Versiune nouă", {
        removeCapture()
        when {
            scan != null -> discardScan()
            replacing != null -> documentDetail(replacing.planId())
            origin != null -> origin.restore(this)
            else -> documents()
        }
    })
    val file = if (scan != null) "Document-scanat.pdf" else runCatching {
        resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) it.getString(0) else null
        }
    }.getOrNull()?.take(255) ?: "Document"
    val mime = if (scan != null) "application/pdf" else runCatching { resolver.getType(uri) }.getOrNull().orEmpty()
    fun stream() = scan?.bytes?.inputStream() ?: requireNotNull(resolver.openInputStream(uri))
    val fullSheet = replacing == null && kind == null && ui.height >= ui.width * 2 &&
        activity.resources.configuration.fontScale <= 1.15f
    protectPrivateForm(captured)
    if (scan != null) {
        val tallScan = ui.height >= ui.width * 2 && activity.resources.configuration.fontScale <= 1.15f
        val frameWidth = ui.px(428)
        val pad = ui.px(18)
        val scanHeight = (frameWidth - 2 * pad) * scan.image.height.toLong() / scan.image.width + 2 * pad
        val frameHeight = if (tallScan) scanHeight.coerceIn(ui.px(314).toLong(), ui.px(350).toLong()).toInt()
            else ui.gap(350)
        ui.add(android.widget.ImageView(activity).apply {
            contentDescription = "Previzualizarea scanării PDF"
            scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
            background = ui.box(ui.directoryTint,radius=18)
            setPadding(pad, pad, pad, pad)
            setImageBitmap(scan.image)
        },frameWidth,frameHeight,ui.gap(if (tallScan) 41 else 14))
    } else if (mime.startsWith("image/") || mime == "application/pdf") localPreview(uri, mime, fullSheet)
    text(file,true).apply {
        gravity = android.view.Gravity.CENTER
        if (fullSheet) {
            minimumHeight = ui.px(48)
            (layoutParams as android.widget.LinearLayout.LayoutParams).bottomMargin = ui.px(23)
        }
    }
    if (scan != null) {
        val again = formButton("Scanează din nou", false) {
            if (captured) scanDocument(kind,id) else scanFromImage(kind,id)
        }
        val cancel = formButton("Renunță la fotografie", false) { discardScan() }
        val spacing = ui.gap(12)
        val half = (ui.px(444) - spacing) / 2
        if (listOf(again, cancel).all {
            it.paint.measureText(it.text.toString()) + it.paddingLeft + it.paddingRight <= half
        }) {
            add(android.widget.LinearLayout(activity).apply {
                addView(again, half, -2)
                addView(cancel, android.widget.LinearLayout.LayoutParams(half, -2).apply { marginStart = spacing })
            }, 6)
        } else {
            add(again, 6)
            add(cancel, 6)
        }
    } else if (captured) button("Renunță la fotografie", false) {
        removeCapture()
        discardScan()
    }
    var link = draft?.link ?: kind
    var target = draft?.target ?: id
    var type = draft?.type ?: replacing?.getString("documentType") ?: scopes[link] ?: "OTHER"
    val pdf = mime == "application/pdf"
    val allowed = documentTypes.filterKeys { pdf || it !in setOf("CONTRACT", "CONTRACT_ATTACHMENT", "BOOKING_DOCUMENT") }
    val actions = PlanSession(this, event.id, java.time.ZoneId.systemDefault(), null, event.capabilities, true)
    fun Button.documentChoice(symbol: Int) {
        if (!fullSheet) return
        gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
        val foreground = ui.ink
        setTextColor(foreground)
        setCompoundDrawablesRelative(ui.inlineIcon(symbol, 42).apply { setTint(foreground) }, null,
            ui.inlineIcon(R.drawable.people_directory_next, 30).apply { setTint(foreground) }, null)
        compoundDrawablePadding = ui.gap(22)
        minimumHeight = maxOf(ui.minTouch, ui.px(72))
        setPadding(0, ui.gap(8), 0, ui.gap(8))
        background = android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(ui.directoryTint), null, ui.box(android.graphics.Color.WHITE))
        (layoutParams as android.widget.LinearLayout.LayoutParams).topMargin = 0
        directoryDivider()
    }
    if (fullSheet) directoryDivider()
    lateinit var category: Button
    category = button("Tip · ${documentTypes[type]}", false) {
        if (link != null) message("Tipul este stabilit de legătura aleasă.")
        else actions.choose("Tip de document", allowed.values.toList()) { index ->
            type = allowed.keys.elementAt(index)
            category.text = "Tip · ${documentTypes[type]}"
        }
    }
    category.documentChoice(R.drawable.team_document)
    if (replacing != null) {
        category.isEnabled = false
        text("Noua versiune devine curentă și păstrează legăturile și accesul documentului. Descărcarea va fi disponibilă după verificare.")
    } else if (kind == null) {
        val options = purposes.keys.filter { "${it.lowercase()}.read" in event.capabilities &&
            (pdf || it !in listOf("CONTRACT", "BOOKING")) }
        if (options.isNotEmpty()) {
            lateinit var button: Button
            button = button(linkLabel?.let { "Legat de · $it" } ?: "Leagă de o înregistrare", false) {
                actions.choose("Legătură", listOf("Fără legătură") + options.map { purposes.getValue(it) }) { index ->
                    if (index == 0) {
                        link = null
                        target = null
                        type = "OTHER"
                        category.text = "Tip · " + documentTypes[type]
                        button.text = "Leagă de o înregistrare"
                    } else {
                        val selected = options[index - 1]
                        if (replacing == null) checkpointEditor()
                        request(call = {
                            (fetch(path("/${documentRoutes.getValue(selected)}")) as JSONObject).planItems()
                                .filter { it.planId("workspaceId") == event.id }
                        }) { rows ->
                            if (rows.isEmpty()) message("Nu există înregistrări disponibile.")
                            else {
                                val labels = rows.map { row -> row.associationLabel(selected) }
                                actions.choose(purposes.getValue(selected), labels) { position ->
                                    link = selected
                                    target = rows[position].planId()
                                    type = scopes.getValue(selected)
                                    category.text = "Tip · ${documentTypes[type]}"
                                    button.text = "Legat de · ${labels[position]}"
                                }
                            }
                        }
                    }
                }
            }
            button.documentChoice(R.drawable.calendar)
        }
    } else text("Legat de · ${purposes[kind]}")
    val privateDocument = if (replacing == null) check("Clasificare privată · organizatori", draft?.privateAccess ?: true) else null
    if (fullSheet) directoryDivider()
    val details = if (replacing == null) button("Titlu, descriere și dosar", false) {} else null
    details?.documentChoice(R.drawable.document_folder)
    val startDetails = ui.content.childCount
    val title = input("Titlu", draft?.title ?: replacing?.planString("title") ?: if (captured || scan != null) "Document scanat" else file, limit = 180)
    title.isEnabled = replacing == null
    val description = if (replacing == null) officeNote("Descriere, opțional",draft?.description.orEmpty(),2000) else null
    var folderId: String? = draft?.folder
    if (replacing == null) {
        val folder = button("Dosar · " + (folderLabel ?: "Fără dosar"),false) {}
        folder.setOnClickListener {
            if (replacing == null) checkpointEditor()
            request(call = { documentFolders(event.id) }) { folders ->
                if (folders.isEmpty()) message("Evenimentul nu are dosare. Poți salva documentul fără dosar.")
                else actions.choose("Dosar",listOf("Fără dosar") + folders.map { it.getString("name") }) { position ->
                    val choice = folders.getOrNull(position-1)
                    folderId = choice?.planId()
                    folder.text = "Dosar · " + (choice?.getString("name") ?: "Fără dosar")
                }
            }
        }
    }
    text("Accesul respectă permisiunile evenimentului. Nu se acordă drepturi suplimentare.")
    if (details != null) {
        val fields = (startDetails until ui.content.childCount).map { ui.content.getChildAt(it) }
        fun expand(open: Boolean) {
            fields.forEach { it.visibility = if (open) android.view.View.VISIBLE else android.view.View.GONE }
            details.text = if (open) "Ascunde detaliile" else "Titlu, descriere și dosar"
        }
        expand(draft?.expanded == true)
        details.setOnClickListener {
            if (title.isShown && title.entryValue.isBlank()) title.requiredText(1)
            else expand(!title.isShown)
        }
    }
    if (replacing == null) {
        saveForm = {
            DocumentUploadDraft(uri, kind, id, captured, scan, title.text.toString(), description?.text?.toString().orEmpty(),
                privateDocument?.isChecked != false, title.visibility == android.view.View.VISIBLE, type, link, target, folderId, origin)
        }
        // The thumbnail request can still be blocking when Android recreates this screen.
        if (scan == null) saveForm?.invoke()?.let { retainDuringRestore(it) }
    }
    peopleStretch()
    button("Salvează") {
        val name = title.requiredText(1) ?: return@button
        val purpose = when (type) {
            "CONTRACT" -> "CONTRACT_ATTACHMENT"
            "OTHER" -> "GENERAL_COMMERCIAL_DOCUMENT"
            else -> type
        }
        val max = (if (type == "EXPENSE_RECEIPT" || type == "PAYMENT_EVIDENCE") 15 else 25) * 1024 * 1024
        if ((!pdf && type !in listOf("OTHER", "EXPENSE_RECEIPT", "PAYMENT_EVIDENCE")) ||
            mime !in listOf("application/pdf", "image/jpeg", "image/png", "image/webp")) {
            message("Alege un PDF sau o imagine JPEG, PNG ori WebP. Contractele și rezervările necesită PDF.")
            return@button
        }
        val classification = replacing?.planString("classification") ?: if (privateDocument?.isChecked == true) "WEDDING_PRIVATE" else when (purpose) {
            "CONTRACT_ATTACHMENT" -> "CONTRACTUAL"
            "EXPENSE_RECEIPT", "PAYMENT_EVIDENCE" -> "FINANCIAL"
            else -> "COMMERCIAL"
        }
        val document = body("workspaceId" to event.id, "title" to name, "documentType" to type,
            "classification" to classification)
        if (link != null) document.put("resourceType", link).put("resourceId", target)
        val folder = folderId
        if (folder != null) document.put("folderId",folder)
        description?.entryValue?.takeIf { it.isNotBlank() }?.let { document.put("description",it) }
        val user = access.identity.userId
        val sessionId = mediaApi.accountId ?: return@button restricted()
        val context = activity.applicationContext
        val selected = link
        val resourceId = target
        val pendingSave = (saveForm?.invoke() as? DocumentUploadDraft)?.let(::DocumentSave)
        if (pendingSave != null) retainDuringRestore(pendingSave)
        fun SarbatoApi.upload(): String {
            check(accountId == sessionId && access.identity.userId == user && event.id == document.getString("workspaceId"))
            if (folder != null) check(documentFolders(event.id).any { it.planId() == folder })
            if (selected != null) {
                val resources = fetch(path("/" + documentRoutes.getValue(selected))) as JSONObject
                check(resources.planItems().any { it.planId("workspaceId") == event.id && it.planId() == resourceId })
            }
            val digest = MessageDigest.getInstance("SHA-256")
            val size = stream().use { stream ->
                val buffer = ByteArray(64 * 1024)
                var total = 0
                while (true) {
                    val count = stream.read(buffer)
                    if (count < 0) break
                    total += count
                    if (total > max) throw ApiError("UPLOAD_MISMATCH", 413)
                    digest.update(buffer, 0, count)
                }
                total
            }
            if (size == 0) throw ApiError("UPLOAD_MISMATCH", 413)
            val checksum = digest.digest().joinToString("") { "%02x".format(it) }
            if (replacing != null) {
                val latest = readDocument(event.id, replacing.planId())
                if (latest.planVersion() != replacing.planVersion() || latest.planString("workspaceId") != event.id ||
                    latest.planString("status") != "AVAILABLE") throw ApiError("VERSION_CONFLICT", 412)
                if (latest.planItems("versions").any { it.planString("contentHash") == checksum })
                    throw ApiError("DUPLICATE_CONTENT", 409)
            }
            val metadata = body("workspaceId" to event.id, "purpose" to purpose, "originalFileName" to file,
                "contentType" to mime, "sizeBytes" to size, "checksumSha256" to checksum)
            val scope = if (replacing == null) document.toString() else "${replacing.planId()}/${replacing.planVersion()}"
            val upload = EventEntryIntent(context, user, "/uploads/$scope", metadata)
            val session = try {
                fetch("/uploads", "POST", metadata, key = upload.key()) as JSONObject
            } catch (error: ApiError) {
                if (error.status == 410) upload.complete()
                throw error
            }
            val uploadId = session.planId()
            if (session.getString("status") != "COMPLETED") {
                val signed = session.getJSONObject("upload")
                require(signed.getString("method") == "PUT")
                val connection = signed.storageConnection()
                try {
                    connection.requestMethod = "PUT"
                    connection.doOutput = true
                    connection.setFixedLengthStreamingMode(size)
                    check(signed.getJSONObject("headers").getString("Content-Type") == mime)
                    connection.setRequestProperty("Content-Type",mime)
                    connection.outputStream.use { output ->
                        stream().use { check(it.copyTo(output) == size.toLong()) }
                    }
                    check(connection.responseCode in 200..299)
                } finally { connection.disconnect() }
                fetch("/uploads/$uploadId/complete", "POST", body("checksumSha256" to checksum))
            }
            val record = fetch("/uploads/$uploadId") as JSONObject
            check(record.planId("workspaceId") == event.id && record.getString("status") == "COMPLETED" &&
                record.planId() == uploadId && record.getString("purpose") == purpose &&
                record.getString("expectedChecksum") == checksum && !record.isNull("storageObjectId"))
            check(accountId == sessionId && access.identity.userId == user && event.id == document.getString("workspaceId"))
            if (selected != null) {
                val targets = fetch(path("/" + documentRoutes.getValue(selected))) as JSONObject
                if (targets.planItems().none { it.planId("workspaceId") == event.id && it.planId() == resourceId })
                    throw ApiError("VERSION_CONFLICT",412)
            }
            document.put("uploadSessionId", uploadId)
            val documentId = if (replacing == null) {
                (fetch("/documents", "POST", document, key = uploadId) as JSONObject).planId()
            } else {
                val destination = replacing.planId()
                val version = fetch("/documents/$destination/versions?workspaceId=${event.id}", "POST",
                    body("uploadSessionId" to uploadId), replacing.planVersion(), uploadId) as JSONObject
                check(version.planId("documentId") == destination && version.planId("workspaceId") == event.id)
                destination
            }
            val result = readDocument(event.id, documentId)
            check(result.planId("workspaceId") == event.id && result.activeDocumentVersion().getString("contentHash") == checksum)
            if (replacing == null) check(result.getString("documentType") == type && result.getString("title") == name &&
                result.getString("classification") == classification && result.planString("folderId") == folder &&
                result.planString("description") == document.planString("description"))
            if (selected != null) check(result.planItems("links").any { it.getString("resourceType") == selected &&
                it.planId("workspaceId") == event.id && it.planId("resourceId") == resourceId })
            upload.complete()
            removeCapture()
            return documentId
        }
        fun uploadFile() = request(call = {
            if (pendingSave == null) upload() else pendingSave.execute { upload() }
        }, failure = { error ->
            when ((error as? ApiError)?.status) {
                403 -> { removeCapture(); restricted() }
                413 -> message("Fișierul trebuie să aibă între un octet și ${max / 1024 / 1024} MB.")
                409 -> message(if (error.code == "DUPLICATE_CONTENT") "Acest fișier există deja în istoricul documentului."
                    else "Verifică documentele existente și spațiul disponibil pentru eveniment.")
                410 -> message("Sesiunea de încărcare a expirat. Încearcă din nou.")
                412 -> message("Documentul sau legătura s-a schimbat. Verifică selecția înainte de a continua.")
                415 -> message("Formatul fișierului nu este acceptat pentru acest tip de document.")
                else -> message("Nu am putut confirma încărcarea. Verifică documentele înainte de a reîncerca.")
            }
        }) { id ->
            if (pendingSave != null) {
                // A failed follow-up read must not leave the submitted form editable.
                sectionPage("Documente", { discardScan() })
                saveForm = { pendingSave }
                retainDuringRestore(pendingSave)
                text(if (scan == null) "Documentul a fost salvat." else "Scanarea a fost salvată.")
                button("Deschide documentul") { documentDetail(id, 3) }
            }
            documentDetail(id, 3)
        }
        if (replacing == null) uploadFile()
        else confirm("Încarci o versiune nouă?", "$name\n$file", "Încarcă") { uploadFile() }
    }.also { save ->
        centerIcon(save, ui.inlineIcon(R.drawable.plan_task_tick, 36).apply { setTint(save.currentTextColor) })
    }
}

// Use the signed URL verbatim, without passing the organizer API session to storage.
internal fun JSONObject.storageConnection(): HttpURLConnection {
    require(Instant.parse(getString("expiresAt")).isAfter(Instant.now()))
    val address = URL(getString("url"))
    require(address.protocol == "https" || (BuildConfig.BUILD_TYPE == "localQa" && address.protocol == "http" &&
        address.host in setOf("127.0.0.1", "localhost", "10.0.2.2")))
    return (address.openConnection() as HttpURLConnection).apply {
        instanceFollowRedirects = false
        useCaches = false
        connectTimeout = 10000
        readTimeout = 45000
    }
}

internal fun SarbatoApi.documentFolders(workspace: String): List<JSONObject> {
    val result = fetch("/document-folders?workspaceId=$workspace") as org.json.JSONArray
    return List(result.length(),result::getJSONObject).onEach {
        check(it.planId("workspaceId") == workspace && it.isNull("vendorOrganizationId"))
    }
}

private fun JSONObject.associationLabel(kind: String): String {
    val title = planString("title") ?: planString("description") ?: planString("reference")
        ?: optJSONObject("currentVersion")?.planString("summary")
        ?: if (kind == "CONTRACT") "Contract · versiunea " + optInt("currentVersionNumber")
        else purposes.getValue(kind)
    val day = listOf("expenseDate","paidAt","serviceStartAt","createdAt").firstNotNullOfOrNull { planString(it) }?.take(10)
    val amount = listOf("amountMinor","totalMinor").firstOrNull { !isNull(it) }?.let {
        java.math.BigDecimal.valueOf(getLong(it),2).toPlainString().replace('.',',') + " " + optString("currency")
    }
    return listOfNotNull(title,day,amount).joinToString(" · ")
}
