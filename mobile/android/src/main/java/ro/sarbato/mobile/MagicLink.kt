package ro.sarbato.mobile

import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.Space
import android.widget.TextView

internal fun EntryActivity.magicPage(state: LoginState) {
    val address = state.linkSentTo
    if (address != null && state.linkLifetime() == 0L) {
        magicExpired(state, address)
    } else {
        heading()
        if (address == null) magicForm(state) else linkSent(state, address, LoginAction.LINK)
    }
}

private fun EntryActivity.magicForm(state: LoginState) = with(ui) {
    if (!state.offerMagicLink) {
        passwordLogin(state)
        return@with
    }
    fun TextView.sp(size: Int) = setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(size))
    fun space(weight: Float) = content.addView(Space(activity), LinearLayout.LayoutParams(0, 0, weight))
    keepEditorVisible()
    scroll.isFocusable = false
    val scaled = resources.configuration.fontScale > 1.15f
    // Divide spare height between the header, address and actions. With the
    // keyboard visible these spacers shrink before the form needs to scroll.
    space(.09f)
    val title = text("Conectare fără parolă", 61, 785, true).apply {
        sp(if (scaled) 55 else 61)
        gravity = Gravity.START
        isAccessibilityHeading = true
        val longest = paint.measureText("Conectare")
        if (longest > px(428)) setTextSize(TypedValue.COMPLEX_UNIT_PX, textSize * px(428) / longest)
        setLineSpacing(textSize - lineHeight, 1f)
    }
    add(title, px(432), top = gap(48))
    val explanation = text("Îți trimitem pe email un link de conectare.", 26, 470).apply {
        sp(26)
        textScaleX = .99f
        gravity = Gravity.START
        if (!scaled) setLineSpacing(textSize * 34 / 26 - lineHeight, 1f)
    }
    add(explanation, px(430), top = gap(if (scaled) 14 else 23))
    space(.26f)
    val address = requestEmail(state, reset = false)
    val editor = address.editor
    val label = address.label
    space(.47f)
    val send = action("Trimite linkul") {
        if (!state.offerMagicLink || !address.submit(this@magicForm, state)) return@action
        requestLink(state, LoginAction.LINK)
    }.apply {
        sp(30)
        minHeight = controlHeight(84)
        setPadding(px(14), gap(5), px(8), gap(11))
        translationX = px(1).toFloat()
    }
    add(send, px(439), top = gap(36))
    address.submitWithKeyboard(send)
    val usePassword = action("Folosește parola", primary = false, link = true) { passwordLogin(state) }.apply {
        sp(26)
        textScaleX = .96f
        fontVariationSettings = "'wght' 600"
        setPadding(px(12), px(6), px(6), px(6))
    }
    add(usePassword, px(438), top = gap(22))
    space(.18f)

    // Let the gaps give way before the keyboard covers either action.
    scroll.addOnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
        if (bottom - top == oldBottom - oldTop) return@addOnLayoutChangeListener
        val short = bottom - top < px(if (scaled) 1000 else 790)
        fun gap(view: View, regular: Int, compact: Int) {
            val params = view.layoutParams as LinearLayout.LayoutParams
            val value = ui.gap(if (short) compact else regular)
            if (params.topMargin != value) {
                params.topMargin = value
                view.layoutParams = params
            }
        }
        gap(title, if (scaled) 30 else 48, 10)
        gap(label, if (scaled) 38 else 75, 18)
        gap(send, 36, 18)
        gap(usePassword, 22, 10)
        content.setPadding(0, 0, 0, px(if (short) 12 else 28))
        if (short) revealEditor()
    }

    observeLogin update@{
        if (isFinishing || isDestroyed) return@update
        val outcome = state.consume()
        if (!state.offerMagicLink) {
            passwordLogin(state)
            return@update
        }
        val ready = state.pending == null
        for (control in listOf(editor, send, usePassword)) control.isEnabled = ready
        send.text = if (ready) "Trimite linkul" else "Se verifică…"
        val error = outcome?.exceptionOrNull()
        when {
            state.interrupted -> {
                state.interrupted = false
                linkMessage("Nu am putut confirma rezultatul. Verifică mesajele înainte de a încerca din nou.")
            }
            error != null -> linkMessage((error as? ApiError)?.explanation
                ?: "Nu am putut confirma rezultatul. Verifică internetul și încearcă din nou.")
            outcome != null -> refreshRequestPage(state)
        }
    }
}
