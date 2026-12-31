package ro.sarbato.mobile

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock

private const val VERIFIED_ADDRESS = "verifiedAddress"
private const val PASSWORD_CHANGED = "passwordChanged"
private const val RESET_OPT_OUT_UNTIL = "resetOptOutUntil"
private const val RESET_LIFETIME = 30 * 60 * 1000L

internal fun Activity.openChangedLogin() {
    if (isFinishing || isDestroyed) return
    // The reset response contains neither a verified address nor a session.
    startActivity(Intent(this, EntryActivity::class.java)
        .putExtra("screen", Destination.LOGIN.name).putExtra(PASSWORD_CHANGED, true))
    finish()
}

internal fun Activity.openConfirmedLogin(email: String) {
    startActivity(Intent(this, EntryActivity::class.java)
        .putExtra("screen", Destination.LOGIN.name).putExtra(VERIFIED_ADDRESS, email)
        .putExtra(INVITE_TICKET, intent.getStringExtra(INVITE_TICKET)))
    finish()
}

internal enum class AccessRestriction { EVENT, TEAM_CHANGED, TASK }

internal enum class LoginAction {
    LOGIN, RESTORE, RESET, LINK, LOGOUT;
    val requestsEmail get() = this == RESET || this == LINK
}

/** In memory only, after a confirmed login or a successful authenticated GET. */
internal class LoginAccount(val access: AccountAccess? = null, val problem: String? = null,
                            val offline: Boolean = false) {
    var selected: WorkspaceSummary? = null
}

internal fun Throwable.temporaryAccessFailure() = when (this) {
    is ApiError -> status in setOf(408, 429, 500, 502, 503, 504)
    is javax.net.ssl.SSLException -> false
    else -> this is java.io.IOException
}

/** Hold a request across rotation, without retaining an editor, password or Activity. */
internal class LoginState(intent: Intent, saved: Bundle?, val api: SarbatoApi, application: Context) {
    val passwordChanged = intent.getBooleanExtra(PASSWORD_CHANGED, false)
    private val recovery by lazy { application.getSharedPreferences("recovery", Context.MODE_PRIVATE) }

    // The email may open in a fresh process. Carry only the device's opt-out
    // through the reset window, never a recipient or a password.
    private fun rememberAfterReset(): Boolean {
        val remaining = recovery.getLong(RESET_OPT_OUT_UNTIL, 0) - System.currentTimeMillis()
        if (remaining in 1..RESET_LIFETIME) return false
        if (recovery.contains(RESET_OPT_OUT_UNTIL)) recovery.edit().remove(RESET_OPT_OUT_UNTIL).apply()
        return true
    }

    private fun recordResetChoice(remember: Boolean) {
        val edit = recovery.edit()
        if (remember) edit.remove(RESET_OPT_OUT_UNTIL)
        else edit.putLong(RESET_OPT_OUT_UNTIL, System.currentTimeMillis() + RESET_LIFETIME)
        edit.apply()
    }
    val confirmed = intent.getStringExtra(VERIFIED_ADDRESS)?.takeIf(::isRegistrationEmail)
    var email = saved?.getString("loginAddress") ?: intent.getStringExtra(REQUEST_ADDRESS) ?: confirmed.orEmpty()
    val exchangedId = intent.getStringExtra(EXCHANGED_ID)
    var remember = saved?.getBoolean("remember", true) ?: if (passwordChanged) rememberAfterReset()
        else intent.getBooleanExtra(EXCHANGED_REMEMBER, true)
    // A runtime 501 applies to all forms sharing the same API in this process.
    // Recheck on a fresh launch, since the service configuration can change.
    private companion object {
        var linkUnavailable = false
    }
    val offerMagicLink get() = BuildConfig.FEATURE_MAGIC_LINK_ENABLED && !linkUnavailable
    var invalidRequestAddress = saved?.getBoolean("invalidRequestAddress") == true
    var invalidCredentials = saved?.getBoolean("invalidCredentials") == true
    // The address editor is inflated after Android restores the view hierarchy.
    var addressSelection = saved?.getIntArray("addressSelection")
    var linkNotice = saved?.getString("linkNotice")
    var linkSentTo = saved?.getString("linkSentTo")
    var resent = saved?.getBoolean("resent") == true
    var requestHistory = RequestHistory(saved?.getBundle(REQUEST_HISTORY) ?: intent.getBundleExtra(REQUEST_HISTORY))
    private val addressAction = when (intent.getStringExtra("screen")) {
        Destination.MAGIC.name -> LoginAction.LINK
        Destination.RESET.name -> LoginAction.RESET
        else -> null
    }
    private var linkRequestAt = saved?.getLong("linkRequestAt") ?: 0L
    val uncertainRenewal get() = requestHistory.uncertain(requireNotNull(addressAction), email)
    fun linkLifetime() = requestHistory.lifetime(requireNotNull(addressAction), email)
    fun linkWaitSeconds() = requestHistory.waitSeconds(requireNotNull(addressAction), email)

