package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Typeface
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import org.json.JSONObject
import java.time.LocalDate

/** Selection belongs to the editor only. It never becomes a decoration in the saved invitation. */
internal class DetailSelection(private val ui: EntryUi, private val surface: Int) : LinearLayout(ui.activity) {
    private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeWidth = maxOf(1f,2f*ui.unit) }
    private val outline = readableStudioInk(surface,0xff79226e.toInt(),3.0)
    init {
        orientation = VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        val pad = ui.px(12)
        setPadding(pad,pad,pad,pad)
    }
    override fun dispatchDraw(canvas: Canvas) {
        super.dispatchDraw(canvas)
        if (!isActivated) return
        val r = ui.px(6).toFloat()
        val a = r + stroke.strokeWidth
        val b = width - a
        val c = height - a
        stroke.color = outline
        stroke.style = Paint.Style.STROKE
        canvas.drawRect(a,a,b,c,stroke)
        for (x in listOf(a,b)) for (y in listOf(a,c)) {
            stroke.style = Paint.Style.FILL
            stroke.color = surface
            canvas.drawCircle(x,y,r,stroke)
            stroke.style = Paint.Style.STROKE
            stroke.color = outline
            canvas.drawCircle(x,y,r,stroke)
        }
    }
}

internal class StudioDetailPaper(
    private val ui: EntryUi, type: String, design: JSONObject, private val content: JSONObject, cover: JSONObject?, studio: Studio?
) {
    private val template = design.optString("template")
    private val style = content.optJSONObject("sectionStyle")
    private val plain = style?.planString("tone") in listOf(null,"plain") &&
        style?.planString("backgroundMode") in listOf(null,"solid") && style?.planString("backgroundColor") == null
    private val model = if (plain) ui.stationery(design) else null
    private val palette = if (model != null && !design.has("editorStyle")) design.studioCopy().put("editorStyle",model) else design
    private val illustrated = template == "bujor" && plain
    private val full = type in setOf("accommodation","faq","contact","registry")
    val surface = ui.studioSurface(palette,content)
    val ink = readableStudioInk(surface,ui.studioTextInk(palette,content))
    val accent = readableStudioInk(surface,palette.studioInk("accent",ink))
    val frame = FrameLayout(ui.activity).apply {
        background = ui.box(surface,radius = 16).apply { setColor(surface) }
        clipToOutline = true
    }
    val stack = LinearLayout(ui.activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
    }
    init {
        val glass = plain && template == "nocturne"
        val ornament = if (plain) ui.coverOrnament(template,design) else null
        val printed = model != null && !illustrated
        if (glass || printed) frame.addView(StationeryImage(ui.activity,template,2,content.stationeryHue()),-1,-1)
        else if (ornament != null) frame.addView(ornament,-1,-1)
        studio?.mediaBackground(frame,content)
        val top = when {
            printed -> 120
            ornament != null -> 52
            else -> 9
        }
        val pad = ui.px(if (illustrated) 10 else 18)
        stack.setPadding(pad,ui.px(top),pad,ui.px(if (printed || ornament != null) 50 else 9))
        val image = style?.planString("backgroundMode") == "image"
        if (glass || image || printed && surface != model?.optString("surface")?.studioColor()) {
            val opacity = if (image) 0xca000000.toInt() else 0xf0000000.toInt()
            stack.background = ui.box((surface and 0xffffff) or opacity,radius = 14)
        }
        frame.addView(stack,FrameLayout.LayoutParams(-1,-2).apply {
            if (glass || image) setMargins(ui.px(17),ui.px(14),ui.px(17),ui.px(14))
        })
        if (illustrated) stack.addView(ui.embroideredBand(content,top = !full,blossom = full),-1,ui.px(if (full) 141 else 80))
        if (full && cover != null) {
            val names = if (!cover.planString("names").isNullOrEmpty()) "names" else "title"
            for (key in listOf("eyebrow",names,"date","venue")) {
                val value = cover.planString(key) ?: continue
                if (cover.textFormat(key,"mobile").optBoolean("hidden")) continue
                val label = if (key == "date") runCatching { LocalDate.parse(value).planDate() }.getOrDefault(value) else value
                val large = key == names
                val size = if (large) (if (illustrated) 49 else 35) else 18
                val view = ui.text(label,size,630,true,if (large || key == "eyebrow") accent else ink).apply {
                    typeface = Typeface.create(ui.studioTitleFace(design.studioFont()),600,
                        illustrated && large && design.studioFont() == "display")
                    includeFontPadding = true
                    if (!large) {
                        letterSpacing = .13f
                        isAllCaps = true
                    }
                }
                stack.addView(view,LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.px(4) })
            }
        }
        ui.renderDecorations(frame,content,accent,studio)
    }
    fun finish() {
        if (illustrated) stack.addView(ui.embroideredBand(content, false),-1,ui.px(if (full) 63 else 77))
    }
}
