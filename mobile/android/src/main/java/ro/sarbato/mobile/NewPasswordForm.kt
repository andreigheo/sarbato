package ro.sarbato.mobile

import android.text.Editable
import android.text.TextUtils
import android.text.TextWatcher
import android.text.method.PasswordTransformationMethod
import android.util.TypedValue
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.WindowInsets
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView

/** The view owns the drafts. Never retain them across recreation or save them in a Bundle. */
internal class NewPasswordForm(
    private val ui: EntryUi, private val state: PasswordReset, back: () -> Unit
) {
    private val password: EditText
    private val confirmation: EditText
    private val toggles = mutableListOf<PasswordToggle>()
    private val rules = mutableListOf<Rule>()
    private val mismatch: FormIssue
    private val submit: Button
    private val arrow: ImageButton
    private val message: TextView
    private val tick = Runnable { update() }
    private val compact = ui.height < ui.px(940) || ui.activity.resources.configuration.fontScale > 1.15f

    private fun TextView.sp(size: Int) = setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(size))

    private fun editor(label: String, second: Boolean): EditText = with(ui) {
        val input = EditText(activity).apply {
            style(this, 28, 520, false, INK)
            sp(28)
            id = if (second) 342 else 341
            contentDescription = label
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            inputType = PASSWORD
            setSingleLine()
            isSaveEnabled = false
            transformationMethod = PasswordTransformationMethod.getInstance()
            setAutofillHints("newPassword")
            imeOptions = EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING or EditorInfo.IME_FLAG_NO_EXTRACT_UI or
                EditorInfo.IME_FLAG_NO_FULLSCREEN or (if (second) EditorInfo.IME_ACTION_DONE else EditorInfo.IME_ACTION_NEXT)
            minHeight = controlHeight(if (second) 67 else 69)
            background = formOutline()
            letterSpacing = .044f
            setPadding(px(24), gap(10), maxOf(px(66), minTouch + px(5)), gap(6))
        }
        val caption = text(label, 23, 535).apply {
            sp(23)
            textScaleX = .96f
            labelFor = input.id
            gravity = Gravity.START
        }
        add(caption, px(432), top = gap(if (compact) 24 else if (second) 57 else 48))
        val row = FrameLayout(activity)
        row.addView(input, FrameLayout.LayoutParams(-1, -2))
        val toggle = PasswordToggle(input, if (second) "confirmarea parolei" else "parola")
        toggles.add(toggle)
        toggle.button.apply {
            val w = iconPx(38)
            val h = iconPx(31)
            val left = (minTouch - w) / 2 - px(if (second) 4 else 6)
            val top = (minTouch - h) / 2 + px(1)
            scaleType = ImageView.ScaleType.FIT_XY
            setPadding(left, top, minTouch - left - w, minTouch - top - h)
        }
        row.addView(toggle.button, FrameLayout.LayoutParams(minTouch, minTouch, Gravity.END or Gravity.CENTER_VERTICAL))
        row.translationX = px(if (second) 5 else 6).toFloat()
        add(row, px(if (second) 440 else 442), top = gap(if (second) 12 else 10))
        input
    }

    private class Rule(val icon: ImageView, val caption: TextView) {
        fun update(label: String, met: Boolean) {
            val description = label + if (met) ", îndeplinită" else ", lipsește"
            if (description == caption.contentDescription) return
            caption.text = label
            caption.contentDescription = description
            icon.setImageResource(if (met) R.drawable.reset_met else R.drawable.reset_unmet)
        }
    }

    init {
        with(ui) {
            scroll.isFocusable = false
            scroll.accessibilityPaneTitle = "Alege o parolă nouă"
            content.isFocusableInTouchMode = true
            content.setPadding(0, 0, 0, px(32))
            keepEditorVisible()
            val header = accessHeader(back)
            arrow = header.third
            header.second.translationX = px(7).toFloat()
            header.second.translationY = unit
            fun space(weight: Float) {
                if (!compact) content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(0, 0, weight))
            }
            space(.12f)
            val title = text("Alege o parolă nouă", 55, 775, true).apply {
                sp(if (compact) 50 else 55)
                gravity = Gravity.START
                isAccessibilityHeading = true
                textScaleX = px(446) / paint.measureText(text.toString()) * textSize / (55 * unit)
                letterSpacing = -.006f
                translationY = px(2).toFloat()
                setLineSpacing(textSize - lineHeight, 1f)
            }
            add(title, px(450), top = gap(if (compact) 20 else 51))
            title.translationX = px(10).toFloat()
            space(.12f)
            password = editor("Parolă nouă", false)
            repeat(3) { index ->
                space(if (index == 0) .08f else .04f)
                val item = text("", 24, 520).apply {
                    sp(24)
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    textScaleX = .925f
                    translationY = -px(3).toFloat()
                    accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
                }
                val icon = ImageView(activity).apply {
                    fitIcon(this, 34, gap(34))
                    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
                }
                val row = LinearLayout(activity).apply {
                    gravity = Gravity.CENTER_VERTICAL
                    isBaselineAligned = false
                    addView(icon, LinearLayout.LayoutParams(gap(34), gap(34)))
                    addView(item, LinearLayout.LayoutParams(-1, -2).apply {
                        marginStart = gap(if (compact) 16 else if (index == 0) 25 else 27)
                    })
                }
                add(row, px(408), top = gap(if (index == 0) 20 else if (compact) 10 else 18))
                rules.add(Rule(icon, item))
            }
            space(.10f)
            confirmation = editor("Confirmă parola nouă", true)
            mismatch = FormIssue(ui, confirmation, keepPasswordToggle = true)
            space(.10f)
            val warning = text("După schimbare, te vei conecta din nou.", 23, 500).apply {
                sp(23)
                textScaleX = .91f
                translationX = px(4).toFloat()
            }
            add(warning, px(444), top = gap(if (compact) 24 else 52))
            space(.08f)
            submit = action("Salvează parola nouă") { save() }.apply {
                sp(31)
                minHeight = controlHeight(81)
                textScaleX = .885f
                setPadding(px(6), 0, 0, px(4))
                translationX = px(2).toFloat()
            }
            add(submit, px(444), top = gap(if (compact) 22 else 42))
            message = text("", 22, 500).apply {
                sp(22)
                visibility = View.GONE
                accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
            }
            add(message, px(444), top = gap(16))
            space(.32f)
            content.requestFocus()
        }
        val changes = object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: Editable?) = validate()
        }
        for (input in listOf(password, confirmation)) {
            input.addTextChangedListener(changes)
            fun next() {
                if (state.busy) return
                if (input === password) {
                    confirmation.requestFocusFromTouch()
                    ui.revealEditor()
                } else if (state.waitSeconds > 0L) {
                    ui.activity.window.insetsController?.hide(WindowInsets.Type.ime())
                    update()
                } else if (submit.isEnabled) submit.performClick()
                else if (!PasswordCriteria(password.text).valid) {
                    password.requestFocusFromTouch()
                    ui.revealEditor()
                } else mismatch.show("Parolele nu coincid.")
            }
            input.setOnEditorActionListener { _, action, _ ->
                if (action == EditorInfo.IME_ACTION_NEXT || action == EditorInfo.IME_ACTION_DONE) {
                    next()
                    true
                } else false
            }
            input.setOnKeyListener { _, key, event ->
                if (key != KeyEvent.KEYCODE_ENTER && key != KeyEvent.KEYCODE_NUMPAD_ENTER) false
                else {
                    if (event.action == KeyEvent.ACTION_UP && !event.isCanceled) next()
                    true
                }
            }
        }
        submit.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(view: View) = Unit
            override fun onViewDetachedFromWindow(view: View) { view.removeCallbacks(tick) }
        })
        update()
    }

    fun mask(clear: Boolean) = toggles.forEach { it.mask(clear) }

    private fun validate() {
        val criteria = PasswordCriteria(password.text)
        rules[0].update(if (criteria.tooLong) "Maximum 128 de caractere" else "Minimum 8 caractere", criteria.lengthOk)
        rules[1].update("Litere mici și mari", criteria.mixedCase)
        rules[2].update("Cel puțin o cifră", criteria.digit)
        val match = TextUtils.equals(password.text, confirmation.text)
        mismatch.show(if (!match && confirmation.length() > 0) "Parolele nu coincid." else null)
        submit.isEnabled = !state.busy && state.waitSeconds == 0L && criteria.valid && match
        submit.alpha = if (submit.isEnabled || state.busy) 1f else .52f
    }

    private fun save() {
        if (!submit.isEnabled || state.busy) return
        mask(false)
        ui.activity.window.insetsController?.hide(WindowInsets.Type.ime())
        state.submit(password.text.toString())
    }

    fun update() {
        val ready = !state.busy
        arrow.isEnabled = ready
        password.isEnabled = ready
        confirmation.isEnabled = ready
        toggles.forEach { it.button.isEnabled = ready }
        val wait = state.waitSeconds
        submit.text = when {
            !ready -> "Se salvează…"
            wait > 0 -> "Reîncearcă în $wait s"
            else -> "Salvează parola nouă"
        }
        submit.removeCallbacks(tick)
        if (wait > 0) submit.postDelayed(tick, 1000)
        validate()
        val notice = state.notice
        message.visibility = if (notice == null) View.GONE else View.VISIBLE
        if (notice != null && message.text != notice) {
            message.text = notice
            message.post { ui.scroll.smoothScrollTo(0, message.bottom + ui.px(12) - ui.scroll.height) }
        } else if (notice == null) message.text = ""
    }
}

