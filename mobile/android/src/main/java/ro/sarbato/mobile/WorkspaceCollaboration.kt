package ro.sarbato.mobile

import android.net.Uri
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.widget.LinearLayout
import android.text.InputType
import android.util.Patterns
import org.json.JSONObject
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

internal val roleNames = linkedMapOf(
    "couple_partner" to "Co-organizator",
    "wedding_planner" to "Organizator de evenimente",
    "family_collaborator" to "Colaborator din familie",
    "viewer" to "Vizualizator"
)

private fun JSONObject.moment(name: String): String =
    Instant.parse(getString(name)).atZone(ZoneId.systemDefault())
        .format(DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm", planRo))

internal fun WorkspaceFlow.team() {
    if ("team.read" !in event.capabilities) return restricted()
    request(call = { fetch(path("/members")) as JSONObject }) { data ->
        sectionPage("Echipă", { more() }, titleSize = if (roomyPortrait) 69 else 32)
        val tall = ui.height >= ui.px(1020) && activity.resources.configuration.fontScale <= 1.15f
        val full = tall && roomyPortrait
        add(ui.text(event.title, if (full) 36 else 22, 510), 0)
        val grants = event.capabilities
        add(ui.text("Membri", if (full) 99 else 36, 760, true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        }, if (full) 41 else if (tall) 58 else 28)
        if (tall) ui.add(android.widget.Space(activity), 1, ui.px(if (full) 9 else 31))
        data.planItems("members").filter { it.optString("status") == "active" }.forEach { member ->
            val self = member.getString("userId") == access.identity.userId
            val role = member.getString("role")
            val label = roleNames[role] ?: if (role == "couple_owner") "Proprietar" else "Membru"
            teamMemberRow((member.planString("name") ?: member.getString("email")) + if (self) " (tu)" else "",
                label, role != "couple_owner" && role != "couple_partner") {
                if (self || role == "couple_owner") message("Rolul acestui cont nu poate fi modificat aici.")
                else editMember(member)
            }
        }
        val invitations = data.planItems("invitations").filter { it.planString("workspaceId") == event.id }
        fun invitationRow(invitation: JSONObject, expired: Boolean) {
            val email = invitation.getString("email")
            val role = roleNames[invitation.getString("role")] ?: "Membru"
            val endpoint = path("/team-invitations/${invitation.planId()}")
            val expiry = if (expired) "Expirată la" else "Expiră la"
            teamInvitationRow(email, "$role · $expiry ${invitation.moment("expiresAt")}")
            if ("team.invite" in grants && event.status == "active") {
                val duplicate = invitations.any { it.planString("status") == "pending" &&
                    it.planId() != invitation.planId() && email.equals(it.planString("email"), true) }
                val resend = {
                    teamConfirm("Retrimiți invitația?", "$email · ${event.title}\nLinkul anterior devine invalid. Noul link expiră în 7 zile.\n$TEAM_RETURN_NOTICE", "Retrimite") {
                        teamChange(endpoint + "/resend", "POST", invitation = invitation)
                    }
                }
                val revoke = {
                    teamConfirm("Revoci invitația?", "$email nu va mai putea folosi linkul.", "Revocă") {
                        teamChange(endpoint, "DELETE", invitation = invitation)
                    }
                }
                if (full && !duplicate) pairedActions("Retrimite invitația", resend, "Revocă invitația", revoke)
                else {
                    if (!duplicate) button("Retrimite invitația", false, resend)
                    button("Revocă invitația", false, revoke)
                }
            }
        }
        for ((key, title) in listOf("pending" to "Invitații în așteptare", "expired" to "Invitații expirate")) {
            val rows = invitations.filter { it.planString("status") == key }
            if (rows.isNotEmpty()) text(title, true).apply {
                if (full) {
                    typeface = activity.resources.getFont(R.font.afacadflux)
                    fontVariationSettings = "'wght' 740"
                    setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(97))
                    setPaddingRelative(0, ui.px(18), 0, ui.px(4))
                }
                isAccessibilityHeading = true
            }
            rows.forEach { invitationRow(it, key == "expired") }
        }
        if ("team.invite" in grants && event.status == "active") {
            peopleStretch()
            button("Invită un coleg") { editMember(null) }.apply {
                if (full) {
                    ui.content.setPadding(0, 0, 0, ui.px(7))
                    minimumHeight = ui.px(80)
                    setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(46))
                    layoutParams = (layoutParams as LinearLayout.LayoutParams).apply { width = ui.px(462) }
                }
                val plus = ui.inlineIcon(R.drawable.people_directory_plus, if (full) 49 else 40).apply { setTint(currentTextColor) }
                centerIcon(this, plus)
            }
        }
    }
}