    var interrupted = saved?.getBoolean("loginPending") == true
    var pending: LoginAction? = null
        private set
    var account: LoginAccount? = null
        private set
    private var dismissAccount: (() -> Unit)? = null
    private var outcome: Result<AccountAccess?>? = null
    private var listener: (() -> Unit)? = null
    private var requestedWorkspace = if (saved != null) saved.getString("loginWorkspaceId")
        else intent.getStringExtra("workspaceId")
    private var refreshOnReturn = false
    private var restoreGeneration = 0L
    private var lostAccess = false
    var accessRestriction: AccessRestriction? = null
        private set

    // Keep only the warning across configuration changes. Never resume the
    // selected workspace or its editor after a denied operation.
    fun restrictSelection(reason: AccessRestriction) {
        accessRestriction = reason
        requestedWorkspace = null
        account?.selected = null
        pendingForm = null
        studioReturn = null
        newWorkspace = null
        creating = false
    }

    // Display metadata belongs only to the current task. It cannot grant membership.
    private var lastIdentity: SessionIdentity? = null
    var expired: SessionIdentity? = null
        private set
    var reconnectError: String? = null

    init {
        if (interrupted && addressAction != null) {
            requestHistory.record(addressAction, email, linkRequestAt, uncertain = true)
        }
        if (saved?.getBoolean("magicEnabled", true) == false) linkUnavailable = true
        // Only a previously authenticated screen may resume its own saved session.
        // Never attach a different account to a freshly verified address.
        val savedId = saved?.getString("loginSessionId")
        val identity = saved?.getStringArray("loginIdentity")?.takeIf { it.size == 3 }?.let {
            SessionIdentity(it[0], it[1], it[2])
        }
        if ((savedId != null && api.restoreAccount(savedId)) ||
            (saved == null && exchangedId != null && api.attachExchangedAccount(exchangedId))) {
            lastIdentity = identity
            interrupted = false
            account = LoginAccount()
            submit(LoginAction.RESTORE)
        } else if (saved?.getBoolean("loginExpired") == true && !SessionStore(application).hasSession()) {
            expired = identity
        } else if (savedId != null || saved?.getBoolean("loginExpired") == true) {
            requestedWorkspace = null
            email = ""
        }
    }

    fun save(out: Bundle) {
        out.putString("loginAddress", email)
        out.putBoolean("remember", remember)
        out.putBoolean("magicEnabled", offerMagicLink)
        out.putBoolean("invalidRequestAddress", invalidRequestAddress)
        out.putBoolean("invalidCredentials", invalidCredentials)
        out.putIntArray("addressSelection", addressSelection)
        out.putString("linkNotice", linkNotice)
        out.putString("linkSentTo", linkSentTo)
        out.putBoolean("resent", resent)
        out.putBundle(REQUEST_HISTORY, requestHistory.snapshot())
        out.putLong("linkRequestAt", linkRequestAt)
        out.putBoolean("loginPending", pending != null || interrupted)
        if (expired != null || (remember && account != null && pending != LoginAction.LOGOUT)) {
            (expired ?: lastIdentity)?.let {
                out.putStringArray("loginIdentity", arrayOf(it.name, it.email, it.userId))
                out.putBoolean("loginExpired", expired != null)
                out.putString("loginWorkspaceId", requestedWorkspace)
            }
        }
        if (remember && account != null && pending != LoginAction.LOGOUT) {
            api.accountId?.let {
                out.putString("loginSessionId", it)
                out.putString("loginWorkspaceId", requestedWorkspace)
            }
        }
    }

