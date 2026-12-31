package ro.sarbato.mobile

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorMatrix
import android.graphics.ColorMatrixColorFilter
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.view.MotionEvent
import android.view.View
import kotlin.math.hypot
import kotlin.math.roundToInt

/** Coordinates are in the original decoded bitmap. Rotation only changes corner ordering. */
internal class ScanEdges(val points: FloatArray, val turns: Int, val grayscale: Boolean, val contrast: Boolean) {
    fun filter(): ColorMatrixColorFilter? {
        if (!grayscale && !contrast) return null
        val matrix = ColorMatrix()
        if (grayscale) matrix.setSaturation(0f)
        if (contrast) matrix.postConcat(ColorMatrix(floatArrayOf(
            1.4f,0f,0f,0f,-51f, 0f,1.4f,0f,0f,-51f, 0f,0f,1.4f,0f,-51f, 0f,0f,0f,1f,0f
        )))
        return ColorMatrixColorFilter(matrix)
    }

    fun straighten(source: Bitmap): Bitmap {
        fun side(i: Int, j: Int) = hypot(points[i] - points[j], points[i+1] - points[j+1])
        val wide = maxOf(side(0,2),side(4,6))
        val tall = maxOf(side(0,6),side(2,4))
        val scale = minOf(1f,2048f/maxOf(wide,tall))
        val w = maxOf(1,(wide*scale).roundToInt())
        val h = maxOf(1,(tall*scale).roundToInt())
        val corners = floatArrayOf(0f,0f,w.toFloat(),0f,w.toFloat(),h.toFloat(),0f,h.toFloat())
        val transform = Matrix()
        require(transform.setPolyToPoly(points,0,corners,0,4))
        val result = Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888)
        result.setHasAlpha(false)
        Canvas(result).apply {
            drawColor(Color.WHITE)
            drawBitmap(source,transform,Paint(Paint.FILTER_BITMAP_FLAG).apply { colorFilter = filter() })
        }
        return result
    }
}

