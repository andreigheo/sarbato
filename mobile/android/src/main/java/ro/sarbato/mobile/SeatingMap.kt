package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.text.InputType
import android.view.MotionEvent
import android.view.View
import org.json.JSONObject
import kotlin.math.*

/** Plan coordinates follow the same top-left origin as the browser editor. */
private class SeatingMap(val ui: EntryUi, plan: JSONObject,
    val select: (JSONObject, Double?, Double?) -> Unit) : View(ui.activity) {
    private val tables = plan.peopleItems("tables")
    private val decor = plan.peopleItems("floorObjects")
    private val items = decor + tables
    private val assignedSeats = plan.peopleItems("assignments").mapNotNull { it.planString("seatingSeatId") }.toSet()
    private val chairs = tables.associateWith { it.peopleItems("seats").sortedBy { seat -> seat.optInt("position") } }
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val leftEdge = minOf(0.0, items.minOfOrNull { it.optDouble("x",0.0) } ?: 0.0)
    private val topEdge = minOf(0.0, items.minOfOrNull { it.optDouble("y",0.0) } ?: 0.0)
    private val compact = items.all { it.optDouble("width") < 25 && it.optDouble("x") < 110 }
    private var fullRoom = false
    private val margin = if (compact) 5.0 else 50.0
    private val floorWidth = if (compact) 100.0 else 1120.0
    private val floorHeight = if (compact) 70.0 else 760.0
    private val rightEdge = maxOf(floorWidth,
        items.maxOfOrNull { it.optDouble("x") + it.optDouble("width") } ?: 0.0)
    private val bottomEdge = maxOf(floorHeight,
        items.maxOfOrNull { it.optDouble("y") + it.optDouble("height") } ?: 0.0)
    private val contentLeft = max(leftEdge,items.minOf { it.getDouble("x") }-margin)
    private val contentTop = max(topEdge,items.minOf { it.getDouble("y") }-margin)
    private val contentRight = min(rightEdge,items.maxOf { it.getDouble("x")+it.getDouble("width") }+margin)
    private val contentBottom = min(bottomEdge,items.maxOf { it.getDouble("y")+it.getDouble("height") }+margin)
    private val xMin get() = if (fullRoom) leftEdge else contentLeft
    private val yMin get() = if (fullRoom) topEdge else contentTop
    private val roomW get() = (if (fullRoom) rightEdge else contentRight) - xMin
    private val roomH get() = (if (fullRoom) bottomEdge else contentBottom) - yMin
    fun toggleView(): Boolean {
        fullRoom = !fullRoom
        invalidate()
        return fullRoom
    }
    private val scale get() = min((width-2f*ui.px(18))/roomW,(height-2f*ui.px(18))/roomH).toFloat()
    private val originX get() = (width - roomW*scale).toFloat()/2
    private val originY get() = (height - roomH*scale).toFloat()/2
    private var selected: JSONObject? = null
    private var startX = 0f
    private var startY = 0f
    private var dx = 0f
    private var dy = 0f
    private var moving = false

    private fun bounds(item: JSONObject): RectF {
        val x = ((item.getDouble("x")-xMin)*scale).toFloat()+originX
        val y = ((item.getDouble("y")-yMin)*scale).toFloat()+originY
        return RectF(x,y,x+(item.getDouble("width")*scale).toFloat(), y+(item.getDouble("height")*scale).toFloat())
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = max(1f,ui.unit*2)
        paint.color = ui.brandColor
        canvas.drawRect(originX,originY,width-originX,height-originY,paint)
        val labelSize = ui.fontPx(22)
        for (item in items) {
            val rect = bounds(item)
            val chosen = selected === item
            if (chosen) rect.offset(dx,dy)
            val table = item.has("capacity")
            val round = item.optString("shape").lowercase() in listOf("round","oval")
            val radius = min(rect.width(),rect.height())*.12f
            canvas.save()
            canvas.rotate(item.optDouble("rotation",0.0).toFloat(),rect.centerX(),rect.centerY())
            paint.style = Paint.Style.FILL
            if (table) {
                val count = item.optInt("capacity").coerceIn(1,100)
                val seats = chairs[item].orEmpty()
                for (i in 0 until count) {
                    val angle = 2*PI*i/count
                    val factor = if (round) 1.0 else 1/max(abs(cos(angle)),abs(sin(angle)))
                    val x = rect.centerX()+((rect.width()/2+radius)*cos(angle)*factor).toFloat()
                    val y = rect.centerY()+((rect.height()/2+radius)*sin(angle)*factor).toFloat()
                    val seat = seats.getOrNull(i)
                    val occupied = seat?.planString("id") in assignedSeats
                    val blocked = seat != null && seat.optString("status") != "available"
                    val size = min(radius*.79f, min(rect.width(),rect.height())*1.35f/count)
                    // Keep the seat outline legible in the close view. At room scale
                    // use dots so adjacent seats do not merge into a heavy ring.
                    val outline = size >= paint.strokeWidth * 2.5f
                    paint.color = if (occupied || blocked || outline) ui.brandColor else ui.directoryMuted
                    paint.style = if (blocked || outline && !occupied) Paint.Style.STROKE else Paint.Style.FILL
                    if (outline) {
                        canvas.save()
                        canvas.rotate(Math.toDegrees(angle).toFloat(), x, y)
                        canvas.drawRoundRect(x-size, y-size*1.24f, x+size, y+size*1.24f, size*.5f, size*.5f, paint)
                        canvas.restore()
                    } else canvas.drawCircle(x,y,size,paint)
                    if (blocked) canvas.drawLine(x-size,y+size,x+size,y-size,paint)
                    paint.style = Paint.Style.FILL
                }
            }
            paint.color = if (chosen) ui.brandColor else if (table) ui.paper else 0xffd9c9b9.toInt()
            if (round) canvas.drawOval(rect,paint) else canvas.drawRoundRect(rect,radius,radius,paint)
            paint.color = ui.brandColor
            paint.style = Paint.Style.STROKE
            if (round) canvas.drawOval(rect,paint) else canvas.drawRoundRect(rect,radius,radius,paint)
            canvas.restore()
            paint.style = Paint.Style.FILL
            paint.textAlign = Paint.Align.CENTER
            paint.textSize = min(labelSize,rect.height()*.48f)
            paint.color = if (chosen) ui.paper else if (table) ui.brandColor else INK
            val label = if (table) (tables.indexOf(item)+1).toString() else item.optString("label")
            val len = paint.breakText(label,true,rect.width(),null)
            canvas.drawText(label.take(len),rect.centerX(),rect.centerY()-(paint.ascent()+paint.descent())/2,paint)
        }
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                startX = event.x
                startY = event.y
                selected = items.asReversed().filter {
                    val r = bounds(it)
                    val half = ui.minTouch/2f
                    abs(startX-r.centerX()) <= max(half,r.width()/2) && abs(startY-r.centerY()) <= max(half,r.height()/2)
                }.minByOrNull { hypot(startX-bounds(it).centerX(),startY-bounds(it).centerY()) } ?: return false
                parent.requestDisallowInterceptTouchEvent(true)
                invalidate()
            }
            MotionEvent.ACTION_MOVE -> {
                val target = selected ?: return false
                val x = event.x-startX
                val y = event.y-startY
                if (!target.optBoolean("locked") && (moving || hypot(x,y) > ui.px(10))) {
                    moving = true
                    val r = bounds(target)
                    dx = x.coerceIn(min(0f,originX-r.left),max(0f,width-originX-r.right))
                    dy = y.coerceIn(min(0f,originY-r.top),max(0f,height-originY-r.bottom))
                    invalidate()
                }
            }
            MotionEvent.ACTION_UP,MotionEvent.ACTION_CANCEL -> {
                val target = selected
                if (target != null && event.actionMasked == MotionEvent.ACTION_UP) {
                    performClick()
                    select(target,if (moving) target.getDouble("x")+dx/scale else null,
                        if (moving) target.getDouble("y")+dy/scale else null)
                }
                parent.requestDisallowInterceptTouchEvent(false)
                selected = null
                moving = false
                dx = 0f
                dy = 0f
                invalidate()
            }
        }
        return true
    }

    override fun performClick(): Boolean { super.performClick(); return true }
}