internal fun WorkspaceFlow.teamChange(endpoint: String, method: String, data: JSONObject? = null,
                                      invitation: JSONObject? = null) {
    val workspace = event.id
    val members = path("/members")
    val grant = if (method == "PATCH") "team.update_role" else "team.invite"
    if (event.status != "active" || grant !in event.capabilities) return restricted()
    retainDuringRestore(TeamChangeReturn)
    request(call = {
        fun directory() = fetch(members) as JSONObject
        val before = directory()
        val overrides = data?.optJSONArray("capabilityOverrides")
        val keys = if (overrides == null) emptyList() else
            List(overrides.length()) { overrides.getJSONObject(it).getString("capability") }
        val active = before.checkedTeamMembers(access.identity.userId, grant, keys)
        val email = invitation?.planString("email") ?: data?.planString("email")
        if (method == "PATCH") {
            val current = active.singleOrNull { endpoint == "$members/${it.planId()}" }
            if (current == null || current.planVersion() != data?.planVersion() ||
                current.getString("role") == "couple_owner" || current.planId("userId") == access.identity.userId)
                throw ApiError("VERSION_CONFLICT", 409)
        }
        if (invitation != null) {
            val current = before.planItems("invitations").singleOrNull { it.planId() == invitation.planId() }
            if (current == null || current.planId("workspaceId") != workspace || current.planVersion() != invitation.planVersion())
                throw ApiError("VERSION_CONFLICT", 409)
        }
        if (method == "POST" && email != null) {
            if (before.planItems("members").any { email.equals(it.planString("email"), true) })
                throw ApiError("ALREADY_IN_TEAM", 409)
            if (before.planItems("invitations").any { it.planString("status") == "pending" &&
                    email.equals(it.planString("email"), true) && it.planId() != invitation?.planId() })
                throw ApiError("ALREADY_INVITED", 409)
        }
        val saved = fetch(endpoint, method, data) as? JSONObject
        val after = directory()
        when (method) {
            "DELETE" -> check(after.planItems("invitations").none { it.planId() == requireNotNull(invitation).planId() } &&
                after.planItems("members").none { it.planString("email") == email })
            "PATCH" -> {
                val result = requireNotNull(saved)
                val row = after.planItems("members").single { it.planId() == result.planId() }
                check(endpoint == "$members/${row.planId()}" && row.planVersion() == result.planVersion() &&
                    row.planId("userId") == result.planId("userId") && row.planString("status") == "active" &&
                    row.planVersion() == requireNotNull(data).planVersion() + 1 &&
                    row.getString("role") == data.getString("roleTemplate") &&
                    row.has("capabilities") && result.has("capabilities") &&
                    row.officeStrings("capabilities").toSet() == result.officeStrings("capabilities").toSet())
            }
            else -> {
                val result = requireNotNull(saved)
                val row = after.planItems("invitations").single { it.planId() == result.planId() }
                check(row.planId("workspaceId") == workspace && row.planVersion() == result.planVersion() &&
                    row.planString("email") == email && row.planString("status") == "pending" &&
                    row.getString("role") == (invitation?.getString("role") ?: data?.getString("roleTemplate")))
            }
        }
    }, failure = { error ->
        if (error is ApiError && error.status == 403 && error.code != "USAGE_LIMIT_REACHED")
            restricted(teamAccessChanged = error.code == "TEAM_ACCESS_CHANGED")
        else when ((error as? ApiError)?.code) {
            "ALREADY_IN_TEAM" -> message("Această adresă aparține deja unui membru al echipei.")
            "ALREADY_INVITED" -> message("Există deja o invitație pentru această adresă. Poți retrimite linkul din Echipă.")
            "USAGE_LIMIT_REACHED" -> message("Ai atins limita de colaboratori. Invitațiile în așteptare ocupă și ele locuri.")
            "VERSION_CONFLICT", "INVITATION_REVOKED", "NOT_FOUND" ->
                teamConfirm("Echipa s-a schimbat", "Recitește lista înainte de a continua.", "Verifică") { team() }
            else -> if (error is ApiError && error.status < 500) message(error.explanation)
                else teamConfirm("Rezultat neconfirmat", "Verifică lista actuală înainte de o nouă trimitere.", "Verifică") { team() }
        }
    }) { team() }
}

internal fun WorkspaceFlow.teamFormAction(inviting: Boolean, label: String, click: () -> Unit) {
    if (!inviting) {
        button(label, click = click)
        return
    }
    // Let TalkBack target the individual fields, not the focusable container
    // that beginPage uses to dismiss the previous editor.
    ui.content.isFocusableInTouchMode = false
    ui.content.isFocusable = false
    ui.content.setPadding(0, 0, 0, ui.gap(27))
    ui.add(formButton(label, true, click).apply {
        minimumHeight = ui.controlHeight(91)
    }, ui.px(462), top = ui.gap(6))
}

