package ro.sarbato.mobile

import android.app.Activity
import android.content.Intent
import android.text.SpannableString
import android.text.style.ScaleXSpan
import android.util.TypedValue
import android.widget.Button
import android.widget.LinearLayout
import android.widget.Space
import android.widget.TextView

internal const val EXPIRED_RECOVERY = "expiredRecovery"
internal const val REQUEST_NEW_LINK = "requestNewLink"
internal const val REQUEST_NEW_RESET = "requestNewReset"

/** The email's token cannot tell us which address should receive another link. */
internal fun Activity.openExpiredLogin(requestLink: Boolean, reset: Boolean = false) {
    if (isFinishing || isDestroyed) return
    startActivity(Intent(this, EntryActivity::class.java)
        .putExtra("screen", Destination.LOGIN.name)
        .putExtra(EXPIRED_RECOVERY, true)
        .putExtra(REQUEST_NEW_RESET, reset)
        .putExtra(REQUEST_NEW_LINK, requestLink))
    finish()
}

internal fun EntryUi.expiredLink(
    address: String?,
    back: () -> Unit,
    renew: () -> Unit,
    password: () -> Unit
): Pair<Button, Button> {
    fun TextView.sp(size: Int) = setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(size))
    scroll.isFocusable = false
    scroll.accessibilityPaneTitle = "Linkul a expirat"
    content.isFocusableInTouchMode = true
    content.setPadding(0, 0, 0, px(28))
    val (_, brand) = accessHeader(back)
    brand.translationX = px(6).toFloat()
    brand.translationY = unit
    val large = activity.resources.configuration.fontScale > 1.15f
    // Distribute only spare height. A wrapped address or a shorter display
    // takes priority over the spaces around the illustration and actions.
    fun space(weight: Float) = content.addView(Space(activity), LinearLayout.LayoutParams(0, 0, weight))
    space(.18f)
    val artHeight = (height - px(655)).coerceIn(gap(145), gap(400))
    add(art(R.drawable.expired_clock), gap(460), if (large) minOf(artHeight, height / 5) else artHeight,
        top = gap(if (large) 10 else 21))
    space(.23f)
    val title = text("Linkul a expirat", 63, 795, true).apply {
        sp(if (large) 55 else 63)
        letterSpacing = -.006f
        translationX = px(2).toFloat()
        isAccessibilityHeading = true
        setLineSpacing(textSize - lineHeight, 1f)
    }
    add(title, px(470), top = if (large) 0 else -gap(18))
    space(.10f)
    val instruction = if (address == null) "Cere un link nou pentru a te conecta."
        else "Cere un link nou pentru\n$address."
    add(text(instruction, 26, 510).apply {
        sp(26)
        translationX = px(3).toFloat()
        if (!large) {
            setLineSpacing(textSize * 35 / 26 - lineHeight, 1f)
            if (address != null) text = SpannableString(instruction).apply {
                setSpan(ScaleXSpan(1.035f), instruction.indexOf('\n') + 1, length, 0)
            }
        }
    }, px(454), top = gap(19))
    space(.23f)
    val request = action("Trimite un link nou", click = renew).apply {
        sp(if (large) 28 else 31)
        textScaleX = .97f
        translationX = px(2).toFloat()
        minHeight = controlHeight(84)
        setPadding(px(3), 0, 0, px(6))
    }
    add(request, px(440), top = gap(if (large) 30 else 106))
    space(.04f)
    val usePassword = action("Conectează-te cu parola", false, true, password).apply {
        sp(26)
        textScaleX = .97f
        translationX = px(2).toFloat()
    }
    add(usePassword, px(442), top = gap(22))
    space(.22f)
    return request to usePassword
}

internal fun EntryActivity.magicExpired(state: LoginState, address: String) {
    val (send, usePassword) = ui.expiredLink(address, ::changeLinkAddress,
        {
            val wait = state.linkWaitSeconds()
            if (wait > 0) linkMessage("Poți retrimite linkul peste $wait s.", transient = true)
            else state.submit(LoginAction.LINK)
        }, { passwordLogin(state) })
    observeLogin update@{
        if (isFinishing || isDestroyed) return@update
        val outcome = state.consume()
        if (!state.offerMagicLink) {
            passwordLogin(state)
            return@update
        }
        val ready = state.pending == null
        send.isEnabled = ready
        send.text = if (ready) "Trimite un link nou" else "Se trimite…"
        usePassword.isEnabled = ready
        val error = outcome?.exceptionOrNull()
        when {
            state.interrupted -> {
                state.interrupted = false
                linkMessage("Nu am putut confirma rezultatul. Verifică mesajele înainte de a încerca din nou.")
            }
            error != null -> linkMessage((error as? ApiError)?.explanation
                ?: "Nu am putut confirma rezultatul. Verifică internetul și încearcă din nou.")
            outcome != null -> {
                state.resent = false
                refreshRequestPage(state)
            }
        }
    }
}