internal fun EntryUi.passwordResult(page: PasswordReset.Page, back: () -> Unit) {
    val title = when (page) {
        PasswordReset.Page.CHANGED -> return activity.openChangedLogin()
        PasswordReset.Page.EXPIRED -> "Linkul a expirat"
        PasswordReset.Page.INVALID -> "Linkul nu mai este valabil."
        PasswordReset.Page.INTERRUPTED -> "Resetarea a fost întreruptă."
        PasswordReset.Page.FORM -> return
    }
    scroll.accessibilityPaneTitle = title
    content.setPadding(0, 0, 0, px(32))
    accessHeader(back)
    add(text(title, 51, 770, true).apply {
        isAccessibilityHeading = true
        setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(51))
    }, px(450), top = gap(62))
    val info = when (page) {
        PasswordReset.Page.INTERRUPTED -> "Verifică emailul. Dacă parola nu s-a schimbat, redeschide ultimul link sau cere unul nou."
        else -> "Cere un nou link de resetare și folosește cel mai recent email."
    }
    add(text(info, 24, 500), px(444), top = gap(32))
    add(action("Cere un link nou") { activity.openExpiredLogin(true, true) },
        px(444), top = gap(46))
    add(action("Conectează-te", primary = false, link = true) { activity.openExpiredLogin(false) },
        px(444), top = gap(36))
}
