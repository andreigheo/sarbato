package ro.sarbato.mobile

import android.graphics.Color
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.format.DateTimeFormatter

private fun String.contractDate() = runCatching {
    LocalDate.parse(take(10)).format(DateTimeFormatter.ofPattern("d MMMM yyyy", planRo))
}.getOrNull()

// A summary of the actual version. Never draw a signature or imply an attachment is a signed PDF.
internal fun WorkspaceFlow.contractOverview(contract: JSONObject, booking: JSONObject?, status: String,
                                            compact: Boolean = false, currentPdf: Boolean = false) {
    val version = contract.optJSONObject("currentVersion")
    val document = version?.optJSONObject("document")
    val title = version?.planString("summary") ?: booking?.planString("title") ?: "Contract"
    val provider = booking?.vendorTitle() ?: document?.optJSONObject("event")?.planString("title")
    val largeText = activity.resources.configuration.fontScale > 1.24f
    val roomy = !compact && !largeText && ui.height > ui.width * 1.82f
    if (version != null) {
        val number = version.getInt("versionNumber")
        val versionLabel = "Versiunea $number"
        val coverHeight = if (roomy) minOf(ui.px(422), (ui.height * .4f).toInt()) else 0
        val frame = android.widget.FrameLayout(activity).apply {
            background = ui.box(if (ui.dark) ui.directoryTint else 0xffebe3ea.toInt(), radius = 20)
            minimumHeight = coverHeight
            isScreenReaderFocusable = true
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
            contentDescription = listOfNotNull(provider, versionLabel, "PDF".takeIf { currentPdf }).joinToString(" · ")
        }
        // A folded sheet represents the current version, including before a file exists.
        val sheet = object : android.widget.FrameLayout(activity) {
            private val paint = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG)
            private val outlinePath = android.graphics.Path()
            private val corner = android.graphics.Path()
            private val shade = ui.gap(7).toFloat()
            init {
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
                setWillNotDraw(false)
                setLayerType(View.LAYER_TYPE_SOFTWARE,null)
            }
            override fun onSizeChanged(w: Int,h: Int,oldw: Int,oldh: Int) {
                val x = ui.gap(16).toFloat()
                val y = ui.gap(17).toFloat()
                val right = w - x
                val bottom = h - y
                val fold = (if (roomy) ui.px(58) else ui.gap(if (compact) 40 else 58)).toFloat()
                val curve = ui.px(6).toFloat()
                outlinePath.apply {
                    reset()
                    moveTo(x+curve,y)
                    lineTo(right-fold,y)
                    lineTo(right,y+fold)
                    lineTo(right,bottom-curve)
                    quadTo(right,bottom,right-curve,bottom)
                    lineTo(x+curve,bottom)
                    quadTo(x,bottom,x,bottom-curve)
                    lineTo(x,y+curve)
                    quadTo(x,y,x+curve,y)
                    close()
                }
                corner.apply {
                    reset()
                    moveTo(right-fold,y)
                    lineTo(right,y+fold)
                    lineTo(right-fold+curve,y+fold)
                    quadTo(right-fold,y+fold,right-fold,y+fold-curve)
                    close()
                }
            }
            override fun onDraw(canvas: android.graphics.Canvas) {
                paint.setShadowLayer(shade,0f,shade/2,0x44371a39)
                paint.color = if (ui.dark) 0xff241c26.toInt() else 0xfffaf7fa.toInt()
                canvas.drawPath(outlinePath,paint)
                paint.color = if (ui.dark) ui.directoryTint else Color.WHITE
                canvas.drawPath(corner,paint)
            }
        }
        val content = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            val side = if (roomy) ui.px(44) else ui.gap(49)
            if (roomy) minimumHeight = coverHeight - ui.px(33)
            setPadding(side, if (roomy) ui.px(55) else ui.gap(if (compact) 36 else 44),
                side, ui.gap(if (compact) 36 else 48))
        }
        val icon = android.widget.ImageView(activity).apply {
            setImageDrawable(ui.setupIcon("guestlist",if (compact) 32 else 46))
        }
        val edge = ui.iconPx(if (compact) 32 else 46)
        content.addView(icon,edge,edge)
        content.addView(ui.text(provider ?: "Contract",if (compact) 29 else 34,770,true).apply {
            gravity = Gravity.START
            maxLines = if (largeText) 3 else 2
            ellipsize = TextUtils.TruncateAt.END
        },LinearLayout.LayoutParams(-1,-2).apply { topMargin = if (roomy) ui.px(21) else ui.gap(8) })
        fun stroke(width: Int,height: Int,gap: Int,color: Int) {
            val length = if (roomy) ui.px(width) else ui.gap(width)
            content.addView(View(activity).apply { background = ui.box(color,radius = 4) },
                LinearLayout.LayoutParams(length,maxOf(1, if (roomy) ui.px(height) else ui.gap(height))).apply {
                    topMargin = if (roomy) ui.px(gap) else ui.gap(gap)
                })
        }
        stroke(136,4,if (compact) 8 else 16,0xffed6649.toInt())
        if (!compact) {
            for ((index,length) in listOf(210,210,149,210,170,192,144).withIndex()) {
                val gap = when (index) { 0 -> 22; 3 -> 16; else -> 12 }
                stroke(length,6,gap,if (ui.dark) 0xff715d76.toInt() else 0xffc7b6c8.toInt())
            }
        }
        val footer = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            orientation = if (largeText) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
            val name = ui.text(versionLabel,19,620,false,ui.directoryMuted).apply { gravity = Gravity.START }
            if (largeText) addView(name, -1, -2) else addView(name, LinearLayout.LayoutParams(0, -2, 1f))
            if (currentPdf) addView(ui.text("PDF", 19, 720, explicitColor = Color.WHITE).apply {
                background = ui.box(0xffba151c.toInt(), radius = 8)
                if (roomy) {
                    gravity = Gravity.CENTER
                    minimumWidth = ui.px(50)
                    minimumHeight = ui.px(30)
                }
                setPadding(ui.gap(9), ui.gap(4), ui.gap(9), ui.gap(4))
            }, -2, -2)
        }
        if (roomy) content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(1, 0, 1f))
        content.addView(footer, LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(if (compact) 12 else 25) })
        sheet.addView(content,-1,-2)
        val sheetWidth = if (largeText) ui.px(370) else if (roomy) ui.px(300) else ui.gap(310)
        frame.addView(sheet,android.widget.FrameLayout.LayoutParams(sheetWidth,-2,Gravity.CENTER).apply {
            if (roomy) topMargin = ui.px(4)
        })
        // The illustration includes space around the paper for its shadow.
        val inset = ui.gap(if (compact) 4 else 11)
        frame.setPadding(0,inset,0,inset)
        ui.add(frame,ui.px(428),-2,ui.gap(if (compact) 18 else if (roomy) 41 else 24))
    }
    add(ui.text(title,if (compact) 34 else 36,770,true).apply {
        isAccessibilityHeading = true
        gravity = Gravity.CENTER
    },if (compact) 14 else if (roomy) 34 else 19)
    val waiting = !compact && contract.state() in setOf("IN_REVIEW","READY_FOR_ACKNOWLEDGEMENT")
    ui.add(budgetStatusLabel(status, waiting), -2, -2, ui.gap(if (roomy) 18 else 8))
    fun rule(gap: Int = 0) {
        ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) },ui.px(450),maxOf(1,ui.px(1)),ui.gap(gap))
    }
    var first = true
    fun detail(label: String, value: String, icon: String) {
        if (first) rule(if (compact) 10 else if (roomy) 70 else 25)
        first = false
        val term = ui.text(label,22,490).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            val symbol = if (label == "Valoare") {
                requireNotNull(activity.getDrawable(R.drawable.workspace_budget)).mutate().apply {
                    setTint(ui.ink)
                    setBounds(0, 0, ui.iconPx(34), ui.iconPx(34))
                }
            } else ui.setupIcon(icon,32,ui.ink)
            val drawable = if (roomy) {
                val side = ui.px(40)
                val inset = maxOf(0, (side - symbol.bounds.width()) / 2)
                android.graphics.drawable.LayerDrawable(arrayOf(symbol)).apply {
                    setLayerInset(0, inset, inset, inset, inset)
                    setBounds(0, 0, side, side)
                }
            } else symbol
            setCompoundDrawablesRelative(drawable,null,null,null)
            compoundDrawablePadding = if (roomy) ui.px(21) else ui.gap(19)
        }
        val amount = ui.text(value,23,670)
        val stacked = largeText || term.paint.measureText(label) + amount.paint.measureText(value) > ui.px(360)
        val row = LinearLayout(activity).apply {
            orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = ui.gap(if (compact) 54 else if (roomy) 105 else 63)
            setPadding(0,ui.gap(9),0,ui.gap(9))
            isScreenReaderFocusable = true
        }
        row.addView(term,if (stacked) -1 else -2,-2)
        if (stacked) {
            amount.gravity = Gravity.START
            row.addView(amount,LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(6) })
        } else {
            amount.gravity = Gravity.END
            row.addView(amount,LinearLayout.LayoutParams(0,-2,1f))
        }
        add(row,0)
        rule()
    }
    for ((key, label) in mapOf("total" to "Valoare", "deposit" to "Avans")) {
        val money = document?.optJSONObject(key)
        if (money?.planString("currency") != null && money.optLong("amountMinor", -1L) >= 0)
            detail(label, money.contractAmount(), "wallet")
    }
    val service = document?.optJSONObject("dates")?.planString("serviceDate")?.contractDate()
    service?.let { detail("Serviciu", it, "calendar") }
    val dates = document?.optJSONArray("paymentSchedule")
    if (dates != null) {
        val due = (0 until dates.length()).mapNotNull { dates.optJSONObject(it)?.planString("dueAt") }
        due.minOrNull()?.contractDate()?.let { detail("Prima scadență", it, "calendar") }
    }
}

