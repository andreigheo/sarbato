package ro.sarbato.mobile

import android.app.Dialog
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.os.SystemClock
import android.text.Editable
import android.text.TextWatcher
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewTreeObserver
import android.view.WindowInsets
import android.view.WindowManager
import android.view.accessibility.AccessibilityNodeInfo
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.*

internal fun EntryActivity.verify(address: String) {
    if (verificationDialog?.isShowing == true || isFinishing || isDestroyed) return
    verification.open(address)
    val dialog = Dialog(this, R.style.LaunchTheme)
    verificationDialog = dialog
    val page = EntryUi(this, ui.width, ui.height)
    val root = FrameLayout(this).apply {
        setBackgroundColor(PAPER)
        setOnApplyWindowInsetsListener { view, insets ->
            val safe = insets.getInsets(WindowInsets.Type.displayCutout() or
                WindowInsets.Type.navigationBars() or WindowInsets.Type.ime())
            view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
            // Reserve the gap inside the scrollable viewport, including when Android
            // subsequently brings the selection into view on its own.
            val clearance = if (insets.isVisible(WindowInsets.Type.ime())) page.px(12) else 0
            page.scroll.setPadding(0, 0, 0, clearance)
            insets
        }
    }
    val state = verification
    var editingAddress = false
    with(page) {
        content.isFocusableInTouchMode = true
        content.setPadding(0, 0, 0, px(26))
        // A pending ScrollView animation to the cursor would undo the IME clearance.
        scroll.isSmoothScrollingEnabled = false
        scroll.accessibilityPaneTitle = "Verifică emailul"
        root.addView(scroll)
        val (header, brand, back) = heading(this) { if (!state.pending) dialog.cancel() }

        val notice = text("", 20, 500).apply {
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
            visibility = View.GONE
        }
        fun feedback(message: String?) {
            notice.text = message
            notice.visibility = if (message == null) View.GONE else View.VISIBLE
            if (message != null) notice.post {
                val target = notice.bottom - scroll.height + px(12)
                if (target > scroll.scrollY) scroll.smoothScrollTo(0, target)
            }
        }
        val mail = ImageButton(activity).apply {
            setBackgroundColor(Color.TRANSPARENT)
            setPadding(0, 0, 0, 0)
            setImageResource(R.drawable.verification_envelope)
            scaleType = ImageView.ScaleType.FIT_CENTER
            contentDescription = "Deschide emailul"
            setOnClickListener {
                try {
                    // Keep the inbox (including its first-run setup) out of the registration task.
                    startActivity(Intent.makeMainSelectorActivity(Intent.ACTION_MAIN, Intent.CATEGORY_APP_EMAIL)
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                } catch (_: ActivityNotFoundException) {
                    feedback("Nu am găsit o aplicație de email. Deschide mesajul pe alt dispozitiv.")
                } catch (_: SecurityException) {
                    feedback("Accesul la aplicația de email este restricționat. Poți folosi alt dispozitiv.")
                }
            }
        }
        val large = resources.configuration.fontScale > 1.15f
        val portrait = !large && height >= px(960)
        // Keep the envelope compact. On tall screens distribute the remaining
        // space around it and the form, without stretching the image.
        fun spacing(compact: Int, tall: Int) = if (portrait) px(tall) else gap(compact)
        val available = (height / unit).toInt() - 669
        val retryHeight = maxOf(minTouch, gap(available.coerceIn(145, 364)))
        val artHeight = if (portrait) minOf(gap(426), height * 29 / 100) else retryHeight
        val artWidth = if (portrait) gap(468) else gap(400)
        add(mail, artWidth, artHeight, spacing(20, 54))
        val title = text("Verifică emailul", 63, 795, true).apply {
            isAccessibilityHeading = true
            setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(63))
            letterSpacing = -.013f
            textScaleX = .97f
            val longest = paint.measureText("emailul")
            if (longest > px(460)) setTextSize(TypedValue.COMPLEX_UNIT_PX, textSize * px(460) / longest)
            setLineSpacing(textSize - lineHeight, 1f)
        }
        add(title, px(470), top = spacing(0, 29))
        val instruction = text("Deschide linkul trimis la\n$address sau introdu codul.", 24, 535).apply {
            letterSpacing = -.004f
            translationX = px(1).toFloat()
            setLineSpacing(px(3).toFloat(), 1f)
            if (large) setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(24))
        }
        add(instruction, px(458), top = spacing(10, 23))
        val code = VerificationCode(this).apply { translationX = px(1).toFloat() }
        add(code, px(434), code.minHeight, spacing(47, 57))
        val invalidMessage = text("", 21, 500).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            val icon = requireNotNull(activity.getDrawable(R.drawable.form_error))
            icon.setBounds(0, 0, iconPx(29), iconPx(29))
            setCompoundDrawables(icon, null, null, null)
            compoundDrawablePadding = gap(13)
            textScaleX = .952f
            setTextColor(0xffcf1016.toInt())
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
            visibility = View.GONE
        }
        add(invalidMessage, px(430), top = gap(21))
        code.accessibilityDelegate = object : View.AccessibilityDelegate() {
            override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
                super.onInitializeAccessibilityNodeInfo(host, info)
                if (state.invalidCode) {
                    info.isContentInvalid = true
                    info.error = state.codeError
                }
            }
        }
        var editing = false
        var rejected = false
        var awaitingEdit = false
        lateinit var confirm: Button
        scroll.addOnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
            if (bottom - top < oldBottom - oldTop && code.hasFocus()) {
                scroll.post {
                    val end = when {
                        editing -> confirm.bottom
                        rejected -> invalidMessage.bottom
                        else -> code.bottom
                    }
                    val target = minOf(code.top, end + px(12) - scroll.height)
                    if (target > scroll.scrollY) scroll.scrollTo(0, target)
                }
            }
        }
        fun incomplete() {
            dialog.window?.insetsController?.hide(WindowInsets.Type.ime())
            code.requestFocus()
            feedback("Introdu toate cele 6 cifre.")
        }
        val disabled = ColorStateList.valueOf(0xffd5c1d4.toInt())
        confirm = action("Confirmă emailul") {
            if (state.invalidCode) {
                awaitingEdit = true
                state.retry()
                code.requestFocusFromTouch()
                code.selectAll()
                code.post { getSystemService(InputMethodManager::class.java).showSoftInput(code, 0) }
            } else if (code.length() == 6) {
                dialog.window?.insetsController?.hide(WindowInsets.Type.ime())
                state.submit(api, code.text.toString())
            } else incomplete()
        }.apply {
            setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(27))
            translationX = px(1).toFloat()
            setPadding(px(2), 0, 0, px(3))
            minHeight = controlHeight(70)
            minimumHeight = minHeight
            letterSpacing = -.01f
        }
        add(confirm, px(451), top = spacing(53, 54))
        val resend = action("Retrimite emailul", false, true) {
            dialog.window?.insetsController?.hide(WindowInsets.Type.ime())
            state.submit(api, null)
        }
        val change = action("Schimbă adresa", false, true) {
            editingAddress = true
            dialog.dismiss()
        }
        for (link in listOf(resend, change)) {
            link.minHeight = controlHeight(60)
            link.minimumHeight = link.minHeight
            link.translationX = px(1).toFloat()
            add(link, px(450), top = if (link === resend) spacing(12, 21) else 0)
        }
        add(notice, px(450), top = gap(6))

        fun View.place(width: Int, top: Int, height: Int = -2, tall: Int? = null) {
            val span = if (this === mail) gap(width) else px(width)
            layoutParams = LinearLayout.LayoutParams(span, height).apply {
                topMargin = if (tall == null) gap(top) else spacing(top, tall)
            }
        }
        val originalTitleSize = title.textSize
        val originalInstruction = instruction.text
        val originalSize = instruction.textSize
        fun layoutCode() {
            val filled = code.length() > 0
            val invalid = state.invalidCode && filled
            val entered = filled && !invalid
            if (editing == entered && rejected == invalid) return
            editing = entered
            rejected = invalid
            content.isFocusableInTouchMode = !filled
            content.isFocusable = !filled
            scroll.isFocusable = !filled
            // Move the entire row so a 48 dp button never protrudes past its parent.
            val offset = when {
                entered -> 5
                invalid -> 3
                else -> 0
            }
            header.translationX = px(offset).toFloat()
            header.translationY = px(if (filled) 2 else 0).toFloat()
            brand.translationX = px(if (entered) 3 else 1 - offset).toFloat()
            brand.translationY = if (filled) 0f else px(1).toFloat()
            mail.visibility = if (entered) View.GONE else View.VISIBLE
            change.visibility = mail.visibility
            if (invalid) {
                mail.setImageResource(R.drawable.verification_retry_envelope)
                val limit = if (portrait) gap(364) else minOf(gap(240), height / 6)
                mail.place(if (portrait) 390 else 270, 11, minOf(retryHeight, limit.coerceAtLeast(minTouch)), 52)
            } else {
                mail.setImageResource(R.drawable.verification_envelope)
                mail.place(if (portrait) 468 else 400, 20, artHeight, 54)
            }
            title.gravity = if (filled) Gravity.START or Gravity.CENTER_VERTICAL else Gravity.CENTER
            title.setTextSize(TypedValue.COMPLEX_UNIT_PX,
                if (invalid) originalTitleSize * 60 / 63 else originalTitleSize)
            title.setLineSpacing(0f, 1f)
            title.setLineSpacing(title.textSize - title.lineHeight, 1f)
            title.textScaleX = when {
                invalid -> if (large) .94f else .987f
                entered -> .96f
                else -> .97f
            }
            when {
                invalid -> title.place(434, 0, tall = 49)
                entered -> title.place(434, 35, tall = 60)
                else -> title.place(470, 0, tall = 29)
            }
            instruction.gravity = title.gravity
            instruction.text = if (filled) "Introdu codul primit la\n$address." else originalInstruction
            instruction.setTextSize(TypedValue.COMPLEX_UNIT_PX, if (filled) originalSize * 25 / 24 else originalSize)
            instruction.setLineSpacing(px(if (invalid) 1 else 3).toFloat(), 1f)
            instruction.textScaleX = when {
                invalid -> 1.02f
                entered -> 1.014f
                else -> 1f
            }
            when {
                invalid -> instruction.place(430, 7, tall = 29)
                entered -> instruction.place(430, 13, tall = 34)
                else -> instruction.place(458, 10, tall = 23)
            }
            code.translationX = if (invalid) unit / 2 else px(1).toFloat()
            code.setExpanded(entered)
            code.setInvalid(invalid)
            code.setSelectAllOnFocus(invalid)
            if (invalid) {
                code.clearFocus()
                dialog.window?.insetsController?.hide(WindowInsets.Type.ime())
                invalidMessage.text = state.codeError
            }
            invalidMessage.visibility = if (invalid) View.VISIBLE else View.GONE
            when {
                invalid -> code.place(440, 24, code.minHeight, 51)
                entered -> code.place(442, 48, code.minHeight, 66)
                else -> code.place(434, 47, code.minHeight, 57)
            }
            confirm.minHeight = controlHeight(if (filled) 75 else 70)
            confirm.minimumHeight = confirm.minHeight
            confirm.translationX = if (filled) 0f else px(1).toFloat()
            confirm.setPadding(px(if (filled) 4 else 2), 0, 0, px(if (filled) 2 else 3))
            confirm.textScaleX = when {
                invalid -> .98f
                entered -> 1.006f
                else -> 1f
            }
            when {
                invalid -> confirm.place(449, 24, tall = 54)
                entered -> confirm.place(444, 61, tall = 61)
                else -> confirm.place(451, 53, tall = 54)
            }
            resend.setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(if (filled) 23 else 22))
            resend.textScaleX = when {
                invalid -> 1f
                entered -> 1.045f
                else -> 1f
            }
            resend.translationX = if (invalid) 0f else px(1).toFloat()
            change.translationX = resend.translationX
            resend.place(450, if (filled) 15 else 12, tall = when {
                invalid -> 24
                entered -> 25
                else -> 21
            })
            change.setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(if (invalid) 23 else 22))
            change.textScaleX = 1f
            change.place(450, if (invalid) 10 else 0)
            // A compact device may need scrolling. Leave both the code and Confirm
            // above the keyboard whenever there is enough room for both.
            content.viewTreeObserver.addOnPreDrawListener(object : ViewTreeObserver.OnPreDrawListener {
                override fun onPreDraw(): Boolean {
                    content.viewTreeObserver.removeOnPreDrawListener(this)
                    if (rejected) {
                        scroll.scrollTo(0, minOf(code.top, (invalidMessage.bottom + px(12) - scroll.height).coerceAtLeast(0)))
                    } else if (code.hasFocus()) {
                        val end = if (editing) confirm.bottom else code.bottom
                        scroll.scrollTo(0, minOf(code.top, (end + px(12) - scroll.height).coerceAtLeast(0)))
                    }
                    return true
                }
            })
        }

        fun remaining(deadline: Long): Long {
            val ms = deadline - SystemClock.elapsedRealtime()
            return if (ms > 0) 1 + (ms - 1) / 1000 else 0
        }
        val countdown = object : Runnable {
            override fun run() {
                resend.removeCallbacks(this)
                val wait = remaining(state.retryAt)
                val checkWait = remaining(state.verifyAt)
                resend.text = when {
                    state.resending -> "Se retrimite…"
                    wait > 0 -> "Retrimite în $wait s"
                    else -> "Retrimite emailul"
                }
                resend.isEnabled = !state.pending && wait == 0L
                resend.alpha = if (resend.isEnabled) 1f else .7f
                confirm.isEnabled = code.length() == 6 && !awaitingEdit && !state.pending && checkWait == 0L
                confirm.backgroundTintList = if (confirm.isEnabled) null else disabled
                confirm.text = when {
                    state.pending && !state.resending -> "Se verifică…"
                    checkWait > 0 -> "Reîncearcă în $checkWait s"
                    state.invalidCode -> "Încearcă din nou"
                    else -> "Confirmă emailul"
                }
                if (wait > 0 || checkWait > 0) resend.postDelayed(this, 1000)
            }
        }
        var clearingOldCode = false
        code.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: Editable?) {
                awaitingEdit = false
                if (!clearingOldCode) state.clearNotice()
                layoutCode()
                feedback(null)
                countdown.run()
            }
        })
        code.setOnEditorActionListener { _, action, _ ->
            if (action != EditorInfo.IME_ACTION_DONE) false
            else {
                if (code.length() < 6) incomplete()
                else if (confirm.isEnabled) confirm.performClick()
                true
            }
        }
        dialog.setOnDismissListener {
            resend.removeCallbacks(countdown)
            if (verificationDialog === dialog) {
                verificationDialog = null
                if (!isDestroyed) observeVerification(null)
            }
            if (editingAddress && !isDestroyed && !isFinishing) {
                val editor = findViewById<EditText>(if (registration != null) 103 else 201)
                editor.requestFocusFromTouch()
                editor.selectAll()
                fun keyboard() {
                    editor.post { getSystemService(InputMethodManager::class.java).showSoftInput(editor, 0) }
                }
                if (editor.hasWindowFocus()) keyboard()
                else editor.viewTreeObserver.addOnWindowFocusChangeListener(
                    object : ViewTreeObserver.OnWindowFocusChangeListener {
                        override fun onWindowFocusChanged(hasFocus: Boolean) {
                            if (!hasFocus) return
                            editor.viewTreeObserver.removeOnWindowFocusChangeListener(this)
                            keyboard()
                        }
                    })
            }
        }
        dialog.setContentView(root)
        requireNotNull(dialog.window).apply {
            setBackgroundDrawable(ColorDrawable(PAPER))
            @Suppress("DEPRECATION")
            if (android.os.Build.VERSION.SDK_INT < 35) setDecorFitsSystemWindows(false)
            setLayout(-1, -1)
            isNavigationBarContrastEnforced = false
            @Suppress("DEPRECATION")
            setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN or
                WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        }
        dialog.show()
        dialog.window?.insetsController?.hide(WindowInsets.Type.statusBars() or WindowInsets.Type.ime())
        observeVerification {
            if (dialog.isShowing && !isDestroyed && !isFinishing) {
                if (state.consumeSuccess()) {
                    dialog.dismiss()
                    openConfirmedLogin(address)
                } else {
                    dialog.setCancelable(!state.pending)
                    back.isEnabled = !state.pending
                    code.isEnabled = !state.pending
                    change.isEnabled = !state.pending
                    mail.isEnabled = !state.pending
                    if (state.resent && code.length() > 0) {
                        // Only the new message is valid. Keep its confirmation visible.
                        clearingOldCode = true
                        code.text.clear()
                        clearingOldCode = false
                    }
                    state.presentCodeError(hasDigits = code.length() > 0)
                    layoutCode()
                    countdown.run()
                    feedback(state.notice)
                }
            }
        }
    }
}
