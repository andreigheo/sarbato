package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.view.View
import android.widget.LinearLayout
import android.widget.Spinner

private class AppearancePreview(val ui: EntryUi, val night: Boolean, val title: String): View(ui.activity) {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG)
    override fun onDraw(canvas: Canvas) {
        canvas.save()
        val scale = minOf(width/164f, height/248f, ui.gap(238)/248f)
        canvas.translate((width-164*scale)/2f, (height-248*scale)/2f)
        canvas.scale(scale,scale)
        val ink = if (night) 0xfff4eef5.toInt() else PLUM
        val accent = if (night) 0xff6a3960.toInt() else 0xffead9e6.toInt()
        pen.color = if (night) 0xff33112b.toInt() else PAPER
        canvas.drawRoundRect(2f,2f,162f,246f,12f,12f,pen)
        pen.style = Paint.Style.STROKE
        pen.strokeWidth = if (isSelected) 5f else 2f
        pen.color = if (isSelected) ui.brandColor else ui.directoryRule
        canvas.drawRoundRect(3f,3f,161f,245f,12f,12f,pen)
        pen.style = Paint.Style.FILL
        pen.color = ink
        pen.typeface = resources.getFont(R.font.afacadflux)
        pen.textSize = 23f
        canvas.drawText("Sarbato",14f,35f,pen)
        pen.textSize = 19f
        canvas.drawText(android.text.TextUtils.ellipsize(title,android.text.TextPaint(pen),134f,
            android.text.TextUtils.TruncateAt.END).toString(),14f,76f,pen)
        pen.color = accent
        canvas.drawRoundRect(RectF(14f,87f,150f,95f),4f,4f,pen)
        canvas.drawRoundRect(RectF(14f,143f,150f,209f),8f,8f,pen)
        pen.color = ink
        canvas.drawText("Planul tău",14f,131f,pen)
        repeat(4) { canvas.drawCircle(25f+38f*it,228f,6f,pen) }
        canvas.restore()
    }
}

internal fun WorkspaceFlow.themeExamples(selector: Spinner) {
    val row = LinearLayout(activity)
    val examples = listOf(false,true).mapIndexed { index, dark ->
        AppearancePreview(ui,dark,if (hasEvent) event.title else "Eveniment").apply {
            isFocusable = true
            contentDescription = if (dark) "Alege tema închisă" else "Alege tema deschisă"
            setOnClickListener { selector.setSelection(index) }
            row.addView(this, LinearLayout.LayoutParams(0,ui.controlHeight(238),1f))
        }
    }
    selector.onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
        override fun onNothingSelected(parent: android.widget.AdapterView<*>?) = Unit
        override fun onItemSelected(parent: android.widget.AdapterView<*>?, view: View?, position: Int, id: Long) {
            examples.forEachIndexed { index, preview ->
                preview.isSelected = position == index
                preview.invalidate()
            }
        }
    }
    val width = maxOf(ui.gap(392), 2 * ui.minTouch).coerceAtMost(ui.px(444))
    ui.content.addView(row,1,LinearLayout.LayoutParams(width,-2).apply { topMargin = ui.gap(24) })
    ui.content.addView(View(activity).apply { setBackgroundColor(ui.directoryRule) }, 2,
        LinearLayout.LayoutParams(ui.px(444), maxOf(1, ui.px(1))).apply { topMargin = ui.gap(20) })
}
