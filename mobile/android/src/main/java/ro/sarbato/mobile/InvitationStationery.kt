package ro.sarbato.mobile

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.ColorMatrixColorFilter
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Rect
import android.graphics.RectF
import android.util.LruCache
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import org.json.JSONObject
import java.lang.ref.WeakReference
import java.util.concurrent.Executors
import kotlin.math.cos
import kotlin.math.sin

/** Only package-owned artwork is cached. Guest photos never enter this cache. */
private object StationeryAssets {
    val reader = Executors.newSingleThreadExecutor()
    val bitmaps = object : LruCache<String, Bitmap>(3 * 1024 * 1024) {
        override fun sizeOf(key: String, value: Bitmap) = value.allocationByteCount
    }
    private var index: JSONObject? = null

    fun model(context: Context, id: String): JSONObject? {
        if (!id.matches(Regex("[a-z0-9_-]{1,100}"))) return null
        val models = index ?: context.assets.open("stationery/index.json").bufferedReader().use {
            JSONObject(it.readText())
        }.also { index = it }
        return models.optJSONObject(id)
    }
}

internal fun EntryUi.stationery(design: JSONObject): JSONObject? =
    StationeryAssets.model(activity, design.optString("template"))

internal fun JSONObject.stationeryHue(): Int = optInt("sceneHue").coerceIn(-180, 180)

private fun hueFilter(hue: Int): ColorMatrixColorFilter? {
    if (hue == 0) return null
    val angle = Math.toRadians(hue.toDouble())
    val c = cos(angle).toFloat()
    val s = sin(angle).toFloat()
    // CSS hue-rotate, applied only to the illustration.
    return ColorMatrixColorFilter(floatArrayOf(
        .213f+.787f*c-.213f*s, .715f-.715f*c-.715f*s, .072f-.072f*c+.928f*s, 0f,0f,
        .213f-.213f*c+.143f*s, .715f+.285f*c+.140f*s, .072f-.072f*c-.283f*s, 0f,0f,
        .213f-.213f*c-.787f*s, .715f-.715f*c+.715f*s, .072f+.928f*c+.072f*s, 0f,0f,
        0f,0f,0f,1f,0f
    ))
}

/** Frame 0 is the front cover, 1 the opened cover, 2 the illustrated paper. */
internal class StationeryImage(
    context: Context, private val template: String, private val frame: Int, hue: Int,
    thumbnail: Boolean = false, private val portrait: JSONObject? = null,
    private val editorPaper: BujorEditorPaper? = null
) : View(context) {
    private val file = when {
        editorPaper != null -> "stationery/bujor-editor.webp"
        template == "nocturne" -> "catalog/nocturne.webp"
        else -> "stationery/$template-$frame.webp"
    }
    private val sample = when {
        template == "nocturne" -> if (thumbnail) 8 else 2
        thumbnail -> if (frame == 2) 4 else 2
        else -> 1
    }
    private val key = "$sample:$file"
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG).apply { colorFilter = hueFilter(hue) }
    private val src = Rect()
    private val dst = RectF()
    private val mask = Path()
    private var image: Bitmap? = null

    init { importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        setMeasuredDimension(resolveSize(0, widthMeasureSpec), resolveSize(0, heightMeasureSpec))
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        image = StationeryAssets.bitmaps.get(key)
        if (image != null) return
        val target = WeakReference(this)
        val assets = context.assets
        val path = file
        val cacheKey = key
        val scale = sample
        StationeryAssets.reader.execute {
            if (target.get() == null) return@execute
            val bitmap = StationeryAssets.bitmaps.get(cacheKey) ?: runCatching {
                assets.open(path).use {
                    BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = scale })
                }
            }.getOrNull()?.also { StationeryAssets.bitmaps.put(cacheKey, it) } ?: return@execute
            target.get()?.let { view ->
                view.post {
                    if (view.isAttachedToWindow) {
                        view.image = bitmap
                        view.invalidate()
                    }
                }
            }
        }
    }

    override fun onDetachedFromWindow() {
        image = null
        super.onDetachedFromWindow()
    }

    override fun onDraw(canvas: Canvas) {
        val bitmap = image ?: return
        val w = width.toFloat()
        val h = height.toFloat()
        if (w <= 0 || h <= 0) return
        if (editorPaper != null) return editorPaper.draw(canvas, bitmap, paint, w, h)
        dst.set(0f,0f,w,h)
        if (portrait != null) {
            val shape = portrait.optString("portrait")
            mask.rewind()
            when (shape) {
                "arch" -> mask.addRoundRect(dst, floatArrayOf(w/2,w/2,w/2,w/2,4f,4f,4f,4f), Path.Direction.CW)
                "disc" -> mask.addOval(dst, Path.Direction.CW)
                "wide" -> mask.addRoundRect(dst,w/2,h*.24f,Path.Direction.CW)
                "gem" -> {
                    mask.moveTo(.28f*w,0f); mask.lineTo(.72f*w,0f); mask.lineTo(w,.28f*h); mask.lineTo(w,.72f*h)
                    mask.lineTo(.72f*w,h); mask.lineTo(.28f*w,h); mask.lineTo(0f,.72f*h); mask.lineTo(0f,.28f*h)
                    mask.close()
                }
                else -> mask.addRoundRect(dst,w*.05f,w*.05f,Path.Direction.CW)
            }
            val saved = canvas.save()
            canvas.clipPath(mask)
            val scale = maxOf(w / bitmap.width, h / bitmap.height)
            val x = (w - bitmap.width*scale)/2
            val y = (h - bitmap.height*scale) * portrait.optInt("focus",40) / 100
            dst.set(x,y,x+bitmap.width*scale,y+bitmap.height*scale)
            canvas.drawBitmap(bitmap,null,dst,paint)
            canvas.restoreToCount(saved)
        } else if (frame != 2 || template == "nocturne") {
            canvas.drawBitmap(bitmap,null,dst,paint)
        } else {
            // Preserve both embroidered edges when long names or larger fonts grow the page.
            val (top, bottom) = when (template) {
                "herbar" -> 32 to 14
                "luna" -> 38 to 12
                "confetti" -> 45 to 7
                "timp", "catifea" -> 35 to 10
                else -> 36 to 14
            }
            val a = bitmap.height * top / 100
            val b = bitmap.height - bitmap.height * bottom / 100
            val scale = minOf(w / bitmap.width, h / bitmap.height)
            val edge = a * scale
            val foot = h - (bitmap.height-b) * scale
            fun band(start: Int, end: Int, y: Float, y2: Float) {
                src.set(0,start,bitmap.width,end)
                dst.set(0f,y,w,y2)
                canvas.drawBitmap(bitmap,src,dst,paint)
            }
            band(0,a,0f,edge)
            band(a,b,edge,foot)
            band(b,bitmap.height,foot,h)
        }
    }
}

