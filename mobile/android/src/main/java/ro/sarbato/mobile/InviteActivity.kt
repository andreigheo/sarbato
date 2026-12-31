package ro.sarbato.mobile

import android.app.Activity
import android.app.AlertDialog
import android.os.Build
import android.os.Bundle
import android.text.InputFilter
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.Toast
import org.json.JSONObject
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** Dedicated public surface. Only the login hand-off can enter an authenticated workspace. */
class InviteActivity : Activity() {
    internal lateinit var ui: EntryUi
    private val ticket get() = intent.getStringExtra(INVITE_TICKET).orEmpty()
    internal val link get() = InviteTickets.get(ticket)
    internal val api by lazy { SarbatoApi(SessionStore(applicationContext)) }
    private var previous: (() -> Unit)? = null
    private var busy = false
    private var transferred = false
    private var dialog: AlertDialog? = null
    internal var accessDialog: android.app.Dialog? = null
    internal var accessGeneration = 0L
        private set

    internal var refreshGuestOnReturn: (() -> Unit)? = null
    private var pendingRefresh: (() -> Unit)? = null
    private var readGeneration = 0L

    override fun onStop() {
        val refresh = refreshGuestOnReturn
        if (refresh != null && !isFinishing && !isChangingConfigurations) {
            retainDraftValues()
            pendingRefresh = refresh
            readGeneration++
            busy = false
            dialog?.dismiss()
            dialog = null
            page("Se verifică invitația…")
        }
        super.onStop()
    }

    override fun onStart() {
        super.onStart()
        // The document picker delivers its result after onStart. Wait for the
        // selected URI (or cancellation) before rebuilding the photo screen.
        if (link?.photoTransfer?.picking == true) return
        val refresh = pendingRefresh ?: return
        pendingRefresh = null
        refresh()
    }

    override fun onPause() {
        accessGeneration++
        accessDialog?.dismiss()
        accessDialog = null
        super.onPause()
    }
    // Keep an unsent response across rotation and backgrounding in memory only.
    private class Draft(val identity: String, val values: MutableMap<String, String>) {
        val intent = PlanIntent()
    }
    internal fun responseIntent() = requireNotNull(draft).intent
    private var draft: Draft? = null
    private val controls = mutableMapOf<String, () -> String>()
    internal var memberKey = ""
    internal fun rsvpScope(identity: String) =
        draft?.identity?.takeIf { it.startsWith("$identity/") }?.substringAfterLast('/')

    internal fun beginDraft(identity: String) {
        if (draft?.identity != identity) draft = Draft(identity, mutableMapOf())
    }
    internal fun remembered(key: String, initial: String, value: () -> String): String {
        val path = "$memberKey/$key"
        controls[path] = value
        return draft?.values?.get(path) ?: initial
    }
    private fun retainDraftValues() {
        val current = draft ?: return
        controls.forEach { (key, read) -> current.values[key] = read() }
    }
    override fun onRetainNonConfigurationInstance(): Any? {
        retainDraftValues()
        return draft
    }
    internal fun showDialog(builder: AlertDialog.Builder) {
        dialog?.dismiss()
        dialog = builder.show()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // A task snapshot can be taken before onStop clears private guest data.
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
        draft = lastNonConfigurationInstance as? Draft
        if (Build.VERSION.SDK_INT >= 33) onBackInvokedDispatcher.registerOnBackInvokedCallback(
            android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, ::back)
        val root = FrameLayout(this)
        root.setBackgroundColor(PAPER)
        root.setOnApplyWindowInsetsListener { view, insets ->
            val safe = insets.getInsets(WindowInsets.Type.displayCutout() or WindowInsets.Type.navigationBars()
                or WindowInsets.Type.ime())
            view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
            insets
        }
        setContentView(root)
        window.insetsController?.hide(WindowInsets.Type.statusBars())
        window.isNavigationBarContrastEnforced = false
        root.post {
            if (isFinishing || isDestroyed) return@post
            ui = EntryUi(this, root.width - root.paddingLeft - root.paddingRight, root.height)
            root.addView(ui.scroll)
            ui.keepEditorVisible()
            open()
        }
    }

