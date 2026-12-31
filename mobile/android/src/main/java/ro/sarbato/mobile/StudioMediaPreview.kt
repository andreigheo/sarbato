package ro.sarbato.mobile

import android.graphics.*
import android.graphics.drawable.GradientDrawable
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.lang.ref.WeakReference
import java.nio.ByteBuffer
import java.util.concurrent.Executors
import kotlin.math.max
import kotlin.math.roundToInt

private const val studioBytes = 20 * 1024 * 1024
private val studioImages = Executors.newSingleThreadExecutor()

internal class InvitationBytes : OutputStream() {
    private val data = ByteArrayOutputStream()
    override fun write(b: Int) {
        if (data.size() >= studioBytes) throw ApiError("", 413)
        data.write(b)
    }
    override fun write(b: ByteArray, off: Int, len: Int) {
        if (data.size() + len > studioBytes) throw ApiError("", 413)
        data.write(b, off, len)
    }
    fun bitmap(limit: Int): Bitmap {
        val source = ImageDecoder.createSource(ByteBuffer.wrap(data.toByteArray()))
        return ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
            require(info.mimeType in setOf("image/jpeg", "image/png", "image/webp") && !info.isAnimated)
            val width = info.size.width
            val height = info.size.height
            require(width > 0 && height > 0 && width.toLong() * height <= 150_000_000L)
            val scale = minOf(1f, limit.toFloat() / max(width, height))
            decoder.setTargetSize(max(1, (width * scale).roundToInt()), max(1, (height * scale).roundToInt()))
            decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            decoder.setTargetColorSpace(ColorSpace.get(ColorSpace.Named.SRGB))
        }
    }
}

internal fun InputStream.readStudioPhoto(): Bitmap = InvitationBytes().let { sink ->
    use { it.copyTo(sink) }
    sink.bitmap(2048)
}

internal fun SarbatoApi.readStudioPhoto(workspace: String, id: String, size: Int = 2048): Bitmap {
    val sink = InvitationBytes()
    downloadInvitationMedia(workspace, id, sink)
    return sink.bitmap(size)
}

/** The preview and the final cropped upload use the same normalized transform. */
internal data class StudioCrop(
    val x: Int = 50, val y: Int = 50, val zoom: Int = 100, val turns: Int = 0
) {
    fun transform(photo: Bitmap, w: Int, h: Int): Matrix {
        val width = if (turns % 2 == 0) photo.width else photo.height
        val height = if (turns % 2 == 0) photo.height else photo.width
        val scale = max(w.toFloat() / width, h.toFloat() / height) * zoom / 100f
        return Matrix().apply {
            postTranslate(-photo.width / 2f, -photo.height / 2f)
            postRotate(turns * 90f)
            postScale(scale, scale)
            postTranslate((w - width * scale) * x / 100f + width * scale / 2f,
                (h - height * scale) * y / 100f + height * scale / 2f)
        }
    }
}

internal class StudioPhotoView(private val flow: WorkspaceFlow, private val remote: String? = null) : View(flow.activity) {
    constructor(studio: Studio, remote: String? = null) : this(studio.flow, remote)
    private val canReadPhoto = flow.event.status == "active" && "invitation.write" in flow.event.capabilities
    var crop = StudioCrop()
    var overlay = Color.TRANSPARENT
    var grid = false
    var bitmap: Bitmap? = null
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private var started = false
    private var failed = false
    private var cropChanged: ((StudioCrop) -> Unit)? = null
    private var gesture: android.view.ScaleGestureDetector? = null
    private var lastX = 0f
    private var lastY = 0f
    private var positionX = 0f
    private var positionY = 0f
    private var scale = 100f

    fun enableCropping(change: (StudioCrop) -> Unit) {
        cropChanged = change
        gesture = android.view.ScaleGestureDetector(context, object : android.view.ScaleGestureDetector.SimpleOnScaleGestureListener() {
            override fun onScale(detector: android.view.ScaleGestureDetector): Boolean {
                scale = (scale * detector.scaleFactor).coerceIn(100f,300f)
                change(crop.copy(zoom = scale.roundToInt()))
                return true
            }
        }).apply { isQuickScaleEnabled = false }
        contentDescription = "Previzualizarea decupării. Pentru zoom și poziție folosește și cursoarele de mai jos."
    }

    override fun onTouchEvent(event: android.view.MotionEvent): Boolean {
        val change = cropChanged ?: return super.onTouchEvent(event)
        val image = bitmap ?: return false
        gesture?.onTouchEvent(event)
        when (event.actionMasked) {
            android.view.MotionEvent.ACTION_DOWN -> {
                scale = crop.zoom.toFloat()
                positionX = crop.x.toFloat()
                positionY = crop.y.toFloat()
                parent?.requestDisallowInterceptTouchEvent(true)
            }
            android.view.MotionEvent.ACTION_MOVE -> if (event.pointerCount == 1) {
                val box = RectF(0f,0f,image.width.toFloat(),image.height.toFloat())
                crop.transform(image,width,height).mapRect(box)
                if (box.width() - width > 1f)
                    positionX = (positionX - (event.x - lastX)*100/(box.width()-width)).coerceIn(0f,100f)
                if (box.height() - height > 1f)
                    positionY = (positionY - (event.y - lastY)*100/(box.height()-height)).coerceIn(0f,100f)
                change(crop.copy(x = positionX.roundToInt(),y = positionY.roundToInt()))
            }
            android.view.MotionEvent.ACTION_UP, android.view.MotionEvent.ACTION_CANCEL ->
                parent?.requestDisallowInterceptTouchEvent(false)
        }
        val pointer = if (event.actionMasked == android.view.MotionEvent.ACTION_POINTER_UP &&
            event.actionIndex == 0 && event.pointerCount > 1) 1 else 0
        lastX = event.getX(pointer)
        lastY = event.getY(pointer)
        return true
    }

