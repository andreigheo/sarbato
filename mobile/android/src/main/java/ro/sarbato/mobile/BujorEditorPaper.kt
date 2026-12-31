package ro.sarbato.mobile

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.ColorMatrixColorFilter
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.RectF

/** The project’s 505 × 1020 stock illustration, with the linen fitted to the edited text. */
internal class BujorEditorPaper {
    private val src = Rect()
    private val dst = RectF()
    private val print = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG).apply {
        colorFilter = ColorMatrixColorFilter(floatArrayOf(
            1.38f, -.38f, 0f, 0f, 6f,
            -.08f, 1.44f, -.36f, 0f, 9f,
            -.08f, -.32f, 1.55f, 0f, -1f,
            0f, 0f, 0f, 1f, 0f
        ))
    }

    fun draw(canvas: Canvas, bitmap: Bitmap, tint: Paint, w: Float, h: Float) {
        val unit = w / 436f
        // Keep a custom hue unchanged. Only the unprinted fabric stretches vertically.
        val ink = if (tint.colorFilter == null) print else tint
        fun band(start: Int, end: Int, inset: Float, top: Float, bottom: Float) {
            src.set(0,start,bitmap.width,end)
            dst.set(inset*unit,top,w-inset*unit,bottom)
            canvas.drawBitmap(bitmap,src,dst,ink)
        }
        band(300,900,0f,0f,h)
        band(0,284,25f,26*unit,210*unit)
        band(912,1020,20f,h-97*unit,h-19*unit)
    }
}
