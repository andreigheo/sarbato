package ro.sarbato.mobile

import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ImageDecoder
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.pdf.PdfDocument
import android.net.Uri
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.Toast
import java.io.ByteArrayOutputStream
import kotlin.math.roundToInt

internal class DocumentScan(val image: Bitmap, val bytes: ByteArray)

private fun Bitmap.scanned(edges: ScanEdges): DocumentScan {
    val clean = edges.straighten(this)
    try {
        val width = if (clean.width > clean.height) 842 else 595
        val height = if (clean.width > clean.height) 595 else 842
        val ratio = minOf((width - 24f)/clean.width,(height - 24f)/clean.height)
        val dx = (width - clean.width * ratio)/2f
        val dy = (height - clean.height * ratio)/2f
        val bounds = RectF(dx,dy,width-dx,height-dy)
        fun draw(canvas: Canvas) {
            canvas.drawColor(Color.WHITE)
            canvas.drawBitmap(clean,null,bounds,Paint(Paint.FILTER_BITMAP_FLAG))
        }
        val document = PdfDocument()
        val bytes = try {
            val page = document.startPage(PdfDocument.PageInfo.Builder(width,height,1).create())
            try { draw(page.canvas) } finally { document.finishPage(page) }
            ByteArrayOutputStream().use { output ->
                document.writeTo(output)
                output.toByteArray()
            }
        } finally { document.close() }
        val pageImage = Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888)
        draw(Canvas(pageImage))
        return DocumentScan(pageImage,bytes)
    } finally { clean.recycle() }
}

private fun WorkspaceFlow.scanAllowed(kind: String?) =
    canUploadDocument() && (kind == null || peopleCan(kind.lowercase()+".read"))

internal fun WorkspaceFlow.scanFromImage(kind: String? = null, id: String? = null) {
    if (!scanAllowed(kind)) return restricted()
    val select = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
        .setType("image/*").putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("image/jpeg","image/png","image/webp"))
    activity.workspaceResult(14218, select) { uri -> reviewDocumentScan(uri,kind,id,cameraOutput = false) }
}

internal fun WorkspaceFlow.reviewDocumentScan(uri: Uri, kind: String?, id: String?, cameraOutput: Boolean) {
    // The picker may also have been opened from the document list. Keep only a
    // completed scan from this attachment, never another picker or pending read.
    val previous = previousScanDraft()?.takeIf {
        when (it) {
            is ScanSession -> it.kind == kind && it.id == id
            is ScanReview -> it.session.kind == kind && it.session.id == id
            is DocumentUploadDraft -> it.scan != null && it.kind == kind && it.id == id
            else -> false
        }
    }
    val input = ScanInput(activity.applicationContext.contentResolver, uri, kind, id, cameraOutput, previous)
    if (!input.restore(this)) restricted()
}

// Rotation can replace the workspace while ImageDecoder is still reading. Share
// the result only with the revalidated pending form. No Activity or View is kept.
private class ScanInput(
    val resolver: android.content.ContentResolver, val uri: Uri, val kind: String?,
    val id: String?, val cameraOutput: Boolean, private val priorScan: WorkspaceDraft?
) : WorkspaceDraft {
    override val retryAfterAccessFailure = true

    private fun discardCameraFile() {
        if (cameraOutput) runCatching { resolver.delete(uri, null, null) }
    }

    private val decoded by lazy {
        runCatching {
            ImageDecoder.decodeBitmap(ImageDecoder.createSource(resolver,uri)) { decoder, info, _ ->
                check(info.mimeType in setOf("image/jpeg","image/png","image/webp") && !info.isAnimated)
                val size = info.size
                require(size.width > 0 && size.height > 0 && size.width.toLong()*size.height <= 150_000_000L)
                val ratio = minOf(1f,2048f/maxOf(size.width,size.height))
                decoder.setTargetSize(maxOf(1,(size.width*ratio).roundToInt()),maxOf(1,(size.height*ratio).roundToInt()))
                decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            }
        }.also { discardCameraFile() }
    }

    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.scanAllowed(kind)) {
            discardCameraFile()
            return false
        }
        with(flow) {
            sectionPage("Scanează documentul", { discardScan() })
            retainDuringRestore(this@ScanInput)
            request(call = { decoded.getOrThrow() }, failure = {
                if (priorScan != null) {
                    // A failed replacement must not paint the old photograph before a fresh access check.
                    Toast.makeText(activity, "Fotografia nouă nu a putut fi deschisă.", Toast.LENGTH_LONG).show()
                    retainDuringRestore(priorScan)
                    retryPendingForm()
                } else {
                    sectionPage("Scanează documentul", { discardScan() })
                    text("Fotografia nu a putut fi deschisă. Alege o imagine JPEG, PNG sau WebP.")
                    button("Scanează din nou") { if (cameraOutput) scanDocument(kind,id) else scanFromImage(kind,id) }
                    button("Alege un fișier",false) { chooseUpload(kind,id) }
                }
            }) { source ->
                ScanSession(source,uri,kind,id,cameraOutput).edit(flow)
            }
        }
        return true
    }
}