    @Deprecated("Native Activity result callback")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: android.content.Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != PHOTO_REQUEST) return
        pendingRefresh = null
        val target = link ?: run {
            if (::ui.isInitialized) expired()
            return
        }
        target.photoTransfer.picking = false
        val selected = data?.data?.takeIf { resultCode == RESULT_OK && it.scheme == "content" }
        if (selected == null) {
            // Cancelling an additional pick must retain the existing selection across rotation.
            target.photoUri = target.photoTransfer.photos.firstOrNull()?.uri
            target.photoEvent = target.photoTransfer.event.takeIf { target.photoUri != null }
        } else target.photoUri = selected
        if (::ui.isInitialized && !busy) resumeGuestPhoto()
    }

    override fun onDestroy() {
        dialog?.dismiss()
        controls.clear()
        if (isFinishing && !transferred) InviteTickets.remove(ticket)
        super.onDestroy()
    }

    @Deprecated("Compatibility with Android 11 and 12")
    override fun onBackPressed() = back()

    private fun back() {
        if (busy) Toast.makeText(this, "Așteaptă răspunsul.", Toast.LENGTH_SHORT).show()
        else previous?.invoke() ?: finish()
    }

    internal fun open() {
        val target = link ?: return expired()
        if (!target.isGuest) {
            val connected = SessionStore(applicationContext).hasSession()
            page("Invitație în echipă")
            label(if (target.kind == InviteKind.VENDOR)
                "Folosește contul care a primit invitația în organizația furnizorului."
                else "Folosește adresa care a primit invitația de colaborare.")
            label("Vei putea verifica rolul înainte de a accepta sau refuza.")
            action(if (connected) "Verifică invitația" else "Conectează-te") {
                transferred = true
                inviteLogin(ticket, useSession = true)
            }
            if (!connected) action("Creează un cont", false) {
                transferred = true
                inviteLogin(ticket, useSession = false, register = true)
            }
        } else if (target.photoTransfer.picking) {
            page("Pregătește fotografia")
        } else if (target.photoTransfer.running) {
            val generation = readGeneration
            page("Se verifică fotografia…")
            refreshGuestOnReturn = ::open
            val transfer = target.photoTransfer
            if (!transfer.stopRequested) action("Oprește trimiterea",false) {
                transfer.stopRequested = true
                label("Oprim trimiterea…")
            }
            fun awaitTransfer() {
                if (isFinishing || isDestroyed || generation != readGeneration) return
                if (link !== target) return expired()
                if (transfer.running) ui.scroll.postDelayed({ awaitTransfer() }, 500)
                else open()
            }
            awaitTransfer()
        } else if (target.photoTransfer.completed || target.photoEvent != null && target.photoUri != null) {
            resumeGuestPhoto()
        } else if (target.submitting) {
            page("Se verifică răspunsul…")
            ui.scroll.postDelayed({ if (!isFinishing && !isDestroyed) open() }, 500)
        } else if (target.kind == InviteKind.RSVP || target.uncertain || draft != null) showRsvp()
        else if (target.kind == InviteKind.COMPANION) companionGuide()
        else cover()
    }

    private fun beginPage(title: String, onBack: (() -> Unit)?) {
        refreshGuestOnReturn = null
        previous = onBack
        controls.clear()
        memberKey = ""
        window.insetsController?.hide(WindowInsets.Type.ime())
        ui.content.removeAllViews()
        ui.content.setPadding(0, 0, 0, ui.px(42))
        ui.content.isFocusableInTouchMode = true
        ui.content.requestFocus()
        ui.scroll.scrollTo(0, 0)
        ui.scroll.accessibilityPaneTitle = title
    }

    internal fun rsvpPage(title: String, onBack: () -> Unit) {
        beginPage(title, onBack)
        val row = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        val back = android.widget.ImageButton(this).apply {
            setImageResource(R.drawable.back)
            contentDescription = "Înapoi"
            setBackgroundColor(android.graphics.Color.TRANSPARENT)
            ui.fitIcon(this, 36)
            setOnClickListener { this@InviteActivity.back() }
        }
        row.addView(back, ui.minTouch, ui.minTouch)
        val heading = ui.text(title, 35, 760, true).apply { isAccessibilityHeading = true }
        row.addView(heading, LinearLayout.LayoutParams(0, -2, 1f))
        row.addView(View(this), ui.minTouch, 1)
        ui.add(row, ui.px(484), top = ui.gap(12))
    }

    internal fun page(title: String, onBack: (() -> Unit)? = null) {
        beginPage(title, onBack)
        ui.accessHeader(::back)
        label(title, true)
    }

    internal fun expired() {
        draft = null
        page("Redeschide invitația")
        label("Linkul nu mai este disponibil aici. Deschide din nou mesajul primit.")
        action("Închide") { finish() }
    }

    internal fun label(value: String, heading: Boolean = false) {
        if (value.isBlank()) return
        val title = if (heading) ui.text(value, 38, 730, true) else ui.text(value, 23, 460)
        title.isAccessibilityHeading = heading
        ui.add(title, ui.px(440), top = ui.gap(if (heading) 27 else 15))
    }

    internal fun action(value: String, primary: Boolean = true, run: () -> Unit): Button {
        val button = ui.action(value, primary) { if (!busy && !isFinishing && !isDestroyed) run() }
        button.setPadding(ui.px(12), ui.gap(10), ui.px(12), ui.gap(10))
        ui.add(button, ui.px(444), top = ui.gap(21))
        return button
    }

    internal fun field(caption: String, initial: String, maximum: Int, lines: Boolean = false,
                       parent: LinearLayout? = null): EditText {
        val value = EditText(this)
        value.id = View.generateViewId()
        value.isSaveEnabled = false
        value.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
        value.inputType = InputType.TYPE_CLASS_TEXT or (if (lines) InputType.TYPE_TEXT_FLAG_MULTI_LINE else 0)
        value.imeOptions = android.view.inputmethod.EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
        value.filters = arrayOf(InputFilter.LengthFilter(maximum))
        value.setText(remembered(caption, initial) { value.text.toString() })
        ui.style(value, 23, 460, false, INK)
        value.gravity = Gravity.START or Gravity.CENTER_VERTICAL
        value.minHeight = ui.minTouch
        value.background = ui.formOutline()
        value.setPadding(ui.px(16), ui.px(12), ui.px(16), ui.px(12))
        val title = ui.text(caption, 22, 630).apply { labelFor = value.id }
        if (parent == null) {
            ui.add(title, ui.px(444), top = ui.gap(18))
            ui.add(value, ui.px(444), top = ui.gap(8))
        } else {
            title.gravity = Gravity.START
            parent.addView(title, LinearLayout.LayoutParams(-1, -2).apply { topMargin = ui.px(12) })
            parent.addView(value, LinearLayout.LayoutParams(-1, -2).apply { topMargin = ui.px(8) })
        }
        return value
    }

    internal fun request(
        call: SarbatoApi.(InviteLink) -> JSONObject,
        failed: ((Throwable) -> Unit)? = null,
        done: (JSONObject) -> Unit
    ) {
        val target = link ?: return expired()
        if (busy || !target.isGuest) return
        val generation = readGeneration
        busy = true
        showDialog(AlertDialog.Builder(this).setMessage("Se verifică…").setCancelable(false))
        Thread({
            val result = runCatching { api.call(target) }
            runOnUiThread {
                if (generation != readGeneration || isFinishing || isDestroyed) return@runOnUiThread
                dialog?.dismiss()
                dialog = null
                busy = false
                if (link !== target) return@runOnUiThread expired()
                val error = result.exceptionOrNull()
                when {
                    error == null -> done(result.getOrThrow())
                    failed != null -> failed(error)
                    error is ApiError && error.status in listOf(401, 403, 404, 410) -> expired()
                    else -> {
                        page("Invitație indisponibilă")
                        label(if (error is ApiError) error.explanation else "Verifică internetul și încearcă din nou.")
                        action("Reîncarcă") { open() }
                    }
                }
            }
        }, "sarbato-guest").start()
    }

    internal fun cover() {
        refreshGuestOnReturn = ::cover
        draft = null
        request({ target ->
            val data = invitation(target.token)
            if (!target.markedAccess) {
                target.markedAccess = recordGuestInteraction {
                    publicLink("/guest/link-access", "POST", body("token" to target.token,
                        "source" to "guest_page", "idempotencyKey" to target.accessKey))
                }
            }
            data
        }) { data ->
            reveal(data) { renderInvitation(data) }
        }
    }

    private fun renderInvitation(data: JSONObject) {
        val household = data.getJSONObject("household")
        val zones = data.planItems("events").map { event ->
            event.planString("timezone")?.let { runCatching { ZoneId.of(it) }.getOrNull() }
        }
        val invitation = data.getJSONObject("invitation").withCountdownZone(zones.distinct().singleOrNull())
        val sections = invitation.getJSONObject("document").planItems("sections").filter { it.optBoolean("visible", true) }
        val title = "Pentru ${household.getString("name")}"
        val rsvp = data.planItems("events").any { it.optBoolean("rsvpEnabled") }
        val fallbackRsvp = rsvp && sections.none { section ->
            section.studioKind() == "rsvp" &&
                !section.getJSONObject("content").textFormat("buttonLabel", "mobile").optBoolean("hidden")
        }
        val hero = sections.firstOrNull()?.takeIf { it.studioKind() == "hero" }
        val illustrated = hero != null && ui.stationery(invitation.getJSONObject("settings")) != null &&
            hero.getJSONObject("content").planString("mediaId") == null
        val experience = invitation.optJSONObject("experience")
        val direct = experience?.planString("opening") == "direct"
        val envelope = experience?.optBoolean("enabled") == true && (
            experience.planString("opening") in listOf("matched", "model") ||
                experience.planString("opening") == null && experience.optString("style") == "envelope")
        if (envelope && hero != null) {
            rsvpPage(title) { finish() }
            val design = invitation.getJSONObject("settings")
            if (design.optString("template") == "bujor") ui.bujorBorder(invitation.openingHue())
            directInvitation(sections, design, GuestCover(title, fallbackRsvp), illustrated, sectionRsvp = rsvp, envelope = true)
        } else if (direct && hero != null) {
            rsvpPage("Direct") { finish() }
            directInvitation(sections, invitation.getJSONObject("settings"), GuestCover(title, fallbackRsvp), illustrated, sectionRsvp = rsvp)
        } else if (illustrated) {
            beginPage(title, null)
            ui.invitationDocument(invitation, ui.px(500), guestCover = GuestCover(title, fallbackRsvp), guestRsvp = rsvp)
        } else {
            page(title)
            ui.invitationDocument(invitation, ui.px(460), guestRsvp = rsvp)
            if (direct || envelope) action("Vezi programul") { companionGuide() }
            if (fallbackRsvp) action("Confirmă prezența") { showRsvp() }
        }
        refreshGuestOnReturn = ::cover
        action("Ghidul zilei", false) { companionGuide() }
        data.planItems("events").forEach { row ->
            label(row.getString("title"), true)
            row.planAt("startAt")?.let { at ->
                val zone = runCatching { ZoneId.of(row.getString("timezone")) }.getOrDefault(ZoneId.of("UTC"))
                label(at.atZone(zone).format(DateTimeFormatter.ofPattern("d MMMM yyyy · HH:mm z", planRo)))
            }
            listOf("locationName", "locationAddress", "description", "dressCode").forEach { key ->
                row.planString(key)?.let { label(it) }
            }
            eventActions(row)
        }
        if (!direct && invitation.optJSONObject("experience")?.optBoolean("enabled") == true)
            action("Revezi deschiderea", false) {
                request({ target -> this.invitation(target.token) }) { fresh ->
                    if (fresh.getJSONObject("household").planId() != household.planId()) return@request expired()
                    reveal(fresh, replay = true) { renderInvitation(fresh) }
                }
            }
        if (sections.isEmpty() && data.planItems("events").isEmpty()) label("Programul nu a fost publicat încă.")
    }
}

// Never hide an authorized invitation because an access marker could not be delivered.
internal fun recordGuestInteraction(send: () -> Unit): Boolean = try {
    send()
    true
} catch (error: java.io.IOException) {
    if (error is ApiError && error.status < 500 && error.status !in setOf(408, 429)) throw error
    false
}
