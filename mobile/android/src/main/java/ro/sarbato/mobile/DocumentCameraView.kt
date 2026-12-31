package ro.sarbato.mobile

import android.app.Activity
import android.content.res.ColorStateList
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.view.Gravity
import android.view.TextureView
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.ScrollView
import kotlin.math.roundToInt

internal class DocumentCameraView(
    activity: Activity,
    onBack: () -> Unit,
    onTorch: (Boolean) -> Unit,
    onCapture: () -> Unit
) {
    private val metrics = activity.resources.displayMetrics
    private val ui = EntryUi(activity, metrics.widthPixels, metrics.heightPixels).apply {
        applyTheme(activity.intent.getStringExtra(DocumentCameraActivity.THEME) ?: "system")
    }
    val surfaceColor get() = ui.paper
    val preview = TextureView(activity).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    private val torch = ScanControl(activity, shutter = false).apply {
        contentDescription = "Bliț"
        setOnClickListener {
            if (isEnabled) {
                isSelected = !isSelected
                stateDescription = if (isSelected) "Activat" else "Dezactivat"
                onTorch(isSelected)
            }
        }
    }
    private val shutter = ScanControl(activity, shutter = true).apply {
        contentDescription = "Fotografiază documentul"
        setOnClickListener {
            if (isEnabled) {
                busy()
                onCapture()
            }
        }
    }
    private val marks = ScanCorners(activity)
    private val finder = object : FrameLayout(activity) {
        init {
            setBackgroundColor(Color.BLACK)
            addView(preview, -1, -1)
            addView(marks, -1, -1)
            addView(torch, ui.minTouch, ui.minTouch)
            addView(shutter, ui.minTouch, ui.minTouch)
        }

        // The parent has already excluded the system bars. Use the actual space
        // beneath the wrapping title, including in landscape and split screen.
        override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
            val w = View.MeasureSpec.getSize(widthMeasureSpec)
            val h = View.MeasureSpec.getSize(heightMeasureSpec)
            val landscape = w > h
            val short = minOf(w, h)
            val long = maxOf(w, h)
            val diameter = (short * .248f).roundToInt().coerceIn(ui.minTouch, ui.minTouch * 2 + ui.gap(6))
            val light = (short * .144f).roundToInt().coerceIn(ui.minTouch, diameter)
            val inset = (diameter * .065f).roundToInt()
            val offset = inset + (diameter - light) / 2
            val side = ((short * .148f).roundToInt() - light / 2)
                .coerceAtMost((short - diameter) / 2 - light - ui.gap(8)).coerceAtLeast(0)
            val release = maxOf((short - diameter) / 2, side + light + ui.gap(8)).coerceAtMost(short - diameter)
            (shutter.layoutParams as FrameLayout.LayoutParams).apply {
                width = diameter
                height = diameter
                gravity = if (landscape) Gravity.RIGHT or Gravity.TOP else Gravity.LEFT or Gravity.BOTTOM
                if (landscape) setMargins(0, release, inset, 0) else setMargins(release, 0, 0, inset)
            }
            (torch.layoutParams as FrameLayout.LayoutParams).apply {
                width = light
                height = light
                gravity = if (landscape) Gravity.RIGHT or Gravity.TOP else Gravity.LEFT or Gravity.BOTTOM
                if (landscape) setMargins(0, side, offset, 0) else setMargins(side, 0, 0, offset)
            }
            val across = (short * .074f).roundToInt() - marks.bleed
            val start = (long * .083f).roundToInt() - marks.bleed
            val end = inset + diameter + (long * .07f).roundToInt() - marks.bleed
            (marks.layoutParams as FrameLayout.LayoutParams).apply {
                if (landscape) setMargins(start, across, end, across) else setMargins(across, start, across, end)
            }
            super.onMeasure(widthMeasureSpec, heightMeasureSpec)
        }
    }
    private val notice = ui.text("", 24, 550).apply {
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        val inset = ui.gap(32)
        setPadding(inset, inset, inset, inset)
    }
    private val failure = ScrollView(activity).apply {
        isFillViewport = true
        addView(notice, -1, -2)
        visibility = View.GONE
    }
    val root: View = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setBackgroundColor(ui.paper)
        addView(LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            val side = ui.gap(24)
            val top = ui.gap(23)
            setPadding(side, top, side, top)
            addView(ImageButton(activity).apply {
                contentDescription = "Înapoi"
                setImageResource(R.drawable.back)
                setColorFilter(ui.ink)
                background = RippleDrawable(ColorStateList.valueOf(0x337f627b), null, null)
                ui.fitIcon(this, 42)
                setOnClickListener { onBack() }
            }, ui.minTouch, ui.minTouch)
            addView(ui.text("Scanează documentul", 36, 760, true).apply {
                isAccessibilityHeading = true
            }, LinearLayout.LayoutParams(0, -2, 1f))
        }, -1, -2)
        addView(finder, LinearLayout.LayoutParams(-1, 0, 1f))
        addView(failure, LinearLayout.LayoutParams(-1, 0, 1f))
    }

    init { busy() }

    fun ready(torchAvailable: Boolean) {
        failure.visibility = View.GONE
        finder.visibility = View.VISIBLE
        shutter.isEnabled = true
        torch.isEnabled = torchAvailable
        if (!torchAvailable) torch.isSelected = false
        torch.stateDescription = when {
            !torchAvailable -> "Indisponibil"
            torch.isSelected -> "Activat"
            else -> "Dezactivat"
        }
    }

    fun busy() {
        // A new camera session needs its texture even after a previous refusal.
        failure.visibility = View.GONE
        finder.visibility = View.VISIBLE
        disableControls()
    }

    private fun disableControls() {
        shutter.isEnabled = false
        torch.isEnabled = false
        torch.isSelected = false
        torch.stateDescription = "Indisponibil"
    }

    fun unavailable(message: String) {
        disableControls()
        finder.visibility = View.GONE
        failure.visibility = View.VISIBLE
        notice.text = message
    }
}