internal class ScanCropView(private val ui: EntryUi, private val source: Bitmap, initial: ScanEdges) : View(ui.activity) {
    private val w = source.width.toFloat()
    private val h = source.height.toFloat()
    private var corners = initial.points.copyOf()
    private val transform = Matrix()
    private val inverse = Matrix()
    private val drawn = FloatArray(8)
    private var dragging = -1
    private var offsetX = 0f
    private var offsetY = 0f
    private var active = 0
    private var turns = initial.turns
    private val labels = listOf("Stânga sus", "Dreapta sus", "Dreapta jos", "Stânga jos")
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG)
    private val photo = Paint(Paint.FILTER_BITMAP_FLAG)
    private val shape = Path()
    var grayscale = initial.grayscale
    var contrast = initial.contrast
    var changed: () -> Unit = {}

    init {
        contentDescription = "Fotografia documentului"
        isSaveEnabled = false
        background = ui.box(ui.directoryTint, radius = 16)
        clipToOutline = true
    }

    fun edges() = ScanEdges(corners.copyOf(),turns,grayscale,contrast)
    fun label() = labels[active/2]
    fun position(): String {
        val x = corners[active] / w
        val y = corners[active+1] / h
        val (left, top) = when (turns) {
            1 -> 1f-y to x
            2 -> 1f-x to 1f-y
            3 -> y to 1f-x
            else -> x to y
        }
        return "${label()} · ${(left*100).roundToInt()}% orizontal, ${(top*100).roundToInt()}% vertical"
    }
    fun selectCorner(index: Int) {
        active = index * 2
        invalidate()
        changed()
    }
    fun rotate() {
        turns = (turns+1)%4
        corners = FloatArray(8) { corners[(it+6)%8] }
        layoutImage()
        selectCorner((active/2 + 1)%4)
    }
    fun reset() {
        corners = full(source).points
        val shift = turns*2
        corners = FloatArray(8) { corners[(it+8-shift)%8] }
        selectCorner(0)
    }
    fun nudge(dx: Int, dy: Int): Boolean {
        val (x,y) = when (turns) {
            1 -> dy to -dx
            2 -> -dx to -dy
            3 -> -dy to dx
            else -> dx to dy
        }
        return move(active,corners[active]+x*w/100f,corners[active+1]+y*h/100f)
    }
    private fun move(index: Int, x: Float, y: Float): Boolean {
        val next = corners.copyOf()
        next[index] = x.coerceIn(0f,w)
        next[index+1] = y.coerceIn(0f,h)
        if (next.contentEquals(corners)) return false
        // Reject crossed edges and nearly singular transforms before PDF conversion.
        for (i in 0..6 step 2) {
            val j = (i+2)%8
            val k = (i+4)%8
            val cross = (next[j]-next[i])*(next[k+1]-next[j+1]) -
                (next[j+1]-next[i+1])*(next[k]-next[j])
            if (cross < w*h*.015f) return false
        }
        corners = next
        invalidate()
        changed()
        return true
    }

    private fun layoutImage() {
        val gap = ui.minTouch/2f
        val widthPx = if (turns%2 == 0) w else h
        val heightPx = if (turns%2 == 0) h else w
        val scale = minOf((width-gap*2)/widthPx,(height-gap*2)/heightPx)
        if (scale <= 0f) return
        transform.setTranslate(-w/2,-h/2)
        transform.postRotate(turns*90f)
        transform.postScale(scale,scale)
        transform.postTranslate(width/2f,height/2f)
        transform.invert(inverse)
    }
    override fun onSizeChanged(w: Int,h: Int,oldw: Int,oldh: Int) = layoutImage()

    override fun onDraw(canvas: Canvas) {
        photo.colorFilter = edges().filter()
        canvas.drawBitmap(source,transform,photo)
        transform.mapPoints(drawn,corners)
        shape.reset()
        shape.fillType = Path.FillType.EVEN_ODD
        shape.addRect(RectF(0f,0f,width.toFloat(),height.toFloat()),Path.Direction.CW)
        shape.moveTo(drawn[0], drawn[1])
        for (i in 2..6 step 2) shape.lineTo(drawn[i],drawn[i+1])
        shape.close()
        pen.style = Paint.Style.FILL
        pen.color = 0x44000000
        canvas.drawPath(shape,pen)
        pen.strokeCap = Paint.Cap.ROUND
        for (i in 0..6 step 2) {
            val x = drawn[i]
            val y = drawn[i+1]
            val next = (i+2)%8
            pen.color = 0xaaffffff.toInt()
            pen.strokeWidth = ui.px(2).toFloat()
            canvas.drawLine(x,y,drawn[next],drawn[next+1],pen)
            for (endpoint in intArrayOf(next,(i+6)%8)) {
                val dx = drawn[endpoint]-x
                val dy = drawn[endpoint+1]-y
                val ratio = minOf(.4f,ui.px(36)/hypot(dx,dy))
                pen.strokeWidth = ui.px(11).toFloat()
                pen.color = Color.WHITE
                canvas.drawLine(x,y,x+ratio*dx,y+ratio*dy,pen)
                pen.color = PLUM
                pen.strokeWidth = ui.px(7).toFloat()
                canvas.drawLine(x,y,x+ratio*dx,y+ratio*dy,pen)
            }
            if (active == i) {
                pen.color = Color.WHITE
                canvas.drawCircle(x,y,ui.px(12).toFloat(),pen)
                pen.color = PLUM
                canvas.drawCircle(x,y,ui.px(8).toFloat(),pen)
            }
        }
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                transform.mapPoints(drawn,corners)
                fun distance(i: Int) = hypot(event.x-drawn[i],event.y-drawn[i+1])
                dragging = (0..6 step 2).minBy { distance(it) }
                if (distance(dragging) > ui.minTouch*.8f) {
                    dragging = -1
                    return false
                }
                offsetX = drawn[dragging] - event.x
                offsetY = drawn[dragging+1] - event.y
                parent.requestDisallowInterceptTouchEvent(true)
                selectCorner(dragging/2)
            }
            MotionEvent.ACTION_MOVE, MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_UP -> {
                if (dragging != -1 && event.actionMasked != MotionEvent.ACTION_CANCEL) {
                    val point = floatArrayOf(event.x+offsetX,event.y+offsetY)
                    inverse.mapPoints(point)
                    move(dragging,point[0],point[1])
                }
                if (event.actionMasked != MotionEvent.ACTION_MOVE) {
                    dragging = -1
                    parent.requestDisallowInterceptTouchEvent(false)
                    if (event.actionMasked == MotionEvent.ACTION_UP) performClick()
                }
            }
        }
        return true
    }
    override fun performClick(): Boolean {
        super.performClick()
        return true
    }
    companion object {
        fun full(bitmap: Bitmap): ScanEdges {
            val w = bitmap.width.toFloat()
            val h = bitmap.height.toFloat()
            return ScanEdges(floatArrayOf(0f,0f,w,0f,w,h,0f,h),0,false,false)
        }
    }
}
