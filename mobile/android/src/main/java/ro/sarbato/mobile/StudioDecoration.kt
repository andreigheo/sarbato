package ro.sarbato.mobile

import android.annotation.SuppressLint
import android.graphics.*
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.util.TypedValue
import android.os.Bundle
import android.view.Gravity
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.FrameLayout
import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.*

internal fun JSONArray.orderedLayers(): List<JSONObject> = (0 until length()).mapNotNull { i ->
    optJSONObject(i)?.takeIf { it.planString("id") != null }?.let { it to it.optInt("zIndex", i + 1).coerceIn(0, 60) }
}.sortedBy { it.second }.map { it.first }

internal fun JSONObject.showsOnPhone() = showsOn("mobile")

internal fun JSONObject.showsOn(device: String): Boolean {
    if (optBoolean("hidden")) return false
    val devices = optJSONArray("visibleOn") ?: return true
    return devices.length() == 0 || (0 until devices.length()).any { devices.optString(it) == device }
}

internal fun JSONObject.hidesOrnaments(device: String = "mobile") = optJSONObject("artDirection")?.optJSONObject(device)
    ?.optBoolean("hideDecorations") == true

internal fun EntryUi.renderDecorations(frame: FrameLayout, content: JSONObject, accent: Int, studio: Studio? = null, device: String = "mobile") {
    val layers = content.optJSONArray("decorations") ?: return
    if (!content.hidesOrnaments(device) && layers.length() > 0) DecorationSurface(this, frame, layers, accent, studio, device = device)
}

private data class OrnamentPose(val x: Float, val y: Float, val scale: Float, val angle: Float) {
    fun save(layer: JSONObject) {
        val original = layer.pose()
        // A translation must preserve untouched, implicit or fractional web values.
        if (x != original.x) layer.put("x", x.roundToInt())
        if (y != original.y) layer.put("y", y.roundToInt())
        if (scale != original.scale) layer.put("scale", scale.roundToInt())
        if (angle != original.angle) layer.put("rotation", angle.roundToInt())
    }
}

private fun JSONObject.pose() = OrnamentPose(optDouble("x", 50.0).toFloat().coerceIn(4f, 96f),
    optDouble("y", 50.0).toFloat().coerceIn(4f, 96f), optDouble("scale", 100.0).toFloat().coerceIn(25f, 200f),
    optDouble("rotation", 0.0).toFloat().coerceIn(-180f, 180f))

private class Ornament(val data: JSONObject, val view: View) {
    val id = data.getString("id")
    var pose = data.pose()
    var cx = 0f
    var cy = 0f
    var size = 0f
    fun handle(ui: EntryUi): PointF {
        val angle = Math.toRadians(pose.angle.toDouble())
        val distance = size / 2f + ui.minTouch * .58f
        return PointF(cx + distance * sin(angle).toFloat(), cy - distance * cos(angle).toFloat())
    }
    fun near(x: Float, y: Float, touch: Int): Boolean {
        val a = Math.toRadians(-pose.angle.toDouble())
        val dx = x - cx
        val dy = y - cy
        val r = max(size, touch.toFloat()) / 2f
        return abs(dx * cos(a) - dy * sin(a)) <= r && abs(dx * sin(a) + dy * cos(a)) <= r
    }
    fun corner(x: Float, y: Float, touch: Int): Boolean {
        val a = Math.toRadians(-pose.angle.toDouble())
        val dx = x - cx
        val dy = y - cy
        val u = abs(dx * cos(a) - dy * sin(a)) - size / 2
        val v = abs(dx * sin(a) + dy * cos(a)) - size / 2
        return hypot(u, v) <= min(touch * .4, size * .29)
    }
}

