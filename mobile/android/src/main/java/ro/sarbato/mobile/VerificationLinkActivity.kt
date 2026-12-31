package ro.sarbato.mobile

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.widget.FrameLayout
import android.widget.TextView
import android.widget.Toast
import java.security.MessageDigest

/** Accept the worker's link, never an arbitrary API URL or a redirect target. */
private class VerificationLink(val email: String, val token: String)

/** Reopening the same email during a request or cooldown must not start a parallel flow.
 *  Keep only the fingerprint and UI state in this process. A new link has its own state. */
private object RecentVerificationLinks {
    private val states = mutableMapOf<List<Byte>, VerificationState>()
    private val main = Handler(Looper.getMainLooper())

    private fun key(link: VerificationLink) = MessageDigest.getInstance("SHA-256")
        .digest("${link.email}\n${link.token}".toByteArray()).asList()

    fun open(link: VerificationLink?, saved: Bundle?) =
        link?.let { states[key(it)] } ?: VerificationState(saved)

    fun track(link: VerificationLink, state: VerificationState): Boolean {
        val id = key(link)
        val previous = states[id]
        if (previous != null) return previous === state
        states[id] = state
        main.postDelayed(object : Runnable {
            override fun run() {
                val remaining = maxOf(state.verifyAt, state.retryAt) - SystemClock.elapsedRealtime()
                if (state.pending || remaining > 0) main.postDelayed(this, remaining.coerceIn(1000L, 60000L))
                else states.remove(id)
            }
        }, 60000L)
        return true
    }
}

private fun parseVerificationLink(value: String): VerificationLink? {
    if (value.length !in 1..2048 || value.any { it.isWhitespace() || it.isISOControl() }) return null
    val uri = Uri.parse(value)
    val issuedOrigin = if (BuildConfig.BUILD_TYPE == "localQa")
        uri.scheme == "http" && uri.encodedAuthority == "127.0.0.1:3000"
    else uri.scheme == "https" && uri.encodedAuthority == "sarbato.space"
    if (!issuedOrigin || uri.encodedPath != "/verify-email" || uri.fragment != null ||
        uri.queryParameterNames != setOf("email", "token")) return null
    val address = uri.getQueryParameters("email").singleOrNull() ?: return null
    val token = uri.getQueryParameters("token").singleOrNull() ?: return null
    if (!isRegistrationEmail(address) || address != address.trim() ||
        !token.matches(Regex("[a-zA-Z0-9_-]{43}"))) return null
    return VerificationLink(address.lowercase(), token)
}

/** The link alone never confirms an address. Show the recipient and require a tap. */
class VerificationLinkActivity : Activity() {
    private class Pending(
        val link: VerificationLink?,
        val state: VerificationState,
        val magic: MagicExchange?,
        val reset: PasswordReset? = null,
        val magicInterrupted: Boolean = false,
        private val restoredExpired: Boolean = false
    ) {
        val magicExpired get() = restoredExpired || magic?.expired == true
    }
    private lateinit var pending: Pending
    private var render: (() -> Unit)? = null
    private var started = false
    private var maskReset: ((Boolean) -> Unit)? = null

    override fun onRetainNonConfigurationInstance(): Any = pending

    private fun leave() {
        if (pending.state.pending || pending.magic?.busy == true || pending.reset?.busy == true) {
            Toast.makeText(this, "Verificarea este în curs. Așteaptă răspunsul.", Toast.LENGTH_SHORT).show()
        } else finish()
    }

    @Deprecated("Compatibility with Android 11 and 12")
    override fun onBackPressed() = leave()

