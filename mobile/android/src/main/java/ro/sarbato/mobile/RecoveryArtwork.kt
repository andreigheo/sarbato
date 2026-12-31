package ro.sarbato.mobile

import android.content.Context
import android.graphics.BitmapShader
import android.graphics.Canvas
import android.graphics.ColorMatrixColorFilter
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Shader
import android.graphics.drawable.BitmapDrawable
import android.view.View

/** The original illustration is opaque. Keep the cream paper fold and leaves,
 * but project its shadow in black on the dark surface. Coordinates follow
 * the 484 × 370 artwork, independent of screen size and density. */
internal class RecoveryArtwork(context: Context) : View(context) {
    private val source = (context.getDrawable(R.drawable.onboarding_warning) as BitmapDrawable).bitmap
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG).apply {
        shader = BitmapShader(source, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP)
    }
    private val shade = Paint(Paint.FILTER_BITMAP_FLAG).apply {
        colorFilter = ColorMatrixColorFilter(floatArrayOf(
            0f, 0f, 0f, 0f, 0f,
            0f, 0f, 0f, 0f, 0f,
            0f, 0f, 0f, 0f, 0f,
            0f, -2f, 0f, 0f, 480f
        ))
    }
    private val outline = Path().apply {
        moveTo(138f, 37f)
        quadTo(138f, 33f, 143f, 33f)
        lineTo(284f, 32f)
        lineTo(364f, 114f)
        lineTo(363f, 195f)
        quadTo(382f, 211f, 377f, 239f)
        lineTo(388f, 204f)
        quadTo(374f, 171f, 415f, 153f)
        quadTo(428f, 190f, 391f, 207f)
        lineTo(379f, 248f)
        quadTo(386f, 241f, 393f, 232f)
        quadTo(411f, 200f, 440f, 209f)
        quadTo(426f, 241f, 396f, 238f)
        quadTo(376f, 250f, 366f, 271f)
        quadTo(394f, 242f, 426f, 265f)
        cubicTo(393f, 295f, 382f, 265f, 362f, 276f)
        lineTo(361f, 315f)
        quadTo(361f, 317f, 358f, 317f)
        lineTo(139f, 316f)
        quadTo(136f, 316f, 136f, 313f)
        lineTo(137f, 189f)
        cubicTo(125f, 174f, 100f, 202f, 73f, 168f)
        quadTo(104f, 148f, 134f, 179f)
        cubicTo(119f, 113f, 84f, 166f, 52f, 110f)
        quadTo(94f, 96f, 119f, 141f)
        lineTo(102f, 97f)
        quadTo(61f, 81f, 74f, 43f)
        quadTo(115f, 54f, 105f, 96f)
        lineTo(115f, 122f)
        quadTo(112f, 102f, 127f, 91f)
        cubicTo(143f, 121f, 119f, 132f, 126f, 149f)
        lineTo(137f, 174f)
        close()
    }

    init { importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO }

    override fun onDraw(canvas: Canvas) {
        val scale = minOf(width / 484f, height / 370f)
        canvas.save()
        canvas.translate((width - 484f * scale) / 2, (height - 370f * scale) / 2)
        canvas.scale(scale, scale)
        canvas.drawBitmap(source, 0f, 0f, shade)
        canvas.drawPath(outline, ink)
        canvas.restore()
    }
}
