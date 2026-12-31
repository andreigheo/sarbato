package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.text.Editable
import android.text.InputFilter
import android.text.InputType
import android.text.Spanned
import android.text.TextWatcher
import android.text.method.DigitsKeyListener
import android.text.style.ReplacementSpan
import android.util.TypedValue
import android.view.Gravity
import android.view.inputmethod.EditorInfo
import android.widget.EditText
import kotlin.math.roundToInt

internal class VerificationCode(private val ui: EntryUi) : EditText(ui.activity) {
    private var expanded = false
    private var invalid = false
    private val filled get() = expanded || invalid
    private var fieldWidth = ui.px(434)
    private var gap = ui.px(10)
    private val inset = ui.px(6)
    private val outline = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG)
    private val digitBounds = Rect()
    private val digits = Array(6) { Digit(it) }

    init {
        id = 106
        contentDescription = "Cod de verificare, 6 cifre"
        isSaveEnabled = false
        isSaveFromParentEnabled = false
        setAutofillHints("emailOTPCode")
        setSingleLine()
        val ascii = DigitsKeyListener.getInstance("0123456789")
        keyListener = ascii
        setRawInputType(InputType.TYPE_CLASS_NUMBER)
        filters = arrayOf(ascii, InputFilter.LengthFilter(6))
        imeOptions = EditorInfo.IME_ACTION_DONE or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
        background = null
        textDirection = TEXT_DIRECTION_LTR
        applyGeometry()

        addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: Editable) {
                for ((i, digit) in digits.withIndex()) {
                    if (i < s.length) s.setSpan(digit, i, i + 1, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                    else s.removeSpan(digit)
                }
            }
        })
    }

    internal fun setExpanded(expanded: Boolean) {
        if (this.expanded == expanded) return
        this.expanded = expanded
        if (invalid) return
        applyGeometry()
        requestLayout()
        invalidate()
    }

    internal fun setInvalid(invalid: Boolean) {
        if (this.invalid == invalid) return
        this.invalid = invalid
        applyGeometry()
        requestLayout()
        invalidate()
    }

    private fun applyGeometry() {
        fieldWidth = ui.px(when {
            invalid -> 440
            expanded -> 442
            else -> 434
        })
        gap = ui.px(if (filled) 8 else 10)
        fill.color = if (invalid) 0xfffbe6e4.toInt() else 0xfff1e5f1.toInt()
        val portrait = !invalid && ui.height >= ui.px(960) && resources.configuration.fontScale <= 1.15f
        if (filled) ui.style(this, if (invalid) 38 else if (portrait) 50 else 40, 690, false, PLUM)
        else ui.style(this, 32, 550, false, INK)
        gravity = Gravity.LEFT or Gravity.CENTER_VERTICAL
        setPadding(inset, 0, inset, 0)
        setWidth(fieldWidth)
        val cellHeight = when {
            invalid -> 82
            expanded -> 88
            else -> 73
        }
        val metrics = paint.fontMetrics
        val digitHeight = kotlin.math.ceil(metrics.bottom - metrics.top).toInt() + 2 * inset
        // The six cells keep their portrait proportions while the keyboard is
        // open. On short screens reserve room for the enlarged glyphs instead.
        val cell = if (portrait) ui.px(cellHeight) else minOf(ui.px(cellHeight), digitHeight)
        minHeight = maxOf(ui.controlHeight(cellHeight), cell)
        val available = minHeight - 2 * inset
        if (metrics.bottom - metrics.top > available) {
            setTextSize(TypedValue.COMPLEX_UNIT_PX, textSize * available / (metrics.bottom - metrics.top))
        }
        paint.getTextBounds("0", 0, 1, digitBounds)
    }

    private fun edge(index: Int) = ((fieldWidth + gap) * index / 6f).roundToInt()
    private fun outlineEdge(index: Int): Float = if (filled)
        index * (fieldWidth + gap - ui.unit) / 6f + ui.unit / 2 else edge(index).toFloat()

    // Let EditText lay out the actual six characters, including selection and cursor offsets.
    private inner class Digit(private val index: Int) : ReplacementSpan() {
        private val pitch get() = edge(index + 1) - edge(index)

        override fun getSize(paint: Paint, text: CharSequence, start: Int, end: Int,
                             fm: Paint.FontMetricsInt?): Int {
            if (fm != null) paint.getFontMetricsInt(fm)
            return if (index == 5) pitch - gap - 2 * inset else pitch
        }

        override fun draw(canvas: Canvas, text: CharSequence, start: Int, end: Int,
                          x: Float, top: Int, y: Int, bottom: Int, paint: Paint) {
            val center = x - edge(index) - inset +
                (outlineEdge(index) + outlineEdge(index + 1) - gap) / 2f
            val baseline = if (filled) {
                (top + bottom) / 2f - digitBounds.exactCenterY() + (if (invalid) 0f else ui.unit)
            } else y.toFloat()
            canvas.drawText(text, start, end, center - paint.measureText(text, start, end) / 2f, baseline, paint)
        }
    }

    override fun onSelectionChanged(selStart: Int, selEnd: Int) {
        super.onSelectionChanged(selStart, selEnd)
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val radius = ui.px(14).toFloat()
        for (i in digits.indices) {
            // The native caret remains visible at the end of a complete code.
            val active = isFocused && i == selectionEnd
            outline.color = when {
                invalid -> 0xffe43f3a.toInt()
                active -> PLUM
                expanded -> 0xff977699.toInt()
                else -> 0xff8d7e87.toInt()
            }
            outline.strokeWidth = (if (active) 3f else if (filled) 1.8f else 1.6f) * ui.unit
            val half = outline.strokeWidth / 2
            val left = outlineEdge(i) + half
            val right = outlineEdge(i + 1) - gap - half
            if (filled) canvas.drawRoundRect(left, half, right, height - half, radius, radius, fill)
            canvas.drawRoundRect(left, half, right, height - half, radius, radius, outline)
        }
        super.onDraw(canvas)
    }
}