    override fun onDraw(canvas: Canvas) {
        val photo = bitmap
        if (photo == null) {
            canvas.drawColor(0xff3c303d.toInt())
            if (!started && remote != null) {
                started = true
                if (canReadPhoto) loadImage(remote) else failed = true
            }
            paint.textSize = flow.ui.fontPx(18)
            paint.color = Color.WHITE
            paint.textAlign = Paint.Align.CENTER
            val label = when {
                !canReadPhoto -> "Imagine privată"
                failed -> "Imagine indisponibilă sau în verificare"
                else -> "Se încarcă imaginea…"
            }
            val short = if (width < flow.ui.px(230) || paint.measureText(label) > width - 4) {
                if (failed || !canReadPhoto) "Indisponibilă" else "Se încarcă…"
            } else label
            paint.textSize *= minOf(1f,(width-4).coerceAtLeast(1)/paint.measureText(short).coerceAtLeast(1f))
            canvas.drawText(short, width / 2f, (height - paint.ascent() - paint.descent()) / 2f, paint)
            return
        }
        canvas.drawBitmap(photo, crop.transform(photo, width, height), paint)
        canvas.drawColor(overlay)
        if (grid) {
            paint.strokeWidth = resources.displayMetrics.density
            paint.color = 0xbfffffff.toInt()
            val r = flow.ui.px(7).toFloat().coerceAtLeast(3f)
            for (x in listOf(2*r,width-2*r)) for (y in listOf(2*r,height-2*r)) {
                paint.color = PLUM
                canvas.drawCircle(x,y,r,paint)
                paint.color = Color.WHITE
                canvas.drawCircle(x,y,r*.72f,paint)
            }
            paint.color = 0xbfffffff.toInt()
            for (p in 1..2) {
                canvas.drawLine(width * p / 3f, 0f, width * p / 3f, height.toFloat(), paint)
                canvas.drawLine(0f, height * p / 3f, width.toFloat(), height * p / 3f, paint)
            }
        }
    }

    private fun loadImage(id: String) {
        val target = WeakReference(this)
        val api = flow.mediaApi
        val owner = api.accountId ?: return
        val workspace = flow.event.id
        val size = max(width,height).coerceIn(144,1000)
        studioImages.execute {
            if (api.accountId != owner || target.get()?.isAttachedToWindow != true) return@execute
            val result = runCatching { api.readStudioPhoto(workspace, id, size) }.getOrNull()
            val view = target.get() ?: return@execute
            view.post {
                if (api.accountId == owner && view.isAttachedToWindow && view.flow.activity.workspace === view.flow &&
                    view.flow.hasEvent && view.flow.event.id == workspace && view.flow.peopleCan("invitation.write")) {
                    view.bitmap = result
                    view.failed = result == null
                    if (result == null) view.contentDescription = "Imagine indisponibilă sau în verificare"
                    view.invalidate()
                }
            }
        }
    }
}

internal fun Studio.mediaPreview(container: LinearLayout, content: JSONObject, hero: Boolean = false) {
    val id = content.planString("mediaId") ?: return
    val view = StudioPhotoView(this, id).apply {
        contentDescription = content.planString("alt") ?: content.planString("caption") ?: "Fotografie"
        if (hero) crop = content.photoPosition(true)
    }
    container.addView(view, -1, flow.ui.px(if (hero) 420 else 284))
}

internal fun JSONObject.photoPosition(hero: Boolean): StudioCrop {
    val device = if (hero) optJSONObject("artDirection")?.optJSONObject("mobile") else null
    fun offset(key: String) = (device?.optInt(key, optInt(key, 50)) ?: optInt(key, 50)).coerceIn(0, 100)
    return StudioCrop(offset("focalX"), offset("focalY"))
}

internal fun JSONObject.photoOverlay(hero: Boolean): Int {
    val color = planString(if (hero) "overlayColor" else "backgroundOverlayColor")
        ?.studioColor() ?: if (hero) 0xff14251d.toInt() else 0xff19151d.toInt()
    val opacity = if (hero) optInt("overlayOpacity", 46) else optInt("backgroundOverlayOpacity", 42)
    return (color and 0xffffff) or ((opacity.coerceIn(0, 100) * 255 / 100) shl 24)
}

internal fun Studio.mediaBackground(frame: FrameLayout, content: JSONObject, hero: Boolean = false) {
    val style = content.optJSONObject("sectionStyle")
    val main = hero && !content.planString("mediaId").isNullOrEmpty()
    val media = if (main) content.planString("mediaId") else if (style?.optString("backgroundMode") == "image")
        content.planString("backgroundMediaId") ?: content.planString("mediaId") else null
    if (media == null) {
        if (style?.optString("backgroundMode") == "gradient") {
            val angle = ((style.optInt("gradientAngle", 135) % 360 + 360 + 22) % 360) / 45
            val directions = GradientDrawable.Orientation.values()
            frame.background = GradientDrawable(directions[(angle + 4) % 8],
                intArrayOf(style.optString("gradientFrom").studioColor(), style.optString("gradientTo").studioColor()))
        }
        return
    }
    val view = StudioPhotoView(this, media).apply {
        crop = content.photoPosition(main)
        overlay = content.photoOverlay(main)
        contentDescription = content.planString("alt") ?: "Fotografie de fundal"
    }
    frame.addView(view, 0, FrameLayout.LayoutParams(-1, -1))
}
