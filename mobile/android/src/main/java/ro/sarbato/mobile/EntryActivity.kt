package ro.sarbato.mobile

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.drawable.InsetDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.text.InputType
import android.text.method.PasswordTransformationMethod
import android.view.*
import android.widget.*
import java.util.concurrent.Executors

class EntryActivity : Activity() {
    private val sessions by lazy { SessionStore(applicationContext) }
    internal val api by lazy { SarbatoApi(sessions) }
    private val worker = Executors.newSingleThreadExecutor()
    private var running = false
    internal lateinit var ui: EntryUi
    internal var registration: RegistrationState? = null
    internal var saveRegistration: ((Bundle) -> Unit)? = null
    private val passwordControls = mutableMapOf<EditText, PasswordToggle>()
    private var pausedRevision: Long? = null
    private var refreshPrivateEditor = false
    private var openedRecovery = false

    internal fun maskPasswords(clear: Boolean = false) = passwordControls.values.forEach { it.mask(clear) }
    internal fun passwordToggle(input: EditText) = passwordControls.getValue(input)

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        // The notification shade can cover the form without pausing this activity.
        if (!hasFocus) maskPasswords()
    }

    override fun onPause() {
        pausedRevision = sessions.revision()
        maskPasswords()
        // A translucent activity may pause us without triggering onStop.
        // Discard the private dialog now and recheck access even on a short return.
        if (!isFinishing && workspace?.privateEditorVisible == true) {
            workspace?.checkpointEditor()
            login?.background()
            login?.attach(null)
            refreshPrivateEditor = true
        }
        super.onPause()
    }

    override fun onResume() {
        super.onResume()
        // A verification link can open a different account above an unfinished form.
        // A simple HOME leaves the masked draft intact. A session change discards it.
        pausedRevision?.let {
            if (it != sessions.revision()) {
                maskPasswords(clear = true)
                if (screen == Destination.MAGIC || screen == Destination.RESET) finish()
            }
        }
        pausedRevision = null
        if (refreshPrivateEditor && !isFinishing) {
            refreshPrivateEditor = false
            login?.attach(renderLogin)
        }
    }

    private class Retained(val registration: RegistrationState?, val verification: VerificationState,
                           val login: LoginState?, val pendingFile: WorkspaceFile?)
    private var login: LoginState? = null
    private var linkDialog: AlertDialog? = null
    private var renderLogin: (() -> Unit)? = null
    internal fun observeLogin(render: () -> Unit) {
        renderLogin = render
        if (visible) login?.attach(render)
    }
    internal lateinit var verification: VerificationState
    internal var verificationDialog: android.app.Dialog? = null
    private var renderVerification: (() -> Unit)? = null
    private var restoringVerification = false
    internal fun observeVerification(render: (() -> Unit)?) {
        renderVerification = render
        verification.attach(if (visible) render else null)
    }
    internal var uncertainDialog: AlertDialog? = null
    internal var roleDialog: android.app.Dialog? = null
    private var visible = false
    private var registrationResult: ((Result<Unit>) -> Unit)? = null

    internal fun observeRegistration(receive: (Result<Unit>) -> Unit) {
        registrationResult = receive
        if (visible) registration?.attach(receive)
    }

    override fun onStart() {
        super.onStart()
        visible = true
        refreshPrivateEditor = false
        login?.attach(renderLogin)
        login?.linkNotice?.let { linkMessage(it) }
        verification.attach(renderVerification)
        registrationResult?.let { registration?.attach(it) }
    }

    override fun onStop() {
        visible = false
        linkDialog?.dismiss()
        linkDialog = null
        if (!isFinishing) workspace?.checkpointEditor()
        if (!isFinishing && (!isChangingConfigurations || login?.pendingForm != null || login?.studioReturn != null)) login?.background()
        login?.attach(null)
        verification.attach(null)
        registration?.detach()
        super.onStop()
    }

    internal var workspace: WorkspaceFlow? = null
    internal var fileSelection: WorkspaceFile? = null

    internal fun abandonFileSelection() {
        val pending = fileSelection ?: return
        fileSelection = null
        // Only a camera destination allocated by scanDocument belongs to us.
        // Never delete a URI returned by a picker or export destination.
        if (pending.code == 14212) pending.output?.let { output ->
            runCatching { contentResolver.delete(output, null, null) }
        }
    }

    @Suppress("DEPRECATION")
    internal fun workspaceResult(code: Int, intent: Intent, output: Uri? = null, organizationId: String? = null, receive: WorkspaceFlow.(Uri) -> Unit) {
        val flow = workspace ?: return
        val owner = login?.api?.accountId ?: return
        if (organizationId != null && flow.hasEvent) return
        if (organizationId == null && !flow.hasEvent) return
        abandonFileSelection()
        fileSelection = WorkspaceFile(owner, if (flow.hasEvent) flow.event.id else null, organizationId, receive, code, output)
        try {
            startActivityForResult(intent, code)
        } catch (_: android.content.ActivityNotFoundException) {
            fileSelection = null
            flow.message("Nu există o aplicație pentru alegerea fișierului.")
        }
    }

    private fun leaveForm() {
        workspace?.let { it.back(); return }
        if (registration?.pending == true) {
            Toast.makeText(this, "Înregistrarea este în curs. Așteaptă răspunsul.", Toast.LENGTH_SHORT).show()
        } else if (login?.pending != null) {
            Toast.makeText(this, "Așteaptă răspunsul înainte de a reveni.", Toast.LENGTH_SHORT).show()
        } else if (login?.linkSentTo != null && ::ui.isInitialized) {
            changeLinkAddress()
        } else {
            if (screen == Destination.RESET || screen == Destination.MAGIC) {
                setResult(RESULT_CANCELED, Intent().putExtra(REQUEST_HISTORY, login?.requestHistory?.snapshot()))
            }
            finish()
        }
    }

    @Deprecated("Compatibility with Android 11 and 12")
    override fun onBackPressed() = leaveForm()

    override fun onRetainNonConfigurationInstance(): Any {
        // Only retain callbacks that capture data, never the launching screen.
        // Transfer ownership so the old Activity cannot discard a pending camera URI.
        val pendingFile = fileSelection?.takeIf {
            it.code == 14212 || it.code == 14218 || it.code == DOCUMENT_ARCHIVE_DESTINATION
        }
        if (pendingFile != null) fileSelection = null
        return Retained(registration, verification, login, pendingFile)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putBoolean("openedRecovery", openedRecovery)
        if (screen == Destination.RESET || screen == Destination.MAGIC) {
            val editor = currentFocus as? EditText
            login?.addressSelection = if (editor != null && editor.isEnabled &&
                (editor.id == 321 || editor.id == 291)) {
                intArrayOf(editor.selectionStart, editor.selectionEnd)
            } else null
        }
        saveRegistration?.invoke(outState)
        login?.save(outState)
        verification.save(outState, restoringVerification || verificationDialog?.isShowing == true || verification.pending)
        super.onSaveInstanceState(outState)
    }

    private val screen get() = Destination.valueOf(intent.getStringExtra("screen")!!)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        openedRecovery = savedInstanceState?.getBoolean("openedRecovery") == true
        val retained = lastNonConfigurationInstance as? Retained
        fileSelection = retained?.pendingFile
        if (fileSelection != null && fileSelection?.account != sessions.currentId) abandonFileSelection()
        verification = retained?.verification ?: VerificationState(savedInstanceState)
        restoringVerification = savedInstanceState?.getBoolean("verifying") == true
        if (screen == Destination.REGISTER) {
            // A second configuration change can arrive before root.post builds
            // the editors. Preserve the previous state until they take over.
            if (savedInstanceState != null) {
                saveRegistration = { out -> out.putAll(savedInstanceState) }
            }
            registration = retained?.registration
                ?: RegistrationState(savedInstanceState)
        }
        if (screen == Destination.LOGIN || screen == Destination.MAGIC || screen == Destination.RESET) {
            if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
            login = retained?.login ?: LoginState(intent, savedInstanceState, api, applicationContext)
        }
        if (screen == Destination.REGISTER || login != null) {
            if (Build.VERSION.SDK_INT >= 33) {
                onBackInvokedDispatcher.registerOnBackInvokedCallback(
                    android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT
                ) { leaveForm() }
            }
        }
        val root = FrameLayout(this)
        root.setBackgroundColor(PAPER)
        setContentView(root)
        window.insetsController?.hide(WindowInsets.Type.statusBars())
        window.isNavigationBarContrastEnforced = false
        root.setOnApplyWindowInsetsListener { view, insets ->
            val safe = insets.getInsets(WindowInsets.Type.displayCutout() or WindowInsets.Type.navigationBars() or WindowInsets.Type.ime())
            view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
            insets
        }
        root.post {
            if (isFinishing || isDestroyed) return@post
            ui = EntryUi(this, root.width - root.paddingLeft - root.paddingRight, root.height)
            ui.content.isFocusableInTouchMode = true
            ui.content.setPadding(0, 0, 0, ui.px(28))
            root.addView(ui.scroll)
            if (screen == Destination.REGISTER || screen == Destination.INVITATION) heading()
            when (screen) {
                Destination.REGISTER -> registerForm(requireNotNull(registration), savedInstanceState)
                Destination.LOGIN -> {
                    val recovery = intent.getBooleanExtra(EXPIRED_RECOVERY, false)
                    loginForm(requireNotNull(login), savedInstanceState == null && !recovery)
                    if (recovery && !openedRecovery && intent.getBooleanExtra(REQUEST_NEW_LINK, false)) {
                        openedRecovery = true
                        intent.removeExtra(REQUEST_NEW_LINK)
                        val destination = if (intent.getBooleanExtra(REQUEST_NEW_RESET, false))
                            Destination.RESET else Destination.MAGIC
                        launchAddressForm(destination, "")
                    }
                }
                Destination.RESET -> resetPage(requireNotNull(login))
                Destination.MAGIC -> magicPage(requireNotNull(login))
                Destination.INVITATION -> invitationForm()
            }
            if (restoringVerification) verification.address?.let { address ->
                // The login editors are created after Android restores its view hierarchy.
                if (screen == Destination.LOGIN) findViewById<EditText>(201).setText(address)
                verify(address)
            }
            restoringVerification = false
        }
    }

    override fun onDestroy() {
        abandonFileSelection()
        workspace?.dispose()
        login?.attach(null)
        if (isFinishing) login?.let {
            if (!it.remember && it.account != null) it.api.forgetAccount()
        }
        registration?.detach()
        roleDialog?.dismiss()
        uncertainDialog?.dismiss()
        verification.attach(null)
        verificationDialog?.dismiss()
        worker.shutdownNow()
        super.onDestroy()
    }

    internal fun heading(page: EntryUi = ui, close: () -> Unit = ::leaveForm) = with(page) {
        val verificationHeader = page !== this@EntryActivity.ui
        val header = page.accessHeader(close, if (screen == Destination.INVITATION) 183 else 142)
        header.second.apply {
            if (verificationHeader) {
                translationX = px(1).toFloat()
                translationY = px(1).toFloat()
            } else if (login?.confirmed != null) {
                translationX = px(6).toFloat()
                translationY = px(2).toFloat()
            } else if (screen == Destination.RESET && login?.linkSentTo != null) {
                translationX = unit
            } else if (login?.linkSentTo != null) {
                translationX = px(1).toFloat()
                translationY = px(1).toFloat()
            } else if (screen == Destination.MAGIC || screen == Destination.RESET) {
                translationX = px(7).toFloat()
                translationY = px(if (screen == Destination.RESET) 1 else 2).toFloat()
            } else if (screen == Destination.LOGIN) {
                translationX = px(2).toFloat()
                translationY = px(2).toFloat()
            } else if (screen == Destination.REGISTER) {
                translationX = px(3).toFloat()
                translationY = px(2).toFloat()
            }
        }
        header
    }

    internal fun changeLinkAddress() {
        val state = login ?: return
        if (state.pending != null) return
        state.linkSentTo = null
        state.resent = false
        refreshRequestPage(state)
    }

    internal fun refreshLogin(state: LoginState) {
        val root = ui.scroll.parent as? FrameLayout ?: return
        workspace?.dispose()
        workspace = null
        state.attach(null)
        maskPasswords(clear = true)
        passwordControls.clear()
        window.insetsController?.hide(WindowInsets.Type.ime())
        root.removeView(ui.scroll)
        ui = EntryUi(this, ui.width, ui.height)
        ui.content.setPadding(0, 0, 0, ui.px(28))
        root.addView(ui.scroll)
        loginForm(state, fresh = false)
    }

    internal fun refreshRequestPage(state: LoginState) {
        val root = ui.scroll.parent as? FrameLayout ?: return
        root.removeView(ui.scroll)
        ui = EntryUi(this, ui.width, ui.height)
        ui.content.isFocusableInTouchMode = true
        ui.content.setPadding(0, 0, 0, ui.px(28))
        root.addView(ui.scroll)
        if (screen == Destination.RESET) resetPage(state) else magicPage(state)
    }

    internal fun openAddressForm(destination: Destination, address: String) {
        val state = login ?: return
        if (state.pending != null || state.account != null || !hasWindowFocus()) return
        if (destination == Destination.MAGIC && !state.offerMagicLink) return
        launchAddressForm(destination, address)
    }

    @Suppress("DEPRECATION")
    private fun launchAddressForm(destination: Destination, address: String) {
        maskPasswords(clear = true)
        window.insetsController?.hide(WindowInsets.Type.ime())
        startActivityForResult(Intent(this, EntryActivity::class.java)
            .putExtra("screen", destination.name)
            .putExtra(EXCHANGED_REMEMBER, login?.remember ?: true)
            .putExtra(REQUEST_HISTORY, login?.requestHistory?.snapshot())
            .putExtra(REQUEST_ADDRESS, address), ADDRESS_REQUEST)
    }

    @Deprecated("Native Activity result callback")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == fileSelection?.code) {
            val uri = (fileSelection?.output ?: data?.data)?.takeIf { resultCode == RESULT_OK && it.scheme == "content" }
            if (uri == null) {
                abandonFileSelection()
            } else {
                fileSelection?.uri = uri
                workspace?.deliverFile()
            }
            return
        }
        if (requestCode != ADDRESS_REQUEST || screen != Destination.LOGIN) return
        val state = login ?: return
        data?.getBundleExtra(REQUEST_HISTORY)?.let { state.requestHistory = RequestHistory(it) }
        if (resultCode != RESULT_OK) return
        val address = data?.getStringExtra(REQUEST_ADDRESS) ?: return
        state.email = address
        findViewById<EditText>(201)?.setText(address)
        if (data.getBooleanExtra(MAGIC_UNAVAILABLE, false)) {
            state.disableMagicLink()
            linkMessage(ApiError("FEATURE_DISABLED", 501).explanation)
        }
    }

    internal fun linkMessage(value: String, transient: Boolean = false) {
        val state = login ?: return
        // A message with a relative deadline would be stale after HOME or rotation.
        state.linkNotice = if (transient) null else value
        if (!visible || isFinishing || isDestroyed || linkDialog?.isShowing == true) return
        linkDialog = AlertDialog.Builder(this).setMessage(value)
            .setPositiveButton("Am înțeles") { _, _ -> state.linkNotice = null }
            .setOnCancelListener { state.linkNotice = null }
            .show()
    }

    internal fun go(next: Destination) {
        startActivity(Intent(this, EntryActivity::class.java).putExtra("screen", next.name)
            .putExtra(INVITE_TICKET, intent.getStringExtra(INVITE_TICKET)))
        finish()
    }

    internal fun message(value: String) {
        AlertDialog.Builder(this).setMessage(value).setPositiveButton("Am înțeles", null).show()
    }

    internal fun <T> request(button: Button, call: () -> T, done: (T) -> Unit) {
        if (running) return
        val label = button.text
        button.text = "Se verifică…"
        button.isEnabled = false
        running = true
        worker.execute {
            val result = runCatching(call)
            runOnUiThread {
                if (isFinishing || isDestroyed) return@runOnUiThread
                running = false
                button.isEnabled = true
                button.text = label
                result.fold(done) { error ->
                    if (screen == Destination.LOGIN && error is ApiError && error.code == "EMAIL_NOT_VERIFIED") {
                        findViewById<EditText>(202).text.clear()
                        verify(findViewById<EditText>(201).text.trim().toString())
                    } else message((error as? ApiError)?.explanation
                        ?: "Nu am putut confirma rezultatul. Verifică internetul și încearcă din nou.")
                }
            }
        }
    }

    internal fun field(label: String, kind: Int, id: Int, password: Boolean = false) =
        EditText(this).apply {
            val registering = screen == Destination.REGISTER
            ui.style(this, if (registering) 23 else 22, if (registering) 500 else 450, false, INK)
            this.id = id
            contentDescription = label
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            inputType = kind
            setSingleLine()
            isSaveEnabled = !password
            if (password) transformationMethod = PasswordTransformationMethod.getInstance()
            minHeight = ui.minTouch
            if (registering) {
                // Keep the entire 48 dp touch area, with the thinner outline of the form.
                val inset = when (id) { 103 -> 7; 104 -> 6; else -> 4 }
                background = InsetDrawable(ui.formOutline(), 0, 0, 0, ui.px(inset))
                if (id == 103) textScaleX = .94f
                if (password) letterSpacing = .027f
            } else background = ui.box(PAPER, 0xffd5cbcf.toInt(), 13)
            setPadding(ui.px(if (registering && id != 102) 23 else 21),
                ui.px(if (registering && !password) 4 else 8),
                ui.px(if (password) 62 else 16), ui.px(if (registering) 12 else 8))
            setHintTextColor(0xff785d70.toInt())
        }

    internal fun column(label: String, input: EditText, password: Boolean = false): View = with(ui) {
        val col = LinearLayout(this@EntryActivity).apply { orientation = LinearLayout.VERTICAL }
        val standardLogin = screen == Destination.LOGIN && login?.confirmed == null
        val changed = login?.passwordChanged == true
        col.addView(text(label, if (changed) 22 else 21, if (standardLogin) 600 else if (login?.confirmed == null) 500 else 650).apply {
            labelFor = input.id
            if (standardLogin) {
                if (changed) textScaleX = .975f
                translationX = px(if (changed) 1 else 2).toFloat()
                translationY = -px(2).toFloat()
            }
        }, LinearLayout.LayoutParams(-2, -2))
        val row = FrameLayout(this@EntryActivity)
        row.addView(input, FrameLayout.LayoutParams(-1, -2))
        if (password) {
            val toggle = PasswordToggle(input, if (input.id == 105) "confirmarea parolei" else "parola")
            val eye = toggle.button.apply {
                if (screen == Destination.REGISTER || login?.confirmed != null) fitIcon(this, 36)
                else if (standardLogin) {
                    // The eye is wider than it is tall. Keep the complete 48 dp button.
                    scaleType = ImageView.ScaleType.FIT_XY
                    val w = iconPx(if (changed) 37 else 35)
                    val h = iconPx(if (changed) 31 else 30)
                    val left = (minTouch - w) / 2 - px(if (changed) 3 else 5)
                    val top = (minTouch - h) / 2
                    setPadding(left, top, minTouch - left - w, minTouch - top - h)
                }
            }
            passwordControls[input] = toggle
            row.addView(eye, FrameLayout.LayoutParams(minTouch, minTouch, Gravity.END or Gravity.CENTER_VERTICAL))
        }
        col.addView(row, LinearLayout.LayoutParams(-1, -2).apply {
            topMargin = px(when {
                changed && password -> 11
                changed || login?.confirmed != null -> 14
                else -> 10
            })
        })
        col
    }

    internal fun check(label: String) = CheckBox(this).apply {
        ui.style(this, 20, 500, false, INK)
        buttonTintList = ColorStateList.valueOf(PLUM)
        text = label
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        minHeight = ui.minTouch
    }

    internal fun editError(input: EditText, reason: String) {
        input.requestFocus()
        input.error = reason
    }

    internal fun switchAction(prefix: String, label: String, target: Destination): LinearLayout = with(ui) {
        val row = LinearLayout(this@EntryActivity).apply { gravity = Gravity.CENTER }
        if (resources.configuration.fontScale > 1.15f) row.orientation = LinearLayout.VERTICAL
        row.addView(text(prefix, 21))
        row.addView(action(label, false, true) { go(target) })
        row
    }

    internal fun openPolicy(page: String) {
        val url = Uri.parse("https://sarbato.space/$page")
        runCatching { startActivity(Intent(Intent.ACTION_VIEW, url)) }.onFailure { message(url.toString()) }
    }
}

internal const val EMAIL = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS
internal const val PASSWORD = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
