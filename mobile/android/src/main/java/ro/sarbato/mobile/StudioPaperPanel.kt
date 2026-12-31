package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.Shader
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import org.json.JSONObject

/** Reuse the printed borders of the local Bujor sheet in section editors. */
internal fun EntryUi.studioPaperPanel(design: JSONObject, content: JSONObject, timer: Boolean): LinearLayout {
    val bujor = design.optString("template") == "bujor"
    val plain = content.optJSONObject("sectionStyle")?.planString("tone") in listOf(null, "plain")
    val surface = if (bujor && plain && !design.has("editorStyle"))
        stationery(design)?.optString("surface")?.studioColor(PAPER) ?: PAPER
        else studioSurface(design, content)
    return LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        background = box(surface, radius = 18)
        clipToOutline = true
        val inset = px(if (timer) 24 else 10)
        setPadding(inset, px(8), inset, px(12))
        if (bujor) addView(embroideredBand(content, top = true), -1, px(48))
    }
}

internal fun EntryUi.paperHeading(design: JSONObject, content: JSONObject) =
    text(content.planString("title") ?: "Galerie", 26, 710, true).apply {
        applyStudioText(this, design, content, "title", true)
        if (design.optString("template") == "bujor" && !content.has("textStyles") && !design.has("editorStyle")) {
            if (content.optJSONObject("sectionStyle")?.planString("tone") in listOf(null, "plain")) {
                setTextColor(stationery(design)?.optString("accent")?.studioColor() ?: PLUM)
            }
            letterSpacing = .17f
            isAllCaps = true
        }
        gravity = Gravity.CENTER
    }

internal fun EntryUi.embroideredBand(content: JSONObject, top: Boolean, blossom: Boolean = false): View {
    val upperBand = top
    val size = px(if (blossom) 285 else 420)
    val sheet = StationeryImage(activity, "bujor", 2, content.stationeryHue())
    return object : FrameLayout(activity) {
        private val edge = Paint().apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.DST_IN) }
        override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
            super.onSizeChanged(w,h,oldw,oldh)
            if (w == 0) return
            val stops = if (upperBand) floatArrayOf(0f, .11f, .22f, .78f, .89f, 1f)
                else floatArrayOf(0f, .15f, .85f, 1f)
            val colors = if (upperBand) intArrayOf(-1,-1,0,0,-1,-1) else intArrayOf(0,-1,-1,0)
            edge.shader = LinearGradient(0f,0f,w.toFloat(),0f,colors,stops,Shader.TileMode.CLAMP)
        }
        override fun dispatchDraw(canvas: Canvas) {
            val save = canvas.saveLayer(0f,0f,width.toFloat(),height.toFloat(),null)
            super.dispatchDraw(canvas)
            canvas.drawRect(0f,0f,width.toFloat(),height.toFloat(),edge)
            canvas.restoreToCount(save)
        }
    }.apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        if (upperBand) sheet.rotation = 180f
        val alignment = if (upperBand || blossom) Gravity.TOP else Gravity.BOTTOM
        addView(sheet, FrameLayout.LayoutParams(size, size * 204 / 100, Gravity.CENTER_HORIZONTAL or alignment).apply {
            if (upperBand) topMargin = -px(32)
        })
    }
}