private class Outline(private val ui: EntryUi) : Drawable() {
    var selection: Ornament? = null
    var dragging = false
    private val stroke = Paint(Paint.ANTI_ALIAS_FLAG)
    override fun draw(canvas: Canvas) {
        val layer = selection ?: return
        val r = layer.size / 2f
        stroke.style = Paint.Style.STROKE
        stroke.pathEffect = DashPathEffect(floatArrayOf(ui.px(6).coerceAtLeast(1).toFloat(),
            ui.px(4).coerceAtLeast(1).toFloat()),0f)
        stroke.color = if (dragging) 0xffdb523a.toInt() else 0x99db523a.toInt()
        stroke.strokeWidth = ui.px(1).coerceAtLeast(1).toFloat()
        if (layer.pose.x == 50f) canvas.drawLine(layer.cx, 0f, layer.cx, bounds.bottom.toFloat(), stroke)
        if (layer.pose.y == 50f) canvas.drawLine(0f, layer.cy, bounds.right.toFloat(), layer.cy, stroke)
        stroke.pathEffect = null
        stroke.color = PLUM
        stroke.strokeWidth = ui.px(2).toFloat()
        canvas.save()
        canvas.translate(layer.cx, layer.cy)
        canvas.rotate(layer.pose.angle)
        canvas.drawRect(-r, -r, r, r, stroke)
        for (x in listOf(-r, r)) for (y in listOf(-r, r)) {
            stroke.style = Paint.Style.FILL
            stroke.color = Color.WHITE
            canvas.drawCircle(x, y, ui.px(6).toFloat(), stroke)
            stroke.style = Paint.Style.STROKE
            stroke.color = PLUM
            canvas.drawCircle(x, y, ui.px(6).toFloat(), stroke)
        }
        canvas.restore()
        if (!layer.data.optBoolean("locked")) {
            val center = layer.handle(ui)
            val button = ui.px(16).coerceAtLeast(1).toFloat()
            val distance = r + ui.minTouch * .58f
            val dx = (center.x - layer.cx) / distance
            val dy = (center.y - layer.cy) / distance
            canvas.drawLine(layer.cx + dx*r,layer.cy + dy*r,center.x,center.y,stroke)
            stroke.style = Paint.Style.FILL
            stroke.color = PLUM
            canvas.drawCircle(center.x, center.y, button, stroke)
            stroke.style = Paint.Style.STROKE
            stroke.color = Color.WHITE
            val s = ui.iconPx(16) * .55f
            stroke.strokeWidth = ui.iconPx(2).coerceAtLeast(1).toFloat()
            canvas.drawArc(center.x-s,center.y-s,center.x+s,center.y+s,15f,300f,false,stroke)
            canvas.drawLine(center.x+s*.7f,center.y-s*.7f,center.x+s*.7f,center.y-s*1.35f,stroke)
            canvas.drawLine(center.x+s*.7f,center.y-s*.7f,center.x,center.y-s*.7f,stroke)
        }
    }
    override fun setAlpha(alpha: Int) { stroke.alpha = alpha }
    override fun setColorFilter(filter: ColorFilter?) { stroke.colorFilter = filter }
    @Deprecated("Legacy drawable API")
    override fun getOpacity() = PixelFormat.TRANSLUCENT
}

private data class Touch(val x: Float, val y: Float, val span: Float, val angle: Float)

private fun MotionEvent.touch(exclude: Int = -1): Touch {
    val indices = (0 until pointerCount).filterNot { it == exclude }
    val first = indices.first()
    val x = getX(first)
    val y = getY(first)
    if (indices.size == 1) return Touch(x, y, 0f, 0f)
    val dx = getX(indices[1]) - x
    val dy = getY(indices[1]) - y
    return Touch(x + dx / 2f, y + dy / 2f, hypot(dx, dy), Math.toDegrees(atan2(dy, dx).toDouble()).toFloat())
}

