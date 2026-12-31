package ro.sarbato.mobile

import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import org.json.JSONObject
import java.util.UUID

/** An in-flight POST survives a configuration change, without retaining its old Activity. */
internal class RegistrationState(saved: Bundle?) {
    var role = saved?.getInt("role") ?: 0
    var roleToVerify = saved?.getInt("verifyRole", role) ?: role
    var emailToVerify = saved?.getString("verifyEmail")
    var retryAt = saved?.getLong("registrationRetryAt") ?: 0L
    var pending = false
        private set
    private var result: Result<Unit>? = null
    private var listener: ((Result<Unit>) -> Unit)? = null

    fun attach(onResult: (Result<Unit>) -> Unit) {
        listener = onResult
        deliver()
    }

    fun detach() {
        listener = null
    }

    private fun deliver() {
        val outcome = result ?: return
        val receive = listener ?: return
        result = null
        pending = false
        receive(outcome)
    }

    fun submit(api: SarbatoApi, data: JSONObject) {
        if (pending) return
        pending = true
        val main = Handler(Looper.getMainLooper())
        Thread({
            val outcome = runCatching {
                val response = api.postAuth("registrations", data)
                UUID.fromString(response.getString("userId"))
                check(response.getBoolean("emailVerificationRequired"))
            }
            val error = outcome.exceptionOrNull() as? ApiError
            // Count from receipt, even when the form is temporarily in the background.
            val retryDeadline = if (error?.status == 429) {
                val now = SystemClock.elapsedRealtime()
                val seconds = (error.retryAfterSeconds ?: 60L).coerceIn(0L, (Long.MAX_VALUE - now) / 1000)
                now + seconds * 1000
            } else 0L
            main.post {
                retryAt = retryDeadline
                result = outcome
                deliver()
            }
        }, "sarbato-registration").start()
    }
}