private class ScanCorners(activity: Activity) : View(activity) {
    val bleed = (5f * resources.displayMetrics.density).roundToInt() + 1
    private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
    }
    private val corner = Path()

    init { importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO }

    override fun onDraw(canvas: Canvas) {
        val edge = minOf((minOf(width, height) - 2 * bleed) * .098f, 34f * resources.displayMetrics.density)
        if (edge <= 0f) return
        val radius = edge * .23f
        corner.rewind()
        corner.moveTo(edge, 0f)
        corner.lineTo(radius, 0f)
        corner.quadTo(0f, 0f, 0f, radius)
        corner.lineTo(0f, edge)
        for (index in 0..3) {
            val right = index % 2 == 1
            val bottom = index >= 2
            canvas.save()
            canvas.translate((if (right) width - bleed else bleed).toFloat(),
                (if (bottom) height - bleed else bleed).toFloat())
            canvas.scale(if (right) -1f else 1f, if (bottom) -1f else 1f)
            stroke.color = 0xccffffff.toInt()
            stroke.strokeWidth = edge * .27f
            canvas.drawPath(corner, stroke)
            stroke.color = PLUM
            stroke.strokeWidth = edge * .15f
            canvas.drawPath(corner, stroke)
            canvas.restore()
        }
    }
}

private class ScanControl(activity: Activity, private val shutter: Boolean) : ImageButton(activity) {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeJoin = Paint.Join.ROUND }
    private val bolt = Path().apply {
        moveTo(4f, -18f)
        lineTo(-11f, 2f)
        lineTo(0f, 2f)
        lineTo(-3f, 18f)
        lineTo(11f, -2f)
        lineTo(0f, -2f)
        close()
    }

    init {
        background = null
        isSaveEnabled = false
        foreground = RippleDrawable(ColorStateList.valueOf(0x557f627b), null, GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            setColor(Color.WHITE)
        })
    }

    override fun drawableStateChanged() {
        super.drawableStateChanged()
        alpha = if (isEnabled) 1f else .55f
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val diameter = if (shutter) 124f else 72f
        canvas.save()
        canvas.translate(width / 2f, height / 2f)
        canvas.scale(width / diameter, height / diameter)
        pen.style = Paint.Style.FILL
        pen.color = if (shutter) Color.WHITE else if (isSelected) PLUM else 0xf2fffaf6.toInt()
        canvas.drawCircle(0f, 0f, diameter / 2, pen)
        pen.style = Paint.Style.STROKE
        pen.color = if (isSelected) Color.WHITE else PLUM
        pen.strokeWidth = if (shutter) 3.5f else 2.8f
        if (shutter) canvas.drawCircle(0f, 0f, 54f, pen) else canvas.drawPath(bolt, pen)
        canvas.restore()
    }
}
