package ro.sarbato.mobile

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.widget.ImageView
import android.widget.LinearLayout

/** Section textures travel through the ordinary private media contract. */
private enum class StudioStock(val label: String, val base: Int) {
    LINEN("In",0xfff6e8dd.toInt()), COTTON("Bumbac",0xffece9d8.toInt()),
    KRAFT("Kraft",0xffdbbe91.toInt()), SILK("Mătase",0xff422539.toInt());

    fun render(size: Int): Bitmap {
        val image = Bitmap.createBitmap(size,size * 5 / 4,Bitmap.Config.ARGB_8888)
        image.setHasAlpha(false)
        val canvas = Canvas(image)
        canvas.drawColor(base)
        val paint = Paint(Paint.ANTI_ALIAS_FLAG)
        val random = java.util.Random(218L + ordinal)
        val step = if (size >= 600) 6 else 3
        if (this == LINEN || this == SILK) {
            for (p in 0 until image.height step step) {
                paint.color = 0x13ffffff
                canvas.drawLine(0f,p.toFloat(),size.toFloat(),p.toFloat(),paint)
                paint.color = 0x16000000
                if (this == LINEN) canvas.drawLine(p.toFloat(),0f,p.toFloat(),image.height.toFloat(),paint)
                else canvas.drawLine(0f,p+1f,size.toFloat(),p+13f,paint)
            }
        }
        repeat(size * image.height / 6) {
            paint.color = if (random.nextBoolean()) 0x39ffffff else 0x1b301320
            val x = random.nextFloat()*size
            val y = random.nextFloat()*image.height
            if (this == KRAFT && it % 23 == 0) canvas.drawLine(x,y,x+random.nextFloat()*6,y-3f,paint)
            else canvas.drawPoint(x,y,paint)
        }
        return image
    }
}

internal fun Studio.photoPaper(slot: PhotoSlot, selected: Int = 0): Unit = with(flow) {
    if (!canWrite) return@with restricted()
    sectionPage("Textură",{ media(slot.index) })
    val stock = StudioStock.values()[selected]
    val sample = ImageView(activity).apply {
        scaleType = ImageView.ScaleType.CENTER_CROP
        contentDescription = "Textură · " + stock.label
        setImageBitmap(stock.render(360))
    }
    ui.add(sample,ui.px(400),ui.px(420),ui.px(14))
    for (pair in StudioStock.values().toList().chunked(2)) {
        val row = LinearLayout(activity)
        for (choice in pair) {
            val control = ui.action(choice.label,choice == stock) { photoPaper(slot,choice.ordinal) }
            control.isSelected = choice == stock
            row.addView(control,LinearLayout.LayoutParams(0,-2,1f).apply { marginEnd = ui.px(6) })
        }
        add(row)
    }
    text("Textura se încarcă drept imagine privată a invitației. Publicarea rămâne separată.")
    button("Încarcă în schiță") {
        uploadStudioPhoto({ stock.render(960) }) { id ->
            slot.apply(this@photoPaper,id,"",Color.luminance(stock.base) > .3f,0,StudioCrop())
        }
    }
}
