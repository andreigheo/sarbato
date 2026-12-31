package ro.sarbato.mobile

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.drawable.BitmapDrawable
import android.widget.LinearLayout

/** The button and the uploaded transparent PNG use the same paths. */
private enum class Motif(val title: String) {
    PEONY("Bujor"), DOVE("Porumbel"), LEAF("Frunză"), CORNER("Colț");

    fun draw(side: Int): Bitmap {
        val image = Bitmap.createBitmap(side, side, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(image)
        canvas.scale(side / 240f, side / 240f)
        val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            strokeCap = Paint.Cap.ROUND
            strokeJoin = Paint.Join.ROUND
        }
        val wine = 0xff8a1725.toInt()
        val red = 0xffc8362a.toInt()
        val pink = 0xfff99a70.toInt()
        val gold = 0xffd39439.toInt()
        val dark = 0xff485322.toInt()
        val olive = 0xff829043.toInt()
        val ivory = 0xffffe6af.toInt()
        fun paint(color: Int, line: Float = 0f) {
            pen.color = color
            pen.style = if (line > 0) Paint.Style.STROKE else Paint.Style.FILL
            pen.strokeWidth = line
        }
        fun shape(color: Int, stroke: Float = 0f, trace: Path.() -> Unit) {
            paint(color, stroke)
            canvas.drawPath(Path().apply(trace), pen)
        }
        fun branch(x: Float, y: Float, length: Float, angle: Float) {
            val state = canvas.save()
            canvas.translate(x, y)
            canvas.rotate(angle)
            canvas.scale(length / 100f, length / 100f)
            shape(dark) {
                moveTo(0f, 0f)
                cubicTo(-24f,-38f,-15f,-84f,9f,-100f)
                cubicTo(36f,-57f,21f,-22f,0f,0f)
            }
            shape(olive) {
                moveTo(0f,0f)
                cubicTo(6f,-34f,-2f,-60f,9f,-100f)
                cubicTo(31f,-47f,11f,-27f,0f,0f)
            }
            shape(ivory, 1.8f) {
                moveTo(0f,0f)
                quadTo(0f,-48f,6f,-82f)
            }
            canvas.restoreToCount(state)
        }
        when (this) {
            PEONY -> {
                canvas.translate(120f, 120f)
                repeat(3) { ring ->
                    val count = 12 - ring * 3
                    repeat(count) { i ->
                        val state = canvas.save()
                        canvas.rotate((360f / count) * i + ring * 14f)
                        val size = 1f - ring * .23f
                        canvas.scale(size, size)
                        val petal = Path().apply {
                            moveTo(0f,-10f)
                            cubicTo(-14f,-41f,-48f,-90f,-23f,-103f)
                            quadTo(-14f,-112f,-4f,-104f)
                            quadTo(7f,-117f,17f,-105f)
                            cubicTo(49f,-104f,28f,-58f,0f,-10f)
                        }
                        paint(if (i % 2 == 0) red else wine)
                        canvas.drawPath(petal, pen)
                        paint(pink, 2.4f)
                        canvas.drawPath(petal, pen)
                        shape(pink, 1.5f) {
                            moveTo(0f,-44f)
                            quadTo(-14f,-61f,-18f,-89f)
                            moveTo(5f,-42f)
                            quadTo(17f,-68f,15f,-87f)
                        }
                        canvas.restoreToCount(state)
                    }
                }
                paint(wine)
                canvas.drawCircle(0f, 0f, 25f, pen)
                paint(gold)
                repeat(12) {
                    canvas.rotate(30f)
                    canvas.drawCircle(0f,-19f,3.8f,pen)
                    canvas.drawCircle(0f,-9f,2f,pen)
                }
            }
            LEAF -> {
                shape(dark, 5f) {
                    moveTo(22f,222f)
                    quadTo(140f,157f,166f,79f)
                }
                branch(61f,198f,85f,-9f)
                branch(78f,186f,96f,79f)
                branch(105f,160f,104f,-2f)
                branch(132f,129f,95f,65f)
                branch(151f,100f,93f,29f)
            }
            DOVE -> {
                shape(gold) {
                    moveTo(176f,89f); lineTo(232f,88f); lineTo(183f,107f); close()
                }
                val bird = Path().apply {
                    moveTo(18f,181f)
                    lineTo(76f,137f)
                    cubicTo(90f,108f,138f,136f,146f,92f)
                    cubicTo(152f,54f,192f,57f,199f,87f)
                    cubicTo(198f,151f,146f,182f,92f,168f)
                    lineTo(47f,208f); lineTo(42f,187f); close()
                }
                paint(ivory)
                canvas.drawPath(bird,pen)
                paint(wine, 4f)
                canvas.drawPath(bird,pen)
                shape(gold) {
                    moveTo(141f,130f)
                    cubicTo(128f,80f,70f,87f,18f,29f)
                    cubicTo(18f,105f,98f,147f,141f,130f)
                }
                repeat(4) { i ->
                    shape(wine, 3f) {
                        moveTo(20f + i*6f,33f + i*14f)
                        quadTo(88f,79f + i*19f,140f,130f)
                    }
                }
                paint(wine)
                canvas.drawCircle(179f,83f,5f,pen)
                paint(gold)
                canvas.drawCircle(145f,140f,5f,pen)
                branch(208f,93f,38f,148f)
                branch(208f,93f,39f,113f)
            }
            CORNER -> {
                canvas.translate(120f, 120f)
                repeat(4) {
                    canvas.rotate(90f)
                    shape(red) {
                        moveTo(0f,-116f); lineTo(24f,-82f); lineTo(0f,-27f); lineTo(-24f,-82f); close()
                    }
                    shape(wine, 5f) {
                        moveTo(-38f,-91f); lineTo(-53f,-64f); lineTo(-23f,-23f)
                        moveTo(38f,-91f); lineTo(53f,-64f); lineTo(23f,-23f)
                    }
                    paint(gold)
                    canvas.drawRect(64f,-78f,78f,-64f,pen)
                    paint(ivory)
                    canvas.drawCircle(0f,-80f,6f,pen)
                }
                paint(wine)
                canvas.drawRect(-14f,-14f,14f,14f,pen)
            }
        }
        return image
    }
}

