package ro.sarbato.mobile

import android.content.Intent
import android.view.WindowInsets

/** A remembered identity is a label, never a substitute for re-reading /me and /workspaces. */
internal fun EntryActivity.reconnect(state: LoginState, identity: SessionIdentity) {
    fun switchAccount() {
        if (state.pending != null) return
        state.pendingForm = null
        maskPasswords(clear = true)
        // An account opened in another task must not be attached to this one.
        startActivity(Intent(this, EntryActivity::class.java)
            .putExtra("screen", Destination.LOGIN.name)
            .putExtra(EXPIRED_RECOVERY, true))
        finish()
    }
    val form = expiredSessionForm(identity, back = {
        if (state.pending == null) {
            state.pendingForm = null
            finish()
        }
    }, switch = ::switchAccount, edited = { state.reconnectError = null }) { secret ->
        if (state.pending == null && !state.api.hasOtherSession()) {
            maskPasswords()
            window.insetsController?.hide(WindowInsets.Type.ime())
            state.email = identity.email
            state.reconnectError = null
            state.submit(LoginAction.LOGIN, secret)
        } else if (state.pending == null) switchAccount()
    }

    observeLogin update@{
        if (isFinishing || isDestroyed) return@update
        val result = state.consume()
        if (state.expired == null) {
            refreshLogin(state)
            return@update
        }
        if (state.pending == null && state.api.hasOtherSession()) {
            switchAccount()
            return@update
        }
        if (state.pending == LoginAction.RESTORE) maskPasswords(clear = true)
        form.busy(state.pending != null)
        val failure = result?.exceptionOrNull()
        if (failure != null || state.interrupted) {
            state.interrupted = false
            state.reconnectError = (failure as? ApiError)?.explanation
                ?: "Nu am putut confirma rezultatul. Verifică internetul și încearcă din nou."
        }
        form.error(state.reconnectError)
    }
}