private fun JSONObject.documentStatusLabel() = when (state()) {
    "AVAILABLE" -> "Disponibil"
    "PROCESSING" -> "În verificare"
    "QUARANTINED" -> "Fișier izolat"
    "DRAFT" -> "Schiță"
    else -> "Indisponibil"
}

internal fun WorkspaceFlow.contractFiles(contract: JSONObject, docs: List<JSONObject>) {
    if ("document.read" !in event.capabilities) return
    val id = contract.planId()
    val version = contract.optJSONObject("currentVersion")
    fun open(doc: JSONObject) {
        val docId = doc.planId()
        request(call = {
            val fresh = fetch(path("/contracts/$id")) as JSONObject
            require(fresh.planId("workspaceId") == event.id && fresh.planId() == id)
            val current = readDocument(event.id, docId)
            val linked = current.planItems("links").filter { it.planString("workspaceId") == event.id }
            val versions = fresh.planItems("versions").associate { it.planId() to it.getInt("versionNumber") }
            val number = linked.firstNotNullOfOrNull {
                if (it.planString("resourceType") == "CONTRACT_VERSION") versions[it.planId("resourceId")] else null
            }
            require(number != null || linked.any { it.planString("resourceType") == "CONTRACT" && it.planString("resourceId") == id })
            Triple(current, number, fresh.getInt("currentVersionNumber"))
        }) { (current, number, latest) ->
            sectionPage("Document contractual", { budgetContract(id) })
            text(current.getString("title"), true)
            text(if (number == null) "Atașament al contractului"
                else if (number == latest) "Versiunea $number a contractului"
                else "Versiunea anterioară $number a contractului")
            text(current.documentStatusLabel())
            val file = current.planItems("versions").singleOrNull { it.planId() == current.planString("currentVersionId") }
            if (file != null && current.state() == "AVAILABLE") {
                val mime = file.getString("contentType")
                text(file.getString("fileNameSnapshot"))
                if ("document.download" in event.capabilities) {
                    if (mime == "application/pdf" || mime.startsWith("image/")) savedPreview(docId, file.planId(), mime)
                    budgetAction("Descarcă documentul") { saveDocument(docId, file) }
                } else text("Nu ai drept de descărcare sau previzualizare.")
            }
            budgetAction("Detaliile documentului", false) { documentDetail(docId) }
            budgetAction("Verifică starea", false) { open(current) }
        }
    }
    if (docs.isEmpty()) text("Contractul nu are fișiere atașate.")
    else budgetAction("Deschide documentul") {
        if (docs.size == 1) open(docs.single())
        else selectOption("Documente asociate", docs.map { it.getString("title") + " · " + it.documentStatusLabel() }) { open(docs[it]) }
    }.also { open ->
        centerIcon(open, ui.inlineIcon(R.drawable.contract_open, 32).apply { setTint(open.currentTextColor) })
        // Keep the following action below the first viewport even with compact controls.
        (open.layoutParams as LinearLayout.LayoutParams).bottomMargin = ui.px(22)
        open.fitSetupViewport(ui.scroll) { height ->
            open.post {
                if (open.isAttachedToWindow && ui.scroll.height == height && open.bottom > 0) {
                    val layout = open.layoutParams as LinearLayout.LayoutParams
                    val gap = (height - ui.px(22) - open.bottom + layout.topMargin)
                        .coerceIn(ui.gap(12), ui.px(155))
                    if (gap != layout.topMargin) open.layoutParams = layout.apply { topMargin = gap }
                }
            }
        }
    }
    if (version != null && peopleCan("signature.create") && contract.state() !in setOf("CANCELLED", "ARCHIVED")) {
        budgetAction("PDF pentru ambele părți", false) {
            val number = version.getInt("versionNumber")
            confirm("Pregătești PDF-ul versiunii $number?",
                "Documentul se salvează în dosarul contractului. Organizatorul și furnizorul îl pot descărca. Acest pas nu semnează contractul.",
                "Continuă") {
                val route = path("/contracts/$id")
                val payload = body("contractVersionId" to version.planId())
                val intent = EventEntryIntent(activity, access.identity.userId, "$route/documents/materializations", payload)
                request(call = {
                    val fresh = fetch(route) as JSONObject
                    require(fresh.planId("workspaceId") == event.id && fresh.planId() == id &&
                        fresh.planVersion() == contract.planVersion() && fresh.getJSONObject("currentVersion").planId() == version.planId())
                    val record = fetch("$route/documents/materializations", "POST", payload, key = intent.key()) as JSONObject
                    require(record.planId("workspaceId") == event.id && record.planId("contractId") == id &&
                        record.planId("contractVersionId") == version.planId() &&
                        record.getString("contractContentHash") == version.getString("contentHash"))
                    val file = readDocument(event.id, record.planId("documentId"))
                    val active = file.activeDocumentVersion()
                    require(active.planId() == record.planId("documentVersionId") &&
                        active.getString("contentHash") == record.getString("documentContentHash"))
                    intent.complete()
                    file
                }, failure = { error ->
                    if (error is ApiError && error.status == 403) restricted()
                    else confirm("Verifică documentele", "Nu am putut verifica fișierul versiunii $number. Reîncarcă dosarul contractului.", "Reîncarcă") { budgetContract(id) }
                }) { open(it) }
            }
        }
    }
}

