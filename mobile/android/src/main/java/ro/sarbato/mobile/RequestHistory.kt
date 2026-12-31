package ro.sarbato.mobile

import android.os.Bundle
import android.os.SystemClock
import android.util.Base64
import java.security.MessageDigest

internal const val REQUEST_HISTORY = "requestHistory"

/** Short-lived client cooldowns. Only NestJS can confirm delivery eligibility and expiry. */
internal class RequestHistory(saved: Bundle?) {
    private val windows = saved?.let { Bundle(it) } ?: Bundle()

    // Returning to the sign-in form must not leave a list of typed recipients in its state.
    private fun key(action: LoginAction, email: String): String {
        val name = action.name + "/" + email.trim().lowercase()
        val digest = MessageDigest.getInstance("SHA-256").digest(name.toByteArray())
        return Base64.encodeToString(digest, Base64.NO_WRAP)
    }

    private fun window(action: LoginAction, email: String) = windows.getBundle(key(action, email))

    fun lifetime(action: LoginAction, email: String): Long {
        val remaining = (window(action, email)?.getLong("expires") ?: 0L) - SystemClock.elapsedRealtime()
        val duration = if (action == LoginAction.LINK) BuildConfig.MAGIC_WAIT_MS else 1_800_000L
        return if (remaining in 1..duration) remaining else 0L
    }

    fun waitSeconds(action: LoginAction, email: String): Long {
        val remaining = (window(action, email)?.getLong("ready") ?: 0L) - SystemClock.elapsedRealtime()
        return if (remaining in 1..60_000L) (remaining + 999) / 1000 else 0L
    }

    fun uncertain(action: LoginAction, email: String) = window(action, email)?.getBoolean("uncertain") == true

    fun record(action: LoginAction, email: String, at: Long, uncertain: Boolean) {
        val duration = if (action == LoginAction.LINK) BuildConfig.MAGIC_WAIT_MS else 1_800_000L
        val pause = if (uncertain) 60_000L else minOf(60_000L, duration)
        val expiry = if (uncertain) window(action, email)?.getLong("expires") ?: 0L else at + duration
        windows.putBundle(key(action, email), Bundle().apply {
            putLong("ready", at + pause)
            putLong("expires", expiry)
            putBoolean("uncertain", uncertain)
        })
    }

    fun snapshot(): Bundle {
        val now = SystemClock.elapsedRealtime()
        for (id in windows.keySet().toList()) {
            val window = windows.getBundle(id) ?: continue
            if (window.getLong("ready") <= now && window.getLong("expires") <= now) windows.remove(id)
        }
        return Bundle(windows)
    }
}