internal fun Studio.ornamentLibrary(selected: String? = null, addImage: (String, String) -> Unit) = with(flow) {
    val columns = if (activity.resources.configuration.fontScale > 1.2f) 2 else 4
    for (group in Motif.entries.chunked(columns)) {
        val row = LinearLayout(activity)
        for (motif in group) {
            val tile = ui.action(motif.title, false) {
                confirm("Adaugi ornamentul?", "${motif.title} · Imaginea va fi încărcată în spațiul evenimentului. Invitația rămâne în editor.", "Adaugă") {
                    uploadStudioPhoto({ motif.draw(640) }) { media -> addImage(motif.title, media) }
                }
            }
            val icon = BitmapDrawable(activity.resources, motif.draw(ui.px(154).coerceAtLeast(1)))
            val side = minOf(ui.gap(96), ui.px(444 / columns - 14))
            icon.setBounds(0, 0, side, side)
            tile.setCompoundDrawables(null, icon, null, null)
            tile.compoundDrawablePadding = ui.gap(8)
            tile.contentDescription = "Adaugă ilustrația ${motif.title}"
            tile.isSelected = selected == motif.title
            tile.background = if (tile.isSelected) ui.box(ui.directoryTint, ui.brandColor, 14)
                else ui.box(ui.paper, 0xffe2dadd.toInt(), 14)
            ui.style(tile, 17, 650, false, ui.brandColor)
            tile.setPadding(ui.gap(3), ui.gap(8), ui.gap(3), ui.gap(8))
            row.addView(tile, LinearLayout.LayoutParams(0,-2,1f).apply {
                if (row.childCount > 0) marginStart = ui.px(6)
            })
        }
        add(row)
    }
}
