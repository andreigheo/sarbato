package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.abs

/** Moving across several rows inserts the selected moment, preserving all other relative positions. */
internal fun JSONObject.insertMoment(items: JSONArray, from: Int, to: Int) {
    if (from == to) return
    val direction = if (from < to) 1 else -1
    var index = from
    while (index != to) {
        moveProgramItem(items,index,index + direction)
        index += direction
    }
}

private class MomentGrip(
    private val flow: WorkspaceFlow,
    private val rows: List<LinearLayout>,
    private val position: Int,
    private val move: (Int) -> Unit
) : View(flow.activity) {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = flow.ui.brandColor }
    private val slop = ViewConfiguration.get(context).scaledTouchSlop
    private var start = 0f
    private var dragging = false
    private var pointer = -1
    private fun center(i: Int) = rows[i].top + rows[i].height / 2f
    override fun onDraw(canvas: Canvas) {
        val unit = flow.ui.iconPx(25) / 25f
        for (x in listOf(-5,5)) for (y in listOf(-10,0,10)) {
            canvas.drawCircle(width / 2f + x * unit, height / 2f + y * unit, 2.4f * unit, pen)
        }
    }
    private fun reset() {
        parent?.requestDisallowInterceptTouchEvent(false)
        rows[position].translationY = 0f
        rows[position].translationZ = 0f
        rows[position].alpha = 1f
        pointer = -1
        dragging = false
    }
    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                start = event.rawY
                pointer = event.getPointerId(0)
                parent?.requestDisallowInterceptTouchEvent(true)
                return true
            }
            MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_POINTER_DOWN -> reset()
            MotionEvent.ACTION_MOVE, MotionEvent.ACTION_UP -> {
                if (pointer != event.getPointerId(0)) return false
                val delta = event.rawY - start
                if (abs(delta) > slop) dragging = true
                if (event.actionMasked == MotionEvent.ACTION_UP) {
                    val y = center(position) + delta
                    val target = rows.indices.minBy { abs(center(it) - y) }
                    val moved = dragging
                    reset()
                    if (!moved) performClick() else if (target != position) move(target)
                } else if (dragging) {
                    rows[position].apply {
                        translationY = delta.coerceIn(center(0)-center(position),center(rows.lastIndex)-center(position))
                        translationZ = flow.ui.px(5).toFloat()
                        alpha = .85f
                    }
                }
            }
        }
        return true
    }
    override fun performClick(): Boolean = super.performClick()
}

internal fun WorkspaceFlow.momentRows(items: JSONArray, onEdit: (Int) -> Unit, move: (Int,Int) -> Unit) {
    val rows = mutableListOf<LinearLayout>()
    val names = List(items.length()) { i -> items.optJSONObject(i)?.planString("title") ?: "Momentul ${i+1}" }
    val positions = names.mapIndexed { i,name -> "${i+1} · $name" }
    val stacked = activity.resources.configuration.fontScale > 1.15f
    for (i in names.indices) {
        val name = names[i]
        val item = items.optJSONObject(i)
        val time = studioMomentTime(item?.planString("time").orEmpty())
        val details = listOfNotNull(if (validMomentHour(time)) time else "Verifică ora",
            item?.planString("detail")).joinToString(" · ")
        val entry = card(name,details) { onEdit(i) }
        rows.add(entry)
        entry.orientation = LinearLayout.HORIZONTAL
        entry.gravity = Gravity.CENTER_VERTICAL
        entry.setPadding(ui.px(3),ui.px(3),ui.px(13),ui.px(3))
        entry.minimumHeight = ui.minTouch
        entry.background = ui.box(ui.paper,if (ui.dark) 0xff796373.toInt() else 0xffd5c9d2.toInt(),14)
        (entry.layoutParams as LinearLayout.LayoutParams).topMargin = ui.px(9)
        val title = entry.getChildAt(0) as TextView
        val info = entry.getChildAt(1) as TextView
        entry.removeAllViews()
        if (names.size > 1) {
            val grip = MomentGrip(this,rows,i) { move(i,it) }.apply {
                contentDescription = "Reordonează · $name"
                isFocusable = true
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
                setOnClickListener {
                    selectOption("Alege poziția pentru $name",positions) { target ->
                        if (target != i) move(i,target)
                    }
                }
            }
            val size = maxOf(ui.minTouch,ui.px(62))
            entry.addView(grip,size,size)
        }
        val fields = LinearLayout(activity).apply {
            orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            ui.style(title,23,590,false,ui.ink)
            title.gravity = Gravity.START
            ui.style(info,21,520,false,ui.ink)
            info.gravity = if (stacked) Gravity.START else Gravity.END
            addView(title,if (stacked) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1.15f))
            addView(info,if (stacked) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
        }
        entry.addView(fields,LinearLayout.LayoutParams(0,-2,1f).apply { marginEnd = ui.px(15); marginStart = ui.px(6) })
        entry.addView(ui.art(R.drawable.workspace_edit).apply {
            setColorFilter(ui.brandColor)
            ui.fitIcon(this, 26, ui.px(26))
        },ui.px(26),ui.px(26))
    }
    if (names.size < 2) return
    // Keep individual, keyboard-accessible move actions even where drag gestures are unsuitable.
    for (i in (if (names.size == 2) 0..0 else names.indices)) {
        val controls = LinearLayout(activity).apply { orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL }
        fun action(label: String, from: Int, to: Int) {
            val control = ui.action(label,primary = false,link = true) { move(from,to) }
            control.minimumHeight = ui.minTouch
            ui.style(control,18,620,false,ui.brandColor)
            control.setPadding(ui.px(3),ui.px(4),ui.px(3),ui.px(4))
            controls.addView(control,if (stacked) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
        }
        if (i > 0) action("Mută mai sus · ${names[i]}",i,i-1)
        if (i < names.lastIndex) action("Mută mai jos · ${names[i]}",i,i+1)
        if (names.size == 2) action("Mută mai sus · ${names[1]}",1,0)
        add(controls,4)
    }
}
