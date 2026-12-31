package ro.sarbato.mobile

import android.app.Dialog
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.graphics.drawable.RippleDrawable
import android.graphics.drawable.StateListDrawable
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowInsets
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.RadioButton

/** The enum names are the registrationIntent values accepted by NestJS. */
internal enum class RegistrationRole(val label: String, val icon: Int) {
    EVENT_ORGANIZER("Organizez un eveniment", R.drawable.role_calendar),
    SERVICE_PROVIDER("Ofer servicii", R.drawable.role_service),
    INVITED_MEMBER("Intru într-o echipă", R.drawable.role_team)
}

// On a tall phone the sheet occupies the lower half of the screen. Short
// windows keep compact spacing and let the existing ScrollView handle overflow.
private fun EntryUi.pickerSize(value: Int) =
    maxOf(gap(value), minOf(px(value), height * value / 1055))

private fun EntryUi.option(index: Int, selected: Boolean, choose: () -> Unit): RadioButton {
    val role = RegistrationRole.entries[index]
    val large = activity.resources.configuration.fontScale > 1.15f
    val ring = GradientDrawable().apply {
        shape = GradientDrawable.OVAL
        setStroke(px(2), PLUM)
    }
    val dot = GradientDrawable().apply {
        shape = GradientDrawable.OVAL
        setColor(if (selected) PLUM else Color.TRANSPARENT)
    }
    // A single native radio target owns its decoration and accessible checked state.
    val icon = LayerDrawable(arrayOf(ring, dot, activity.getDrawable(role.icon))).apply {
        val circle = gap(33)
        val centre = gap(18)
        val symbol = minOf(iconPx(76), gap(64))
        setLayerSize(0, circle, circle)
        setLayerSize(1, centre, centre)
        setLayerSize(2, symbol, symbol)
        for (i in 0..1) setLayerGravity(i, Gravity.START or Gravity.CENTER_VERTICAL)
        setLayerGravity(2, Gravity.CENTER)
        setLayerInsetLeft(1, (circle - centre) / 2)
        val inset = if (large) gap(42) else pickerSize(58)
        setLayerInsetLeft(2, inset)
        val offset = px(if (index == 2) 2 else 1)
        setBounds(0, offset, inset + symbol, symbol + offset)
    }
    val fill = if (selected) 0xffeddbec.toInt() else PAPER
    val states = StateListDrawable().apply {
        addState(intArrayOf(android.R.attr.state_focused), box(fill, PLUM, 15))
        addState(intArrayOf(), box(fill, radius = 15).apply {
            if (!selected) setStroke(px(1).coerceAtLeast(1), 0xff8d7e87.toInt())
        })
    }
    return RadioButton(activity).apply {
        buttonDrawable = null
        isAllCaps = false
        style(this, 24, 650, false, INK)
        letterSpacing = -.016f
        textScaleX = .965f
        text = role.label
        isChecked = selected
        background = RippleDrawable(ColorStateList.valueOf(0x337f627b), states, null)
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        minHeight = maxOf(minTouch, pickerSize(78))
        val baselineOffset = px(1 + index)
        setPadding(px(19), gap(7) - baselineOffset, px(10), gap(7) + baselineOffset)
        setCompoundDrawables(icon, null, null, null)
        compoundDrawablePadding = if (large) gap(10) else pickerSize(22)
        setOnClickListener { choose() }
    }
}

internal fun EntryActivity.showRolePicker(selected: Int, select: (Int) -> Unit): Dialog {
    val dialog = Dialog(this, R.style.LaunchTheme)
    val root = FrameLayout(this).apply {
        setBackgroundColor(0x50140716)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        setOnClickListener { dialog.cancel() }
    }
    with(EntryUi(this, ui.width, ui.height)) {
        val corner = pickerSize(34).toFloat()
        scroll.background = box(PAPER).apply {
            cornerRadii = floatArrayOf(corner, corner, corner, corner, 0f, 0f, 0f, 0f)
        }
        scroll.clipToOutline = true
        scroll.isClickable = true
        scroll.isFillViewport = false
        scroll.accessibilityPaneTitle = "Cum folosești Sarbato?"
        val handle = View(activity).apply {
            background = box(0xffc7b6c1.toInt(), radius = 5)
            translationX = px(2).toFloat()
        }
        add(handle, pickerSize(66), pickerSize(9), pickerSize(23))
        var down: Float? = null
        scroll.setOnTouchListener { _, event ->
            if (event.actionMasked == MotionEvent.ACTION_DOWN) {
                down = event.rawY.takeIf { event.y <= px(56) && scroll.scrollY == 0 }
            }
            val start = down ?: return@setOnTouchListener false
            if (event.actionMasked == MotionEvent.ACTION_UP && event.rawY - start > px(48)) dialog.cancel()
            true
        }
        val heading = text("Cum folosești Sarbato?", 47, 760, true).apply {
            isAccessibilityHeading = true
            minHeight = pickerSize(65)
        }
        add(heading, px(460), top = pickerSize(25))
        RegistrationRole.entries.forEachIndexed { index, _ ->
            val radio = option(index, selected == index) {
                select(index)
                dialog.dismiss()
            }
            radio.translationX = px(1).toFloat()
            add(radio, px(443), top = pickerSize(if (index == 0) 23 else 18))
        }
        add(text("Poți avea mai multe roluri.", 22, 500).apply {
            textScaleX = .968f
            minHeight = pickerSize(34)
            translationX = px(2).toFloat()
        }, px(440), top = pickerSize(29))
        root.addView(scroll, FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM))
        root.setOnApplyWindowInsetsListener { view, insets ->
            val safe = insets.getInsets(WindowInsets.Type.displayCutout() or WindowInsets.Type.navigationBars())
            view.setPadding(safe.left, safe.top, safe.right, 0)
            // Keep the gesture strip clear even halfway through a long list.
            scroll.setPadding(0, 0, 0, safe.bottom)
            content.setPadding(0, 0, 0, px(24))
            insets
        }
    }
    dialog.setContentView(root)
    requireNotNull(dialog.window).apply {
        setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
        // Android 15 and later already lay out this window edge to edge.
        @Suppress("DEPRECATION")
        if (android.os.Build.VERSION.SDK_INT < 35) setDecorFitsSystemWindows(false)
        clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND)
        setLayout(-1, -1)
        isNavigationBarContrastEnforced = false
        setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN)
    }
    dialog.show()
    dialog.window?.insetsController?.hide(WindowInsets.Type.statusBars() or WindowInsets.Type.ime())
    return dialog
}