    override fun onSaveInstanceState(outState: Bundle) {
        when {
            pending.reset != null -> outState.putString("resetPage", pending.reset?.page?.name)
            pending.magicExpired -> outState.putBoolean("magicExpired", true)
            pending.magic != null || pending.magicInterrupted -> outState.putBoolean("magicOpened", true)
            else -> pending.state.save(outState, showing = true)
        }
        super.onSaveInstanceState(outState)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        var invitation: InviteLink? = null
        pending = lastNonConfigurationInstance as? Pending ?: run {
            // Only a retained instance can continue an exchange. Never reread a restored Intent.
            savedInstanceState?.getString("resetPage")?.let {
                return@run Pending(null, VerificationState(null), null, PasswordReset.restored(applicationContext, it))
            }
            if (savedInstanceState?.getBoolean("magicExpired") == true) {
                return@run Pending(null, VerificationState(null), null, restoredExpired = true)
            }
            if (savedInstanceState?.getBoolean("magicOpened") == true) {
                return@run Pending(null, VerificationState(null), null, magicInterrupted = true)
            }
            val value = runCatching {
                when (intent.action) {
                    Intent.ACTION_SEND -> intent.getCharSequenceExtra(Intent.EXTRA_TEXT)?.toString()
                        ?.takeIf { intent.type == "text/plain" }
                    Intent.ACTION_VIEW -> intent.dataString
                    else -> null
                }
            }.getOrNull()
            if (savedInstanceState == null) invitation = value?.let(InviteLink::parse)
            val link = value?.let(::parseVerificationLink)
            val magic = value?.let { MagicExchange.from(it, applicationContext) }
            val reset = value?.let { PasswordReset.from(it, applicationContext) }
            Pending(link, RecentVerificationLinks.open(link, savedInstanceState), magic, reset)
        }
        // Never forward the source Intent or copy the token into saved state.
        intent = Intent()
        invitation?.let {
            launchInvite(it)
            finish()
            return
        }
        if (android.os.Build.VERSION.SDK_INT >= 33) {
            onBackInvokedDispatcher.registerOnBackInvokedCallback(
                android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT
            ) { leave() }
        }
        val root = FrameLayout(this).apply {
            setBackgroundColor(PAPER)
            setOnApplyWindowInsetsListener { view, insets ->
                val safe = insets.getInsets(WindowInsets.Type.displayCutout() or WindowInsets.Type.navigationBars()
                    or WindowInsets.Type.ime())
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
                insets
            }
        }
        setContentView(root)
        window.insetsController?.hide(WindowInsets.Type.statusBars())
        window.isNavigationBarContrastEnforced = false
        root.post {
            if (isFinishing || isDestroyed) return@post
            val reset = pending.reset
            when {
                reset != null -> showReset(root, reset)
                pending.magicExpired -> showExpired(root)
                else -> showPage(root)
            }
        }
    }

    private fun newUi(root: FrameLayout) = EntryUi(this,
        root.width - root.paddingLeft - root.paddingRight, root.height).also {
        root.removeAllViews()
        root.addView(it.scroll)
    }

