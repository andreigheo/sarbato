package ro.sarbato.mobile

import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.ClipboardManager
import android.util.TypedValue
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import android.view.Gravity

internal fun EntryActivity.linkSent(state: LoginState, address: String, request: LoginAction) = with(ui) {
    val reset = request == LoginAction.RESET
    val large = resources.configuration.fontScale > 1.15f
    fun TextView.sp(size: Int) = setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(size))
    fun space(weight: Float) = content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(0, 0, weight))
    scroll.isFocusable = false
    scroll.accessibilityPaneTitle = "Verifică emailul"
    // Reserve room for the wrapped address and the extra paste action on M030.
    val artHeight = (height - px(if (reset) 695 else 655)).coerceIn(
        gap(if (reset) 138 else 145), gap(if (reset) 360 else 400))
    val envelope = if (reset) R.drawable.reset_envelope else R.drawable.magic_envelope
    space(.15f)
    add(art(envelope), gap(if (reset) 492 else 460),
        if (large) minOf(artHeight, height / 6) else artHeight,
        top = if (reset) gap(if (large) 12 else 31) else 0)
    space(.27f)
    val title = text("Verifică emailul", 63, 795, true).apply {
        sp(if (large) 55 else 63)
        letterSpacing = if (reset) -.014f else -.010f
        translationX = if (reset) px(3).toFloat() else unit
        if (reset) translationY = unit
        isAccessibilityHeading = true
        val longest = paint.measureText("emailul")
        if (longest > px(460)) setTextSize(TypedValue.COMPLEX_UNIT_PX, textSize * px(460) / longest)
        setLineSpacing(textSize - lineHeight, 1f)
    }
    add(title, px(470), top = gap(if (reset && !large) -15 else 5))
    space(.15f)
    // Give the address its own line at large font sizes. Longer addresses still wrap.
    val separator = if (large) "\n" else " "
    val purpose = if (reset) "de resetare" else "valabil 15 minute"
    val explanation = text("Dacă există un cont pentru${separator}$address, vei primi un link $purpose.", 26, 510).apply {
        sp(26)
        breakStrategy = android.text.Layout.BREAK_STRATEGY_BALANCED
        textScaleX = .997f
        if (reset) translationX = px(2).toFloat()
        if (!large) setLineSpacing(textSize * 35 / 26 - lineHeight, 1f)
    }
    add(explanation, px(if (large) 456 else 326), top = gap(if (reset) 16 else 18))
    if (reset) {
        val duration = LinearLayout(activity).apply {
            gravity = Gravity.CENTER
            isBaselineAligned = false
            addView(art(R.drawable.reset_clock), LinearLayout.LayoutParams(iconPx(42), iconPx(42)))
            val label = text("Linkul este valabil 30 de minute.", 24, 500).apply {
                sp(24)
                textScaleX = .95f
                gravity = Gravity.START
            }
            addView(label, LinearLayout.LayoutParams(-2, -2).apply { marginStart = px(17) })
            translationX = px(3).toFloat()
        }
        add(duration, px(450), top = gap(if (large) 22 else 45))
    }
    space(.33f)
    val inbox = action("Deschide emailul") {
        try {
            startActivity(Intent.makeMainSelectorActivity(Intent.ACTION_MAIN, Intent.CATEGORY_APP_EMAIL)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (_: ActivityNotFoundException) {
            linkMessage("Nu am găsit o aplicație de email. Deschide mesajul pe alt dispozitiv.")
        } catch (_: SecurityException) {
            linkMessage("Accesul la aplicația de email este restricționat. Poți folosi alt dispozitiv.")
        }
    }.apply {
        sp(31)
        textScaleX = if (reset) .93f else .94f
        if (reset) translationX = px(1).toFloat()
        minHeight = controlHeight(if (reset) 82 else 74)
        setPadding(px(2), 0, 0, px(6))
    }
    add(inbox, px(if (reset) 440 else 442), top = gap(if (reset && !large) 63 else 21))
    val paste = if (reset) null else action("Lipește linkul", primary = false) {
        // Read plain text only on a deliberate tap. Never dereference a clipboard URI.
        val link = try {
            activity.getSystemService(ClipboardManager::class.java).primaryClip
                ?.takeIf { it.itemCount == 1 }?.getItemAt(0)?.text
                ?.takeIf { it.length <= 2048 }?.toString()?.trim()
        } catch (_: SecurityException) {
            null
        }
        if (link == null || !MagicExchange.accepts(link)) {
            linkMessage("Copiază linkul de conectare din email, apoi apasă din nou «Lipește linkul».")
        } else {
            // The same explicit confirmation as sharing from the email app.
            startActivity(Intent(activity, VerificationLinkActivity::class.java).apply {
                action = Intent.ACTION_SEND
                type = "text/plain"
                putExtra(Intent.EXTRA_TEXT, link)
                addFlags(Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS)
            })
        }
    }.apply {
        sp(26)
        minHeight = controlHeight(65)
        minimumHeight = minHeight
        setPadding(px(4), 0, px(4), px(4))
    }
    if (paste != null) add(paste, px(442), top = gap(9))
    val resend = action("Retrimite linkul", primary = false, link = true) {
        val wait = state.linkWaitSeconds()
        if (wait > 0) linkMessage("Poți retrimite linkul peste $wait s.", transient = true)
        else state.submit(request)
    }.apply {
        sp(26)
        textScaleX = if (reset) .945f else .98f
        translationX = unit
        if (reset) {
            fontVariationSettings = "'wght' 600"
            setPadding(0, px(2), 0, 0)
        }
    }
    add(resend, px(442), top = gap(if (reset) 23 else 6))
    val change = if (reset) null else action("Schimbă adresa", primary = false, link = true) {
        changeLinkAddress()
    }.apply { sp(26); textScaleX = .98f; translationX = unit }
    if (change != null) add(change, px(442), top = gap(7))
    val notice = text("Am primit cererea. Verifică emailul.", 21, 500).apply {
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        visibility = View.GONE
    }
    add(notice, px(442), top = gap(6))
    space(.10f)
    // Re-evaluate the monotonic deadline on foreground, including after device sleep.
    val waitingPage = this
    val expire = Runnable {
        if (!isFinishing && !isDestroyed && ui === waitingPage &&
            state.pending == null && state.linkLifetime() == 0L) refreshRequestPage(state)
    }
    scroll.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
        override fun onViewAttachedToWindow(view: View) = Unit
        override fun onViewDetachedFromWindow(view: View) { view.removeCallbacks(expire) }
    })
    observeLogin update@{
        if (isFinishing || isDestroyed) return@update
        val result = state.consume()
        if (!reset && !state.offerMagicLink) {
            passwordLogin(state)
            return@update
        }
        scroll.removeCallbacks(expire)
        val ready = state.pending == null
        if (!reset && ready) scroll.postDelayed(expire, state.linkLifetime())
        for (control in listOfNotNull(inbox, paste, resend, change)) control.isEnabled = ready
        resend.text = if (ready) "Retrimite linkul" else "Se retrimite…"
        notice.visibility = if (state.resent && ready) View.VISIBLE else View.GONE
        val error = result?.exceptionOrNull()
        when {
            state.interrupted -> {
                state.interrupted = false
                linkMessage("Nu am putut confirma rezultatul. Verifică mesajele înainte de a încerca din nou.")
            }
            error != null -> linkMessage((error as? ApiError)?.explanation
                ?: "Nu am putut confirma rezultatul. Verifică internetul și încearcă din nou.")
            result != null -> {
                notice.post { scroll.smoothScrollTo(0, notice.bottom + px(12) - scroll.height) }
            }
        }
    }
}
