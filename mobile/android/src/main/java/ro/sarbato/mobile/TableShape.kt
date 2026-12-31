package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.text.TextPaint
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import kotlin.math.*

internal class TableIcon(val ui: EntryUi, round: Boolean) : View(ui.activity) {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG)
    private val label = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = resources.getFont(R.font.afacadflux)
        setFontVariationSettings("'wght' 760")
        textAlign = Paint.Align.CENTER
        color = ui.ink
    }
    private enum class Chair { OPEN, UNAVAILABLE, FIXED }
    private var shape = if (round) "round" else "rectangle"
    private var title = ""
    private var chairs = List(8) { Chair.OPEN }

    fun preview(table: org.json.JSONObject, fixed: Set<String>) {
        shape = table.optString("shape", "round")
        title = table.operationName
        val seats = table.planItems("seats").sortedBy { it.getInt("position") }
        val capacity = table.getInt("capacity")
        // Large tables use the numerical summary below the drawing.
        chairs = if (capacity !in 1..20) emptyList() else List(capacity) { index ->
            val seat = seats.getOrNull(index)
            when {
                seat?.planString("id") in fixed -> Chair.FIXED
                seats.isNotEmpty() && seat?.planString("status") != "available" -> Chair.UNAVAILABLE
                else -> Chair.OPEN
            }
        }
        contentDescription = "Previzualizare · $title"
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val cx = width*.5f
        val cy = height*.5f
        val unit = min(width/200f,height/144f)
        canvas.save()
        canvas.translate(cx,cy)
        canvas.scale(unit,unit)
        val curved = shape == "round" || shape == "oval"
        val wide = shape == "rectangle" || shape == "oval"
        val rx = if (wide) 60f else 44f
        val ry = if (wide) 32f else 44f
        val paper = if (title.isEmpty() || ui.dark) ui.paper else 0xfff9eee0.toInt()
        fun outline(box: RectF, oval: Boolean = false, surface: Int = paper) {
            for (fill in listOf(true,false)) {
                pen.style = if (fill) Paint.Style.FILL else Paint.Style.STROKE
                pen.strokeWidth = if (title.isEmpty()) 2.4f else 1.5f
                pen.color = if (fill) surface else ui.ink
                if (oval) canvas.drawOval(box,pen) else canvas.drawRoundRect(box,5f,5f,pen)
            }
        }
        val count = chairs.size
        for ((i, chair) in chairs.withIndex()) {
            canvas.save()
            val half: Float
            if (curved) {
                val angle = 2 * PI * i / count
                canvas.translate((rx * sin(angle)).toFloat(), (-ry * cos(angle)).toFloat())
                canvas.rotate(Math.toDegrees(atan2(ry * sin(angle),rx * cos(angle))).toFloat())
                canvas.translate(0f,-9f)
                half = min(11f, 2.7f * ry / count)
            } else {
                val vertical = if (wide) (count * .17f).roundToInt() else count / 4
                val horizontal = count - vertical * 2
                val top = (horizontal + 1) / 2
                val perSide = if (i < top) top else if (i < horizontal) horizontal - top else vertical
                val offset = when {
                    i < top -> i
                    i < horizontal -> i-top
                    i < horizontal + vertical -> i-horizontal
                    else -> i-horizontal-vertical
                }
                val length = if (i < horizontal) rx else ry
                val rotation = if (i < top) 0f else if (i < horizontal) 180f
                    else if (i < horizontal+vertical) 90f else -90f
                canvas.rotate(rotation)
                canvas.translate(length * ((2f*offset+1)/perSide-1), -(if (i<horizontal) ry else rx)-9f)
                half = min(11f, length / perSide - 1.5f)
            }
            outline(RectF(-half,-10f,half,11f),surface = if (chair == Chair.FIXED) ui.brandColor else paper)
            if (chair == Chair.UNAVAILABLE) canvas.drawLine(-half,7f,half,-7f,pen)
            if (title.isNotEmpty() && half > 5f) canvas.drawLine(-half,-6f,half,-6f,pen)
            canvas.restore()
        }
        outline(RectF(-rx,-ry,rx,ry),curved)
        if (title.isNotEmpty()) {
            // Cancel the drawing transform for text while keeping the label inside the table.
            label.textSize = min(ui.fontPx(17) / unit.coerceAtLeast(.01f), ry * .8f)
            val name = TextUtils.ellipsize(title,label,rx*1.72f,TextUtils.TruncateAt.END)
            canvas.drawText(name.toString(),0f,-(label.ascent()+label.descent())/2,label)
        }
        canvas.restore()
    }
}

internal fun WorkspaceFlow.tableShape(initial: String?): () -> String {
    val options = linkedMapOf("round" to "Rotundă","rectangle" to "Dreptunghiulară","square" to "Pătrată",
        "oval" to "Ovală","custom" to "Personalizată")
    var current = initial?.takeIf { it in options } ?: "round"
    text("Formă",true)
    val row = LinearLayout(activity)
    val compact = ui.height < ui.px(940) || activity.resources.configuration.fontScale > 1.15f
    val drawingHeight = ui.gap(if (compact) 136 else 178)
    val cards = options.keys.take(2).associateWith { key ->
        LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            contentDescription = options.getValue(key)
            isFocusable = true
            minimumHeight = ui.minTouch
            addView(TableIcon(ui,key=="round"),-1,drawingHeight)
            addView(ui.text(options.getValue(key),20,620).apply {
                minHeight = ui.gap(48)
                setPadding(0,0,0,ui.gap(5))
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            })
            row.addView(this,LinearLayout.LayoutParams(0,-2,1f).apply {
                if (key == "rectangle") marginStart = ui.px(12)
            })
        }
    }
    add(row,6)
    val extra = button("Alte forme",false) {}
    fun select(key: String) {
        current = key
        cards.forEach { (shape,card) ->
            card.isSelected = shape == key
            card.background = if (card.isSelected) ui.box(ui.directoryTint,ui.brandColor,16)
                else ui.box(ui.paper,ui.directoryRule,16)
        }
        extra.text = if (key in cards) "Alte forme" else "Formă · " + options.getValue(key)
    }
    cards.forEach { (key,card) -> card.setOnClickListener { select(key) } }
    extra.setOnClickListener {
        val more = options.keys.drop(2)
        selectOption("Alte forme",more.map { options.getValue(it) }) { select(more[it]) }
    }
    select(current)
    return { current }
}
