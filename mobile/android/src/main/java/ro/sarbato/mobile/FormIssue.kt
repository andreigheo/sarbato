package ro.sarbato.mobile

import android.graphics.Rect
import android.graphics.drawable.InsetDrawable
import android.view.Gravity
import android.view.View
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.EditText
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.FrameLayout

/** An inline, announced form error. Keep the editor's full touch area. */
internal class FormIssue(
    private val ui: EntryUi, private val field: EditText,
    private val keepPasswordToggle: Boolean = false
) {
    private val normal = field.background
    private val normalEnd = field.paddingRight
    private val row = field.parent as FrameLayout
    private val eye = row.getChildAt(1) as? ImageButton
    private val icon = ImageView(ui.activity).apply {
        setImageResource(R.drawable.form_error)
        ui.fitIcon(this, 30, ui.px(30))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        visibility = View.GONE
    }
    private val message = ui.text("", 19, 520).apply {
        gravity = Gravity.START
        textScaleX = .96f
        translationY = -ui.px(if (eye == null) 4 else 2).toFloat()
        setTextColor(if (ui.dark) 0xffffb4ae.toInt() else ERROR)
        visibility = View.GONE
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    }
    val visible get() = message.visibility == View.VISIBLE
    val occupiedHeight: Int
        get() = if (visible) message.measuredHeight +
            (message.layoutParams as android.view.ViewGroup.MarginLayoutParams).topMargin else 0

    init {
        with(ui) {
            row.addView(icon, FrameLayout.LayoutParams(px(30), px(30), Gravity.END or Gravity.CENTER_VERTICAL).apply {
                rightMargin = px(16)
                bottomMargin = px(2)
            })
            add(message, px(440), top = px(if (eye == null) 6 else 3))
        }
        field.accessibilityDelegate = object : View.AccessibilityDelegate() {
            override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
                super.onInitializeAccessibilityNodeInfo(host, info)
                if (visible) {
                    info.isContentInvalid = true
                    info.error = message.text
                }
            }
        }
        field.setOnFocusChangeListener { _, focused -> if (focused && visible) reveal() }
        val resize = View.OnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
            if (bottom - top < oldBottom - oldTop && visible && field.hasFocus()) reveal()
        }
        field.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(view: View) = ui.scroll.addOnLayoutChangeListener(resize)
            override fun onViewDetachedFromWindow(view: View) = ui.scroll.removeOnLayoutChangeListener(resize)
        })
        if (field.isAttachedToWindow) ui.scroll.addOnLayoutChangeListener(resize)
        message.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
            if (visible && field.hasFocus()) reveal()
        }
    }

    fun reveal() {
        ui.scroll.post {
            if (!field.isAttachedToWindow || !visible || !field.hasFocus()) return@post
            val rect = Rect()
            field.getDrawingRect(rect)
            ui.scroll.offsetDescendantRectToMyCoords(field, rect)
            val target = minOf(rect.top, message.bottom + ui.px(12) - ui.scroll.height)
            if (target > ui.scroll.scrollY) ui.scroll.scrollTo(0, target)
            if (rect.top < ui.scroll.scrollY) ui.scroll.scrollTo(0, maxOf(0, rect.top - ui.px(12)))
        }
    }

    fun show(error: String?) {
        val invalid = error != null
        if (visible == invalid && (!invalid || error == message.text)) {
            if (invalid && field.hasFocus()) reveal()
            return
        }
        val left = field.paddingLeft
        val top = field.paddingTop
        val bottom = field.paddingBottom
        field.background = if (invalid) {
            InsetDrawable(ui.box(PAPER, ERROR, 13), 0, 0, 0, ui.px(4))
        } else normal
        field.setPadding(left, top, if (invalid) maxOf(normalEnd, ui.px(60)) else normalEnd, bottom)
        message.text = error.orEmpty()
        message.visibility = if (invalid) View.VISIBLE else View.GONE
        if (eye == null || !keepPasswordToggle) {
            icon.visibility = message.visibility
            eye?.visibility = if (invalid) View.GONE else View.VISIBLE
        }
    }

    private companion object {
        const val ERROR = 0xffcf1016.toInt()
    }
}