// The two engraved stationery motifs from engraving.tsx, in the same 180 × 40 view box.
private class Engraving(context: Context, template: String, color: Int) : View(context) {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        this.color = color
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
        strokeWidth = 1.8f
    }
    private val die = Path().apply {
        if (template == "amintirea") {
            moveTo(21f,36f); cubicTo(3f,33f,4f,19f,12f,13f)
            quadTo(12f,22f,16f,20f); quadTo(25f,12f,19f,3f)
            cubicTo(34f,8f,40f,33f,21f,36f)
            quadTo(12f,31f,23f,21f); quadTo(30f,30f,21f,36f)
        } else {
            moveTo(4f,36f); lineTo(29f,11f)
            moveTo(10f,30f); quadTo(4f,14f,22f,7f); lineTo(20f,12f); lineTo(26f,5f)
            lineTo(36f,3f); lineTo(33f,15f); lineTo(25f,19f); lineTo(32f,18f)
            quadTo(26f,32f,10f,30f); close()
            moveTo(17f,23f); lineTo(17f,16f)
        }
        offset(70f,0f)
        moveTo(2f,20f); lineTo(49f,20f); lineTo(55f,17f); lineTo(61f,20f); lineTo(55f,23f); lineTo(49f,20f)
        moveTo(178f,20f); lineTo(131f,20f); lineTo(125f,17f); lineTo(119f,20f); lineTo(125f,23f); lineTo(131f,20f)
    }
    override fun onDraw(canvas: Canvas) {
        canvas.scale(width / 180f, height / 40f)
        canvas.drawPath(die,pen)
    }
}

internal fun LinearLayout.stationeryPortrait(template: String, model: JSONObject, size: Int, hue: Int, small: Boolean) {
    val shape = model.optString("portrait")
    val (w,h) = when (shape) {
        "frame" -> return
        "ink" -> 48 to 11
        "arch" -> 33 to 42
        "folio" -> 30 to 44
        "ticket" -> 45 to 40
        "wide" -> 52 to 40
        "gem" -> 39 to 39
        else -> 35 to 35
    }
    val view = if (shape == "ink") Engraving(context,template,model.getString("accent").studioColor())
        else StationeryImage(context, template, 0, hue, small, model)
    if (shape == "ticket") view.rotation = -3f
    addView(view, LinearLayout.LayoutParams(size*w/100,size*h/100).apply {
        gravity = Gravity.CENTER_HORIZONTAL
        bottomMargin = size*6/100
    })
}
