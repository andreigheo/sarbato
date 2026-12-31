package ro.sarbato.mobile

import android.app.Activity
import android.content.Intent
import android.text.Editable
import android.text.TextWatcher
import android.util.TypedValue
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.WindowInsets
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.TextView

internal const val ADDRESS_REQUEST = 29
internal const val REQUEST_ADDRESS = "magicAddress"
internal const val MAGIC_UNAVAILABLE = "magicUnavailable"

internal fun EntryActivity.passwordLogin(state: LoginState) {
    if (state.pending != null) return
    setResult(Activity.RESULT_OK, Intent()
        .putExtra(REQUEST_ADDRESS, state.email)
        .putExtra(REQUEST_HISTORY, state.requestHistory.snapshot())
        .putExtra(MAGIC_UNAVAILABLE, intent.getStringExtra("screen") == Destination.MAGIC.name && !state.offerMagicLink))
    finish()
}

internal class RequestEmail(
    val label: TextView, val editor: EditText, val issue: FormIssue
) {
    fun submit(activity: EntryActivity, state: LoginState): Boolean {
        if (state.pending != null) return false
        if (!isRegistrationEmail(state.email.trim())) {
            state.invalidRequestAddress = true
            issue.show(INVALID_EMAIL)
            editor.requestFocusFromTouch()
            return false
        }
        activity.window.insetsController?.hide(WindowInsets.Type.ime())
        return true
    }

    fun submitWithKeyboard(button: Button) {
        editor.setOnKeyListener { _, key, event ->
            if (key != KeyEvent.KEYCODE_ENTER && key != KeyEvent.KEYCODE_NUMPAD_ENTER) false
            else {
                if (event.action == KeyEvent.ACTION_UP && !event.isCanceled && button.isEnabled)
                    button.performClick()
                true
            }
        }
        editor.setOnEditorActionListener { _, action, _ ->
            action == EditorInfo.IME_ACTION_DONE && button.isEnabled && button.performClick()
        }
    }
}

private const val INVALID_EMAIL = "Introdu o adresă de email validă."

internal fun EntryActivity.requestEmail(state: LoginState, reset: Boolean) = with(ui) {
    val editor = field("Email", EMAIL, if (reset) 321 else 291).apply {
        setAutofillHints(View.AUTOFILL_HINT_EMAIL_ADDRESS)
        imeOptions = EditorInfo.IME_ACTION_DONE or EditorInfo.IME_FLAG_NO_EXTRACT_UI or
            EditorInfo.IME_FLAG_NO_FULLSCREEN
        setText(state.email)
        minHeight = controlHeight(if (reset) 69 else 70)
        fontVariationSettings = "'wght' 500"
        setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(24))
        if (reset) textScaleX = .993f
        background = formOutline()
        setPadding(px(if (reset) 23 else 24), gap(if (reset) 6 else 8), px(16), gap(8))
    }
    val label = text("Email", 22, 600).apply {
        setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(22))
        labelFor = editor.id
        gravity = Gravity.START
    }
    add(label, px(432), top = gap(if (reset) 42 else 75))
    val row = FrameLayout(activity).apply { addView(editor, FrameLayout.LayoutParams(-1, -2)) }
    if (reset) row.translationX = px(3).toFloat()
    add(row, px(if (reset) 437 else 432), top = gap(13))
    val issue = FormIssue(this, editor)
    if (state.invalidRequestAddress) issue.show(INVALID_EMAIL)
    state.addressSelection?.takeIf { it.size == 2 && state.pending == null }?.let { range ->
        editor.requestFocusFromTouch()
        editor.setSelection(range[0].coerceIn(0, editor.length()), range[1].coerceIn(0, editor.length()))
        revealEditor()
    }
    editor.addTextChangedListener(object : TextWatcher {
        override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
        override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
        override fun afterTextChanged(s: Editable?) {
            state.email = s.toString()
            state.invalidRequestAddress = false
            issue.show(null)
        }
    })
    state.addressSelection = null
    RequestEmail(label, editor, issue)
}

// Reopen a known confirmation only for the same action and recipient.
internal fun EntryActivity.requestLink(state: LoginState, action: LoginAction) {
    val wait = state.linkWaitSeconds()
    if (wait > 0 && state.uncertainRenewal) {
        linkMessage("Nu am putut confirma rezultatul. Verifică mesajele sau încearcă din nou peste $wait s.",
            transient = true)
    } else if (wait > 0) {
        state.linkSentTo = state.email.trim()
        refreshRequestPage(state)
    } else state.submit(action)
}
