package ro.sarbato.mobile

import android.graphics.drawable.GradientDrawable
import android.text.Editable
import android.text.TextWatcher
import android.util.TypedValue
import android.view.Gravity
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.WindowInsets
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView

internal class ExpiredSessionForm(
    val password: EditText,
    private val toggle: PasswordToggle,
    private val issue: FormIssue,
    private val login: Button,
    private val change: Button,
    private val arrow: View
) {
    fun busy(value: Boolean) {
        if (value) toggle.mask(false)
        for (control in listOf(password, toggle.button, login, change, arrow)) control.isEnabled = !value
        login.text = if (value) "Se verifică…" else "Conectează-te"
    }

    fun error(text: String?) {
        issue.show(text)
        if (text != null && password.isEnabled) {
            password.requestFocusFromTouch()
            issue.reveal()
        }
    }
}

internal fun EntryActivity.expiredSessionForm(
    identity: SessionIdentity,
    back: () -> Unit,
    switch: () -> Unit,
    edited: () -> Unit,
    submit: (String) -> Unit
): ExpiredSessionForm = with(ui) {
    fun TextView.sp(size: Int) = setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(size))
    scroll.isFocusable = false
    content.isFocusableInTouchMode = false
    content.isFocusable = false
    content.setPadding(0, 0, 0, px(28))
    scroll.accessibilityPaneTitle = "Sesiunea a expirat"
    val (_, brand, arrow) = accessHeader(back)
    brand.translationX = px(2).toFloat()
    brand.translationY = px(2).toFloat()
    val compact = height < px(940) || resources.configuration.fontScale > 1.15f
    fun space(weight: Float) {
        if (!compact) content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(0, 0, weight))
    }
    space(.12f)
    add(text("Sesiunea a expirat", 55, 780, true).apply {
        sp(if (compact) 50 else 55)
        textScaleX = .982f
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, px(448), top = gap(if (compact) 16 else 28))
    val lockHeight = if (compact) minOf(gap(205), height / 6) else gap(288)
    space(.16f)
    add(art(R.drawable.session_lock).apply {
        // Blend the cropped shadow into the paper below the lock.
        foreground = GradientDrawable().apply {
            orientation = GradientDrawable.Orientation.TOP_BOTTOM
            setColors(intArrayOf(PAPER and 0x00ffffff, PAPER), floatArrayOf(.91f, 1f))
        }
    }, gap(450), lockHeight)
    space(.21f)
    add(text("Conectează-te din nou pentru a reveni la plan.", 25, 500).apply {
        sp(25)
        textScaleX = .975f
        translationX = px(2).toFloat()
        breakStrategy = android.text.Layout.BREAK_STRATEGY_SIMPLE
        if (resources.configuration.fontScale <= 1f) setLineSpacing(textSize * 31 / 25 - lineHeight, 1f)
    }, px(416), top = -gap(2))

    val password = field("Parolă", PASSWORD, 202, true).apply {
        sp(23)
        fontVariationSettings = "'wght' 500"
        letterSpacing = .096f
        background = formOutline()
        minHeight = controlHeight(60)
        setPadding(px(23), gap(8), maxOf(minTouch, px(62)), gap(8))
        setAutofillHints(View.AUTOFILL_HINT_PASSWORD)
        imeOptions = EditorInfo.IME_ACTION_DONE or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING or
            EditorInfo.IME_FLAG_NO_EXTRACT_UI or EditorInfo.IME_FLAG_NO_FULLSCREEN
    }
    fun dismissKeyboard() {
        maskPasswords()
        password.clearFocus()
        window.insetsController?.hide(WindowInsets.Type.ime())
    }
    val words = identity.name.trim().ifEmpty { identity.email.ifEmpty { "?" } }.split(Regex("\\s+"))
    val initials = buildString {
        appendCodePoint(words.first().codePointAt(0))
        if (words.size > 1) appendCodePoint(words.last().codePointAt(0))
    }.uppercase()
    val avatar = text(initials, 32, 700).apply {
        setTextColor(PLUM)
        sp(32)
        background = box(0xffdcbadf.toInt(), radius = 40)
        textScaleX = minOf(.94f, gap(68) / paint.measureText(initials))
        isFocusable = false
        isClickable = false
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        // A neutral tap dismisses the IME. ScrollView can still intercept a drag.
        setOnTouchListener { view, event ->
            if (event.actionMasked == MotionEvent.ACTION_UP && event.x >= 0 && event.x < view.width &&
                event.y >= 0 && event.y < view.height) dismissKeyboard()
            true
        }
    }
    val details = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        translationY = -px(3).toFloat()
        addView(text(identity.name, 27, 700).apply {
            setTextColor(0xff360d29.toInt())
            sp(27)
            gravity = Gravity.START
            textScaleX = .98f
        })
        addView(text(identity.email, 23, 450).apply {
            setTextColor(0xff594058.toInt())
            sp(23)
            gravity = Gravity.START
            textScaleX = .99f
        })
    }
    val account = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        isBaselineAligned = false
        val side = maxOf(gap(80), avatar.lineHeight + gap(8))
        addView(avatar, side, side)
        addView(details, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = gap(25) })
    }
    space(.19f)
    add(account, px(440), top = gap(if (compact) 22 else 39))
    val row = column("Parolă", password, true)
    space(.11f)
    add(row, px(442), top = gap(if (compact) 20 else 33))
    val toggle = passwordToggle(password)
    toggle.button.apply {
        scaleType = ImageView.ScaleType.FIT_XY
        val w = iconPx(36)
        val h = iconPx(31)
        val left = (minTouch - w) / 2 - px(1)
        val top = (minTouch - h) / 2
        setPadding(left, top, minTouch - left - w, minTouch - top - h)
    }
    val issue = FormIssue(this, password, keepPasswordToggle = true)
    val login = action("Conectează-te") {
        if (!password.isEnabled) return@action
        toggle.mask(false)
        val reason = when {
            password.text.isBlank() -> "Introdu parola."
            password.length() > 128 -> "Folosește cel mult 128 de caractere."
            else -> null
        }
        issue.show(reason)
        if (reason != null) {
            password.requestFocusFromTouch()
            issue.reveal()
        }
        else {
            window.insetsController?.hide(WindowInsets.Type.ime())
            submit(password.text.toString())
        }
    }.apply {
        sp(27)
        textScaleX = .98f
        minHeight = controlHeight(71)
        setPadding(px(4), 0, 0, px(4))
    }
    space(.16f)
    add(login, px(448), top = gap(if (compact) 26 else 60))
    val change = action("Schimbă contul", false, true) {
        dismissKeyboard()
        switch()
    }.apply {
        sp(24)
        textScaleX = .94f
        translationX = px(2).toFloat()
    }
    space(.04f)
    add(change, px(440), top = gap(if (compact) 10 else 20))
    space(.01f)
    password.addTextChangedListener(object : TextWatcher {
        override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
        override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
        override fun afterTextChanged(s: Editable?) {
            if (!toggle.changingVisibility) {
                edited()
                issue.show(null)
            }
        }
    })
    password.setOnKeyListener { _, key, event ->
        if (key != KeyEvent.KEYCODE_ENTER && key != KeyEvent.KEYCODE_NUMPAD_ENTER) false
        else {
            if (event.action == KeyEvent.ACTION_UP && !event.isCanceled && login.isEnabled) login.performClick()
            true
        }
    }
    password.setOnEditorActionListener { _, action, _ ->
        action == EditorInfo.IME_ACTION_DONE && login.isEnabled && login.performClick()
    }
    keepEditorVisible()
    scroll.addOnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
        if (bottom - top < oldBottom - oldTop) scroll.post {
            if (!password.hasFocus() || issue.visible) return@post
            val limit = row.top - px(12)
            val target = (change.bottom + px(12) - scroll.height).takeIf { it <= limit }
                ?: (login.bottom + px(12) - scroll.height)
            if (target in (scroll.scrollY + 1)..limit) scroll.scrollTo(0, target)
        }
    }
    ExpiredSessionForm(password, toggle, issue, login, change, arrow)
}
