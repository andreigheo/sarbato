package ro.sarbato.mobile

import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.Space
import android.widget.TextView

// The original card touches the full width of the sheet. Blend just its four
// outer edges into the native paper, keeping the key and its shadow intact.
private fun EntryUi.recoveryCard() = art(R.drawable.reset_key).apply {
    val clearPaper = PAPER and 0xffffff
    fun edges(orientation: GradientDrawable.Orientation, inset: Float) = GradientDrawable().apply {
        this.orientation = orientation
        setColors(intArrayOf(PAPER, clearPaper, clearPaper, PAPER),
            floatArrayOf(0f, inset, 1f - inset, 1f))
    }
    setImageDrawable(LayerDrawable(arrayOf(drawable,
        edges(GradientDrawable.Orientation.TOP_BOTTOM, .055f),
        edges(GradientDrawable.Orientation.LEFT_RIGHT, .02f))))
}

internal fun EntryActivity.resetPage(state: LoginState) {
    heading()
    val address = state.linkSentTo
    if (address != null) linkSent(state, address, LoginAction.RESET) else resetForm(state)
}

private fun EntryActivity.resetForm(state: LoginState) = with(ui) {
    fun TextView.sp(size: Int) = setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(size))
    scroll.isFocusable = false
    keepEditorVisible()
    val large = resources.configuration.fontScale > 1.15f
    fun space(weight: Float) = content.addView(Space(activity), LinearLayout.LayoutParams(0, 0, weight))
    space(.15f)
    val title = text("Ai uitat parola?", 60, 785, true).apply {
        sp(if (large) 54 else 60)
        textScaleX = .98f
        gravity = Gravity.START
        isAccessibilityHeading = true
        setLineSpacing(textSize - lineHeight, 1f)
    }
    add(title, px(432), top = gap(50))
    space(.16f)
    val illustration = recoveryCard()
    add(illustration, gap(500), gap(320), top = gap(1))
    space(.22f)
    val instruction = text("Introdu adresa de email a contului tău.", 26, 510).apply {
        sp(26)
        textScaleX = .92f
        gravity = Gravity.START
        translationX = px(4).toFloat()
    }
    add(instruction, px(436), top = gap(19))
    space(.10f)
    val address = requestEmail(state, reset = true)
    space(.29f)
    val send = action("Trimite linkul de resetare") {
        if (address.submit(this@resetForm, state)) requestLink(state, LoginAction.RESET)
    }.apply {
        sp(if (large) 28 else 31)
        textScaleX = .89f
        minHeight = controlHeight(82)
        setPadding(px(12), gap(6), px(6), gap(10))
        translationX = px(2).toFloat()
    }
    add(send, px(443), top = gap(26))
    address.submitWithKeyboard(send)
    val back = action("Înapoi la conectare", false, true) { passwordLogin(state) }.apply {
        sp(26)
        textScaleX = .925f
        fontVariationSettings = "'wght' 590"
        setPadding(0, px(3), 0, 0)
        translationX = px(3).toFloat()
    }
    add(back, px(442), top = gap(23))
    space(.08f)
    // Let the illustration collapse before the keyboard can cover the actions.
    scroll.addOnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
        if (bottom - top == oldBottom - oldTop) return@addOnLayoutChangeListener
        val short = bottom - top < px(if (large) 1000 else 910)
        fun gap(view: View, regular: Int, compact: Int) {
            val params = view.layoutParams as LinearLayout.LayoutParams
            val value = ui.gap(if (short) compact else regular)
            if (params.topMargin != value) {
                params.topMargin = value
                view.layoutParams = params
            }
        }
        val available = bottom - top
        illustration.visibility = if (available < px(720)) View.GONE else View.VISIBLE
        illustration.layoutParams = illustration.layoutParams.apply {
            val room = (available - px(690)).coerceIn(ui.gap(108), ui.gap(320))
            height = if (large) minOf(room, available / 6) else room
        }
        gap(title, if (large) 26 else 50, 12)
        gap(instruction, 19, 12)
        gap(address.label, if (large) 26 else 42, 18)
        gap(back, 23, 8)
        content.setPadding(0, 0, 0, px(if (short) 12 else 44))
        if (short) revealEditor()
    }
    observeLogin update@{
        if (isFinishing || isDestroyed) return@update
        val outcome = state.consume()
        val ready = state.pending == null
        for (control in listOf(address.editor, send, back)) control.isEnabled = ready
        send.text = if (ready) "Trimite linkul de resetare" else "Se trimite…"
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