private class ScanReview(val session: ScanSession, private val scan: DocumentScan) : WorkspaceDraft {
    override val retryAfterAccessFailure = true

    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.scanAllowed(session.kind) || session.source.isRecycled || scan.image.isRecycled) return false
        session.inspect(flow, scan)
        return true
    }
}

private class ScanSession(
    val source: Bitmap, val uri: Uri, val kind: String?, val id: String?, val cameraOutput: Boolean,
    private var edges: ScanEdges = ScanCropView.full(source)
) : WorkspaceDraft {
    override val retryAfterAccessFailure = true

    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.scanAllowed(kind) || source.isRecycled) return false
        edit(flow)
        return true
    }

    fun edit(flow: WorkspaceFlow) {
        with(flow) {
            if (!scanAllowed(kind)) return restricted()
            sectionPage("Scanează documentul",{ discardScan() })
            protectPrivateForm(cameraOutput)
            val crop = ScanCropView(ui,source,edges)
            val cropLimit = maxOf(ui.minTouch * 3, ui.height - ui.minTouch * 2)
            ui.add(crop,ui.px(460),minOf(ui.px(540), cropLimit),ui.px(12))
            saveForm = { ScanSession(source,uri,kind,id,cameraOutput,crop.edges()) }
            text("Trage cele patru colțuri până la marginile foii.")
            val row = LinearLayout(activity).apply {
                if (resources.configuration.fontScale > 1.2f) orientation = LinearLayout.VERTICAL
            }
            val rotate = ui.action("Rotește 90°",false) { crop.rotate() }
            val reset = ui.action("Resetează colțurile",false) { crop.reset() }
            for (control in listOf(rotate,reset)) {
                ui.style(control,21,620,false,PLUM)
                control.minHeight = ui.minTouch
                control.setPadding(ui.px(4),ui.px(8),ui.px(4),ui.px(8))
                row.addView(control, if (row.orientation == LinearLayout.VERTICAL)
                    LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f).apply {
                        marginEnd = ui.px(4)
                        marginStart = ui.px(4)
                    })
            }
            add(row)
            check("Alb-negru",edges.grayscale).setOnCheckedChangeListener { _, enabled ->
                crop.grayscale = enabled
                crop.invalidate()
            }
            check("Contrast ridicat",edges.contrast).setOnCheckedChangeListener { _, enabled ->
                crop.contrast = enabled
                crop.invalidate()
            }
            fun generate(preview: Boolean) {
                if (!scanAllowed(kind)) return restricted()
                val current = crop.edges()
                edges = current
                retainDuringRestore(this@ScanSession)
                request(call = { source.scanned(current) },
                    failure = { message("Nu s-a putut crea PDF-ul. Verifică marginile sau alege altă fotografie.") }) { scan ->
                    if (preview) inspect(flow,scan) else use(flow,scan)
                }
            }
            button("Folosește scanarea") { generate(false) }
            button("Previzualizează pagina",false) { generate(true) }
            text("Fotografia se îndreaptă după colțurile alese. PDF-ul are o pagină fără metadatele imaginii. Încărcarea începe după Salvare.")
            val corner = button("Alege colțul",false) {
                selectOption("Alege colțul",listOf("Stânga sus","Dreapta sus","Dreapta jos","Stânga jos")) { crop.selectCorner(it) }
            }
            val position = text(crop.position()).apply { accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
            crop.changed = {
                corner.text = "Alege colțul · " + crop.label()
                position.text = crop.position()
                rotate.contentDescription = "Rotește 90°. Rotire curentă " + crop.edges().turns * 90 + " grade"
            }
            crop.changed()
            val arrows = LinearLayout(activity)
            fun direction(mark: String, description: String, x: Int, y: Int) {
                val move = ui.action(mark,false) {
                    if (!crop.nudge(x,y)) message("Ai ajuns la limita selecției.")
                }.apply {
                    ui.glyph(this, 25)
                    contentDescription = "Mută colțul $description cu un procent"
                    minWidth = 0
                    minimumWidth = 0
                    setPadding(0,0,0,0)
                }
                arrows.addView(move, LinearLayout.LayoutParams(0,ui.minTouch,1f).apply { marginEnd = ui.px(5) })
            }
            direction("←","la stânga",-1,0)
            direction("↑","în sus",0,-1)
            direction("↓","în jos",0,1)
            direction("→","la dreapta",1,0)
            add(arrows)
            button("Scanează din nou",false) { if (cameraOutput) scanDocument(kind,id) else scanFromImage(kind,id) }
            button("Renunță la fotografie",false) { discardScan() }
        }
    }

    fun inspect(flow: WorkspaceFlow, scan: DocumentScan) {
        with(flow) {
            sectionPage("Previzualizarea scanării PDF", { edit(flow) })
            protectPrivateForm(cameraOutput)
            saveForm = { ScanReview(this@ScanSession, scan) }
            val wide = ui.width >= ui.px(812) && ui.width > ui.height &&
                activity.resources.configuration.fontScale <= 1.25f
            val padding = ui.px(10)
            val width = ui.px(460)
            val paperHeight = ((width - 2 * padding) * scan.image.height.toFloat() / scan.image.width).roundToInt()
            val limit = maxOf(ui.minTouch * 3, ui.height - ui.minTouch * if (wide) 3 else 2)
            val height = minOf(ui.px(645), limit, paperHeight + 2 * padding)
            val preview = ImageView(activity).apply {
                contentDescription = "Pagina îndreptată"
                scaleType = ImageView.ScaleType.FIT_CENTER
                background = ui.box(ui.directoryTint,radius=18)
                setImageBitmap(scan.image)
                setPadding(padding, padding, padding, padding)
            }
            val size = "O pagină A4 · ${(scan.bytes.size + 1023)/1024} KiB"
            val accept = { use(flow, scan) }
            val adjust = { edit(flow) }
            if (wide) {
                val row = LinearLayout(activity).apply {
                    gravity = android.view.Gravity.CENTER_VERTICAL
                    addView(preview, width, height)
                }
                val commands = LinearLayout(activity).apply {
                    orientation = LinearLayout.VERTICAL
                    addView(ui.text(size, 22), -1, -2)
                    for (action in listOf(formButton("Folosește scanarea", true, accept),
                        formButton("Înapoi la ajustări", false, adjust))) {
                        addView(action, LinearLayout.LayoutParams(-1, -2).apply { topMargin = ui.gap(12) })
                    }
                }
                row.addView(commands, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = ui.gap(24) })
                ui.add(row, minOf(ui.px(820), ui.width - ui.px(40)), top = ui.gap(16))
            } else {
                ui.add(preview, width, height, ui.px(16))
                text(size)
                button("Folosește scanarea", true, accept)
                button("Înapoi la ajustări", false, adjust)
            }
        }
    }

    private fun use(flow: WorkspaceFlow, scan: DocumentScan) {
        if (!flow.scanAllowed(kind)) return flow.restricted()
        flow.newDocument(uri,kind,id,cameraOutput,scan=scan)
    }
}
