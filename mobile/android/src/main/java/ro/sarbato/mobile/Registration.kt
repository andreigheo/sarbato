package ro.sarbato.mobile

import android.app.AlertDialog
import android.content.res.ColorStateList
import android.graphics.drawable.LayerDrawable
import android.os.Bundle
import android.os.SystemClock
import android.text.*
import android.view.WindowInsets
import android.view.inputmethod.EditorInfo
import android.text.method.LinkMovementMethod
import android.text.style.ClickableSpan
import android.view.Gravity
import android.view.View
import android.view.accessibility.AccessibilityManager
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.*

// Limit the mark independently of the 48 dp registration and login targets.
internal fun EntryUi.consentMark(): LayerDrawable {
    val size = gap(40)
    return LayerDrawable(arrayOf(activity.getDrawable(R.drawable.consent))).apply {
        setLayerSize(0, size, size)
        setLayerGravity(0, Gravity.CENTER)
    }
}

internal fun EntryActivity.registerForm(state: RegistrationState, saved: Bundle?) = with(ui) {
    keepEditorVisible()
    val title = text("Creează un cont", 51, 740, true).apply {
        gravity = Gravity.START
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, fontSp(51))
        setLineSpacing(textSize - lineHeight, 1f)
        isAccessibilityHeading = true
        translationY = px(1).toFloat()
    }
    val large = activity.resources.configuration.fontScale > 1.15f
    val tall = !large && height >= px(1000)
    fun formGap(normal: Int, spacious: Int) = if (tall) px(spacious) else gap(normal)
    add(title, px(440), top = formGap(12, 37))
    val first = field("Prenume", InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_WORDS, 101)
    val last = field("Nume", InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_WORDS, 102)
    val names = LinearLayout(activity)
    val given = column("Prenume", first)
    val family = column("Nume", last)
    names.addView(given)
    names.addView(family)
    fun arrangeNames(picker: Boolean) {
        val stacked = large || (picker && tall)
        names.orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
        given.layoutParams = if (stacked) LinearLayout.LayoutParams(-1, -2) else LinearLayout.LayoutParams(0, -2, 1f)
        family.layoutParams = if (stacked) LinearLayout.LayoutParams(-1, -2).apply {
            // In the role sheet, keep the next field label below the sheet edge.
            topMargin = if (large) gap(13) else px(34)
        } else LinearLayout.LayoutParams(0, -2, 1f).apply { leftMargin = px(21) }
    }
    arrangeNames(false)
    fun View.marginAbove(amount: Int) {
        val params = layoutParams as LinearLayout.LayoutParams
        if (params.topMargin != amount) {
            params.topMargin = amount
            layoutParams = params
        }
    }
    fun Button.select(index: Int) {
        state.role = index
        val choice = RegistrationRole.entries[index]
        text = choice.label
        val icon = requireNotNull(activity.getDrawable(if (index == 0) R.drawable.calendar else choice.icon))
        icon.setBounds(0, 0, iconPx(39), iconPx(39))
        val chevron = requireNotNull(activity.getDrawable(R.drawable.chevron))
        chevron.setBounds(0, 0, iconPx(30), iconPx(30))
        setCompoundDrawables(icon, null, chevron, null)
    }
    val role = Button(activity).apply {
        style(this, 22, 500, false, INK)
        isAllCaps = false
        background = formOutline()
        setPadding(gap(22), gap(5), gap(18), gap(7))
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        compoundDrawablePadding = gap(23)
        select(state.role)
        minHeight = minTouch
        stateListAnimator = null
        setOnClickListener {
            if (roleDialog?.isShowing == true) return@setOnClickListener
            maskPasswords()
            content.requestFocus()
            window.insetsController?.hide(WindowInsets.Type.ime())
            // The sheet shows both names above its edge. Keep the actual fields
            // and their values, then restore the form's previous arrangement.
            val positions = if (tall) listOf(title, this, names).associateWith {
                (it.layoutParams as LinearLayout.LayoutParams).topMargin
            } else emptyMap()
            if (tall) {
                arrangeNames(true)
                title.marginAbove(px(53))
                marginAbove(px(46))
                names.marginAbove(px(32))
            }
            roleDialog = showRolePicker(state.role) { select(it) }
            roleDialog?.setOnDismissListener {
                if (isFinishing || isDestroyed) return@setOnDismissListener
                if (tall) {
                    arrangeNames(false)
                    positions.forEach { (view, margin) -> view.marginAbove(margin) }
                }
                if (!isInTouchMode) requestFocus()
                if (getSystemService(AccessibilityManager::class.java)?.isTouchExplorationEnabled == true) {
                    postOnAnimation {
                        if (isAttachedToWindow && hasWindowFocus() && roleDialog?.isShowing != true) {
                            performAccessibilityAction(AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS, null)
                        }
                    }
                }
            }
        }
    }
    role.translationX = px(2).toFloat()
    add(role, px(446), top = formGap(15, 25))
    names.translationX = px(2).toFloat()
    add(names, px(445), top = formGap(20, 24))
    val email = field("Email", EMAIL, 103)
    val password = field("Parolă", PASSWORD, 104, true)
    val confirm = field("Confirmă parola", PASSWORD, 105, true)
    fun input(label: String, edit: EditText, margin: Int) =
        column(label, edit, edit !== email).apply {
            if (edit !== email) {
                // The outline ends above the 48 dp target. Move only the eye inside it.
                val inset = android.graphics.Rect()
                edit.background?.getPadding(inset)
                passwordToggle(edit).button.apply {
                    val shift = minOf(paddingTop, inset.bottom / 2)
                    setPadding(paddingLeft, paddingTop - shift, paddingRight, paddingBottom + shift)
                }
            }
            translationX = px(3).toFloat()
            add(this, px(446), top = margin)
        }
    val emailColumn = input("Email", email, formGap(15, 20))
    val emailIssue = FormIssue(this, email)
    val passwordColumn = input("Parolă", password, formGap(11, 19))
    val passwordRules = PasswordRules(this)
    val confirmColumn = input("Confirmă parola", confirm, formGap(19, 22))
    val mismatch = FormIssue(this, confirm)
    var review = saved?.getBoolean("registrationReview") == true
    // Both secrets start empty after recreation. An email error alone should
    // not mark an untouched confirmation as wrong while typing the password.
    var reviewConfirmation = false
    val terms = check("").apply {
        contentDescription = "Accept termenii și politica de confidențialitate"
        buttonTintList = null
        buttonDrawable = consentMark()
        isChecked = saved?.getBoolean("terms") ?: false
    }
    first.setText(saved?.getString("first"))
    last.setText(saved?.getString("last"))
    email.setText(saved?.getString("email"))
    first.setAutofillHints("personGivenName")
    last.setAutofillHints("personFamilyName")
    email.setAutofillHints(View.AUTOFILL_HINT_EMAIL_ADDRESS)
    for (field in listOf(first, last, email, password)) field.imeOptions = EditorInfo.IME_ACTION_NEXT
    confirm.imeOptions = EditorInfo.IME_ACTION_DONE
    saveRegistration = { out ->
        out.putString("first", first.text.toString())
        out.putString("last", last.text.toString())
        out.putString("email", email.text.toString())
        out.putBoolean("terms", terms.isChecked)
        out.putBoolean("registrationReview", review)
        out.putInt("role", state.role)
        out.putBoolean("choosingRole", roleDialog?.isShowing == true)
        out.putString("verifyEmail", state.emailToVerify)
        out.putInt("verifyRole", state.roleToVerify)
        out.putBoolean("submitting", state.pending)
        out.putBoolean("uncertain", uncertainDialog?.isShowing == true)
        out.putLong("registrationRetryAt", state.retryAt)
    }
    val notice = SpannableString("Accept termenii și politica de confidențialitate.")
    for ((word, page) in listOf("termenii" to "terms", "politica de confidențialitate" to "privacy")) {
        val offset = notice.indexOf(word)
        notice.setSpan(object : ClickableSpan() {
            override fun onClick(widget: View) = openPolicy(page)
        }, offset, offset + word.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
    }
    val consent = LinearLayout(activity).apply {
        isBaselineAligned = false
        gravity = Gravity.CENTER_VERTICAL
    }
    consent.addView(terms, LinearLayout.LayoutParams(minTouch, minTouch))
    consent.addView(text("", 21).apply {
        text = notice
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        minHeight = minTouch
        setLineSpacing(gap(4).toFloat(), 1f)
        movementMethod = LinkMovementMethod.getInstance()
        setLinkTextColor(PLUM)
    }, LinearLayout.LayoutParams(0, -2, 1f))
    add(consent, px(440), top = gap(27))
    val consentError = text("Acceptă termenii și politica de confidențialitate pentru a continua.", 19).apply {
        visibility = View.GONE
        setTextColor(0xffa22030.toInt())
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_ASSERTIVE
    }
    terms.setOnCheckedChangeListener { control, checked ->
        if (checked) consentError.visibility = View.GONE
        if (checked && control.isInTouchMode && currentFocus is EditText) {
            window.insetsController?.hide(WindowInsets.Type.ime())
            content.requestFocus()
        }
    }
    add(consentError, px(444), top = gap(6))

    val login = switchAction("Ai cont? ", "Conectează-te", Destination.LOGIN)
    val loginLink = login.getChildAt(1) as Button
    val incompleteTint = ColorStateList.valueOf(0xffcbb8c9.toInt())
    val errorTint = ColorStateList.valueOf(0xffb9a6b5.toInt())
    lateinit var submit: Button
    fun address() = email.text.trim().toString().lowercase()
    fun updateSubmit() {
        val remaining = state.retryAt - SystemClock.elapsedRealtime()
        val registering = state.emailToVerify != address()
        val invalidPassword = registering && password.length() > 0 && !PasswordCriteria(password.text).valid
        val checking = review && registering
        val addressError = when {
            !checking || isRegistrationEmail(address()) -> null
            !address().substringAfter('@', "").contains('.') -> "Introdu o adresă completă."
            else -> "Introdu o adresă de email validă."
        }
        emailIssue.show(addressError)
        if (checking && confirm.length() > 0) reviewConfirmation = true
        val different = checking && reviewConfirmation && password.length() > 0 &&
            !TextUtils.equals(password.text, confirm.text)
        if (different && confirm.transformationMethod == null) maskPasswords()
        mismatch.show(if (different) "Parolele nu coincid." else null)
        val incomplete = emailIssue.visible || mismatch.visible
        passwordRules.present(incomplete && !invalidPassword)
        login.visibility = if (incomplete) View.GONE else View.VISIBLE
        val margin = if (incomplete) formGap(15, 47) else formGap(12, 37)
        val params = title.layoutParams as LinearLayout.LayoutParams
        if (params.topMargin != margin) {
            params.topMargin = margin
            title.layoutParams = params
            title.translationY = px(if (incomplete) -2 else 1).toFloat()
            title.textScaleX = if (incomplete && large) .98f else 1f
            role.translationY = px(if (incomplete) -1 else 0).toFloat()
            names.translationY = px(if (incomplete) -3 else 0).toFloat()
            for (column in listOf(emailColumn, passwordColumn, confirmColumn)) {
                column.translationX = px(if (incomplete) 1 else 3).toFloat()
            }
            val button = submit.layoutParams as LinearLayout.LayoutParams
            button.width = px(if (incomplete) 444 else 450)
            button.topMargin = gap(when {
                !incomplete -> 51
                tall -> 50
                else -> 26
            })
            submit.layoutParams = button
        }
        submit.isEnabled = !state.pending && remaining <= 0 && !invalidPassword && !incomplete
        submit.backgroundTintList = when {
            incomplete -> errorTint
            invalidPassword -> incompleteTint
            else -> null
        }
        submit.text = when {
            state.pending -> "Se creează contul…"
            remaining > 0 -> "Reîncearcă în ${1 + (remaining - 1) / 1000} s"
            state.emailToVerify == address() -> "Confirmă adresa de email"
            else -> "Creează contul"
        }
    }
    val cooldown = object : Runnable {
        override fun run() {
            if (isFinishing || isDestroyed) return
            updateSubmit()
            if (state.retryAt > SystemClock.elapsedRealtime()) submit.postDelayed(this, 1000)
        }
    }
    fun busy(working: Boolean) {
        for (view in listOf(role, first, last, email, password, confirm, terms, submit, loginLink)) {
            view.isEnabled = !working
        }
        // Confirming an existing request does not resubmit the registration.
        val submitted = state.emailToVerify == address()
        if (submitted && state.role != state.roleToVerify) role.select(state.roleToVerify)
        role.isEnabled = !working && !submitted
        role.alpha = if (role.isEnabled) 1f else .65f
        submit.removeCallbacks(cooldown)
        if (working) {
            submit.text = "Se creează contul…"
        } else cooldown.run()
    }
    fun advance(address: String) {
        review = false
        reviewConfirmation = false
        state.emailToVerify = address
        state.roleToVerify = state.role
        password.text.clear()
        confirm.text.clear()
        maskPasswords()
        busy(false)
        verify(address)
    }
    fun uncertain(address: String) {
        if (uncertainDialog?.isShowing == true || isFinishing || isDestroyed) return
        uncertainDialog = AlertDialog.Builder(activity)
            .setMessage("Nu am putut confirma rezultatul. Verifică mesajele primite înainte de a trimite din nou.")
            .setPositiveButton("Am primit codul") { _, _ ->
                advance(address)
            }
            .setNegativeButton("Înapoi", null).show()
    }
    submit = action("Creează contul") {
        maskPasswords()
        val address = address()
        val secret = password.text.toString()
        when {
            state.pending || state.retryAt > SystemClock.elapsedRealtime() -> Unit
            state.emailToVerify == address -> verify(address)
            first.text.isBlank() -> editError(first, "Completează prenumele.")
            first.text.trim().length > 80 -> editError(first, "Prenumele poate avea cel mult 80 de caractere.")
            last.text.isBlank() -> editError(last, "Completează numele.")
            last.text.trim().length > 80 -> editError(last, "Numele poate avea cel mult 80 de caractere.")
            !isRegistrationEmail(address) -> {
                review = true
                updateSubmit()
                email.requestFocusFromTouch()
            }
            !PasswordCriteria(secret).valid ->
                editError(password, "Folosește 8–128 caractere, litere mici, mari și o cifră.")
            secret != confirm.text.toString() -> {
                review = true
                reviewConfirmation = true
                updateSubmit()
                confirm.requestFocusFromTouch()
            }
            !terms.isChecked -> {
                window.insetsController?.hide(WindowInsets.Type.ime())
                consentError.visibility = View.VISIBLE
                terms.requestFocusFromTouch()
                consentError.post { scroll.smoothScrollTo(0, consent.top) }
            }
            else -> {
                val data = body("firstName" to first.text.trim().toString(), "lastName" to last.text.trim().toString(),
                    "email" to address, "password" to secret, "registrationIntent" to RegistrationRole.entries[state.role].name,
                    "acceptedTermsVersion" to "2026-07-18", "marketingConsent" to false)
                window.insetsController?.hide(WindowInsets.Type.ime())
                busy(true)
                state.submit(api, data)
            }
        }
    }
    submit.minHeight = controlHeight(70)
    submit.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, fontSp(26))
    submit.setPadding(px(6), 0, 0, px(4))
    submit.translationX = px(1).toFloat()
    add(submit, px(450), top = gap(51))
    add(login, px(450), top = gap(27))
    email.addTextChangedListener(object : TextWatcher {
        private var previousAddress = address()
        override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
        override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
        override fun afterTextChanged(s: Editable?) {
            val current = address()
            if (previousAddress.isNotEmpty() && previousAddress != current) terms.isChecked = false
            previousAddress = current
            if (state.emailToVerify != null) busy(state.pending) else if (review) updateSubmit()
        }
    })
    passwordRules.bind(password, confirm, ::updateSubmit)
    confirm.setOnEditorActionListener { _, action, _ ->
        if (action != EditorInfo.IME_ACTION_DONE) return@setOnEditorActionListener false
        // Keep the M005 password guidance reachable even when its CTA is dimmed.
        when {
            emailIssue.visible -> email.requestFocusFromTouch()
            mismatch.visible && PasswordCriteria(password.text).valid -> confirm.requestFocusFromTouch()
            else -> submit.performClick()
        }
        true
    }
    busy(state.pending)
    if (saved?.getBoolean("choosingRole") == true && role.isEnabled) role.performClick()
    if (!state.pending && saved != null && (saved.getBoolean("submitting") || saved.getBoolean("uncertain"))) {
        uncertain(address())
    }
    observeRegistration { outcome ->
        outcome.fold({ verification.open(address(), issued = true); advance(address()) }) { error ->
            busy(false)
            when {
                error !is ApiError || error.status >= 500 -> uncertain(address())
                "firstName" in error.fieldNames -> editError(first, "Verifică prenumele.")
                "lastName" in error.fieldNames -> editError(last, "Verifică numele.")
                "email" in error.fieldNames -> editError(email, "Introdu o adresă de email validă.")
                "password" in error.fieldNames -> editError(password, "Verifică regulile parolei.")
                error.status == 409 -> message("Verifică emailul sau încearcă să te conectezi.")
                else -> message(error.explanation)
            }
        }
    }
}