    fun attach(render: (() -> Unit)?) {
        bindAccount(null)
        listener = render
        if (render != null && refreshOnReturn) {
            refreshOnReturn = false
            // A read completed while stopped may already describe a revoked membership.
            if (pending == LoginAction.RESTORE && outcome?.isSuccess == true && api.accountId != null) {
                outcome = null
                pending = null
                // A cold restore has no previous account to display while rechecking.
                account = LoginAccount()
            }
            if (pending == null && account != null && api.accountId != null) {
                submit(LoginAction.RESTORE)
                return
            }
        }
        render?.invoke()
    }

    fun background() {
        // A second HOME may interrupt a membership read started on the first return.
        if (pending == LoginAction.RESTORE) restoreGeneration++
        refreshOnReturn = account?.access != null || pending == LoginAction.RESTORE ||
            pending == LoginAction.LOGIN
    }

    var pendingForm: PendingForm? = null
    var studioReturn: Pair<String, String>? = null
    fun takeStudioReturn(user: String, workspace: String): Boolean {
        val target = studioReturn
        studioReturn = null
        return target == (user to workspace)
    }

    var entryDraft = EventEntryDraft()
    var creating = false
    var newWorkspace: String? = null
    fun created(id: String, configure: Boolean = true) {
        accessRestriction = null
        requestedWorkspace = id
        newWorkspace = if (configure) id else null
        creating = false
        entryDraft = EventEntryDraft()
        submit(LoginAction.RESTORE)
    }

    fun refreshEvents() {
        accessRestriction = null
        requestedWorkspace = null
        newWorkspace = null
        creating = false
        submit(LoginAction.RESTORE)
    }

    fun select(id: String?) {
        pendingForm = null
        studioReturn = null
        val current = account ?: return
        if (pending != null || api.accountId == null) return
        if (id != null && current.access?.workspaces?.none { it.id == id } != false) return
        creating = false
        newWorkspace = null
        accessRestriction = null
        requestedWorkspace = id
        if (id == null) {
            current.selected = null
            listener?.invoke()
        } else {
            // Revalidate membership and permissions by ID. Ordering may change between GETs.
            submit(LoginAction.RESTORE)
        }
    }

    fun disableMagicLink() {
        linkUnavailable = true
        listener?.invoke()
    }

    fun takeLostAccess(): Boolean = lostAccess.also { lostAccess = false }

    fun bindAccount(dismiss: (() -> Unit)?) {
        dismissAccount?.invoke()
        dismissAccount = dismiss
    }