/** Temporary transforms are applied only to views. Commit exactly once per completed gesture. */
internal class DecorationSurface(
    private val ui: EntryUi,
    private val frame: FrameLayout,
    layers: JSONArray,
    private val accent: Int,
    private val studio: Studio?,
    private val device: String = "mobile",
    private val select: ((String) -> Unit)? = null,
    private val commit: ((JSONObject, JSONObject) -> Unit)? = null
) {
    private val items = mutableListOf<Ornament>()
    private val outline = Outline(ui)
    private var held: Ornament? = null
    private var waitingForPinch = false
    private var rotating = false
    private var resizing = false
    private var priorSelection: String? = null
    private var anchor: Touch? = null
    private var origin: OrnamentPose? = null
    private var moved = false
    private val slop = ViewConfiguration.get(frame.context).scaledTouchSlop

    init {
        layers.orderedLayers().filter { it.showsOn(device) }.forEach { data ->
            val color = data.planString("color")?.studioColor(0xff20211f.toInt()) ?: Color.WHITE
            val view = when (data.optString("kind")) {
                "shape" -> View(frame.context).apply {
                    background = GradientDrawable().apply {
                        shape = GradientDrawable.OVAL
                        setColor((color and 0xffffff) or 0x1a000000)
                        setStroke(ui.px(1).coerceAtLeast(1), (color and 0xffffff) or 0x57000000)
                    }
                }
                "monogram" -> ui.text(data.planString("text") ?: data.optString("label"), 36, 630, true, color).apply {
                    gravity = Gravity.CENTER
                    maxLines = 2
                    setAutoSizeTextTypeUniformWithConfiguration(1, ui.px(36).coerceAtLeast(2), 1, TypedValue.COMPLEX_UNIT_PX)
                }
                "image" -> {
                    val id = data.planString("mediaId")
                    if (studio != null && id != null) StudioPhotoView(studio, id)
                    else if (ui.activity is InviteActivity && id != null) ui.activity.guestArtwork(id)
                    else if (select != null) ui.text("Imagine", 15, 550, explicitColor = accent)
                    else return@forEach
                }
                else -> return@forEach
            }
            view.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            view.alpha = data.optInt("opacity", 100).coerceIn(0, 100) / 100f
            val side = ui.px(96).coerceAtLeast(1)
            frame.addView(view, FrameLayout.LayoutParams(side, side, Gravity.TOP or Gravity.LEFT))
            items += Ornament(data, view)
        }
        frame.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> items.forEach(::position) }
        if (select != null) {
            frame.foreground = outline
            frame.setOnTouchListener(::onTouch)
            if (items.isNotEmpty()) enablePrecisionControls()
        }
    }

    private fun position(item: Ornament) {
        val pose = item.pose
        // Web renderer centers the layer on its anchor and clips at 42cqi.
        item.cx = frame.width * pose.x.coerceIn(4f, 96f) / 100f
        item.cy = frame.height * pose.y.coerceIn(4f, 96f) / 100f
        item.size = min(frame.width * .42f, ui.unit * .96f * pose.scale)
        item.view.apply {
            val side = layoutParams.width
            x = item.cx - side / 2f
            y = item.cy - side / 2f
            scaleX = item.size / side
            scaleY = scaleX
            rotation = pose.angle
        }
        outline.invalidateSelf()
    }

    fun highlight(id: String?) {
        outline.selection = items.find { it.id == id }
        outline.invalidateSelf()
        describeSelection()
    }

    fun annotate(data: JSONObject) {
        val item = items.find { it.id == data.optString("id") } ?: return
        item.pose = data.pose()
        item.view.alpha = data.optInt("opacity", 100).coerceIn(0, 100) / 100f
        position(item)
        if (outline.selection === item && data === item.data) describeSelection()
    }

    private fun describeSelection() {
        val layer = outline.selection
        frame.stateDescription = if (layer == null) "Ornamente vizibile · ${items.size}" else {
            val label = layer.data.planString("label") ?: "Ornament"
            val lock = if (layer.data.optBoolean("locked")) " · Poziție blocată" else ""
            val pose = layer.pose
            "$label$lock · Orizontal ${pose.x.roundToInt()}% · Vertical ${pose.y.roundToInt()}% · " +
                "Mărime ${pose.scale.roundToInt()}% · Rotire ${pose.angle.roundToInt()}° · Opacitate ${layer.data.optInt("opacity",100)}%"
        }
    }

    private fun enablePrecisionControls() {
        val steps = mapOf(
            KeyEvent.KEYCODE_DPAD_LEFT to Triple(R.drawable.studio_align_left, "Mută la stânga cu 1%", "x"),
            KeyEvent.KEYCODE_DPAD_RIGHT to Triple(R.drawable.studio_align_right, "Mută la dreapta cu 1%", "x"),
            KeyEvent.KEYCODE_DPAD_UP to Triple(R.drawable.studio_undo, "Mută în sus cu 1%", "y"),
            KeyEvent.KEYCODE_DPAD_DOWN to Triple(R.drawable.studio_redo, "Mută în jos cu 1%", "y")
        )
        fun nudge(key: Int): Boolean {
            val layer = outline.selection ?: return false
            if (layer.data.optBoolean("locked") || held != null) return false
            val axis = steps[key]?.third ?: return false
            val delta = if (key == KeyEvent.KEYCODE_DPAD_LEFT || key == KeyEvent.KEYCODE_DPAD_UP) -1 else 1
            val old = if (axis == "x") layer.pose.x.roundToInt() else layer.pose.y.roundToInt()
            val next = (old + delta).coerceIn(4,96)
            if (next == old) return false
            commit?.invoke(layer.data,layer.data.studioCopy().put(axis,next))
            annotate(layer.data)
            select?.invoke(layer.id)
            return true
        }
        frame.isFocusable = true
        frame.setOnKeyListener { _, key, event ->
            event.action == KeyEvent.ACTION_DOWN && event.isAltPressed && nudge(key)
        }
        frame.accessibilityDelegate = object : View.AccessibilityDelegate() {
            override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
                super.onInitializeAccessibilityNodeInfo(host,info)
                info.addAction(AccessibilityNodeInfo.AccessibilityAction(R.drawable.studio_layers, "Selectează ornamentul următor"))
                if (outline.selection?.data?.optBoolean("locked") == false)
                    steps.values.forEach { (id,title,_) -> info.addAction(AccessibilityNodeInfo.AccessibilityAction(id,title)) }
            }
            override fun performAccessibilityAction(host: View, action: Int, args: Bundle?): Boolean {
                if (action == R.drawable.studio_layers && held == null) {
                    val current = items.indexOfFirst { it === outline.selection }
                    select?.invoke(items[(current+1) % items.size].id)
                    return true
                }
                steps.entries.find { it.value.first == action }?.let { return nudge(it.key) }
                return super.performAccessibilityAction(host, action, args)
            }
        }
    }

    private fun update(item: Ornament, touch: Touch) {
        val start = anchor ?: return
        val pose = origin ?: return
        // Rebase when two fingers meet, avoiding a sudden 180° flip as they cross.
        if ((touch.span > 0f || start.span > 0f) && (touch.span < slop || start.span < slop)) {
            anchor = touch
            origin = item.pose
            return
        }
        val rotate = start.span >= slop && touch.span >= slop
        val travel = hypot(touch.x - start.x, touch.y - start.y)
        val twist = Math.toRadians((touch.angle - start.angle).toDouble())
        val pinchDistance = if (rotate) hypot(touch.span * cos(twist) - start.span, touch.span * sin(twist)) else 0.0
        if (!moved && travel < slop && pinchDistance < slop) return
        moved = true
        fun bearing(point: Touch) = Math.toDegrees(atan2(point.y - item.cy, point.x - item.cx).toDouble()).toFloat()
        val angle = pose.angle + when {
            rotating -> bearing(touch) - bearing(start)
            rotate -> touch.angle - start.angle
            else -> 0f
        }
        val scale = when {
            rotate -> pose.scale * touch.span / start.span
            resizing -> pose.scale * hypot(touch.x - item.cx,touch.y - item.cy) /
                hypot(start.x - item.cx,start.y - item.cy).coerceAtLeast(1f)
            else -> pose.scale
        }.coerceIn(25f,200f)
        // Keep the content under the fingers anchored during a combined pinch and rotation.
        var dx = touch.x - start.x
        var dy = touch.y - start.y
        if (rotate) {
            val x = frame.width * pose.x / 100f - start.x
            val y = frame.height * pose.y / 100f - start.y
            val limit = frame.width * .42f
            val ratio = min(limit,ui.unit * .96f * scale) / min(limit,ui.unit * .96f * pose.scale).coerceAtLeast(1f)
            dx += ratio * (x * cos(twist) - y * sin(twist)).toFloat() - x
            dy += ratio * (x * sin(twist) + y * cos(twist)).toFloat() - y
        }
        fun axis(value: Float, delta: Float, length: Int): Float {
            if (rotating || resizing || abs(delta) < .01f) return value
            val percent = value + delta * 100f / length.coerceAtLeast(1)
            return if (abs(percent - 50f) < 1.25f) 50f else percent.coerceIn(4f, 96f)
        }
        item.pose = OrnamentPose(axis(pose.x, dx, frame.width),
            axis(pose.y, dy, frame.height), scale,
            if (angle in -180f..180f) angle else ((angle + 540f) % 360f) - 180f)
        outline.dragging = true
        position(item)
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun onTouch(view: View, event: MotionEvent): Boolean {
        if (event.actionMasked == MotionEvent.ACTION_DOWN) {
            val handle = outline.selection?.takeIf { selected ->
                val point = selected.handle(ui)
                !selected.data.optBoolean("locked") && point.x in 0f..frame.width.toFloat() &&
                    point.y in 0f..frame.height.toFloat() &&
                    hypot(event.x - point.x, event.y - point.y) <= ui.minTouch / 2f
            }
            rotating = handle != null
            val corner = if (rotating) null else outline.selection?.takeIf {
                !it.data.optBoolean("locked") && it.corner(event.x,event.y,ui.minTouch)
            }
            resizing = corner != null
            val hit = handle ?: corner ?: items.asReversed().find { it.near(event.x, event.y, ui.minTouch) }
            val target = hit ?: outline.selection?.takeUnless { it.data.optBoolean("locked") } ?: return false
            priorSelection = outline.selection?.id
            waitingForPinch = hit == null
            held = target
            highlight(target.id)
            moved = false
            anchor = event.touch()
            origin = target.pose
            if (!waitingForPinch && !target.data.optBoolean("locked")) view.parent?.requestDisallowInterceptTouchEvent(true)
            return true
        }
        val item = held ?: return false
        val locked = item.data.optBoolean("locked")
        when (event.actionMasked) {
            MotionEvent.ACTION_POINTER_DOWN, MotionEvent.ACTION_POINTER_UP -> {
                if (!locked && !waitingForPinch) {
                    val before = if (event.actionMasked == MotionEvent.ACTION_POINTER_DOWN) event.actionIndex else -1
                    update(item,event.touch(before))
                }
                rotating = false
                resizing = false
                if (waitingForPinch && event.actionMasked == MotionEvent.ACTION_POINTER_DOWN) {
                    waitingForPinch = false
                    view.parent?.requestDisallowInterceptTouchEvent(true)
                }
                anchor = event.touch(if (event.actionMasked == MotionEvent.ACTION_POINTER_UP) event.actionIndex else -1)
                origin = item.pose
            }
            MotionEvent.ACTION_MOVE -> if (!locked && !waitingForPinch) update(item, event.touch())
            MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_UP -> {
                if (event.actionMasked == MotionEvent.ACTION_UP && !locked && !waitingForPinch) update(item,event.touch())
                held = null
                view.parent?.requestDisallowInterceptTouchEvent(false)
                outline.dragging = false
                if (event.actionMasked == MotionEvent.ACTION_UP && !waitingForPinch) {
                    if (moved && !locked) {
                        val change = item.data.studioCopy()
                        item.pose.save(change)
                        commit?.invoke(item.data, change)
                    } else view.performClick()
                    item.pose = item.data.pose()
                    select?.invoke(item.id)
                } else {
                    item.pose = item.data.pose()
                    highlight(priorSelection)
                }
                position(item)
            }
        }
        return true
    }
}
