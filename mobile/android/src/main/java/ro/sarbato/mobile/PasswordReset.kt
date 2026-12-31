package ro.sarbato.mobile

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import java.security.MessageDigest
import java.util.WeakHashMap

/** The worker issues a single-use link. Only a POST with a new password can validate it. */
internal class PasswordReset private constructor(context: Context, private var token: String?) {
    enum class Page { FORM, CHANGED, INVALID, EXPIRED, INTERRUPTED }

    companion object {
        private val origin = if (BuildConfig.BUILD_TYPE == "localQa")
            "http://127.0.0.1:3000" else "https://sarbato.space"
        private val prefix = "$origin/reset-password?token="
        private val inFlight = mutableSetOf<List<Byte>>()
        // Android can create a separate task for each opening of the same email.
        // Only currently open forms participate. Never keep a draft or a link alive here.
        private val forms = WeakHashMap<PasswordReset, Unit>()
        // The API throttles this operation. Reopening the link in another
        // window in the same process does not start a new quota.
        private var retryAt = 0L

        fun from(value: String, context: Context): PasswordReset? {
            if (value.length != prefix.length + 43 || !value.startsWith(prefix)) return null
            val key = value.substring(prefix.length)
            if (!key.matches(Regex("[a-zA-Z0-9_-]{43}"))) return null
            return PasswordReset(context, key).also { forms[it] = Unit }
        }

        // Do not recover the token from the launch Intent after a process restart.
        fun restored(context: Context, page: String) = PasswordReset(context, null).apply {
            this.page = Page.entries.firstOrNull { it != Page.FORM && it.name == page } ?: Page.INTERRUPTED
        }
    }

    private val api = SarbatoApi(SessionStore(context))
    var page = Page.FORM
        private set
    var busy = false
        private set
    private var problem: String? = null
    val waitSeconds get() = (retryAt - SystemClock.elapsedRealtime() + 999).coerceAtLeast(0L) / 1000
    val notice get() = if (waitSeconds > 0) ApiError("RATE_LIMITED", 429).explanation else problem
    var render: (() -> Unit)? = null
        set(value) {
            field = value
            value?.invoke()
        }

    fun submit(password: String) {
        val key = token ?: return
        if (busy || !PasswordCriteria(password).valid) return
        if (waitSeconds > 0) {
            render?.invoke()
            return
        }
        val id = MessageDigest.getInstance("SHA-256").digest(key.toByteArray()).asList()
        if (!inFlight.add(id)) {
            problem = "Salvarea este în curs în altă fereastră."
            render?.invoke()
            return
        }
        problem = null
        busy = true
        render?.invoke()
        val main = Handler(Looper.getMainLooper())
        Thread({
            val result = runCatching {
                val data = api.postAuth("password-resets", body("token" to key, "password" to password))
                check(data.getBoolean("reset"))
            }
            main.post {
                inFlight.remove(id)
                busy = false
                val error = result.exceptionOrNull() as? ApiError
                when {
                    result.isSuccess -> page = Page.CHANGED
                    error?.code == "TOKEN_EXPIRED" -> page = Page.EXPIRED
                    error?.code == "TOKEN_INVALID" -> page = Page.INVALID
                    error?.status == 429 -> {
                        retryAt = SystemClock.elapsedRealtime() + (error.retryAfterSeconds ?: 60L)
                            .coerceIn(1L, 60L) * 1000
                    }
                    error != null && error.status in 400..499 -> problem = error.explanation
                    else -> problem = "Nu am putut confirma schimbarea parolei. Verifică emailul înainte de a încerca din nou."
                }
                if (page != Page.FORM) {
                    // A second draft cannot be used after the server consumes or rejects the link.
                    // Only the window that submitted the new password can claim success.
                    val affected = forms.keys.filter { it !== this && it.token == key }
                    for (form in affected) {
                        form.complete(if (page == Page.CHANGED) Page.INVALID else page)
                        form.render?.invoke()
                    }
                    complete(page)
                }
                render?.invoke()
            }
        }, "sarbato-password-reset").start()
    }

    private fun complete(result: Page) {
        forms.remove(this)
        token = null
        page = result
    }

    fun release() {
        forms.remove(this)
        render = null
        token = null
    }
}
