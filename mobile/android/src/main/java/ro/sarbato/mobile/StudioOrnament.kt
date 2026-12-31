package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.view.View
import org.json.JSONObject

/** The four built-in designs have no catalogue bitmap. Draw them at the actual cover size. */
internal fun EntryUi.coverOrnament(template: String, design: JSONObject): View? {
    val default = when (template) {
        "classic" -> 0xff9a5f3b.toInt()
        "garden" -> 0xff21483a.toInt()
        "editorial" -> 0xff20211f.toInt()
        "minimal" -> 0xff557565.toInt()
        else -> return null
    }
    return object : View(activity) {
        val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = design.studioInk("accent",default) }
        val outline = RectF()
        val path = Path()
        override fun onDraw(canvas: Canvas) {
            val scale = width / 460f
            if (scale <= 0f) return
            val h = height / scale
            canvas.scale(scale,scale)
            pen.style = Paint.Style.STROKE
            pen.strokeWidth = 1.6f
            pen.alpha = 180
            if (template == "classic" || template == "garden") {
                outline.set(13f,13f,447f,h-13f)
                canvas.drawRoundRect(outline,20f,20f,pen)
            }
            repeat(2) {
                val save = canvas.save()
                if (it == 1) canvas.rotate(180f,230f,h/2)
                canvas.translate(230f,42f)
                when (template) {
                    "minimal" -> canvas.drawLine(-40f,0f,40f,0f,pen)
                    "editorial" -> {
                        canvas.drawLine(-200f,0f,200f,0f,pen)
                        pen.strokeWidth = 4f
                        canvas.drawLine(-200f,-9f,-115f,-9f,pen)
                        pen.strokeWidth = 1.6f
                    }
                    else -> {
                        repeat(2) {
                            canvas.scale(-1f,1f)
                            path.rewind()
                            path.moveTo(18f,0f)
                            path.quadTo(65f,10f,124f,-7f)
                            canvas.drawPath(path,pen)
                            if (template == "garden") for (i in 0..4) {
                                val leaf = canvas.save()
                                canvas.translate(30f + 18f*i, 3f - i*i*.4f)
                                canvas.rotate(if (i%2 == 0) -36f else 34f)
                                outline.set(0f,-4f,22f,4f)
                                canvas.drawOval(outline, pen)
                                canvas.restoreToCount(leaf)
                            }
                        }
                        repeat(8) {
                            outline.set(-3f,-15f,3f,-3f)
                            canvas.drawOval(outline,pen)
                            canvas.rotate(45f)
                        }
                    }
                }
                canvas.restoreToCount(save)
            }
        }
    }
}
