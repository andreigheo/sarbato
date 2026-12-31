package ro.sarbato.mobile

import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.ViewConfiguration
import java.net.ConnectException
import java.net.UnknownHostException

/** Restore the address, timing and operation status. Never save a code or link token. */
internal class VerificationState(saved: Bundle?) {
    private companion object {
        const val EXPIRED_LINK = "Linkul a expirat. Cere un email nou."
        const val INVALID_LINK = "Linkul nu este valid sau a expirat. Cere un email nou."
        const val RESENT = "Dacă adresa este eligibilă, vei primi un cod nou."
        const val CONFIRM_UNCERTAIN =
            "Nu am putut verifica rezultatul. Încearcă să te conectezi sau introdu codul din nou."
        const val RESEND_UNCERTAIN =
            "Nu am putut confirma retrimiterea. Verifică mesajele înainte de a cere alt cod."
    }

    var address = saved?.getString("verificationAddress")
        private set
    // A new address starts a fresh issuance cooldown, but not a fresh HTTP rate limit.
    private var issuedUntil = saved?.getLong("resendAt") ?: 0L
    private var limitedUntil = saved?.getLong("resendLimitAt") ?: 0L
    val retryAt get() = maxOf(issuedUntil, limitedUntil)
    var verifyAt = saved?.getLong("checkAt") ?: 0L
        private set
    var pending = false
        private set
    private var operation: String? = null
    private var rejectedLinkStatus = saved?.getInt("rejectedLinkStatus") ?: 0
    val needsNewLink get() = rejectedLinkStatus != 0
    // The primary action changes under the user's finger after a rejected link.
    var enableResendAt = 0L
        private set
    var notice: String? = when (saved?.getString("verificationInFlight")) {
        "resend" -> RESEND_UNCERTAIN
        "confirm" -> CONFIRM_UNCERTAIN
        "link" -> "Nu am putut verifica rezultatul. Încearcă să te conectezi sau deschide din nou linkul."
        else -> when {
            maxOf(limitedUntil, verifyAt) > SystemClock.elapsedRealtime() ->
                ApiError("", 429).explanation
            !needsNewLink -> null
            saved?.getBoolean("replacementSent") == true -> RESENT
            rejectedLinkStatus == 410 -> EXPIRED_LINK
            else -> INVALID_LINK
        }
    }
        private set
    val resending get() = operation == "resend"
    var codeError: String? = null
        private set
    val invalidCode get() = codeError != null
    private var codeErrorShown = false
    var resent = saved?.getBoolean("replacementSent") == true
        private set
    private var verified = false
    private var listener: (() -> Unit)? = null

    fun save(out: Bundle, showing: Boolean) {
        out.putString("verificationAddress", address)
        out.putBoolean("verifying", showing)
        out.putLong("resendAt", issuedUntil)
        out.putLong("resendLimitAt", limitedUntil)
        out.putLong("checkAt", verifyAt)
        out.putString("verificationInFlight", operation)
        out.putInt("rejectedLinkStatus", rejectedLinkStatus)
        out.putBoolean("replacementSent", needsNewLink && resent)
    }

    fun open(email: String, issued: Boolean = false) {
        if (email != address) {
            rejectedLinkStatus = 0
            issuedUntil = 0
            clearNotice()
            verified = false
        }
        address = email
        if (issued) issuedUntil = SystemClock.elapsedRealtime() + 60_000
    }

    fun clearNotice() {
        notice = null
        codeError = null
        resent = false
    }

    /** Rotation discards the digits. Still announce a reply received during recreation. */
    fun presentCodeError(hasDigits: Boolean) {
        val message = codeError ?: return
        if (hasDigits) {
            codeErrorShown = true
        } else {
            if (!codeErrorShown && notice == null) notice = message
            codeError = null
        }
    }

    fun retry() {
        if (pending || !invalidCode) return
        clearNotice()
        listener?.invoke()
    }

    fun attach(onChange: (() -> Unit)?) {
        listener = onChange
        listener?.invoke()
    }

    fun detach(onChange: (() -> Unit)?) {
        if (listener === onChange) listener = null
    }

    fun consumeSuccess(): Boolean {
        if (!verified) return false
        verified = false
        return true
    }

    fun submit(api: SarbatoApi, code: String?, token: String? = null) {
        val email = address ?: return
        val resend = code == null && token == null
        if (needsNewLink && !resend) return
        val deadline = if (resend) maxOf(retryAt, enableResendAt) else verifyAt
        if (pending || SystemClock.elapsedRealtime() < deadline) return
        if (code != null && !code.matches(Regex("[0-9]{6}"))) return
        pending = true
        operation = when {
            resend -> "resend"
            token != null -> "link"
            else -> "confirm"
        }
        notice = null
        resent = false
        if (!resend) {
            codeError = null
            codeErrorShown = false
        }
        listener?.invoke()
        val main = Handler(Looper.getMainLooper())
        Thread({
            val failure = runCatching {
                if (resend) {
                    check(api.postAuth("email-verification-requests", body("email" to email)).getBoolean("accepted"))
                } else {
                    val credential = if (token != null) "token" to token else "code" to requireNotNull(code)
                    check(api.postAuth("email-verifications", body("email" to email, credential)).getBoolean("verified"))
                }
            }.exceptionOrNull()
            main.post {
                pending = false
                operation = null
                val now = SystemClock.elapsedRealtime()
                notice = when {
                    failure is ApiError && failure.status == 429 -> {
                        val seconds = (failure.retryAfterSeconds ?: 60L).coerceIn(1L, (Long.MAX_VALUE - now) / 1000)
                        if (resend) limitedUntil = now + seconds * 1000 else verifyAt = now + seconds * 1000
                        failure.explanation
                    }
                    failure is ApiError && token != null &&
                        ((failure.status == 410 && failure.code == "TOKEN_EXPIRED") ||
                        (failure.status == 400 && failure.code == "TOKEN_INVALID")) -> {
                        rejectedLinkStatus = failure.status
                        enableResendAt = now + ViewConfiguration.getDoubleTapTimeout()
                        if (failure.status == 410) EXPIRED_LINK else INVALID_LINK
                    }
                    failure is ApiError && code != null && failure.status == 400 &&
                        failure.code == "TOKEN_INVALID" -> {
                        codeError = "Codul nu este valid. Verifică cele 6 cifre."
                        null
                    }
                    failure is ApiError && code != null && failure.status == 410 &&
                        failure.code == "TOKEN_EXPIRED" -> {
                        codeError = "Codul a expirat. Cere un cod nou."
                        null
                    }
                    failure is ApiError && failure.status > 0 -> failure.explanation
                    failure != null && resend -> RESEND_UNCERTAIN
                    failure != null && code != null && failure !is ConnectException &&
                        failure !is UnknownHostException -> CONFIRM_UNCERTAIN
                    failure != null -> "Verifică internetul și încearcă din nou."
                    resend -> {
                        codeError = null
                        resent = true
                        issuedUntil = now + 60_000
                        RESENT
                    }
                    else -> {
                        verified = true
                        null
                    }
                }
                listener?.invoke()
            }
        }, "sarbato-verification").start()
    }
}
