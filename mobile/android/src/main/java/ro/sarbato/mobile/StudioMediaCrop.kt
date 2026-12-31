package ro.sarbato.mobile

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.view.Gravity
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.SeekBar
import org.json.JSONObject
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

internal class StudioCropEditor(
    private val studio: Studio,
    private val slot: PhotoSlot,
    private val source: Bitmap,
    private val original: String?
) {
    private val flow = studio.flow
    private val target = slot.target(studio) ?: JSONObject()
    private val hero = slot.hero(studio)
    private val background = hero || slot.backdrop
    private val initial = if (original != null) target.photoPosition(hero) else StudioCrop()
    private var crop = initial
    private val preferredRatio = if (slot.poster) 16f / 9f else 0.8f
    private var ratio = if (background || slot.poster) preferredRatio else 0f
    private var alt = target.planString("alt").orEmpty()
    private var dark = target.optJSONObject("sectionStyle")?.optString("textColor")?.studioColor(Color.WHITE)
        ?.let { Color.luminance(it) < 0.35f } ?: false
    private var opacity = target.optInt(if (hero) "overlayOpacity" else "backgroundOverlayOpacity", 42).coerceIn(0, 85)

    private fun ratio(): Float = when {
        ratio != 0f -> ratio
        crop.turns % 2 == 0 -> source.width.toFloat() / source.height
        else -> source.height.toFloat() / source.width
    }

    private fun slider(label: String, value: Int, lower: Int, upper: Int, change: (Int) -> Unit): SeekBar {
        val caption = flow.text("$label · $value%")
        val bar = SeekBar(flow.activity).apply {
            id = android.view.View.generateViewId()
            caption.labelFor = id
            min = lower
            max = upper
            progress = value
            minimumHeight = flow.ui.minTouch
            isSaveEnabled = false
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onStartTrackingTouch(bar: SeekBar) = Unit
                override fun onStopTrackingTouch(bar: SeekBar) = Unit
                override fun onProgressChanged(bar: SeekBar, progress: Int, user: Boolean) {
                    caption.text = "$label · $progress%"
                    if (user) change(progress)
                }
            })
        }
        flow.ui.add(bar, flow.ui.px(444), flow.ui.minTouch)
        return bar
    }

    private fun dimensions(): Pair<Int, Int> {
        val r = ratio()
        val w = min(444f, 520 * r)
        return flow.ui.px(w.roundToInt()).coerceAtLeast(1) to flow.ui.px((w / r).roundToInt()).coerceAtLeast(1)
    }

    fun show() {
        with(flow) {
            sectionPage("Încadrare", { slot.close(studio) })
            val photo = StudioPhotoView(studio).apply {
                bitmap = source
                crop = this@StudioCropEditor.crop
                background = ui.box(ui.paper, radius = 16)
                clipToOutline = true
                grid = true
                contentDescription = "Previzualizarea decupării"
            }
            val (w, h) = dimensions()
            ui.add(photo, w, h, ui.px(18))
            fun redraw(resize: Boolean = false) {
                if (resize) {
                    val (nextWidth, nextHeight) = dimensions()
                    photo.layoutParams = photo.layoutParams.apply { width = nextWidth; height = nextHeight }
                }
                photo.crop = crop
                photo.invalidate()
            }
            val rotate = formButton("Rotește 90°", false) {
                crop = crop.copy(turns = (crop.turns + 1) % 4)
                redraw(true)
            }
            val aspect = formButton(when {
                ratio != 0f -> "Păstrează proporțiile originale"
                slot.poster -> "Decupează la 16:9"
                else -> "Decupează în format portret"
            }, false) {
                ratio = if (ratio == 0f) preferredRatio else 0f
                show()
            }
            val compact = activity.resources.configuration.fontScale <= 1.15f &&
                ui.px(184) >= ui.minTouch && rotate.paint.measureText(rotate.text.toString()) + ui.gap(30) < ui.px(184)
            if (compact) {
                val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
                row.addView(rotate, ui.px(184), -2)
                row.addView(aspect, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = ui.gap(12) })
                add(row)
            } else {
                add(rotate)
                add(aspect, 6)
            }
            val zoom = slider("Zoom", crop.zoom, 100, 300) { crop = crop.copy(zoom = it); redraw() }
            if (background) button("Lizibilitate") { readability() }
            val horizontal = slider("Poziție orizontală", crop.x, 0, 100) { crop = crop.copy(x = it); redraw() }
            val vertical = slider("Poziție verticală", crop.y, 0, 100) { crop = crop.copy(y = it); redraw() }
            photo.enableCropping { next ->
                crop = next
                zoom.progress = next.zoom
                horizontal.progress = next.x
                vertical.progress = next.y
                redraw()
            }
            button("Resetează încadrarea", false) { crop = initial; ratio = if (background || slot.poster) preferredRatio else 0f; show() }
            if (!slot.backdrop && slot.layer == null) {
                val description = input("Descriere accesibilă", alt, limit = 240)
                description.addTextChangedListener(object : android.text.TextWatcher {
                    override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
                    override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
                    override fun afterTextChanged(s: android.text.Editable?) { alt = s?.toString().orEmpty() }
                })
            }
            if (!background) finishButton()
            button("Anulează", false) { slot.close(studio) }
        }
    }

    private fun readability() {
        with(flow) {
            sectionPage("Lizibilitate", { show() })
            val frame = FrameLayout(activity).apply {
                background = ui.box(ui.paper, radius = 16)
                clipToOutline = true
            }
            val photo = StudioPhotoView(studio).apply {
                bitmap = source
                crop = this@StudioCropEditor.crop
                contentDescription = "Fotografie de fundal"
            }
            frame.addView(photo, -1, -1)
            val lines = android.widget.LinearLayout(activity).apply {
                orientation = android.widget.LinearLayout.VERTICAL
                gravity = Gravity.CENTER
                setPadding(ui.px(16),0,ui.px(16),0)
            }
            val keys = listOf("eyebrow","names","title","date","hour","venue","subtitle","body")
            val fields = keys.filter { target.planString(it) != null && !target.textFormat(it,"mobile").optBoolean("hidden") }
            val labels = fields.ifEmpty { listOf("title") }.map { key ->
                val title = key == "names" || key == "title"
                val raw = target.planString(key) ?: event.title
                val value = if (hero && key == "date")
                    runCatching { java.time.LocalDate.parse(raw).planDate() }.getOrDefault(raw) else raw
                val sample = ui.text(value,if (title) 38 else 21,if (title) 720 else 450,title)
                ui.applyStudioText(sample,studio.settings,target,key,title)
                sample.setPadding(0,ui.px(4),0,ui.px(4))
                lines.addView(sample,-1,-2)
                sample
            }
            frame.addView(lines, FrameLayout.LayoutParams(-1, -2, Gravity.CENTER))
            val (w, h) = dimensions()
            ui.add(frame, w, h, ui.px(16))
            val options = LinearLayout(activity).apply {
                background = ui.box(ui.paper, ui.directoryRule, 14)
                if (activity.resources.configuration.fontScale > 1.3f) orientation = LinearLayout.VERTICAL
            }
            add(options)
            val result = ui.text("", 22, 630).apply {
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                setPadding(ui.gap(16), ui.gap(10), ui.gap(16), ui.gap(10))
                accessibilityLiveRegion = android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE
            }
            fun redraw() {
                val tint = if (dark) Color.WHITE else 0xff19151d.toInt()
                val color = if (dark) 0xff281324.toInt() else Color.WHITE
                photo.overlay = (tint and 0xffffff) or ((opacity * 255 / 100) shl 24)
                photo.invalidate()
                labels.forEach { it.setTextColor(color) }
                val contrast = estimate(w,h,color,photo.overlay,lines,labels)
                val number = String.format(planRo, "%.1f", contrast)
                val good = contrast >= 4.5f
                result.setTextColor(if (!good) ui.ink else if (ui.dark) 0xffc7efce.toInt() else 0xff214b2e.toInt())
                result.background = ui.box(if (!good) ui.directoryTint else if (ui.dark) 0xff24432e.toInt()
                    else 0xffdcebd8.toInt(), radius = 12)
                result.text = if (contrast == 0f) "Contrast necunoscut în zonele transparente."
                    else if (contrast >= 4.5f) "Contrast estimat bun · $number la 1"
                    else "Contrast estimat redus · $number la 1. Crește intensitatea sau schimbă textul."
            }
            for ((value,label) in listOf(false to "Text deschis",true to "Text închis")) {
                val control = ui.action(label,false) { dark = value; readability() }.apply {
                    isSelected = dark == value
                    background = if (isSelected) ui.box(ui.directoryTint, radius = 14) else null
                    setPadding(ui.gap(8), ui.gap(7), ui.gap(8), ui.gap(7))
                }
                if (options.orientation == LinearLayout.VERTICAL) options.addView(control, -1, -2)
                else options.addView(control,LinearLayout.LayoutParams(0,-2,1f))
            }
            frame.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> redraw() }
            slider("Intensitate", opacity, 0, 85) { opacity = it; redraw() }
            add(result, 0)
            redraw()
            finishButton()
            text("Contrastul este estimat în zona textului. Verifică și invitația pe diferite ecrane.")
            button("Înapoi la încadrare", false) { show() }
        }
    }

    private fun estimate(width: Int, height: Int, text: Int, overlay: Int,
                         group: android.widget.LinearLayout, labels: List<android.widget.TextView>): Float {
        val inverse = Matrix()
        if (!crop.transform(source, width, height).invert(inverse)) return 0f
        val point = FloatArray(2)
        val mix = Color.alpha(overlay) / 255f
        fun channel(base: Int, top: Int) = (base * (1f - mix) + top * mix).roundToInt()
        val ink = Color.luminance(text)
        var lowest = 21f
        val zones = labels.filter { it.height > 0 }.map { label ->
            val left = group.x + label.x
            val top = group.y + label.y
            android.graphics.RectF(left,top,left+label.width,top+label.height)
        }.ifEmpty { listOf(android.graphics.RectF(width*.1f,height*.4f,width*.9f,height*.6f)) }
        for (zone in zones) for (x in 0..16) for (y in 0..6) {
            point[0] = (zone.left + x * zone.width() / 16).coerceIn(0f,width.toFloat())
            point[1] = (zone.top + y * zone.height() / 6).coerceIn(0f,height.toFloat())
            inverse.mapPoints(point)
            val pixel = source.getPixel(point[0].toInt().coerceIn(0, source.width - 1), point[1].toInt().coerceIn(0, source.height - 1))
            if (Color.alpha(pixel) != 255) return 0f
            val surface = Color.luminance(Color.rgb(channel(Color.red(pixel), Color.red(overlay)),
                channel(Color.green(pixel), Color.green(overlay)), channel(Color.blue(pixel), Color.blue(overlay))))
            lowest = min(lowest, (max(surface, ink) + 0.05f) / (min(surface, ink) + 0.05f))
        }
        return lowest
    }

    private fun finishButton() {
        val reuse = original != null && crop == initial && (ratio == 0f || background)
        val label = if (reuse) "Aplică în schiță" else "Încarcă în schiță"
        if (!reuse) flow.text("Se încarcă numai fotografia încadrată, fără metadatele originale. Publicarea rămâne separată.")
        flow.button(label) {
            if (reuse) slot.apply(studio, requireNotNull(original), alt.trim(), dark, opacity, initial)
            else {
                val position = crop
                val aspect = ratio()
                studio.uploadStudioPhoto({
                    val width = if (position.turns % 2 == 0) source.width else source.height
                    val height = if (position.turns % 2 == 0) source.height else source.width
                    val outputWidth = max(1, (min(width.toFloat(), height * aspect) * 100f / position.zoom).roundToInt())
                    val outputHeight = (outputWidth / aspect).roundToInt().coerceIn(1, 2048)
                    Bitmap.createBitmap(outputWidth, outputHeight, Bitmap.Config.ARGB_8888).apply {
                        setHasAlpha(source.hasAlpha())
                        Canvas(this).drawBitmap(source, position.transform(source, outputWidth, outputHeight),
                            Paint(Paint.FILTER_BITMAP_FLAG))
                    }
                }) { id -> slot.apply(studio, id, alt.trim(), dark, opacity, StudioCrop()) }
            }
        }
    }
}
