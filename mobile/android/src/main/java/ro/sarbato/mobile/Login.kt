package ro.sarbato.mobile

import android.app.AlertDialog
import android.text.Editable
import android.text.TextWatcher
import android.util.TypedValue
import android.view.inputmethod.EditorInfo
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsAnimation
import android.widget.*

internal fun EntryActivity.loginForm(state: LoginState, fresh: Boolean): Unit = with(ui) {
    if (state.account?.offline == true) {
        offlineAccount(state)
        return@with
    }
    state.expired?.let {
        reconnect(state, it)
        return@with
    }
    if (state.account?.access != null && state.pending == null) {
        openWorkspace(state)
        return@with
    }
    // The account dialog owns the screen while a known session is revalidated.
    // A resumed activity may draw before the login observer is reattached.
    if (state.account != null) content.visibility = View.INVISIBLE
    val (_, _, back) = heading()
    val verified = state.confirmed != null
    val changed = state.passwordChanged
    val scaled = resources.configuration.fontScale > 1.15f
    val compactFeedback = scaled || height < px(960)
    // Distribute only the unused height of the plain login form. M019 keeps
    // its original margins and dimensions whenever the keyboard is present.
    val tallLogin = !verified && !changed && !scaled && height >= px(1000)
    val loginSpaces = mutableListOf<Space>()
    fun space(weight: Float) {
        if (!tallLogin) return
        val spacer = Space(activity)
        loginSpaces.add(spacer)
        content.addView(spacer, LinearLayout.LayoutParams(0, 0, weight))
    }
    fun updateSpaces(keyboard: Boolean) {
        val hidden = keyboard || state.invalidCredentials
        for (spacer in loginSpaces) spacer.visibility = if (hidden) View.GONE else View.INVISIBLE
    }
    // Both confirmation screens use a success banner instead of the registration footer.
    // Separate groups on tall screens without increasing field heights.
    val tallConfirmed = (verified || changed) && !scaled && height >= px(1000)
    fun formGap(compact: Int, confirmed: Int) = if (tallConfirmed) px(confirmed) else gap(compact)
    val gaps = mutableMapOf<View, Int>()
    fun section(view: View, width: Int, top: Int) {
        add(view, width, top = top)
        gaps[view] = top
    }
    content.isFocusableInTouchMode = false
    content.isFocusable = false
    scroll.isFocusable = false
    if (!verified) {
        scroll.isSmoothScrollingEnabled = false
        // Padding extends the scroll range. A button can still be drawn in that
        // space during a manual scroll, above the actual edge of the IME.
        scroll.clipToPadding = false
    }
    scroll.setOnApplyWindowInsetsListener { view, insets ->
        // With a physical keyboard Gboard may report itself as visible while
        // occupying only the gesture bar, already excluded by the Activity.
        val ime = insets.getInsets(WindowInsets.Type.ime()).bottom
        val navigation = insets.getInsets(WindowInsets.Type.navigationBars()).bottom
        val clearance = if (ime > navigation) px(12) else 0
        updateSpaces(ime > navigation)
        view.setPadding(0, 0, 0, clearance)
        insets
    }
    fun TextView.sp(size: Int) = setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(size))
    val titleSize = if (verified) 61 else 55
    val title = text("Bine ai revenit", titleSize, if (verified) 800 else 780, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
        sp(titleSize)
        textScaleX = .988f
        translationX = px(if (changed) 3 else 1).toFloat()
        if (verified) {
            translationY = px(1).toFloat()
        }
    }
    space(.19f)
    section(title, px(if (verified) 444 else 450), top = formGap(if (changed) 27 else if (verified) 37 else 50, 64))
    val notice = if (changed) {
        text("Parola a fost schimbată. Conectează-te din nou.", 21, 500).apply {
            sp(21)
            textScaleX = .908f
            breakStrategy = android.text.Layout.BREAK_STRATEGY_SIMPLE
            setLineSpacing(px(2).toFloat(), 1f)
            setTextColor(0xff14331e.toInt())
            background = box(0xffdce7d3.toInt(), radius = 16)
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            compoundDrawablePadding = gap(if (compactFeedback) 10 else 17)
            setCompoundDrawablesRelative(inlineIcon(R.drawable.email_confirmed, 34), null, null, null)
            setPadding(gap(if (compactFeedback) 12 else 18), gap(9), gap(10), gap(11))
            minHeight = gap(80)
            translationX = unit
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
            add(this, px(446), top = formGap(if (compactFeedback) 16 else 25, 50))
        }
    } else null
    val success = if (verified) text("Email confirmat. Te poți conecta.", 23, 560).apply {
        setTextColor(0xff174010.toInt())
        background = box(0xffe1eadb.toInt())
        sp(23)
        textScaleX = .99f
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        compoundDrawablePadding = gap(19)
        setCompoundDrawablesRelative(inlineIcon(R.drawable.email_confirmed, 34), null, null, null)
        setPadding(gap(21), gap(10), gap(10), gap(12))
        minHeight = controlHeight(78)
        translationX = px(1).toFloat()
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        add(this, px(454), top = formGap(27, 55))
    } else null
    val warning = text("Emailul sau parola nu sunt corecte.", 22, 560).apply {
        sp(22)
        textScaleX = .94f
        setTextColor(0xff460d30.toInt())
        background = box(0xfff6e0e1.toInt(), radius = 17)
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        compoundDrawablePadding = gap(if (compactFeedback) 11 else 19)
        setCompoundDrawablesRelative(inlineIcon(R.drawable.login_warning, 36), null, null, null)
        setPadding(gap(if (compactFeedback) 13 else 22), gap(9), gap(10), gap(11))
        minHeight = gap(76)
        translationX = unit
        visibility = View.GONE
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_ASSERTIVE
        add(this, px(444), top = if (compactFeedback) gap(18) else px(51))
    }
    val email = field("Email", EMAIL, 201)
    val password = field("Parolă", PASSWORD, 202, true)
    email.setAutofillHints(View.AUTOFILL_HINT_USERNAME, View.AUTOFILL_HINT_EMAIL_ADDRESS)
    password.setAutofillHints(View.AUTOFILL_HINT_PASSWORD)
    val inline = if (verified) 0 else EditorInfo.IME_FLAG_NO_EXTRACT_UI or EditorInfo.IME_FLAG_NO_FULLSCREEN
    email.imeOptions = EditorInfo.IME_ACTION_NEXT or inline
    password.imeOptions = EditorInfo.IME_ACTION_DONE or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING or inline
    email.setText(state.email)
    fun updateBanner() {
        success?.visibility = if (!state.invalidCredentials && state.email.trim().equals(state.confirmed, true))
            View.VISIBLE else View.GONE
    }
    updateBanner()
    fun addEditor(input: EditText): Pair<View, FormIssue> {
        val height = if (input === email) (if (changed) 60 else 62) else (if (changed) 62 else 63)
        input.minHeight = controlHeight(if (verified) height + 1 else height)
        input.background = formOutline()
        input.sp(23)
        input.fontVariationSettings = "'wght' 500"
        input.setPadding(if (verified) input.paddingLeft else px(23), px(6), input.paddingRight, px(10))
        if (!verified) {
            if (input === password) {
                input.letterSpacing = .075f
                input.setPadding(gap(23), gap(9), input.paddingRight, gap(7))
            } else {
                input.textScaleX = if (changed) 1f else .98f
                if (changed) input.setPadding(gap(23), gap(4), input.paddingRight, gap(12))
                else input.setPadding(gap(24), gap(5), input.paddingRight, gap(11))
            }
        }
        val gap = when {
            input !== email -> if (changed) 24 else if (verified) 26 else 27
            changed -> 32
            verified -> 37
            else -> 40
        }
        val editor = column(if (input === email) "Email" else "Parolă", input, input === password)
        if (changed) editor.translationX = unit
        val width = px(if (verified) 446 else 444)
        if (input === email) section(editor, width, formGap(gap, 55))
        else add(editor, width, top = formGap(gap, 38))
        return editor to FormIssue(this, input, keepPasswordToggle = true)
    }
    space(.17f)
    val (emailRow, emailIssue) = addEditor(email)
    space(.07f)
    val (passwordRow, passwordIssue) = addEditor(password)
    val toggle = passwordToggle(password)
    lateinit var clearRejection: () -> Unit
    email.addTextChangedListener(object : TextWatcher {
        override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
        override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
        override fun afterTextChanged(s: Editable?) {
            emailIssue.show(null)
            if (state.email != s.toString()) {
                maskPasswords()
                password.text.clear()
            }
            state.email = s.toString()
            clearRejection()
            updateBanner()
        }
    })
    password.addTextChangedListener(object : TextWatcher {
        override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
        override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
        override fun afterTextChanged(s: Editable?) {
            if (toggle.changingVisibility) return
            passwordIssue.show(null)
            clearRejection()
        }
    })
    val remember = check("Ține-mă conectat").apply {
        buttonTintList = null
        buttonDrawable = consentMark()
        // CompoundButton resets minHeight to the height of its new drawable.
        minHeight = minTouch
        minimumHeight = minTouch
        setPadding(if (verified || changed) px(18) else gap(16), 0, 0, px(3))
        sp(21)
        if (verified) textScaleX = .97f
        else fontVariationSettings = "'wght' 560"
        isChecked = state.remember
        setOnCheckedChangeListener { _, checked -> state.remember = checked }
        setOnClickListener {
            maskPasswords()
            email.clearFocus()
            password.clearFocus()
            window.insetsController?.hide(WindowInsets.Type.ime())
        }
    }
    val focusSpace = if (verified || scaled) 0 else px(6)
    val options = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        isBaselineAligned = false
        setPadding(focusSpace, 0, 0, 0)
        if (scaled) orientation = LinearLayout.VERTICAL
    }
    options.addView(remember, if (scaled) LinearLayout.LayoutParams(-1, -2) else LinearLayout.LayoutParams(0, -2, 1f))
    fun submit() {
        if (state.pending != null) return
        maskPasswords()
        if (!isRegistrationEmail(email.text.trim().toString())) {
            emailIssue.show("Introdu o adresă de email validă.")
            email.requestFocusFromTouch()
            return
        }
        if (password.text.isBlank() || password.length() > 128) {
            passwordIssue.show(if (password.length() > 128) "Folosește cel mult 128 de caractere." else "Introdu parola.")
            password.requestFocusFromTouch()
            return
        }
        clearRejection()
        window.insetsController?.hide(WindowInsets.Type.ime())
        state.submit(LoginAction.LOGIN, password.text.toString())
    }
    val reset = action("Ai uitat parola?", false, true) { openAddressForm(Destination.RESET, email.text.toString()) }
    style(reset, 21, if (verified) 620 else 560, false, PLUM)
    reset.sp(21)
    if (!verified) reset.textScaleX = .96f
    reset.setPadding(focusSpace, 0, focusSpace, px(3))
    options.addView(reset, LinearLayout.LayoutParams(-2, -2))
    if (changed) options.translationX = unit
    val optionsGap = formGap(if (verified) 26 else if (changed) 33 else 35, 29)
    space(.06f)
    add(options, px(446) + 2 * focusSpace, top = optionsGap)

    val login = action("Conectează-te") { submit() }
    password.setOnEditorActionListener { _, action, _ ->
        action == EditorInfo.IME_ACTION_DONE && login.isEnabled && login.performClick()
    }
    login.minHeight = controlHeight(if (verified) 75 else 70)
    if (verified) {
        login.sp(27)
        login.setPadding(0, 0, 0, px(3))
        login.translationX = px(1).toFloat()
    } else {
        login.sp(if (changed) 27 else 26)
        login.setPadding(px(2), 0, 0, px(3))
    }
    if (changed) {
        login.translationX = unit
        login.textScaleX = .99f
        login.setPadding(px(3), 0, 0, px(5))
    }
    val loginGap = when {
        verified -> 57
        changed && compactFeedback -> 32
        changed -> 58
        else -> 67
    }
    space(.10f)
    section(login, px(if (changed) 452 else 450), top = formGap(loginGap, 65))
    // A cutout or keyboard can appear after creation. Always start with the
    // original margins so repeated changes of focus never accumulate offsets.
    if (!verified && !scaled) {
        fun arrangeLogin(available: Int, keyboard: Boolean) {
            if (state.invalidCredentials) return
            val trim = if (available in px(920)..px(1020))
                ((px(1036) - available + gaps.size - 1) / gaps.size).coerceAtMost(px(20)) else 0
            // M019 leaves a smaller gap above the title and the primary action.
            // If Gboard is taller, reserve 12 units above the keys, then scroll.
            val extra = (px(678) - available).coerceIn(0, px(18))
            val tighten = if (keyboard) (px(664) - available).coerceIn(0, gap(44)) / 2 else 0
            fun margin(child: View, size: Int) {
                val params = child.layoutParams as LinearLayout.LayoutParams
                if (params.topMargin != size) {
                    params.topMargin = size
                    child.layoutParams = params
                }
            }
            // Share the measured height of the validation message between the two gaps.
            val issue = if (keyboard) emailIssue.occupiedHeight + passwordIssue.occupiedHeight else 0
            val aboveOptions = if (keyboard) optionsGap - tighten + px(3) else optionsGap
            val used = minOf(issue / 2, aboveOptions - gap(16)).coerceAtLeast(0)
            margin(options, aboveOptions - used)
            for ((child, gap) in gaps) {
                val reduction = when {
                    !keyboard -> trim
                    child === title -> ui.gap(22)
                    child === emailRow -> tighten
                    child === login -> minOf(gap - ui.gap(12), ui.gap(21) + extra + issue - used)
                    else -> 0
                }
                margin(child, (gap - reduction).coerceAtLeast(0))
            }
        }
        scroll.addOnLayoutChangeListener { view, _, top, _, bottom, _, oldTop, _, oldBottom ->
            val available = bottom - top
            if (available == oldBottom - oldTop || gaps.isEmpty()) return@addOnLayoutChangeListener
            val keyboard = view.paddingBottom > 0
            if (!keyboard && available >= px(1003) && oldBottom > oldTop &&
                available > oldBottom - oldTop && scroll.findFocus() is EditText) {
                scroll.post { if (scroll.paddingBottom == 0) scroll.scrollTo(0, 0) }
            }
            arrangeLogin(available, keyboard)
        }
        login.addOnLayoutChangeListener { _, _, top, _, _, _, oldTop, _, _ ->
            if (top != oldTop && scroll.paddingBottom > 0) arrangeLogin(scroll.height, true)
        }
    }
    // Keep the focused editor visible. Include the action if both fit above the IME.
    fun revealLogin() {
        revealEditor()
        scroll.post {
            val editor = scroll.findFocus() as? EditText ?: return@post
            if (verified ||
                scroll.rootWindowInsets?.isVisible(WindowInsets.Type.ime()) != true) return@post
            val target = login.bottom + px(12) - scroll.height
            if (target <= 0 && !scaled) {
                scroll.scrollTo(0, 0)
                return@post
            }
            val issue = if (editor === password) passwordIssue else emailIssue
            if (issue.visible) {
                issue.reveal()
                return@post
            }
            val rect = android.graphics.Rect()
            editor.getDrawingRect(rect)
            scroll.offsetDescendantRectToMyCoords(editor, rect)
            val editorRow = if (editor === password) passwordRow else emailRow
            if (scroll.paddingBottom > 0 && scroll.height < editorRow.height + px(12)) {
                // In landscape at large text sizes, don't leave half a label above the editor.
                val space = (scroll.height - rect.height()).coerceAtLeast(0)
                scroll.scrollTo(0, rect.top - minOf(px(12), space / 2))
            } else if (target > scroll.scrollY && target <= rect.top - px(12)) {
                // Avoid clipping the wordmark halfway when scrolling programmatically.
                val headerBottom = content.getChildAt(0).bottom
                scroll.scrollTo(0, if (headerBottom <= rect.top - px(45)) maxOf(target, headerBottom) else target)
            }
        }
    }
    for (editor in listOf(email, password)) {
        val issueFocus = editor.onFocusChangeListener
        editor.setOnFocusChangeListener { view, focused ->
            issueFocus?.onFocusChange(view, focused)
            if (focused && view.rootWindowInsets?.isVisible(WindowInsets.Type.ime()) == true) revealLogin()
        }
    }
    scroll.addOnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
        if (bottom - top < oldBottom - oldTop) revealLogin()
    }
    if (!verified) {
        scroll.setWindowInsetsAnimationCallback(object :
            WindowInsetsAnimation.Callback(WindowInsetsAnimation.Callback.DISPATCH_MODE_CONTINUE_ON_SUBTREE) {
            override fun onProgress(insets: WindowInsets, runningAnimations: MutableList<WindowInsetsAnimation>) = insets
            override fun onEnd(animation: WindowInsetsAnimation) {
                if (animation.typeMask and WindowInsets.Type.ime() != 0 && scroll.paddingBottom > 0) revealLogin()
            }
        })
    }
    val separator = LinearLayout(activity).apply { gravity = Gravity.CENTER }
    fun line() = View(activity).apply { setBackgroundColor(0xffd5cbcf.toInt()) }
    separator.addView(line(), LinearLayout.LayoutParams(0, px(2), 1f))
    separator.addView(text("sau", 22).apply {
        minWidth = px(75)
        setPadding(px(12), 0, px(12), 0)
        setSingleLine()
        translationY = -px(2).toFloat()
        if (!verified) {
            fontVariationSettings = "'wght' 550"
            translationX = px(1).toFloat()
        }
    }, -2, -2)
    separator.addView(line(), LinearLayout.LayoutParams(0, px(2), 1f))
    val separatorGap = formGap(if (verified) 35 else 41, 44)
    space(.10f)
    if (changed) add(separator, px(442), top = gap(41))
    else section(separator, px(if (verified) 446 else 442), top = separatorGap)
    val magic = action("Primește un link pe email", false) { openAddressForm(Destination.MAGIC, email.text.toString()) }
    style(magic, 23, if (verified) 680 else 600, false, PLUM)
    magic.sp(23)
    val envelope = inlineIcon(R.drawable.mail, 32)
    magic.setCompoundDrawablesRelative(envelope, null, null, null)
    magic.compoundDrawablePadding = gap(26)
    if (verified) {
        magic.textScaleX = 1.035f
        magic.minHeight = controlHeight(77)
        magic.translationX = px(1).toFloat()
    } else {
        magic.textScaleX = .95f
        magic.minHeight = controlHeight(69)
    }
    if (changed) {
        magic.translationX = unit
        magic.minHeight = controlHeight(71)
        magic.textScaleX = .97f
    }
    // Keep the envelope and label together at the centre, with room to wrap at large font sizes.
    fun alignMagic(width: Int) {
        val label = kotlin.math.ceil(magic.paint.measureText(magic.text.toString())).toInt()
        val occupied = envelope.bounds.width() + magic.compoundDrawablePadding + label
        val side = maxOf(gap(12), (width - occupied) / 2 - gap(3))
        magic.setPaddingRelative(side, gap(5), side, gap(5))
    }
    val magicWidth = px(if (verified || changed) 454 else 450)
    alignMagic(magicWidth)
    space(.07f)
    section(magic, magicWidth, top = formGap(if (changed) 28 else if (verified) 32 else 45, 39))
    val signup = if (!verified && !changed) switchAction("Nu ai cont?", "Creează un cont", Destination.REGISTER)
        .also { row ->
            (row.getChildAt(0) as TextView).apply {
                sp(22)
                textScaleX = .98f
                fontVariationSettings = "'wght' 530"
            }
            (row.getChildAt(1) as TextView).apply {
                textScaleX = .98f
                setPadding(px(6), 0, px(6), 0)
                if (!scaled) translationX = px(3).toFloat()
            }
            if (!scaled) row.translationX = px(3).toFloat()
            space(.09f)
            section(row, px(450), top = gap(56))
            space(.15f)
        } else null

    // Keep the original editors, the opt-out choice and the keyboard while correcting a refusal.
    val passwordGap = (passwordRow.layoutParams as LinearLayout.LayoutParams).topMargin
    val rows = listOf(emailRow, passwordRow, login, magic)
    val widths = rows.associateWith { it.layoutParams.width }
    val emailScale = email.textScaleX
    val spacing = password.letterSpacing
    val recoverScale = reset.textScaleX
    val loginScale = login.textScaleX
    val eyeLeft = toggle.button.paddingLeft
    val eyeRight = toggle.button.paddingRight
    val heights = listOf(email, password, login).associateWith { it.minHeight }
    fun presentCredentialsError(invalid: Boolean) {
        state.invalidCredentials = invalid
        updateSpaces(scroll.paddingBottom > 0)
        warning.visibility = if (invalid) View.VISIBLE else View.GONE
        val ordinary = if (invalid) View.GONE else View.VISIBLE
        notice?.visibility = ordinary
        remember.visibility = ordinary
        signup?.visibility = ordinary
        updateBanner()
        options.gravity = if (invalid) Gravity.END or Gravity.CENTER_VERTICAL else Gravity.CENTER_VERTICAL
        separator.visibility = if (state.offerMagicLink && (!changed || invalid)) View.VISIBLE else View.GONE
        back.translationX = if (invalid) px(6).toFloat() else 0f
        title.translationX = px(if (invalid || changed) 3 else 1).toFloat()
        email.textScaleX = if (invalid) 1f else emailScale
        password.letterSpacing = if (invalid) .096f else spacing
        // Move only the graphic. Translating the 48 dp button clips its touch target.
        val offset = if (invalid && !verified) px(3) else 0
        toggle.button.apply { setPadding(eyeLeft + offset, paddingTop, eyeRight - offset, paddingBottom) }
        reset.sp(if (invalid) 22 else 21)
        reset.textScaleX = if (invalid) .97f else recoverScale
        reset.translationX = if (invalid && !scaled) -px(4).toFloat() else 0f
        login.sp(if (invalid || verified || changed) 27 else 26)
        login.textScaleX = if (invalid) .97f else loginScale
        for ((control, height) in heights) {
            val target = when (control) {
                email -> 61
                password -> 60
                else -> 69
            }
            control.minHeight = if (invalid) controlHeight(target) else height
        }
        fun place(view: View, gap: Int, tall: Int, original: Int = gaps.getValue(view)) {
            val params = view.layoutParams as LinearLayout.LayoutParams
            params.topMargin = when {
                !invalid -> original
                compactFeedback -> ui.gap(gap)
                else -> px(tall)
            }
            widths[view]?.let { width ->
                params.width = if (!invalid) width else px(if (view === login || view === magic) 448 else 442)
                if (view === magic) alignMagic(params.width)
            }
            view.layoutParams = params
        }
        place(title, 28, 64)
        place(emailRow, 22, 54)
        place(passwordRow, 20, 42, passwordGap)
        place(options, 20, 26, optionsGap)
        place(login, 32, 94)
        place(separator, 42, 46, separatorGap)
        place(magic, 45, 44)
        if (invalid) {
            maskPasswords()
            email.clearFocus()
            password.clearFocus()
            window.insetsController?.hide(WindowInsets.Type.ime())
            scroll.scrollTo(0, 0)
        } else scroll.post { revealLogin() }
    }
    clearRejection = { if (state.invalidCredentials) presentCredentialsError(false) }
    if (state.invalidCredentials) presentCredentialsError(true)
    val loginLabel = login.text
    observeLogin update@{
        if (isFinishing || isDestroyed) return@update
        val action = state.pending
        val result = state.consume()
        val pending = state.pending
        val account = state.account
        val failure = result?.exceptionOrNull()
        if (state.expired != null || account?.offline == true) {
            refreshLogin(state)
            return@update
        }
        magic.visibility = if (state.offerMagicLink) View.VISIBLE else View.GONE
        separator.visibility = if (changed && !state.invalidCredentials) View.GONE else magic.visibility
        if (account != null || action == LoginAction.RESTORE) password.text.clear()
        if (action == LoginAction.LOGOUT && result != null && account == null) {
            state.bindAccount(null)
            finish()
            return@update
        }
        content.visibility = if (account == null) View.VISIBLE else View.INVISIBLE
        for (control in listOf(email, password, toggle.button, remember, reset, login, magic, signup?.getChildAt(1))) {
            control?.isEnabled = pending == null && account == null
        }
        login.text = if (pending == LoginAction.LOGIN || pending == LoginAction.RESTORE)
            "Se verifică…" else loginLabel
        if (account?.access != null && pending == null) {
            refreshLogin(state)
            return@update
        }
        if (account != null) {
            state.bindAccount(showAccount(account, state)::dismiss)
            if (state.takeLostAccess()) {
                Toast.makeText(this@loginForm, "Evenimentul nu mai este disponibil.", Toast.LENGTH_LONG).show()
            }
            return@update
        }
        state.bindAccount(null)
        when {
            action == LoginAction.LOGIN && failure is ApiError && failure.status == 401 &&
                failure.code == "INVALID_CREDENTIALS" -> presentCredentialsError(true)
            action == LoginAction.LOGIN && failure is ApiError && failure.code == "EMAIL_NOT_VERIFIED" -> {
                password.text.clear()
                verify(state.email.trim())
            }
            failure != null -> message((failure as? ApiError)?.explanation
                ?: "Nu am putut confirma rezultatul. Verifică internetul și încearcă din nou.")
        }
        if (state.interrupted) {
            state.interrupted = false
            message("Nu am putut confirma rezultatul. Verifică mesajele înainte de a încerca din nou.")
        }
    }
    // Invitation entry attaches its chosen session explicitly. A change of account must show the form.
    if (fresh && !verified && !changed && state.exchangedId == null && intent.getStringExtra(INVITE_TICKET) == null &&
        SessionStore(activity).exists()) state.submit(LoginAction.RESTORE)
}

private fun EntryActivity.showAccount(account: LoginAccount, state: LoginState): AlertDialog {
    val builder = AlertDialog.Builder(this).setCancelable(false)
    val pending = state.pending
    if (pending != null) {
        return builder.setMessage(if (pending == LoginAction.LOGOUT) "Se deconectează…" else "Se încarcă evenimentele…").show()
    }
    return builder.setMessage(account.problem)
        .setPositiveButton("Închide") { _, _ -> finish() }
        .setNeutralButton("Reîncarcă") { _, _ -> state.submit(LoginAction.RESTORE) }.show()
}