internal fun WorkspaceFlow.editMember(member: JSONObject?, initialEmail: String = "", initialRole: String? = null) {
    val email = member?.getString("email")
    sectionPage(if (member == null) "Invită un coleg" else "Drepturi în echipă", { team() })
    protectPrivateForm(blockCapture = false)
    val fontScale = activity.resources.configuration.fontScale
    val roomy = member == null && ui.width / ui.density >= 360f && fontScale <= 1.15f
    // On the 500 px reference, centre all three glyphs at x64 and start
    // the field values at x100. Keep the compact and large-text widths.
    val fieldGap = ui.gap(if (roomy) 28 else 16)
    val fieldIcon = if (roomy) 54 else 32
    // The invite already identifies the event beside the calendar and in its
    // own field. Drop the repeated subtitle before hiding the bottom action.
    if (member != null || fontScale <= 1.4f) text(event.title).apply {
        gravity = Gravity.CENTER
        if (roomy) (layoutParams as LinearLayout.LayoutParams).topMargin = 0
    }
    // Share only spare height. Keep the existing label/control pairs and let the
    // extra gaps between them collapse in landscape or with the keyboard open.
    fun formSpace(weight: Float, before: View? = null) {
        if (member == null && event.status == "active" && "team.invite" in event.capabilities) {
            val index = before?.let { ui.content.indexOfChild(it) } ?: -1
            ui.content.addView(android.widget.Space(activity), index, LinearLayout.LayoutParams(1, 0, weight))
        }
    }
    if (email == null) {
        formSpace(7f)
        add(ui.text("Invită în echipă", 46, 770, true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        }, if (roomy) 38 else 26)
        formSpace(if (roomy) 12f else 14f)
        val context = listOfNotNull(event.title, event.eventDate?.let { java.time.LocalDate.parse(it).planDate() },
            event.location).joinToString(" · ")
        text(context).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            setCompoundDrawablesRelative(ui.setupIcon("calendar", if (roomy) 42 else 28, ui.ink), null, null, null)
            compoundDrawablePadding = ui.gap(if (roomy) 24 else 12)
        }
        formSpace(if (roomy) 10f else 12f)
    }
    val address = if (email == null) input("Email", initialEmail, type = EMAIL, limit = 320).apply {
        formSpace(5f, this)
        isSingleLine = true
        inputType = EMAIL
        // Keep a single email value and the email keyboard. At larger font
        // scales wrap the visible address instead of hiding the first part.
        if (fontScale > 1.15f) {
            setHorizontallyScrolling(false)
            maxLines = 4
            ellipsize = null
        }
        val icon = requireNotNull(activity.getDrawable(R.drawable.mail)).mutate()
        icon.setTint(ui.ink)
        icon.setBounds(0, 0, ui.iconPx(fieldIcon), ui.iconPx(fieldIcon))
        setCompoundDrawablesRelative(icon,null,null,null)
        compoundDrawablePadding = fieldGap
        setPaddingRelative(fieldGap, paddingTop, paddingEnd, paddingBottom)
    } else null
    val invalidAddress = address?.let { editor ->
        val warning = ui.text("Introdu o adresă de email validă.", 22, 610,
            explicitColor = if (ui.dark) 0xffffb4ae.toInt() else 0xffba151c.toInt()).apply {
            gravity = Gravity.START
            visibility = View.GONE
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        add(warning, 6)
        editor.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: android.text.Editable?) { warning.visibility = View.GONE }
        })
        warning
    }
    if (member != null && ui.height >= ui.px(940) && activity.resources.configuration.fontScale <= 1.15f) {
        memberRightsSummary(member)
    } else if (member != null) {
        text(member.getString("name"), true)
        text(requireNotNull(email))
        val rights = member.getJSONArray("capabilities")
        val enabled = List(rights.length(), rights::getString)
        val labels = mapOf("task.write" to "Editare sarcini", "budget.read" to "Vizualizare buget",
            "guest.read" to "Vizualizare participanți", "guest.write" to "Editare participanți",
            "team.invite" to "Invitare colegi", "document.read" to "Citire documente")
        text(labels.filterKeys { it in enabled }.values.joinToString(" · ").ifEmpty { "Acces limitat" })
    }
    if (event.status != "active") return
    val role = initialRole ?: member?.getString("role") ?: "viewer"
    if (member != null && role in roleNames) {
        val reference = TeamMemberRef(member)
        saveForm = { TeamDraft(reference, role) }
    }
    if (role !in roleNames) text("Rolul acestui membru nu poate fi modificat aici.")
    else if (member == null && "team.invite" in event.capabilities || member != null && "team.update_role" in event.capabilities) {
        val keys = roleNames.keys.toList()
        formSpace(8f)
        val labels = roleNames.values.toList()
        val selector = peopleChoice("Rol", labels, keys.indexOf(role))
        val reference = member?.let { TeamMemberRef(it) }
        saveForm = {
            keys.getOrNull(selector.selectedItemPosition)?.let {
                TeamDraft(reference, it, address?.text?.toString().orEmpty())
            }
        }
        fun android.widget.TextView.decorateRole() {
            // Only the drop-down choices need room for Android's check mark.
            (this as? android.widget.CheckedTextView)?.checkMarkDrawable = null
            val icon = requireNotNull(activity.getDrawable(R.drawable.workspace_people)).mutate().apply {
                setBounds(0, 0, ui.iconPx(fieldIcon), ui.iconPx(fieldIcon))
                setTint(ui.ink)
            }
            setCompoundDrawablesRelative(icon, null, ui.setupIcon("chevron", if (roomy) 42 else 25, ui.ink), null)
            compoundDrawablePadding = if (member == null) fieldGap else ui.gap(14)
        }
        if (member == null) {
            formSpace(5f, selector)
            // After a keyboard Tab from Email, the IME may finish opening only
            // after the spinner has focus. Never let it cover the role choices.
            val ime = WindowInsets.Type.ime()
            selector.setOnFocusChangeListener { view, focused ->
                if (focused) view.windowInsetsController?.hide(ime)
            }
            selector.setOnApplyWindowInsetsListener { view, insets ->
                if (view.isFocused && insets.isVisible(ime)) {
                    view.post { if (view.isFocused) view.windowInsetsController?.hide(ime) }
                }
                view.onApplyWindowInsets(insets)
            }
            // The outline replaces the native spinner arrow. Reserve space for
            // our chevron only once, on the selected row before it is measured.
            selector.setPaddingRelative(0, 0, 0, 0)
            if (ui.dark) selector.setPopupBackgroundDrawable(ui.box(ui.paper, ui.directoryRule, 12))
            selector.adapter = ui.choiceAdapter(labels, wrapChoices = true) {
                decorateRole()
                setPaddingRelative(fieldGap, ui.gap(8), ui.gap(if (roomy) 24 else 16), ui.gap(8))
                setTextColor(ui.ink)
            }
            selector.setSelection(keys.indexOf(role))
            formSpace(8f)
            text("Eveniment", true)
            formSpace(5f)
            text(event.title).apply {
                background = ui.formOutline()
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                setCompoundDrawablesRelative(ui.setupIcon("calendar", fieldIcon, ui.ink), null, null, null)
                compoundDrawablePadding = fieldGap
                minimumHeight = ui.minTouch
                setPaddingRelative(fieldGap, ui.gap(10), ui.gap(15), ui.gap(10))
            }
            peopleStretch(96f)
        } else {
            selector.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
                val label = selector.selectedView as? android.widget.TextView ?: return@addOnLayoutChangeListener
                if (label.compoundDrawablesRelative[2] == null) {
                    label.decorateRole()
                    label.setPadding(ui.gap(15), ui.gap(8), ui.gap(15), ui.gap(8))
                }
            }
        }
        teamFormAction(member == null, "Verifică accesul") {
            val recipient = email ?: address?.text.toString().trim().lowercase()
            if (address != null && !Patterns.EMAIL_ADDRESS.matcher(recipient).matches()) {
                invalidAddress?.visibility = View.VISIBLE
                address.requestFocus()
                address.post { if (address.isAttachedToWindow) ui.revealEditor() }
                return@teamFormAction
            }
            val selected = keys.getOrNull(selector.selectedItemPosition)
                ?: return@teamFormAction message("Alege un rol.")
            reviewRights(member, recipient, selected)
        }
    }
    if (member != null && "team.remove" in event.capabilities) {
        button("Revocă accesul", false) { removalReview(member) }
    }
}

private fun searchGroup(type: String) = when (type) {
    "shortcut" -> "ACȚIUNI RAPIDE"
    "task" -> "SARCINI"
    "phase", "milestone", "calendar_event" -> "PLAN ȘI CALENDAR"
    "member" -> "ECHIPĂ"
    "guest", "household", "check_in_session" -> "PARTICIPANȚI"
    "invitation", "campaign" -> "INVITAȚII"
    "vendor", "rfq", "offer", "booking", "review" -> "FURNIZORI"
    "budget_item" -> "BUGET"
    "payment_schedule" -> "PLĂȚI"
    "document", "contract" -> "DOCUMENTE"
    "copilot_conversation", "copilot_proposal" -> "ASISTENT"
    "guest_moment", "gallery" -> "FOTOGRAFII"
    else -> "ORGANIZARE"
}

private class SearchDraft(val typed: String, val submitted: Boolean, val start: Int, val end: Int,
                          val focused: Boolean, val keyboard: Boolean) : WorkspaceDraft {
    // Keep an unfinished query in memory, never results or a search to replay.
    override val retryAfterAccessFailure get() = !submitted && typed.isNotBlank()

    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || "planning.read" !in flow.event.capabilities) return false
        flow.searchPage(typed, submitted, this)
        return true
    }
}

private fun WorkspaceFlow.searchAllowed(result: JSONObject): Boolean {
    val rights = event.capabilities
    val active = event.status == "active"
    return when (result.getString("type")) {
        "shortcut" -> when (result.getString("id")) {
            "shortcut:new-task" -> active && "task.write" in rights
            "shortcut:new-event" -> active && "calendar.write" in rights && "calendar.read" in rights
            "shortcut:plan" -> "timeline.read" in rights || "task.read" in rights || "calendar.read" in rights
            "shortcut:timeline" -> "timeline.read" in rights
            else -> false
        }
        "payment_schedule" -> "budget.read" in rights && "payment.read" in rights
        "budget_item" -> "budget.read" in rights
        "guest", "household" -> "guest.read" in rights
        "task" -> "task.read" in rights
        "document" -> "document.read" in rights
        "vendor" -> "marketplace.read" in rights
        else -> true
    }
}