internal fun WorkspaceFlow.seatingMap(plan: JSONObject) {
    val tables = plan.peopleItems("tables")
    val objects = plan.peopleItems("floorObjects")
    if (tables.isNotEmpty() || objects.isNotEmpty()) {
        val map = SeatingMap(ui,plan) { target,x,y ->
            if (peopleCan("seating.write") && !target.optBoolean("locked")) geometry(plan,target,x,y)
            else message(target.optString("label") + if (target.has("capacity")) " · ${target.optInt("assigned")} din ${target.optInt("capacity")} locuri" else "")
        }
        map.contentDescription = "Planul sălii. Lista meselor și a zonelor este disponibilă mai jos."
        // A single standard 84-unit table occupies about 93 px on the 500 px board.
        // Preserve the larger workspace for multi-table layouts and floor objects.
        val height = if (tables.size == 1 && objects.isEmpty()) 4 * ui.minTouch
            else maxOf(ui.gap(352), 4 * ui.minTouch)
        ui.add(map,ui.px(464),height,ui.gap(12))
        val toggle = button("Vezi sala întreagă",false) {}
        toggle.setOnClickListener {
            toggle.text = if (map.toggleView()) "Apropie mesele" else "Vezi sala întreagă"
        }
        if (plan.peopleItems("assignments").isNotEmpty())
            text("Scaunele colorate au loc fix. Persoanele fără loc fix apar în lista mesei.")
        if (peopleCan("seating.write")) text("Atinge o masă sau trage-o în poziția dorită. Confirmă apoi salvarea.")
    }
    if (peopleCan("seating.write")) {
        button("Adaugă o zonă",false) { geometry(plan,null) }
        objects.forEach { obj ->
            if (obj.optBoolean("locked")) text(obj.getString("label")+" · Blocat")
            else linkRow(obj.getString("label"),R.drawable.workspace_edit) { geometry(plan,obj) }
        }
    }
}