    fun consume(): Result<AccountAccess?>? {
        // Another Activity may have switched accounts while this one was stopped.
        if (account != null && api.accountId == null && pending == null) {
            account = null
            accessRestriction = null
            pendingForm = null
            studioReturn = null
            lastIdentity = null
            requestedWorkspace = null
        }
        val result = outcome ?: return null
        val action = pending
        pending = null
        outcome = null
        val failure = result.exceptionOrNull()
        if (action?.requestsEmail == true) {
            if (failure == null) {
                resent = linkSentTo != null
                linkSentTo = email.trim()
            } else if (action == LoginAction.LINK && failure is ApiError && failure.code == "FEATURE_DISABLED") {
                linkUnavailable = true
            }
            // A server error may follow a successful enqueue. Validation, throttling
            // and explicit feature refusal, on the other hand, are definitive.
            if (failure !is ApiError || (failure.status in 500..599 && failure.code != "FEATURE_DISABLED")) {
                requestHistory.record(action, email, linkRequestAt, uncertain = failure != null)
            }
        }
        if (action == LoginAction.RESTORE || action == LoginAction.LOGOUT) {
            account = when {
                failure is ApiError && failure.status == 401 -> {
                    api.forgetAccount()
                    if (action == LoginAction.RESTORE && failure.code.isNotEmpty() &&
                        !api.hasOtherSession()) {
                        expired = lastIdentity
                        expired?.let { email = it.email }
                    }
                    if (expired == null) requestedWorkspace = null
                    lastIdentity = null
                    null
                }
                failure == null && action == LoginAction.LOGOUT -> null
                api.accountId == null -> {
                    lastIdentity = null
                    requestedWorkspace = null
                    null
                }
                failure == null -> LoginAccount(access = result.getOrThrow()).also { current ->
                    val identity = requireNotNull(current.access).identity
                    if (lastIdentity?.userId?.let { it != identity.userId } == true) {
                        requestedWorkspace = null
                        lostAccess = true
                    }
                    lastIdentity = identity
                    expired = null
                    requestedWorkspace?.let { id ->
                        current.selected = current.access.workspaces.singleOrNull { it.id == id }
                        if (current.selected == null) {
                            requestedWorkspace = null
                            lostAccess = true
                        }
                    }
                }
                // Only a failed read may enter retry mode, including a cold restore.
                // ApiError is an IOException too, but carries an actual HTTP response.
                action == LoginAction.RESTORE && failure is java.io.IOException &&
                    failure !is ApiError && failure !is javax.net.ssl.SSLException ->
                    LoginAccount(offline = true)
                account == null -> null
                action == LoginAction.LOGOUT -> LoginAccount(problem = "Nu am putut confirma deconectarea.")
                else -> LoginAccount(problem = "Nu am putut încărca evenimentele.")
            }
            if (account == null || lostAccess || failure != null || action == LoginAction.LOGOUT) {
                studioReturn = null
                val retry = action == LoginAction.RESTORE && account != null && !lostAccess &&
                    failure?.temporaryAccessFailure() == true &&
                    pendingForm?.canRetry(lastIdentity?.userId, requestedWorkspace) == true
                if (!retry) {
                    pendingForm = if (action == LoginAction.RESTORE && failure is ApiError &&
                        failure.status == 401 && expired != null && !lostAccess)
                        pendingForm?.afterExpiry(expired?.userId, requestedWorkspace)
                    else null
                }
            }
            if (account == null) {
                accessRestriction = null
                creating = false
                newWorkspace = null
                entryDraft = EventEntryDraft()
            }
            if (account != null && failure != null) expired = null
        }
        return result
    }

    fun sessionExpired(error: ApiError) {
        if (pending != null || !error.sessionExpired) return
        pending = LoginAction.RESTORE
        outcome = Result.failure(error)
        listener?.invoke()
    }

    fun submit(action: LoginAction, secret: String = "") {
        if (pending != null) return
        if (action == LoginAction.LINK && !offerMagicLink) return
        if (account == null && action == LoginAction.LOGOUT) return
        if (account != null && action != LoginAction.RESTORE && action != LoginAction.LOGOUT) return
        if (action.requestsEmail) {
            resent = false
            linkRequestAt = SystemClock.elapsedRealtime()
        }
        val address = email.trim()
        val persist = remember
        val selected = requestedWorkspace
        val generation = restoreGeneration
        pending = action
        listener?.invoke()
        val main = Handler(Looper.getMainLooper())
        Thread({
            val result = runCatching {
                when (action) {
                    LoginAction.LOGIN -> {
                        api.login(address, secret, persist)
                        null
                    }
                    LoginAction.RESTORE -> api.accountAccess(selected)
                    LoginAction.LOGOUT -> {
                        api.logout()
                        null
                    }
                    LoginAction.RESET, LoginAction.LINK -> {
                        val path = if (action == LoginAction.RESET) "password-reset-requests" else "magic-link-requests"
                        check(api.postAuth(path, body("email" to address)).getBoolean("accepted"))
                        null
                    }
                }
            }
            val receivedAt = SystemClock.elapsedRealtime()
            main.post {
                // attach() already rechecks reads completed while stopped. Also
                // discard an old success that arrives after we became visible.
                if (action == LoginAction.RESTORE && generation != restoreGeneration &&
                    listener != null && result.isSuccess && api.accountId != null) {
                    pending = null
                    submit(LoginAction.RESTORE)
                    return@post
                }
                if (action.requestsEmail) linkRequestAt = receivedAt
                if (action == LoginAction.RESET && result.isSuccess) recordResetChoice(persist)
                if (action == LoginAction.LOGIN && result.isSuccess && api.accountId != null) {
                    lastIdentity = expired
                    account = LoginAccount()
                    pending = null
                    submit(LoginAction.RESTORE)
                } else {
                    outcome = result
                    listener?.invoke()
                }
            }
        }, "sarbato-login").start()
    }
}