internal fun WorkspaceFlow.search(query: String = "", submitted: Boolean = query.isNotBlank()) =
    searchPage(query, submitted, null)

private fun WorkspaceFlow.searchPage(query: String, submitted: Boolean, draft: SearchDraft?) {
    sectionPage("Căutare", { more() }, titleSize = if (roomyPortrait) 69 else 32)
    pageProgress = true
    protectPrivateForm(blockCapture = false)
    ui.content.isFocusableInTouchMode = false
    ui.content.isFocusable = false
    var showingResults = submitted && query.isNotBlank()
    val caption = text("Caută în eveniment", true)
    val field = formInput(caption, query, InputType.TYPE_CLASS_TEXT, 120)
    if (roomyPortrait) field.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(45))
    // The IME can finish opening after Tab has already moved to Clear or a result.
    // Search has a single editor. Leave its keyboard alone while it holds focus.
    val ime = WindowInsets.Type.ime()
    field.setOnFocusChangeListener { view, focused ->
        if (!focused) view.windowInsetsController?.hide(ime)
    }
    field.setOnApplyWindowInsetsListener { view, insets ->
        if (!view.isFocused && insets.isVisible(ime)) {
            view.post {
                if (view.isAttachedToWindow && !view.isFocused) view.windowInsetsController?.hide(ime)
            }
        }
        view.onApplyWindowInsets(insets)
    }
    if (showingResults) {
        caption.visibility = View.GONE
        field.hint = caption.text
        field.setHintTextColor(ui.directoryMuted)
    }
    saveForm = {
        SearchDraft(field.text.toString(), showingResults, field.selectionStart, field.selectionEnd,
            field.isFocused, field.isFocused && field.rootWindowInsets?.isVisible(ime) == true)
    }
    val submit = guardedSearch { value ->
        if (value.length < 2) field.error = "Introdu cel puțin două caractere."
        else search(value)
    }
    val reset = guardedSearch { search() }
    field.imeOptions = android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH or
        android.view.inputmethod.EditorInfo.IME_FLAG_NO_EXTRACT_UI
    field.setOnEditorActionListener { _, action, _ ->
        if (action == android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH) { submit(field.clean()); true } else false
    }
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = maxOf(ui.minTouch, ui.px(64))
        translationX = ui.px(2).toFloat()
        background = ui.box(if (ui.dark) 0xff241d25.toInt() else 0xfff0edea.toInt(), radius = 20).apply {
            setStroke(maxOf(1, ui.px(1)), ui.directoryRule)
        }
    }
    val lens = requireNotNull(activity.getDrawable(R.drawable.people_directory_search)).mutate()
    lens.setTint(ui.ink)
    val edge = minOf(ui.px(33), ui.iconPx(50))
    lens.setBounds(0, 0, edge, edge)
    field.background = null
    field.setPaddingRelative(ui.px(20), ui.gap(8), ui.gap(6), ui.gap(8))
    field.setCompoundDrawablesRelative(lens, null, null, null)
    field.compoundDrawablePadding = ui.px(22)
    field.isSingleLine = true
    row.addView(field, LinearLayout.LayoutParams(0, -2, 1f))
    val clear = ui.action("×", false) {
        reset("")
    }.apply {
        ui.glyph(this, 43)
        contentDescription = "Șterge căutarea"
        setPadding(0, 0, 0, 0)
        background = null
    }
    row.addView(clear, ui.minTouch, ui.minTouch)
    ui.add(row, ui.px(452), top = ui.gap(if (showingResults) 41 else 8))
    val run = button("Caută") { submit(field.clean()) }
    val start = ui.content.childCount
    fun update(value: String) {
        clear.visibility = if (value.isEmpty()) View.GONE else View.VISIBLE
        // Editing ends this search. Re-typing the same text must not restore stale results.
        if (showingResults && value != query) {
            showingResults = false
            ui.content.removeViews(start, ui.content.childCount - start)
            checkpointEditor()
        }
        run.visibility = if (showingResults) View.GONE else View.VISIBLE
    }
    field.addTextChangedListener(object : android.text.TextWatcher {
        override fun onTextChanged(s: CharSequence, start: Int, before: Int, count: Int) = update(s.toString())
        override fun beforeTextChanged(s: CharSequence, start: Int, count: Int, after: Int) {}
        override fun afterTextChanged(s: android.text.Editable) {}
    })
    update(query)
    if (draft != null && !showingResults) {
        val length = field.length()
        field.setSelection(draft.start.coerceIn(0, length), draft.end.coerceIn(0, length))
        if (draft.focused && field.requestFocus() && draft.keyboard) field.post {
            if (field.isAttachedToWindow && field.isFocused && field.isEnabled)
                field.windowInsetsController?.show(ime)
        }
    }
    if (!showingResults) return
    checkpointEditor()
    val selected = event
    fun accessChanged(error: SearchAccessChanged) {
        if (error.workspace != event.id) return
        restrictSearchAccess(error.workspace, error.grants)
        if ("planning.read" in event.capabilities) search(query) else select(event.id)
    }
    request(call = { searchWorkspace(selected, query) }, failure = { error ->
        if (error is SearchAccessChanged) accessChanged(error)
        else if (error is ApiError && error.status == 403) restricted()
        else if (showingResults) {
            button("Reîncearcă căutarea") { submit(field.clean()) }
            text("Nu am putut încărca rezultatele. Verifică legătura la internet.")
        }
    }) { page ->
        if (!showingResults || event.id != selected.id) return@request
        val results = page.rows.filter { searchAllowed(it) }
        if (page.limited) text("Sunt afișate doar primele rezultate. Scrie un termen mai precis.")
        if (page.documentsUnavailable) {
            text("Nu am putut verifica documentele. Reîncearcă mai târziu.")
            button("Reîncearcă căutarea", false) { submit(field.clean()) }
        }
        if (results.isEmpty() && !page.documentsUnavailable) text("Nu am găsit rezultate. Încearcă alt termen.", true)
        val returnHere = { search(query) }
        fun openBudgetResult(payment: Boolean, show: BudgetSession.() -> Unit) {
            request(call = { loadSearchBudget(this@searchPage, selected, payment) }, failure = { error ->
                when {
                    error is SearchAccessChanged -> accessChanged(error)
                    error is ApiError && error.status == 403 -> restricted()
                    else -> message("Nu am putut deschide bugetul. Reia căutarea.")
                }
            }) { session -> if (event.id == selected.id) session.show() }
        }
        fun openPlanResult(permission: String, open: PlanSession.() -> Unit) {
            planning {
                restrictSearchAccess()
                when {
                    !can("planning.read") -> select(workspaceId)
                    !can(permission) || permission !in event.capabilities -> returnHere()
                    else -> open()
                }
            }
        }
        for ((group, matches) in results.groupBy { searchGroup(it.getString("type")) }) {
            val first = ui.content.childCount == start
            add(ui.text(group, if (roomyPortrait) 30 else 23, 720, explicitColor = ui.directoryMuted).apply {
                gravity = Gravity.START
                isAccessibilityHeading = true
                letterSpacing = if (roomyPortrait) .12f else .09f
            }, (if (first) 59 else 39) - (if (roomyPortrait) 5 else 0))
            matches.forEach { result ->
                val type = result.getString("type")
                val name = if (type == "shortcut") when (result.getString("id")) {
                    "shortcut:new-task" -> "Adaugă sarcină"
                    "shortcut:new-event" -> "Adaugă activitate în calendar"
                    "shortcut:timeline" -> "Deschide etapele planului"
                    else -> result.getString("title")
                } else result.getString("title")
                val value = result.planString("subtitle").orEmpty()
                val state = value.substringAfter(" · ").uppercase()
                val vendor = if (type == "vendor") page.vendors[result.optString("id")] else null
                val payment = if (type == "payment_schedule") page.balances[result.planId()] else null
                val subtitle = when (type) {
                    "check_in_session" -> when (state) {
                        "DRAFT" -> "Prezență · Ciornă"
                        "READY" -> "Prezență · Pregătită"
                        "OPEN" -> "Prezență · Deschisă"
                        "PAUSED" -> "Prezență · Pe pauză"
                        "CLOSED" -> "Prezență · Închisă"
                        "ARCHIVED" -> "Prezență · Arhivată"
                        else -> "Sesiune de prezență"
                    }
                    "contract" -> contractStates[state] ?: "Contract"
                    "budget_item" -> when (state) {
                        "PLANNED" -> "Planificată"
                        "QUOTED" -> "Ofertată"
                        "COMMITTED" -> "Angajată"
                        else -> scheduleStates[state] ?: "Poziție de buget"
                    }
                    "payment_schedule" -> payment?.status ?: "Plată"
                    "household" -> "Grup"
                    "vendor" -> vendor?.subtitle?.takeIf { it.isNotBlank() }
                        ?: value.split(", ").mapNotNull { vendorCategories[it.uppercase()] }.joinToString(", ")
                    else -> when (value) {
                        "meeting" -> if (type == "calendar_event") "Întâlnire" else value
                        "Invitat" -> if (type == "guest" && !peopleFamily) "Participant" else value
                        "not_started" -> "De făcut"
                        "completed" -> "Finalizată"
                        "in_progress" -> "În lucru"
                        "blocked" -> "Blocată"
                        "waiting" -> "În așteptare"
                        "archived" -> "Arhivată"
                        "Quick Create" -> "Adăugare rapidă"
                        "Milestone" -> "Reper"
                        else -> value
                    }
                }
                val icon = when (type) {
                    "task" -> if (value == "completed") R.drawable.plan_task_tick else R.drawable.workspace_plan
                    "phase", "milestone" -> R.drawable.workspace_plan
                    "budget_item", "payment_schedule" -> R.drawable.people_directory_budget
                    "contract", "document" -> R.drawable.contract_sheet
                    "calendar_event" -> R.drawable.plan_task_day
                    "member", "guest" -> R.drawable.plan_task_assignee
                    "household", "vendor" -> R.drawable.workspace_people
                    else -> R.drawable.plan_task_state
                }
                inboxRow(name, icon, subtitle, null, searchType = type, cover = vendor?.cover, balance = payment?.outstanding) {
                    // A detail read can fail after a reassignment or revocation.
                    // Drop the titles before the request, including behind dialogs.
                    search(query, submitted = false)
                    checkpointEditor()
                    when (type) {
                    "shortcut" -> when (result.getString("id")) {
                        "shortcut:new-task" -> planning { if (requireAccess("task.write")) editTask(back = returnHere) }
                        "shortcut:new-event" -> planning { appointment(null, today, returnHere, { agenda(it, false, returnHere) }, false) }
                        "shortcut:plan", "shortcut:timeline" -> plan()
                        else -> message("Această acțiune nu este disponibilă.")
                    }
                    "task" -> openPlanResult("task.read") { detail(result.planId(), returnHere) }
                    "phase", "milestone" -> {
                        val id = result.planId()
                        fun refresh() {
                            openPlanResult("timeline.read") {
                                load({ base -> fetch("$base/timeline") as JSONObject }) { timeline ->
                                    if (type == "phase") {
                                        val row = timeline.planItems("phases").find { it.planId() == id }
                                        if (row == null) returnHere() else phaseDetail(row, returnHere)
                                    } else {
                                        val row = timeline.planMilestones().find { it.planId() == id }
                                        if (row == null) returnHere() else {
                                            sectionPage("Reper", returnHere)
                                            milestoneCard(row, ::refresh)
                                        }
                                    }
                                }
                            }
                        }
                        refresh()
                    }
                    "member" -> team()
                    "calendar_event" -> openPlanResult("calendar.read") {
                        openSource(
                            body("sourceType" to "native_event","sourceId" to result.planId()), today,returnHere)
                    }
                    "household" -> openPlanResult("guest.read") { flow.household(result.planId(), returnHere, name) }
                    "guest" -> openPlanResult("guest.read") { flow.participant(result.planId(), returnHere) }
                    "gallery", "guest_moment" -> planning { moments() }
                    "check_in_session" -> openPlanResult("check_in.read") {
                        attendanceReturn = returnHere
                        attendance(result.planId())
                    }
                    "contingency_plan" -> planning { reserves() }
                    "risk" -> openPlanResult("risk.read") { risk(result.planId(), returnHere) }
                    "risk_mitigation" -> planning { risks() }
                    "automation_rule" -> planning { rules() }
                    "wedding_day_plan" -> openPlanResult("wedding_day.read") { schedule(result.planId(), returnHere) }
                    "run_of_show_item", "wedding_day_checklist_item",
                    "wedding_day_incident", "wedding_day_decision", "wedding_day_announcement" -> planning { coordination() }
                    "review" -> planning { closing() }
                    "vendor" -> vendorFromSearch(result, returnHere)
                    "rfq" -> quoteRequest(result.planId())
                    "offer" -> offerFromSearch(result, returnHere)
                    "booking" -> budgetBooking(result.planId(), returnHere)
                    "invitation" -> studio()
                    "campaign" -> distribution()
                    "document" -> openPlanResult("document.read") {
                        flow.documentDetail(result.planId(), returnTo = returnHere)
                    }
                    "menu", "allergy_issue" -> logisticsMenus()
                    "seating_plan", "seating_table" -> peopleTables()
                    "transport_route", "transport_stop" -> transportPlans()
                    "accommodation_property", "accommodation_room" -> accommodation()
                    "copilot_proposal" -> openProposal(result.planId(), returnHere)
                    "budget_item", "payment_schedule" -> openBudgetResult(type == "payment_schedule") {
                        val schedule = if (type == "payment_schedule") schedules.find { it.planId() == result.planId() } else null
                        val itemId = if (type == "budget_item") result.planId() else schedule?.planId("budgetItemId")
                        val line = items.find { it.planId() == itemId }
                        if (line == null) message("Poziția nu mai este disponibilă.")
                        else if (schedule == null) item(line, returnHere) else scheduleDetail(line, schedule, returnHere)
                    }
                    "contract" -> budgetContract(result.planId(), returnHere)
                    "copilot_conversation" -> conversation(result.planId())
                    else -> message(listOf(name, subtitle).joinToString("\n"))
                    }
                }
            }
        }
    }
}