    private fun showReset(root: FrameLayout, state: PasswordReset) {
        if (state.page != PasswordReset.Page.FORM) {
            state.render = null
            render = null
            maskReset?.invoke(true)
            maskReset = null
            window.insetsController?.hide(WindowInsets.Type.ime())
            newUi(root).passwordResult(state.page, ::leave)
            return
        }
        val form = NewPasswordForm(newUi(root), state, ::leave)
        maskReset = form::mask
        render = {
            if (!isFinishing && !isDestroyed) {
                if (state.page == PasswordReset.Page.FORM) form.update() else showReset(root, state)
            }
        }
        if (started) state.render = render
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus) maskReset?.invoke(false)
    }

    override fun onPause() {
        maskReset?.invoke(false)
        super.onPause()
    }

    private fun showExpired(root: FrameLayout) {
        if (isFinishing || isDestroyed) return
        pending.magic?.render = null
        render = null
        newUi(root).expiredLink(
            address = null,
            back = { finish() },
            renew = { openExpiredLogin(true) },
            password = { openExpiredLogin(false) }
        )
    }

    private fun showPage(root: FrameLayout) = with(newUi(root)) {
        content.setPadding(0, gap(26), 0, gap(30))
        add(art(R.drawable.sarbato_wordmark, "Sarbato"), gap(142), gap(60))
        pending.magic?.let { magic ->
            val confirmation = magicConfirmation(magic, ::leave)
            render = { if (magic.expired) showExpired(root) else confirmation() }
            if (started) magic.render = render
            return@with
        }
        val link = pending.link
        val title = when {
            pending.magicInterrupted -> "Conectarea a fost întreruptă."
            link != null -> "Verifică emailul"
            else -> "Linkul de verificare nu este valid."
        }
        fun TextView.scaled(size: Int) = setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(size))
        val titleSize = if (link != null) 55 else 43
        add(text(title, titleSize, 760, true).apply {
            scaled(titleSize)
            isAccessibilityHeading = true
            gravity = Gravity.START
        }, px(440), top = gap(52))
        if (pending.magicInterrupted) {
            add(text("Redeschide linkul din email. Dacă nu mai este valabil, cere un link nou.", 23, 500)
                .apply { scaled(23) }, px(440), top = gap(30))
        }
        val back = action("Înapoi", false, true) { leave() }.apply { scaled(22) }
        if (link != null) {
            val state = pending.state
            state.open(link.email)
            val instruction = text("", 23, 500).apply { scaled(23) }
            add(instruction, px(440), top = gap(30))
            add(text(link.email, 24, 650).apply { scaled(24) }, px(440), top = gap(20))
            val confirm = action("Confirmă emailul") {
                if (!RecentVerificationLinks.track(link, state)) {
                    Toast.makeText(this@VerificationLinkActivity,
                        "Ai deschis deja acest link. Verifică mesajul cel mai recent.", Toast.LENGTH_LONG).show()
                } else if (!state.pending) {
                    val api = SarbatoApi(SessionStore(applicationContext))
                    if (state.needsNewLink) state.submit(api, null)
                    else state.submit(api, null, link.token)
                }
            }
            confirm.scaled(25)
            add(confirm, px(444), top = gap(48))
            val message = text("", 20, 500).apply { accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
            add(message, px(440), top = gap(20))
            val tick = object : Runnable {
                override fun run() {
                    confirm.removeCallbacks(this)
                    val resend = state.needsNewLink
                    val now = SystemClock.elapsedRealtime()
                    val wait = (if (resend) state.retryAt else state.verifyAt) - now
                    val guard = state.enableResendAt - now
                    val seconds = if (wait > 0) 1 + (wait - 1) / 1000 else 0
                    confirm.isEnabled = !state.pending && wait <= 0 && guard <= 0
                    confirm.text = when {
                        state.resending -> "Se retrimite…"
                        state.pending -> "Se verifică…"
                        wait > 0 && resend -> "Retrimite în $seconds s"
                        wait > 0 -> "Reîncearcă în $seconds s"
                        resend -> "Retrimite mesajul"
                        else -> "Confirmă emailul"
                    }
                    if (!isFinishing && !isDestroyed) {
                        if (wait > 0) confirm.postDelayed(this, minOf(wait, 1000L))
                        else if (guard > 0) confirm.postDelayed(this, guard)
                    }
                }
            }
            render = update@{
                if (isFinishing || isDestroyed) return@update
                if (state.consumeSuccess()) {
                    openConfirmedLogin(link.email)
                } else {
                    instruction.text = if (state.needsNewLink) {
                        "Folosește cel mai recent email pentru această adresă."
                    } else "Confirmă adresa doar dacă ai cerut acest email."
                    back.isEnabled = !state.pending
                    tick.run()
                    message.text = state.notice
                    message.visibility = if (state.notice == null) View.GONE else View.VISIBLE
                    if (state.notice != null) message.post {
                        val target = message.bottom - scroll.height + px(12)
                        if (target > scroll.scrollY) scroll.smoothScrollTo(0, target)
                    }
                }
            }
            if (started) state.attach(render)
        }
        add(back, px(440), top = gap(20))
    }

    override fun onStart() {
        super.onStart()
        started = true
        val magic = pending.magic
        val reset = pending.reset
        if (reset != null) reset.render = render
        else if (magic != null) magic.render = render
        else if (render != null) pending.state.attach(render)
    }

    override fun onDestroy() {
        maskReset?.invoke(true)
        if (!isChangingConfigurations || isFinishing) {
            pending.magic?.release()
            pending.reset?.release()
        }
        super.onDestroy()
    }

    override fun onStop() {
        started = false
        pending.magic?.render = null
        pending.reset?.render = null
        pending.state.detach(render)
        super.onStop()
    }
}