internal fun WorkspaceFlow.geometry(plan: JSONObject, target: JSONObject?, x: Double? = null, y: Double? = null) {
    val id = plan.operationId
    val isTable = target?.has("capacity") == true
    val endpoint = "/seating-plans/$id/" + if (isTable) "tables" else "floor-objects"
    sectionPage(target?.getString("label") ?: "Zonă nouă", { tables(id) })
    val label = if (!isTable) input("Denumire",target?.getString("label").orEmpty(),limit=120) else null
    val types = listOf("stage","dance_floor","entrance","bar","dj_booth","photo_booth","custom")
    val type = if (target == null) peopleChoice("Tip",listOf("Scenă","Ring de dans","Intrare","Bar","Pupitru DJ","Cabină foto","Altul")) else null
    val keys = linkedMapOf("x" to "Poziție orizontală","y" to "Poziție verticală",
        "width" to "Lățime","height" to "Înălțime","rotation" to "Rotire în grade")
    val initial = mapOf("x" to x,"y" to y,"width" to 160.0,"height" to 88.0)
    val fields = keys.mapValues { (key,title) ->
        val value = when (key) {
            "x" -> x
            "y" -> y
            else -> null
        } ?: target?.optDouble(key,0.0) ?: initial[key] ?: 0.0
        input(title,value.toString(),InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL or InputType.TYPE_NUMBER_FLAG_SIGNED,24)
    }
    button("Salvează poziția") {
        if (label != null && !validFields(label)) return@button
        val payload = JSONObject()
        if (label != null) payload.put("label",label.entryValue)
        if (type != null) payload.put("type",types[type.selectedItemPosition])
        for ((key,field) in fields) {
            val value = field.entryValue.replace(',','.').toDoubleOrNull()
            if (value == null || !value.isFinite() || key in listOf("width","height") && value <= 0 ||
                key == "rotation" && abs(value) > 360) {
                activity.editError(field,"Verifică valoarea.")
                return@button
            }
            payload.put(key,value)
        }
        if (target == null) operationWrite(endpoint,payload) { tables(id) }
        else operationWrite("$endpoint/${target.operationId}",payload,"PATCH",target.recordVersion) { tables(id) }
    }
    if (target != null && !isTable) button("Elimină din plan",false) {
        confirm("Elimini din plan?",target.getString("label"),"Elimină") {
            operationWrite("$endpoint/${target.operationId}",JSONObject(),"DELETE",target.recordVersion) { tables(id) }
        }
    }
}