private fun JSONObject.dayLabel(key: String): String {
    val day = Instant.parse(getString(key)).atZone(ZoneId.systemDefault()).toLocalDate()
    val today = java.time.LocalDate.now()
    return when (day) {
        today -> "Azi"
        today.minusDays(1) -> "Ieri"
        else -> day.planDate()
    }
}

// A scan event names a stored object, not the document in the library.
// Neither the activity log nor the inbox grants access to the original filename.
private fun scanLabel(kind: String?) = when (kind) {
    "document_verified" -> "Document verificat"
    "document_quarantined" -> "Document mutat în carantină"
    else -> null
}

internal enum class InboxOrigin { MORE, HOME, PEOPLE, BUDGET }

// Keep only the route. Re-read the inbox after the user and event have been verified.
private data class InboxReturn(val cursor: String?, val onlyUnread: Boolean, val origin: InboxOrigin,
                               val selected: String? = null) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if ("workspace.read" !in flow.event.capabilities) return false
        flow.resumeReadOnReturn(this) { flow.notifications(cursor, onlyUnread, origin, selected) }
        return true
    }
}

internal fun WorkspaceFlow.notifications(cursor: String? = null, onlyUnread: Boolean = false,
    origin: InboxOrigin = InboxOrigin.MORE, selected: String? = null) {
    val route = InboxReturn(cursor, onlyUnread, origin)
    val reload = { notifications(cursor, onlyUnread, origin) }
    val back = {
        when {
            cursor != null -> notifications(null, onlyUnread, origin)
            origin == InboxOrigin.HOME -> home()
            origin == InboxOrigin.PEOPLE && "guest.read" in event.capabilities -> people()
            origin == InboxOrigin.BUDGET && "budget.read" in event.capabilities -> budget()
            else -> more()
        }
    }
    request(call = {
        val count = (fetch(path("/notifications/unread-count")) as JSONObject).getInt("count")
        val results = linkedMapOf<String,JSONObject>()
        val visited = mutableSetOf<String>()
        var next = cursor
        // The API paginates all records. Skip pages containing only read notifications.
        do {
            val query = next?.let { "?cursor=${Uri.encode(it)}" }.orEmpty()
            val page = fetch(path("/notifications$query")) as JSONObject
            for (row in page.planItems()) {
                if (row.planString("workspaceId") != event.id) continue
                if (!onlyUnread || row.isNull("readAt")) results[row.planId()] = row
            }
            next = page.planString("nextCursor")
            check(next == null || visited.add(next))
        } while (onlyUnread && results.isEmpty() && count > 0 && next != null)
        Triple(results.values.toList(), count, next)
    }) { (rows, count, next) ->
        sectionPage("Notificări", back, settings = { notificationOptions(reload) },
            titleSize = if (roomyPortrait) 69 else 32)
        pageProgress = true
        protectPrivateForm(blockCapture = false)
        saveForm = { route }
        val tall = ui.height >= ui.px(1020) && activity.resources.configuration.fontScale <= 1.15f
        val tabs = android.widget.LinearLayout(activity).apply {
            background = ui.box(if (ui.dark) 0xff322637.toInt() else 0xfff0ebed.toInt(),radius=16)
            val pad = ui.gap(3).coerceAtLeast(1)
            setPadding(pad,pad,pad,pad)
        }
        listOf("Toate","Necitite").forEachIndexed { index, title ->
            val selected = (index == 1) == onlyUnread
            val tab = ui.action(title, selected) { if (!selected) notifications(null, index == 1, origin) }
            if (tall && roomyPortrait) tab.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(43))
            tab.isSelected = selected
            if (!selected) tab.background = null
            tabs.addView(tab,android.widget.LinearLayout.LayoutParams(0,-2,1f))
        }
        ui.add(tabs, ui.px(462), top = ui.gap(if (tall) 47 else 20))
        text(event.title)
        if (rows.isEmpty()) text(if (onlyUnread) "Ai citit toate notificările." else "Nu ai notificări.")
        var day = ""
        for (row in rows) {
            val label = row.dayLabel("createdAt")
            if (day != label) {
                ui.add(ui.text(label.uppercase(planRo), if (tall && roomyPortrait) 30 else 22, 730, explicitColor = ui.directoryMuted).apply {
                    gravity = Gravity.START
                    isAccessibilityHeading = true
                    letterSpacing = .09f
                    if (tall) setPadding(0, 0, 0, ui.gap(if (roomyPortrait) 16 else 21))
                }, ui.px(454), top = ui.gap(if (day.isNotEmpty() && tall) 58 else 24))
            }
            day = label
            val unread = row.isNull("readAt")
            val endpoint = path("/notifications/${row.planId()}")
            val setupNotice = row.planString("kind") == "onboarding" &&
                row.planString("actionUrl") == "/plan?generate=1"
            val otherEvent = setupNotice && event.eventType != "wedding"
            val link = row.planString("actionUrl")
            val kind = row.planString("kind")
            val scan = scanLabel(kind)
            val taskNotice = kind == "task_assigned" || kind == "task_reminder" ||
                link?.startsWith("/plan?task=") == true || link?.startsWith("/tasks?task=") == true
            val title = when {
                scan != null -> scan
                otherEvent && row.getString("title") == "Configurarea nunții este gata" ->
                    "Configurarea evenimentului este gata"
                kind == "task_assigned" -> "Ai primit o sarcină"
                kind == "task_reminder" -> "Memento pentru o sarcină"
                taskNotice -> "Actualizare la o sarcină"
                else -> row.getString("title")
            }
            val graphic = when (row.planString("module")) {
                "guests", "rsvp", "team" -> R.drawable.workspace_people
                "calendar", "planning", "event_day" -> R.drawable.plan_task_day
                "documents", "contracts" -> R.drawable.contract_sheet
                "payments", "budget" -> R.drawable.people_directory_budget
                "invitations", "offers" -> R.drawable.mail
                else -> R.drawable.workspace_bell
            }
            val time = Instant.parse(row.getString("createdAt")).atZone(ZoneId.systemDefault())
                .format(DateTimeFormatter.ofPattern("HH:mm",planRo))
            fun renderNotice(detail: String, canOpen: Boolean = true) {
                sectionPage(title,reload)
                protectPrivateForm(blockCapture = false)
                saveForm = { route.copy(selected = row.planId()) }
                text(if (otherEvent && detail == "Datele au fost salvate. Următorul pas este propunerea planului nunții.")
                    "Datele evenimentului au fost salvate." else detail)
                if (setupNotice && !otherEvent && peopleCan("workspace.update") && "planning.read" in event.capabilities)
                    button("Deschide") { onboarding() }
                else if (canOpen) destination(link)?.let { button("Deschide", click = it) }
                button(if (unread) "Marchează ca citită" else "Marchează ca necitită") {
                    request(call = { fetch(endpoint, "PATCH", body("read" to unread), row.planVersion()) }) {
                        reload()
                    }
                }
                button("Șterge notificarea", false) {
                    confirm("Ștergi notificarea?", title, "Șterge") {
                        request(call = { fetch(endpoint, "DELETE") }) { notifications(null, onlyUnread, origin) }
                    }
                }
            }
            fun openNotice() {
                if (scan != null) {
                    val denied = "Documentul nu mai este disponibil."
                    val selectedEvent = event.id
                    if (link != "/documents" || "document.read" !in event.capabilities)
                        return renderNotice(denied, false)
                    request(call = {
                        val scope = fetch("/workspaces/$selectedEvent/bootstrap") as JSONObject
                        check(scope.getJSONObject("workspace").planId() == selectedEvent)
                        val flags = scope.getJSONObject("membership").getJSONArray("capabilities")
                        List(flags.length(), flags::getString).toSet()
                    }, failure = { error ->
                        if (error is ApiError && error.status == 403) restricted()
                        else message("Nu am putut verifica accesul la documente. Încearcă din nou.")
                    }) { grants ->
                        restrictSearchAccess(selectedEvent, grants)
                        if (event.id != selectedEvent || "document.read" !in event.capabilities)
                            renderNotice(denied, false)
                        else renderNotice(if (kind == "document_verified") "Fișierul a trecut verificarea de securitate."
                            else "Fișierul a fost blocat de verificarea de securitate.")
                    }
                    return
                }
                if (!taskNotice) return renderNotice(row.getString("body"))
                // Inbox visibility alone does not grant access to the named task.
                // A reassignment may invalidate the projection while the list is open.
                val raw = link?.substringAfter("?task=", "")
                val id = raw?.let { runCatching { java.util.UUID.fromString(it).toString() }.getOrNull() }
                val unavailable = "Sarcina nu mai este disponibilă."
                if (id == null || link !in setOf("/plan?task=$id", "/tasks?task=$id") ||
                    "task.read" !in event.capabilities) return renderNotice(unavailable, false)
                val taskPath = path("/tasks/$id")
                request(call = {
                    val task = fetch(taskPath) as JSONObject
                    check(task.planId() == id)
                    task.getString("title")
                }, failure = { error ->
                    when {
                        error is ApiError && error.status == 403 -> restricted(AccessRestriction.TASK)
                        error is ApiError && error.status == 404 -> renderNotice(unavailable, false)
                        else -> message("Nu am putut verifica sarcina. Încearcă din nou.")
                    }
                }) { currentTitle -> renderNotice(currentTitle) }
            }
            if (selected == row.planId()) {
                openNotice()
                return@request
            }
            inboxRow(title, graphic, if (unread) "Necitită · $time" else time, unread, action = ::openNotice)
        }
        next?.let { button("Mai vechi", false) { notifications(it, onlyUnread, origin) } }
        if (count > 0) button("Marchează toate ca citite", false) {
            confirm("Marchezi toate notificările?", "Necitite · $count", "Marchează") {
                request(call = { fetch(path("/notifications/mark-all-read"), "POST") }) { notifications(null, onlyUnread, origin) }
            }
        }
    }
}

