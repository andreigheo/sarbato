package ro.sarbato.mobile

import android.content.Context
import android.content.Intent
import android.os.Handler
import android.os.Looper
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.CheckBox
import android.widget.TextView
import java.security.MessageDigest

internal const val EXCHANGED_ID = "exchangedLocalId"
internal const val EXCHANGED_REMEMBER = "exchangedRemember"

/** A one-use link remains in RAM until explicit confirmation. No URL is forwarded. */
internal class MagicExchange private constructor(context: Context, private var token: String?) {
    companion object {
        private val origin = if (BuildConfig.BUILD_TYPE == "localQa")
            "http://127.0.0.1:3000" else "https://sarbato.space"
        private val prefix = "$origin/magic-link?token="
        // Main thread only. Keep no token or Activity here, and no history after handoff.
        private val inFlight = mutableSetOf<List<Byte>>()

        fun accepts(value: String): Boolean =
            BuildConfig.FEATURE_MAGIC_LINK_ENABLED && value.length == prefix.length + 43 &&
                value.startsWith(prefix) && value.substring(prefix.length).matches(Regex("[a-zA-Z0-9_-]{43}"))

        fun from(value: String, context: Context): MagicExchange? =
            if (accepts(value)) MagicExchange(context, value.substring(prefix.length)) else null
    }

    private val store = SessionStore(context)
    private val revision = store.revision()
    private val api = SarbatoApi(store)
    var remember = false
    var notice: String? = null
        private set
    var busy = false
        private set
    var expired = false
        private set
    var render: (() -> Unit)? = null
        set(value) {
            field = value
            value?.invoke()
        }
    @Volatile private var released = false
    private var claim: List<Byte>? = null
    private var success = false
    val enabled get() = !busy && token != null

    private fun releaseClaim() {
        claim?.let { inFlight.remove(it) }
        claim = null
    }

    fun submit() {
        val key = token ?: return
        if (!enabled || released) return
        val fingerprint = MessageDigest.getInstance("SHA-256").digest(key.toByteArray()).asList()
        if (!inFlight.add(fingerprint)) {
            notice = "Ai deschis deja acest link. Revino la prima fereastră pentru a continua."
            render?.invoke()
            return
        }
        claim = fingerprint
        notice = null
        val persist = remember
        busy = true
        render?.invoke()
        val main = Handler(Looper.getMainLooper())
        Thread({
            val result = runCatching { api.exchangeLink(key, persist, revision) }
            if (released) api.forgetAccount()
            main.post {
                busy = false
                token = null
                if (released) {
                    releaseClaim()
                    return@post
                }
                val problem = result.exceptionOrNull() as? ApiError
                success = result.isSuccess && api.accountId != null
                expired = problem?.status == 410 && problem.code == "TOKEN_EXPIRED"
                if (!success) releaseClaim()
                notice = when {
                    success || expired -> null
                    problem?.status == 400 || problem?.status == 410 ->
                        "Linkul nu este valid sau a expirat. Cere un email nou."
                    problem != null -> problem.explanation
                    else -> "Nu am putut confirma conectarea. Verifică internetul și cere un link nou."
                }
                render?.invoke()
            }
        }, "sarbato-magic").start()
    }

    fun release() {
        released = true
        render = null
        token = null
        // The worker may publish the session on either side of this callback.
        // Keep the claim until the request actually ends, even if its owner closes.
        if (busy || success) api.forgetAccount()
        success = false
        if (!busy) releaseClaim()
    }

    fun transferSession(launch: (String) -> Unit): Boolean {
        if (!success) return false
        try {
            val id = api.accountId
            if (id == null) {
                notice = "Sesiunea s-a schimbat. Conectează-te din nou."
                return false
            }
            launch(id)
            return true
        } catch (_: RuntimeException) {
            api.forgetAccount()
            notice = "Nu am putut deschide contul. Cere un link nou."
            return false
        } finally {
            success = false
            releaseClaim()
        }
    }
}

internal fun EntryUi.magicConfirmation(state: MagicExchange, leave: () -> Unit): () -> Unit {
    fun TextView.sp(size: Int) = setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(size))
    add(text("Conectare fără parolă", 55, 760, true).apply {
        sp(55)
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, px(440), top = gap(52))
    add(text("Continuă doar dacă ai cerut acest link și l-ai primit la adresa ta de email.", 24, 500)
        .apply { sp(24); gravity = Gravity.START }, px(440), top = gap(30))
    val remember = CheckBox(activity).apply {
        style(this, 22, 500, false, INK)
        sp(22)
        buttonTintList = null
        buttonDrawable = consentMark()
        setPadding(gap(16), 0, 0, 0)
        text = "Ține-mă conectat"
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        minHeight = minTouch
        isChecked = state.remember
        setOnCheckedChangeListener { _, checked -> state.remember = checked }
    }
    add(remember, px(440), top = gap(32))
    val confirm = action("Conectează-te") { state.submit() }.apply { sp(25) }
    add(confirm, px(440), top = gap(26))
    val message = text("", 22, 500).apply {
        sp(22)
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    }
    add(message, px(440), top = gap(20))
    val back = action("Înapoi", false, true, leave).apply { sp(22) }
    add(back, px(440), top = gap(20))
    return update@{
        if (activity.isFinishing || activity.isDestroyed) return@update
        val transferred = state.transferSession { id ->
            // Build our own back stack. Logout must not restore a previous account or email form.
            activity.startActivities(arrayOf(
                Intent(activity, LaunchActivity::class.java)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK),
                Intent(activity, EntryActivity::class.java).putExtra("screen", Destination.LOGIN.name)
                    .putExtra(EXCHANGED_ID, id).putExtra(EXCHANGED_REMEMBER, state.remember)
            ))
        }
        if (transferred) {
            activity.finish()
            return@update
        }
        remember.isEnabled = state.enabled
        confirm.isEnabled = state.enabled
        back.isEnabled = !state.busy
        confirm.text = if (state.busy) "Se verifică…" else "Conectează-te"
        message.text = state.notice
        message.visibility = if (state.notice == null) View.GONE else View.VISIBLE
        if (state.notice != null) message.post {
            val target = message.bottom - scroll.height + px(12)
            if (target > scroll.scrollY) scroll.smoothScrollTo(0, target)
        }
    }
}