internal fun WorkspaceFlow.contractSignatures(contract: JSONObject) {
    val id = contract.planId()
    if ("signature.read" !in event.capabilities) return restricted()
    request(call = {
        val result = fetch(path("/contracts/$id/signature-envelopes")) as JSONArray
        List(result.length(), result::getJSONObject).onEach {
            require(it.planId("workspaceId") == event.id && it.planId("contractId") == id)
        }
    }) { requests ->
        sectionPage("Semnături electronice", { budgetContract(id) })
        if (requests.isEmpty()) text("Nu există cereri de semnare electronică.")
        val versions = contract.planItems("versions").associate { it.planId() to it.getInt("versionNumber") }
        requests.forEach { row ->
            val stage = when (row.state()) {
                "DRAFT" -> "Schiță"
                "CREATING" -> "În pregătire"
                "READY" -> "Pregătită"
                "SENT" -> "Trimisă"
                "VIEWED" -> "Vizualizată"
                "PARTIALLY_SIGNED" -> "Semnată parțial"
                "COMPLETED" -> "Finalizată"
                "DECLINED" -> "Refuzată"
                "EXPIRED" -> "Expirată"
                "CANCELLED" -> "Anulată"
                "FAILED" -> "Eșuată"
                else -> "Stare indisponibilă"
            }
            val test = row.planString("provider").equals("fake", ignoreCase = true) || row.planString("signatureLevel") == "TEST"
            val title = if (test) "Simulare de semnare" else "Cerere de semnare"
            budgetCard("$title · $stage", listOfNotNull(
                versions[row.planId("contractVersionId")]?.let { "Versiunea $it" },
                row.planAt("sentAt")?.let { "Trimisă · ${it.officeDate()}" },
                row.planAt("completedAt")?.let { "Finalizată · ${it.officeDate()}" },
                row.planAt("expiresAt")?.let { "Termen · ${it.officeDate()}" }
            ).joinToString("\n"))
        }
        button("Reîncarcă", false) { contractSignatures(contract) }
    }
}
