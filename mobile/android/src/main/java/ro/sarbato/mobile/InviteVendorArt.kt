package ro.sarbato.mobile

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapShader
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Shader
import android.graphics.SweepGradient
import android.view.View
import kotlin.random.Random

/** Sleeve and vinyl drawn in the 500-unit invitation coordinate system. */
internal class VendorInvitationArt(context: Context) : View(context) {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG)
    private val pocket = Path().apply {
        moveTo(116f,190f)
        cubicTo(169f,191f,196f,258f,250f,258f)
        cubicTo(300f,258f,331f,192f,383f,189f)
        lineTo(384f,376f)
        quadTo(384f,382f,378f,382f)
        lineTo(122f,382f)
        quadTo(116f,382f,116f,376f)
        close()
    }
    private val sleeve = LinearGradient(126f,374f,350f,154f,
        intArrayOf(0xff521a2e.toInt(),0xff5d1e36.toInt(),0xff68253f.toInt(),0xff893e5c.toInt(),0xffa35371.toInt()),
        floatArrayOf(0f,.3f,.5f,.77f,1f),Shader.TileMode.CLAMP)
    private val sheen = SweepGradient(250f,226f,
        intArrayOf(0xff211b19.toInt(),0xff16110e.toInt(),0xff1a1512.toInt(),0xff241f1c.toInt(),
            0xff2b2623.toInt(),0xff4a4240.toInt(),0xff504644.toInt(),0xff312b28.toInt(),0xff211b19.toInt()),
        floatArrayOf(0f,.55f,.64f,.72f,.75f,.81f,.86f,.93f,1f))
    private val label = LinearGradient(245f,181f,245f,258f,0xffedd6bd.toInt(),0xffe6c6a5.toInt(),Shader.TileMode.CLAMP)
    private val fold = LinearGradient(0f,352f,0f,382f,0x00100009,0x852d0916.toInt(),Shader.TileMode.CLAMP)
    private val shadow = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xff52182f.toInt()
        setShadowLayer(31f,-26f,14f,0x914b2109.toInt())
    }
    private val seamShadow = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xff52182f.toInt()
        setShadowLayer(8f,-6f,4f,0x564f250a)
    }
    private val texture = Paint().apply {
        val random = Random(28)
        val noise = IntArray(96 * 96) { random.nextInt(-16,17) }
        val pixels = IntArray(noise.size) { i ->
            val grain = noise[i] + noise[(i + 97) % noise.size] / 2
            (kotlin.math.abs(grain) shl 24) or (if (grain > 0) 0xffffff else 0)
        }
        shader = BitmapShader(Bitmap.createBitmap(pixels,96,96,Bitmap.Config.ARGB_8888),
            Shader.TileMode.REPEAT,Shader.TileMode.REPEAT)
    }

    init { importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO }

    private fun fill(color: Int) = pen.apply {
        shader = null
        style = Paint.Style.FILL
        this.color = color
    }

    private fun stroke(color: Int, line: Float) = fill(color).apply {
        style = Paint.Style.STROKE
        strokeWidth = line
    }

    override fun onDraw(canvas: Canvas) = with(canvas) {
        scale(this@VendorInvitationArt.width/500f, this@VendorInvitationArt.height/342f)
        translate(0f,-89f)
        drawRoundRect(118f,140f,382f,379f,20f,20f,shadow)
        drawRoundRect(118f,336f,382f,380f,7f,7f,seamShadow)
        drawRoundRect(117f,129f,383f,356f,23f,23f,fill(0xff692039.toInt()))
        drawRoundRect(117f,129f,383f,356f,23f,23f,texture)
        drawRoundRect(117f,129f,383f,356f,23f,23f,stroke(0x80ffc0cb.toInt(),2f))
        drawCircle(248f,229f,123f,fill(0x680b0106))
        drawCircle(250f,226f,122f,fill(0xff161111.toInt()).apply { shader = sheen })
        drawCircle(250f,226f,121f,stroke(0x70ffe9d0,1.3f))
        for (r in 49..119 step 3) {
            drawCircle(250f,226f,r.toFloat(),stroke(0x38000000,.72f))
            drawCircle(250f,226f,r+.86f,stroke(0x0cf3d9bb,.55f))
        }
        for (r in 52..117 step 13) {
            drawCircle(250f,226f,r.toFloat(),stroke(0x90090706.toInt(),1.7f))
            drawCircle(250f,226f,r+1.4f,stroke(0x32ebd7cc,1f))
        }
        drawCircle(250f,226f,46f,fill(0xfff0d7b4.toInt()).apply { shader = label })
        drawCircle(250f,226f,46f,texture)
        drawCircle(250f,226f,45.5f,stroke(0xaaffecd6.toInt(),1.7f))
        drawCircle(250f,226f,6.6f,fill(0xff2f1007.toInt()))
        drawCircle(250f,226f,6.6f,stroke(0xfffae7d9.toInt(),1.6f))

        drawPath(pocket,fill(0xff6a2041.toInt()).apply { shader = sleeve })
        drawPath(pocket,texture)
        drawPath(pocket,fill(0xff000000.toInt()).apply { shader = fold })
        drawPath(pocket,stroke(0x66ffc8d3,1.5f))
        // Debossed sound-wave mark with a bevel catching light from the right.
        val bars = intArrayOf(6,16,30,50,68,54,34,17,6)
        for ((i, length) in bars.withIndex()) {
            val x = 210f + 10f*i
            val top = 319f-length/2f
            drawRoundRect(x-2f,top+1f,x+4f,top+length+1f,3f,3f,fill(0x80ffc9dc.toInt()))
            drawRoundRect(x-3f,top-1f,x+2.5f,top+length,3f,3f,fill(0xff37091d.toInt()))
            drawRoundRect(x-1f,top+2f,x+2f,top+length,2f,2f,fill(0x70490b27))
        }
    }
}

internal class VendorOfficeIcon(context: Context, ink: Int) : View(context) {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 2.8f
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
        color = ink
    }
    private val outline = Path().apply {
        moveTo(2f,36f); lineTo(38f,36f)
        moveTo(5f,36f); lineTo(5f,5f); lineTo(23f,5f); lineTo(23f,36f)
        moveTo(23f,15f); lineTo(35f,15f); lineTo(35f,36f)
        for (x in listOf(11f,17f,29f)) for (y in listOf(13f,22f)) {
            val top = y + if (x == 29f) 7f else 0f
            moveTo(x,top); lineTo(x,top+2f)
        }
    }
    override fun onDraw(canvas: Canvas) {
        canvas.scale(width/40f,height/40f)
        canvas.drawPath(outline,pen)
    }
}
