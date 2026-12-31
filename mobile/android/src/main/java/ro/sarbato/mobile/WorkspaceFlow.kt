package ro.sarbato.mobile

import android.app.AlertDialog
import android.graphics.Color
import android.text.InputFilter
import android.text.InputType
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.widget.*

// Only plain data, kept by the retained LoginState for one foreground transition.
// Never persist form contents into the activity bundle or capture the previous Activity.
internal interface WorkspaceDraft {
    val retryAfterAccessFailure: Boolean get() = false
    // Expiration clears editors unless they can safely re-read the draft after authentication.
    fun afterExpiry(): WorkspaceDraft? = null
    fun restore(flow: WorkspaceFlow): Boolean
}

internal class PendingForm(private val user: String, private val workspace: String,
                           private val draft: WorkspaceDraft) {
    fun canRetry(userId: String?, workspaceId: String?) =
        draft.retryAfterAccessFailure && user == userId && workspace == workspaceId

    fun retryDraft(userId: String, workspaceId: String): WorkspaceDraft? =
        draft.takeIf { canRetry(userId, workspaceId) }

    fun afterExpiry(userId: String?, workspaceId: String?): PendingForm? {
        if (userId != user || workspaceId != workspace) return null
        return draft.afterExpiry()?.let { PendingForm(user, workspace, it) }
    }

    fun resume(flow: WorkspaceFlow): Boolean = flow.hasEvent && flow.event.id == workspace &&
        flow.access.identity.userId == user && flow.event.status == "active" && draft.restore(flow)
}

internal const val WORKSPACE_FILE = 628
internal class WorkspaceFile(val account: String?, val workspace: String?, val organizationId: String?,
                            val receive: WorkspaceFlow.(android.net.Uri) -> Unit,
                            val code: Int, val output: android.net.Uri?, var uri: android.net.Uri? = null)

internal fun EntryActivity.openWorkspace(state: LoginState) {
    observeLogin update@{
        if (isFinishing || isDestroyed) return@update
        val action = state.pending
        state.consume()
        val account = state.account
        workspace?.dispose()
        workspace = null
        if (state.pending == null && account == null) abandonFileSelection()
        if (action == LoginAction.LOGOUT && state.pending == null && account == null) {
            finish()
            return@update
        }
        if (state.pending != null || account?.access == null) {
            refreshLogin(state)
            return@update
        }
        val flow = WorkspaceFlow(this, state, account, account.access)
        workspace = flow
        state.bindAccount(flow::dispose)
        val form = state.pendingForm
        when {
            flow.resumeInvitation() -> Unit
            state.takeLostAccess() -> {
                flow.restricted()
                Toast.makeText(this, "Evenimentul nu mai este disponibil.", Toast.LENGTH_LONG).show()
            }
            state.accessRestriction != null -> flow.restricted(requireNotNull(state.accessRestriction))
            account.selected != null && account.selected?.id == state.newWorkspace -> {
                state.newWorkspace = null
                flow.onboarding()
            }
            flow.deliverFile() -> Unit
            flow.resumeAccountBilling() -> Unit
            account.selected != null && state.takeStudioReturn(flow.access.identity.userId, flow.event.id) &&
                flow.event.status == "active" && "invitation.write" in flow.event.capabilities -> flow.studio()
            form?.resume(flow) == true -> Unit
            account.selected != null -> flow.home()
            state.creating -> flow.createEvent()
            account.access.destination in setOf(AccountDestination.EVENTS, AccountDestination.CREATE_EVENT) -> flow.events()
            else -> flow.contexts()
        }
    }
}

