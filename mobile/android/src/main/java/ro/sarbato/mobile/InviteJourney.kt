package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import org.json.JSONObject

internal fun InviteActivity.journeyHeading(data: JSONObject) {
    val profile = data.optJSONObject("event")
    val hero = data.getJSONObject("invitation").getJSONObject("document").planItems("sections")
        .firstOrNull { it.optBoolean("visible", true) && it.studioKind() == "hero" }?.optJSONObject("content")
    val title = hero?.planString("names") ?: hero?.planString("title") ?: profile?.planString("organizerName")
    title?.let {
        ui.add(ui.text(it, 45, 740, true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        }, ui.px(442), top = ui.gap(24))
    }
    val raw = profile?.planString("eventDate") ?: hero?.planString("date")
    val date = raw?.let { runCatching { java.time.LocalDate.parse(it).planDate() }.getOrDefault(it) }
    val detail = listOfNotNull(date, hero?.planString("venue")).joinToString("   ·   ")
    if (detail.isNotEmpty()) ui.add(ui.text(detail, 22, 490).apply {
        gravity = Gravity.START
    }, ui.px(442), top = ui.gap(6))
}

// The token grants stop names but no route geometry. Use an ordered diagram,
// never a map that could be mistaken for turn-by-turn directions.
internal fun InviteActivity.stopDiagram(pickup: String?, dropoff: String?, start: String, end: String) {
    val box = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        background = ui.box(if (ui.dark) 0xff241c24.toInt() else 0xfff1ede4.toInt(), radius = 23)
        setPadding(ui.gap(14), ui.gap(18), ui.gap(18), ui.gap(18))
    }
    fun stop(name: String?, time: String, first: Boolean) {
        val row = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        val point = object : View(this@stopDiagram) {
            val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = ui.brandColor
                strokeWidth = ui.iconPx(3).toFloat().coerceAtLeast(1f)
            }
            override fun onDraw(canvas: Canvas) {
                val x = width / 2f
                val y = height / 2f
                canvas.drawLine(x, y, x, if (first) height.toFloat() else 0f, ink)
                val radius = minOf(x, ui.iconPx(27) / 2f)
                canvas.drawCircle(x, y, radius, ink)
                ink.color = ui.paper
                canvas.drawCircle(x, y, radius * .47f, ink)
                ink.color = ui.brandColor
            }
        }
        row.addView(point, ui.gap(55), -1)
        val lines = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0, ui.gap(12), 0, ui.gap(12))
            minimumHeight = ui.controlHeight(109)
            gravity = Gravity.CENTER_VERTICAL
        }
        if (name != null) {
            val description = if (first) "Îmbarcare · $name" else "Coborâre · $name"
            lines.addView(ui.text(description, 28, 710, true).apply { gravity = Gravity.START }, -1, -2)
        }
        lines.addView(ui.text(time, 20, 480).apply { gravity = Gravity.START }, -1, -2)
        row.addView(lines, LinearLayout.LayoutParams(0, -2, 1f))
        box.addView(row, -1, -2)
    }
    stop(pickup, start, true)
    stop(dropoff, end, false)
    ui.add(box, ui.px(450), top = ui.gap(18))
}

// One place setting, with no fabricated table layout, chair count or neighbours.
internal fun InviteActivity.placeCard(table: String, seat: String?, name: String) {
    ui.add(ui.text(table, 46, 760, true).apply { isAccessibilityHeading = true },
        ui.px(450), top = ui.gap(13))
    ui.add(View(this).apply { setBackgroundColor(0xffbf4940.toInt()) },
        ui.gap(78), ui.px(2).coerceAtLeast(1), ui.gap(10))
    val card = FrameLayout(this)
    card.addView(object : View(this) {
        val pen = Paint(Paint.ANTI_ALIAS_FLAG)
        val shape = Path()
        override fun onDraw(canvas: Canvas) {
            val factor = minOf(width / 380f, height / 290f)
            canvas.save()
            canvas.translate(width/2f, height/2f)
            canvas.scale(factor, factor)
            pen.color = if (ui.dark) 0xff342731.toInt() else 0xfff5eadd.toInt()
            canvas.drawCircle(0f, 18f, 122f, pen)
            pen.style = Paint.Style.STROKE
            pen.color = ui.brandColor
            pen.strokeWidth = 2f
            canvas.drawCircle(0f,18f,122f,pen)
            canvas.drawCircle(0f,18f,97f,pen)
            pen.strokeCap = Paint.Cap.ROUND
            pen.strokeWidth = 3f
            for (i in -1..1) canvas.drawLine(-148f + 8*i, -43f, -148f + 8*i, -7f, pen)
            canvas.drawArc(-156f,-15f,-140f,1f,0f,180f,false,pen)
            canvas.drawLine(-148f, 1f, -148f, 80f, pen)
            shape.rewind()
            shape.moveTo(150f,80f)
            shape.lineTo(150f,-43f)
            shape.quadTo(133f,-32f,136f,15f)
            shape.lineTo(150f,15f)
            canvas.drawPath(shape,pen)
            pen.style = Paint.Style.FILL
            pen.color = ui.brandColor
            canvas.drawRoundRect(-51f,-143f,51f,-85f,18f,18f,pen)
            canvas.restore()
        }
    }, -1, -1)
    val initials = name.trim().split(Regex("\\s+")).take(2).joinToString("") {
        if (it.isEmpty()) "" else it.substring(0, Character.offsetByCodePoints(it, 0, 1))
    }.uppercase(planRo)
    card.addView(ui.text(initials, 24, 710, explicitColor = ui.paper).apply {
        // The full name remains in the selector. Fit just the decorative initials
        // to the badge, without enlarging the whole illustration at 200% text.
        maxLines = 1
        val factor = minOf(1f, ui.gap(86) / paint.measureText(initials).coerceAtLeast(1f),
            ui.gap(46) / paint.fontSpacing.coerceAtLeast(1f))
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, textSize * factor)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, FrameLayout.LayoutParams(ui.gap(94), ui.gap(55), Gravity.TOP or Gravity.CENTER_HORIZONTAL))
    card.addView(ui.art(R.drawable.rsvp_flower),
        FrameLayout.LayoutParams(ui.gap(164), ui.gap(70), Gravity.CENTER).apply { topMargin = ui.gap(18) })
    ui.add(card, ui.gap(380), ui.gap(290), ui.gap(20))
    seat?.let { label(if (it.startsWith("Loc", true)) it else "Locul $it", true) }
}