private val historyCategories = linkedMapOf(
    "planning" to "Planificare", "team" to "Echipă", "workspace" to "Eveniment",
    "onboarding" to "Configurare", "calendar" to "Calendar", "guests" to "Persoane",
    "rsvp" to "Confirmări", "invitations" to "Invitații", "campaigns" to "Campanii",
    "creative" to "Inspirație și decor", "gallery" to "Galerie", "guest_moments" to "Momente",
    "seating" to "Așezare la mese", "transport" to "Transport", "accommodation" to "Cazare",
    "finance" to "Buget", "commercial" to "Furnizori și contracte", "copilot" to "Asistent",
    "documents" to "Documente", "secure_commerce" to "Contracte și documente",
    "wedding_day" to "Ziua evenimentului", "timeline" to "Program", "risks" to "Riscuri",
    "contingency" to "Planuri de rezervă", "post_wedding" to "După eveniment"
)

private fun WorkspaceFlow.activityRow(summary: String, icon: Int, detail: String, continued: Boolean, open: () -> Unit) {
    val tall = ui.height >= ui.px(1020) && activity.resources.configuration.fontScale <= 1.15f
    val badge = if (tall) ui.px(62) else ui.gap(62)
    val row = LinearLayout(activity).apply {
        minimumHeight = if (tall) maxOf(ui.minTouch, ui.px(112)) else ui.controlHeight(100)
        isFocusable = true
        setOnClickListener(pageClick(open))
    }
    val track = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        addView(android.widget.ImageView(activity).apply {
            setImageResource(icon)
            setColorFilter(ui.brandColor)
            val paper = if (icon == R.drawable.contract_sheet)
                (if (ui.dark) 0xff284431.toInt() else 0xffdcebd4.toInt()) else ui.directoryTint
            background = ui.box(paper, radius = 32)
            ui.fitIcon(this, if (tall) 50 else 32, badge)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, badge, badge)
        if (continued) addView(View(activity).apply {
            setBackgroundColor(ui.directoryTint)
        },LinearLayout.LayoutParams(ui.gap(2).coerceAtLeast(1),0,1f))
    }
    row.addView(track,LinearLayout.LayoutParams(if (tall) ui.px(66) else ui.gap(66),-1))
    row.addView(LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(if (tall) ui.px(20) else ui.gap(20),ui.gap(4),0,ui.gap(22))
        addView(ui.text(summary, if (roomyPortrait) 43 else 25,690).apply { gravity = Gravity.START },-1,-2)
        addView(ui.text(detail, if (roomyPortrait) 34 else 20,440).apply {
            gravity = Gravity.START
            setTextColor(ui.directoryMuted)
            setPadding(0,ui.gap(7),0,0)
        },-1,-2)
    },LinearLayout.LayoutParams(0,-2,1f))
    add(row,0)
}