/** One visible workspace at a time. Never reuse views or request results across accounts. */
internal class WorkspaceFlow(
    val activity: EntryActivity,
    private val state: LoginState,
    account: LoginAccount,
    val access: AccountAccess
) {
    val ui = activity.ui
    val mediaApi: SarbatoApi get() = state.api
    init { ui.applyTheme(access.theme) }
    @Volatile private var selection = account.selected
    val hasEvent get() = selection != null
    val event get() = requireNotNull(selection)
    fun restrictSearchAccess(workspace: String, current: Set<String>) {
        if (active() && selection?.id == workspace) selection = event.restrictTo(current)
    }
    val entryDraft get() = state.entryDraft
    private val owner = state.api.accountId
    private var previous: (() -> Unit)? = null
    private var privateEditor = false
    private var dialog: AlertDialog? = null
        set(value) {
            field = value
            privateEditor = false
        }
    private var privateFormVisible = false
    val privateEditorVisible get() = active() && (privateFormVisible || privateEditor && dialog?.isShowing == true)
    internal fun protectPrivateForm(blockCapture: Boolean) {
        privateFormVisible = true
        // The account activity already blocks recents thumbnails on Android 13+.
        // Camera captures also stay protected after leaving the live viewfinder.
        if (!blockCapture && android.os.Build.VERSION.SDK_INT >= 33) return
        val window = activity.window
        val secure = android.view.WindowManager.LayoutParams.FLAG_SECURE
        if (window.attributes.flags and secure != 0) return
        val header = ui.content.getChildAt(0) ?: return
        window.addFlags(secure)
        header.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(view: View) = Unit
            override fun onViewDetachedFromWindow(view: View) {
                window.clearFlags(secure)
                view.removeOnAttachStateChangeListener(this)
            }
        })
    }
    private var generation = 0
    private var busy = false
    internal var pageProgress = false
    private var closed = false
    internal var navigation: View? = null

    @Suppress("DEPRECATION")
    fun pickFile(callback: WorkspaceFlow.(android.net.Uri) -> Unit) {
        if (!active() || busy) return
        val intent = android.content.Intent(android.content.Intent.ACTION_OPEN_DOCUMENT)
            .addCategory(android.content.Intent.CATEGORY_OPENABLE).setType("*/*")
        activity.workspaceResult(WORKSPACE_FILE, intent, receive = callback)
    }

    fun deliverFile(): Boolean {
        if (!active()) return false
        val file = activity.fileSelection ?: return false
        val uri = file.uri ?: return false
        if (selection?.id != file.workspace || file.account != owner || owner != state.api.accountId) {
            activity.abandonFileSelection()
            return false
        }
        activity.fileSelection = null
        if (file.organizationId != null) {
            if (hasEvent) return false
            val id = android.net.Uri.encode(file.organizationId)
            request(call = {
                val org = fetch("/vendor-organizations/$id") as org.json.JSONObject
                require(org.planId() == file.organizationId && org.optString("status") == "ACTIVE")
            }, failure = { restricted() }) { file.receive(this,uri) }
        } else file.receive(this, uri)
        return true
    }

    fun path(suffix: String) = "/workspaces/${event.id}$suffix"

    // Only the active editor can register a checkpoint. Do not retain any view in LoginState.
    internal var saveStudioInput: (() -> Boolean)? = null

    internal var saveForm: (() -> WorkspaceDraft?)? = null

    // A replacement photo can fail to decode. Only the same active session
    // may recover the previous local draft, never an editor from another event.
    internal fun previousScanDraft(): WorkspaceDraft? {
        if (!active() || !hasEvent || event.status != "active" ||
            owner == null || state.api.accountId != owner) return null
        return state.pendingForm?.retryDraft(access.identity.userId, event.id)
    }

    internal fun retainDuringRestore(draft: WorkspaceDraft) {
        if (active() && hasEvent) state.pendingForm = PendingForm(access.identity.userId, event.id, draft)
    }

    // Keep a destination only if this call actually started a blocking read.
    // onStop skips busy editors, so register it before yielding the main thread.
    // beginPage clears the marker once the destination has been built.
    internal fun resumeReadOnReturn(destination: WorkspaceDraft, start: () -> Unit) {
        if (!active() || busy || !hasEvent || owner == null || state.api.accountId != owner) return
        start()
        if (busy) retainDuringRestore(destination)
    }

    internal fun retryPendingForm() {
        if (!active() || busy || !hasEvent) return
        if (state.pendingForm?.canRetry(access.identity.userId, event.id) != true) return restricted()
        state.submit(LoginAction.RESTORE)
    }

    internal fun checkpointEditor() {
        if (!active() || busy || !hasEvent || owner == null || state.api.accountId != owner) return
        state.pendingForm = saveForm?.invoke()?.let { PendingForm(access.identity.userId, event.id, it) }
        if (saveStudioInput?.invoke() == true)
            state.studioReturn = access.identity.userId to event.id
    }

    fun dispose() {
        if (closed) return
        closed = true
        saveForm = null
        saveStudioInput = null
        removeNavigation()
        dialog?.dismiss()
        ui.content.removeAllViews()
        previous = null
    }

    private fun active() = !closed && activity.workspace === this &&
        !activity.isDestroyed && !activity.isFinishing

    fun back() {
        if (busy || !active()) return
        previous?.invoke() ?: activity.finish()
    }

    internal fun beginPage(title: String, back: (() -> Unit)?) {
        state.pendingForm = null
        pageProgress = false
        privateFormVisible = false
        removeNavigation()
        generation++
        saveForm = null
        saveStudioInput = null
        previous = back
        activity.window.insetsController?.hide(WindowInsets.Type.ime())
        ui.content.removeAllViews()
        // A page may tighten its own footer without changing subsequent screens.
        ui.content.setPadding(0, 0, 0, ui.px(28))
        ui.scroll.scrollTo(0, 0)
        ui.scroll.accessibilityPaneTitle = title
        ui.content.isFocusableInTouchMode = true
        ui.content.requestFocus()
    }

    fun page(title: String, back: (() -> Unit)? = null, subtitle: String? = null, headingSize: Int = 48) {
        if (!active()) return
        beginPage(title,back)
        ui.accessHeader({ this.back() })
        add(ui.text(title, headingSize, 780, true).apply {
            isAccessibilityHeading = true
            gravity = Gravity.START
            scaleSp(headingSize)
        }, 14)
        if (!subtitle.isNullOrBlank()) text(subtitle)
    }

    fun setupPage(title: String, kind: String, step: Int, back: () -> Unit, save: () -> Unit) {
        if (!active()) return
        beginPage(title,back)
        val header = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        val close = ImageButton(activity).apply {
            setImageResource(R.drawable.back)
            setColorFilter(ui.brandColor)
            contentDescription = "Înapoi"
            setBackgroundColor(Color.TRANSPARENT)
            ui.fitIcon(this, 36)
            setOnClickListener { this@WorkspaceFlow.back() }
        }
        header.addView(close,ui.minTouch,ui.minTouch)
        val name = ui.text(kind,if (kind.length > 12) 23 else 31,760,true)
        header.addView(name, LinearLayout.LayoutParams(0, -2, 1f).apply {
            if (step == 4 && kind == "Nuntă" && activity.resources.configuration.fontScale <= 1.15f)
                marginStart = (ui.px(168) - ui.minTouch).coerceAtLeast(0)
        })
        val leave = ui.action("Salvează și ieși",false) { if (active() && !busy) save() }
        leave.background = null
        leave.scaleSp(21)
        header.addView(leave,ui.px(168),-2)
        ui.add(header,ui.px(470),top = ui.gap(8))
        val track = LinearLayout(activity).apply {
            background = ui.box(if (ui.dark) 0xff4b3c50.toInt() else 0xffe6d7e3.toInt(),radius = 6)
            addView(View(activity).apply { background = ui.box(0xfff06449.toInt(),radius = 6) },
                LinearLayout.LayoutParams(0,ui.px(11),step.toFloat()))
            if (step < 4) addView(View(activity),LinearLayout.LayoutParams(0,ui.px(11),4f-step))
        }
        add(track,12)
        text("Pasul $step din 4").apply { setTextColor(if (ui.dark) 0xffc0b6c3.toInt() else 0xff695569.toInt()) }
        add(ui.text(title,46,780,true).apply {
            isAccessibilityHeading = true
            gravity = Gravity.START
            scaleSp(46)
        },12)
    }

    private fun TextView.scaleSp(size: Int) =
        setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(size))

    fun add(view: View, top: Int = 14) {
        if (ui.dark && view is Spinner) {
            view.background = ui.box(PAPER, 0xff8d7e87.toInt(), 13)
            view.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
                (view.selectedView as? TextView)?.setTextColor(ui.ink)
            }
            view.setPadding(ui.px(14),0,ui.px(14),0)
        }
        ui.add(view, ui.px(444), top = ui.gap(top))
    }

    fun text(label: String, bold: Boolean = false): TextView =
        ui.text(label, 22, if (bold) 680 else 450).apply {
            gravity = Gravity.START
            scaleSp(22)
            add(this, if (bold) 24 else 12)
        }

    fun card(title: String, detail: String = "", click: (() -> Unit)? = null): LinearLayout =
        LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            background = ui.box(Color.WHITE, 0xffe2dadd.toInt(), 20)
            val side = ui.gap(16)
            val vertical = ui.gap(11)
            gravity = Gravity.CENTER_VERTICAL
            setPadding(side, vertical, side, vertical)
            minimumHeight = if (click != null) ui.minTouch else 0
            addView(ui.text(title, 26, 680).apply {
                gravity = Gravity.START
                scaleSp(26)
                setTextColor(ui.brandColor)
            })
            if (detail.isNotEmpty()) addView(ui.text(detail, 21).apply {
                gravity = Gravity.START
                scaleSp(21)
                setPadding(0, ui.gap(5), 0, 0)
            })
            if (click != null) {
                isFocusable = true
                foreground = android.graphics.drawable.RippleDrawable(
                    android.content.res.ColorStateList.valueOf(0x22481138), null, ui.box(Color.WHITE))
                setOnClickListener { if (active() && !busy) click() }
            }
            add(this)
        }

    fun button(label: String, primary: Boolean = true, click: () -> Unit): Button =
        formButton(label, primary, click).also { button ->
            // The whole row responds to touch. Only the coloured surface is inset.
            val inset = (ui.minTouch - ui.gap(74)).coerceAtLeast(0) / 2
            val vertical = maxOf(ui.gap(10), inset + ui.gap(5))
            button.background = android.graphics.drawable.InsetDrawable(button.background, 0, inset, 0, inset)
            button.setPadding(ui.gap(14), vertical, ui.gap(14), vertical)
            add(button, 6)
        }

    internal fun formButton(label: String, primary: Boolean, click: () -> Unit): Button =
        ui.action(label, primary) { if (active() && !busy) click() }.apply {
            scaleSp(23)
            setPadding(ui.gap(14), ui.gap(10), ui.gap(14), ui.gap(10))
        }

    internal fun guardedSearch(find: (String) -> Unit): (String) -> Unit {
        val screen = generation
        return { query -> if (active() && !busy && screen == generation) find(query) }
    }

    internal fun pageClick(action: () -> Unit): View.OnClickListener {
        val screen = generation
        return View.OnClickListener { view ->
            if (view.isAttachedToWindow && view.isEnabled && screen == generation && active() && !busy) action()
        }
    }

    fun input(label: String, value: String = "", type: Int = InputType.TYPE_CLASS_TEXT,
              limit: Int = 160): EditText {
        return formInput(text(label, true), value, type, limit).also { add(it, 8) }
    }

    internal fun formInput(caption: TextView, value: String, type: Int, limit: Int): EditText =
        EditText(activity).apply {
            id = View.generateViewId()
            caption.labelFor = id
            isSaveEnabled = false
            inputType = type
            ui.style(this, 23, 460, false, INK)
            scaleSp(23)
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            filters = arrayOf(InputFilter.LengthFilter(limit))
            setText(value)
            setSelection(length())
            background = ui.formOutline()
            minHeight = ui.minTouch
            // TextView.setSingleLine resets minHeight to one line. Keep the View's
            // touch minimum even when the caller later switches to single-line input.
            minimumHeight = ui.minTouch
            setPadding(ui.gap(18), ui.gap(13), ui.gap(18), ui.gap(13))
        }

    fun check(label: String, checked: Boolean = false) = activity.check(label).apply {
        buttonTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
        isChecked = checked
        scaleSp(22)
        add(this)
    }

    internal fun showEditorDialog(editor: AlertDialog, sensitive: Boolean = false) {
        if (!active() || busy) return
        dialog?.dismiss()
        dialog = editor
        privateEditor = sensitive
        if (sensitive && android.os.Build.VERSION.SDK_INT < 33)
            editor.window?.addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE)
        editor.show()
    }

    fun message(label: String) {
        if (!active()) return
        dialog?.dismiss()
        dialog = AlertDialog.Builder(activity).setMessage(label).setPositiveButton("Am înțeles", null).show()
    }

    fun selectEntryDate(data: EventEntryFields, result: () -> Unit) {
        if (!active() || busy) return
        dialog?.dismiss()
        val screen = generation
        fun current() = active() && !busy && screen == generation
        val initial = data.choosingDate ?: data.date ?: java.time.LocalDate.now()
        data.choosingDate = initial
        val calendar = android.app.DatePickerDialog(activity, { _, y, m, d ->
            if (current()) {
                data.date = java.time.LocalDate.of(y, m + 1, d)
                data.choosingDate = null
                result()
            }
        }, initial.year, initial.monthValue - 1, initial.dayOfMonth)
        calendar.datePicker.setOnDateChangedListener { _, y, m, d ->
            if (current()) data.choosingDate = java.time.LocalDate.of(y, m + 1, d)
        }
        calendar.setOnCancelListener { if (current()) data.choosingDate = null }
        dialog = calendar
        calendar.show()
    }

    fun chooseBudgetCurrency(heading: View, choices: List<String>, selected: Int, result: (Int?) -> Unit) {
        if (!active() || busy) return
        dialog?.dismiss()
        val screen = generation
        fun finishChoice(index: Int?) {
            if (active() && !busy && generation == screen) result(index)
        }
        dialog = AlertDialog.Builder(activity).setCustomTitle(heading)
            .setSingleChoiceItems(choices.toTypedArray(), selected) { picker, index ->
                picker.dismiss()
                finishChoice(index)
            }
            .setOnCancelListener { finishChoice(null) }
            .show()
    }

    fun selectPlace(title: String, choices: List<String>, selected: Int, result: (Int?) -> Unit) {
        if (!active() || busy) return
        dialog?.dismiss()
        val screen = generation
        fun finishChoice(index: Int?) {
            if (active() && !busy && generation == screen) result(index)
        }
        val list = AlertDialog.Builder(activity).setTitle(title)
            .setSingleChoiceItems(choices.toTypedArray(), selected) { picker, index ->
                picker.dismiss()
                finishChoice(index)
            }
            .setNegativeButton("Anulează") { _, _ -> finishChoice(null) }
            .setNeutralButton("Scrie manual") { _, _ -> finishChoice(-1) }
            .setOnCancelListener { finishChoice(null) }
            .show()
        dialog = list
        if (selected >= 0) list.listView.setSelection(selected)
    }

    fun selectEventType(labels: List<String>, selected: Int, result: (Int?) -> Unit) {
        if (!active() || busy) return
        dialog?.dismiss()
        val screen = generation
        fun finishChoice(index: Int?) {
            if (active() && !busy && generation == screen) result(index)
        }
        dialog = AlertDialog.Builder(activity).setTitle("Alt eveniment")
            .setSingleChoiceItems(labels.toTypedArray(), selected) { picker, index ->
                picker.dismiss()
                finishChoice(index)
            }
            .setNegativeButton("Anulează") { _, _ -> finishChoice(null) }
            .setOnCancelListener { finishChoice(null) }
            .show()
    }

    fun selectOption(title: String, choices: List<String>, action: (Int) -> Unit) {
        if (!active() || busy) return
        dialog?.dismiss()
        val screen = generation
        dialog = AlertDialog.Builder(activity).setTitle(title)
            .setItems(choices.toTypedArray()) { _, index ->
                if (active() && !busy && generation == screen) action(index)
            }.setNegativeButton("Renunță",null).show()
    }

    fun sectionOptions(title: String, actions: Map<String, () -> Unit>) {
        if (!active() || busy || actions.isEmpty()) return
        dialog?.dismiss()
        val screen = generation
        val panel = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(ui.px(18),ui.gap(14),ui.px(18),ui.gap(16))
            background = ui.box(PAPER, radius = 0).apply {
                cornerRadii = FloatArray(8) { if (it < 4) ui.px(34).toFloat() else 0f }
            }
        }
        panel.addView(View(activity).apply { background = ui.box(ui.directoryRule,radius = 4) },
            LinearLayout.LayoutParams(ui.px(68),ui.px(7)).apply { gravity = Gravity.CENTER_HORIZONTAL })
        panel.addView(ui.text(title,32,770,true).apply {
            isAccessibilityHeading = true
            gravity = Gravity.START
            setPadding(ui.px(18),ui.px(10),ui.px(18),ui.px(7))
        })
        val scroll = ScrollView(activity).apply { addView(panel) }
        val sheet = AlertDialog.Builder(activity).setView(scroll).create()
        val icons = mapOf("Editează" to "edit", "Duplică" to "copy", "Mută mai sus" to "up",
            "Mută mai jos" to "down", "Ascunde" to "hide", "Arată" to "show", "Șterge" to "delete")
        actions.forEach { (name, action) ->
            val tint = if (name != "Șterge") ui.ink else if (ui.dark) 0xffffb4ae.toInt() else 0xffba151c.toInt()
            val item = ui.action(name,false) {
                sheet.dismiss()
                if (active() && !busy && generation == screen) action()
            }
            ui.style(item,22,550,false,tint)
            item.gravity = Gravity.START or Gravity.CENTER_VERTICAL
            item.setPadding(ui.px(21),ui.gap(8),ui.px(10),ui.gap(8))
            item.minHeight = ui.minTouch
            item.minimumHeight = ui.minTouch
            item.background = android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(ui.directoryTint),ui.box(PAPER),null)
            item.setCompoundDrawablesRelative(ui.setupIcon(icons.getValue(name),30,tint),null,null,null)
            item.compoundDrawablePadding = ui.px(24)
            panel.addView(item,-1,-2)
            panel.addView(View(activity).apply { setBackgroundColor(ui.directoryRule) },-1,1)
        }
        panel.addView(ui.action("Renunță",false) { sheet.dismiss() }.apply {
            background = ui.box(ui.directoryTint,radius = 16)
        },LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.px(20) })
        dialog = sheet
        sheet.window?.apply {
            setGravity(Gravity.BOTTOM)
            setBackgroundDrawableResource(android.R.color.transparent)
            setDimAmount(.46f)
        }
        sheet.show()
        sheet.window?.setLayout(-1,-2)
    }

    fun confirm(title: String, detail: String, accept: String, action: () -> Unit) =
        confirmationDialog(title, detail, accept, false, action)

    internal fun teamConfirm(title: String, detail: String, accept: String, action: () -> Unit) =
        confirmationDialog(title, detail, accept, true, action)

    internal fun fitTeamDialog(confirmation: AlertDialog) {
        // A narrow landscape alert stacks both actions and clips Cancel at 200%.
        // Leave the native scrollable message above a full-width button bar.
        if (ui.width > ui.height && activity.resources.configuration.fontScale > 1.15f) {
            confirmation.window?.setLayout(android.view.ViewGroup.LayoutParams.MATCH_PARENT,
                android.view.ViewGroup.LayoutParams.WRAP_CONTENT)
            for (id in listOf(AlertDialog.BUTTON_NEGATIVE, AlertDialog.BUTTON_POSITIVE)) {
                confirmation.getButton(id)?.minimumHeight = ui.minTouch
            }
        }
    }

    private fun confirmationDialog(title: String, detail: String, accept: String, team: Boolean, action: () -> Unit) {
        if (!active() || busy) return
        dialog?.dismiss()
        val dark = team && ui.dark
        val theme = if (dark) android.R.style.Theme_Material_Dialog_Alert else 0
        dialog = AlertDialog.Builder(activity, theme).setTitle(title).setMessage(detail)
            .setNegativeButton("Anulează", null).setPositiveButton(accept) { _, _ ->
                if (active() && !busy) action()
            }.show()
        if (team) dialog?.let { fitTeamDialog(it) }
        if (dark) {
            dialog?.getButton(AlertDialog.BUTTON_NEGATIVE)?.setTextColor(ui.brandColor)
            dialog?.getButton(AlertDialog.BUTTON_POSITIVE)?.setTextColor(ui.brandColor)
        }
    }

    fun confirmAtBottom(title: String, detail: String, accept: String, action: () -> Unit) {
        if (!active() || busy) return
        confirm(title, detail, accept, action)
        dialog?.window?.apply {
            setGravity(android.view.Gravity.BOTTOM)
            setLayout(android.view.ViewGroup.LayoutParams.MATCH_PARENT, android.view.ViewGroup.LayoutParams.WRAP_CONTENT)
        }
    }

    fun refreshEvents() { if (active() && !busy) state.refreshEvents() }
    internal fun restrictSelection(reason: AccessRestriction) {
        if (!active()) return
        activity.abandonFileSelection()
        state.restrictSelection(reason)
    }
    fun creating(value: Boolean) { if (active()) state.creating = value }

    fun select(id: String?) {
        if (!active() || busy) return
        state.select(id)
    }

    fun selectAfterInvite(id: String) {
        if (active()) state.created(id, configure = false)
    }

    fun created(id: String) {
        if (active()) state.created(id)
    }

    fun logout() {
        if (active() && !busy) state.submit(LoginAction.LOGOUT)
    }

    fun changeAccount() = logout()

    // Keep the search term or the safe inbox labels visible in the same window
    // as the progress message. A previous result must already have been dropped.
    private fun checkingAccess(): () -> Unit {
        val offset = ui.scroll.scrollY
        val inactive = mutableListOf<View>()
        fun suspendActions(view: View) {
            if (view.isEnabled && (view.isClickable || view is EditText)) {
                view.isEnabled = false
                inactive.add(view)
            }
            if (view is android.view.ViewGroup) {
                for (i in 0 until view.childCount) suspendActions(view.getChildAt(i))
            }
        }
        suspendActions(ui.content)
        val status = ui.text("Se verifică…", 22, 590).apply {
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
            minimumHeight = ui.gap(44)
        }
        ui.content.addView(status, minOf(1, ui.content.childCount), LinearLayout.LayoutParams(ui.px(444), -2))
        if (offset > 0) ui.scroll.scrollTo(0, 0)
        return {
            ui.content.removeView(status)
            inactive.forEach { it.isEnabled = true }
            if (offset > 0) ui.scroll.scrollTo(0, offset)
        }
    }

    fun <T> request(call: SarbatoApi.() -> T, failure: ((Throwable) -> Unit)? = null, done: (T) -> Unit) =
        request(false, call, failure, done)

    // A read-only screen with its own loading state keeps Back available. Navigating away
    // invalidates its generation, so a late result cannot replace the next screen.
    fun <T> request(inlineProgress: Boolean, call: SarbatoApi.() -> T,
                    failure: ((Throwable) -> Unit)? = null, done: (T) -> Unit) {
        if (!active() || busy) return
        val screen = generation
        val restorePage = if (!inlineProgress && pageProgress) checkingAccess() else null
        if (!inlineProgress) {
            busy = true
            if (restorePage == null)
                dialog = AlertDialog.Builder(activity).setMessage("Se verifică…").setCancelable(false).show()
        }
        Thread({
            val result = runCatching {
                if (owner == null || state.api.accountId != owner) throw ApiError("", 401)
                state.api.call()
            }
            activity.runOnUiThread {
                if (!active() || generation != screen) return@runOnUiThread
                if (!inlineProgress) {
                    restorePage?.invoke()
                    busy = false
                    dialog?.dismiss()
                    dialog = null
                }
                val error = result.exceptionOrNull()
                when {
                    error is ApiError && error.sessionExpired && error.code.isNotEmpty() -> state.sessionExpired(error)
                    state.api.accountId != owner || error is ApiError && error.sessionExpired ->
                        state.submit(LoginAction.RESTORE)
                    error == null -> done(result.getOrThrow())
                    error is TaskAccessLost -> restricted(AccessRestriction.TASK)
                    error is ApiError && error.status == 423 && error.code == "WORKSPACE_ARCHIVED" -> restricted()
                    failure != null -> failure(error)
                    error is ApiError && error.status == 403 -> restricted()
                    error is ApiError && error.status in listOf(409, 412) ->
                        message("Datele s-au schimbat. Verifică ultima versiune înainte de a salva.")
                    error is ApiError -> message(error.explanation)
                    else -> message("Nu am putut confirma rezultatul. Verifică datele înainte de a încerca din nou.")
                }
            }
        }, "sarbato-workspace").start()
    }
}