internal fun WorkspaceFlow.history(cursor: String? = null, category: String? = null) {
    if ("workspace.read" !in event.capabilities) return restricted()
    val endpoint = path("/activity?limit=50") +
        (cursor?.let { "&cursor=${Uri.encode(it)}" } ?: "") +
        (category?.let { "&category=${Uri.encode(it)}" } ?: "")
    request(call = { fetch(endpoint) as JSONObject }) { data ->
        sectionPage("Activitate", {
            when {
                cursor != null -> history(category = category)
                category != null -> history()
                else -> more()
            }
        }, filter = {
            selectOption("Categoria activității", listOf("Toate categoriile") + historyCategories.values) {
                history(category = historyCategories.keys.elementAtOrNull(it - 1))
            }
        }, titleSize = if (roomyPortrait) 69 else 32)
        pageProgress = true
        protectPrivateForm(blockCapture = false)
        text(event.title)
        if (category != null) {
            text(historyCategories[category] ?: "Categorie selectată", true)
            button("Toate categoriile", false) { history() }
        }
        val rows = data.planItems()
        if (rows.isEmpty()) text("Nu există activitate în această selecție.")
        var lastDay = ""
        for ((index, row) in rows.withIndex()) {
            val day = row.dayLabel("occurredAt")
            if (index > 0 && day != lastDay) directoryDivider()
            if (lastDay != day) text(day,true).apply {
                isAccessibilityHeading = true
                if (roomyPortrait) setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(43))
                if (ui.height >= ui.px(1020) && activity.resources.configuration.fontScale <= 1.15f)
                    setPaddingRelative(0, ui.px(if (roomyPortrait) 8 else 14), 0, ui.px(if (roomyPortrait) 22 else 27))
            }
            lastDay = day
            val actor = row.planString("actorName") ?: "Sarbato"
            val isTask = row.planString("entityType").equals("task", ignoreCase = true)
            // An activity summary can outlive the reader's access to the task.
            val summary = scanLabel(row.planString("action")) ?: if (isTask) when (row.planString("action")) {
                "task_created" -> "Sarcină creată"
                "task_assigned" -> "Sarcină atribuită"
                "task_deleted" -> "Sarcină ștearsă"
                "task_copied" -> "Sarcină duplicată"
                "task_completed" -> "Sarcină finalizată"
                else -> "Sarcină actualizată"
            } else row.getString("summary").let {
                when {
                    row.planString("category") != "onboarding" -> it
                    it == "Onboardingul nunții este pregătit pentru generarea planului." ->
                        "Configurarea evenimentului este gata."
                    row.planString("action") == "draft_updated" && it.startsWith("Onboarding salvat la pasul ") ->
                        "Configurarea a fost salvată la pasul " + it.removePrefix("Onboarding salvat la pasul ")
                    else -> it
                }
            }
            val icon = when (row.planString("category")) {
                "team", "guests", "rsvp", "seating" -> R.drawable.workspace_people
                "calendar", "wedding_day", "timeline" -> R.drawable.plan_task_day
                "commercial", "finance" -> R.drawable.people_directory_budget
                "documents", "secure_commerce" -> R.drawable.contract_sheet
                "planning" -> R.drawable.plan_task_state
                "invitations", "campaigns" -> R.drawable.mail
                else -> R.drawable.workspace_edit
            }
            val time = Instant.parse(row.getString("occurredAt")).atZone(ZoneId.systemDefault())
                .format(DateTimeFormatter.ofPattern("HH:mm", planRo))
            val continued = rows.getOrNull(index + 1)?.dayLabel("occurredAt") == day
            activityRow(summary, icon, "$actor · $time", continued) {
                val id = row.planString("entityId")?.let { runCatching { java.util.UUID.fromString(it).toString() }.getOrNull() }
                val grants = event.capabilities
                fun render(taskTitle: String? = null) {
                    sectionPage("Detalii activitate", { history(cursor,category) })
                    text(summary,true)
                    text("$actor · ${row.moment("occurredAt")}")
                    if (isTask) {
                        protectPrivateForm(blockCapture = false)
                        if (taskTitle == null || id == null) text("Sarcina nu mai este disponibilă.")
                        else {
                            text(taskTitle)
                            button("Deschide sarcina") { planning { detail(id) { history(cursor,category) } } }
                        }
                    } else if (id != null) when (row.planString("entityType")?.lowercase()) {
                        "document", "vaultdocument" -> if ("document.read" in grants) button("Deschide documentul") { documentDetail(id) }
                        "contract", "vendorcontract" -> if ("contract.read" in grants) button("Deschide contractul") { budgetContract(id) }
                        "guest" -> if ("guest.read" in grants) button("Deschide persoana") { participant(id) }
                        "invitation_site" -> if ("invitation.read" in grants) button("Deschide invitația") { studio() }
                    }
                    button("Vezi aceeași categorie", false) { history(category = row.getString("category")) }
                }
                if (isTask && id != null && "task.read" in grants) {
                    val endpoint = path("/tasks/$id")
                    request(call = {
                        val task = fetch(endpoint) as JSONObject
                        check(task.planId() == id)
                        task.getString("title")
                    }, failure = { error ->
                        if (error is ApiError && error.status in setOf(403, 404)) render()
                        else message("Nu am putut verifica sarcina. Încearcă din nou.")
                    }) { render(it) }
                } else render()
            }
        }
        data.planString("nextCursor")?.let { button("Mai vechi", false) { history(it, category) } }
    }
}

internal fun WorkspaceFlow.notificationIncident(id: String) {
    if ("incident.read" !in event.capabilities) return restricted()
    val resource = path("/event-day/incidents/${java.util.UUID.fromString(id)}")
    request(call = {
        val row = fetch(resource) as JSONObject
        require(row.planId("workspaceId") == event.id && row.planId() == id)
        row
    }) { row ->
        sectionPage("Incident", { notifications() })
        text(row.getString("title"),true)
        text(row.stateLabel() + " · " + row.moment("startedAt"))
        if (row.optBoolean("restricted")) text("Detaliile private sunt restricționate.")
        else row.planString("descriptionPrivate")?.let { text(it) }
        row.planItems("updates").forEach { update ->
            card(update.moment("occurredAt"), update.planString("body") ?: "Actualizare privată")
        }
        if ("wedding_day.read" in event.capabilities) button("Deschide programul") {
            planning { schedule(row.planId("planId")) }
        }
    }
}
