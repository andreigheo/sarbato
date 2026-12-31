package ro.sarbato.mobile

import android.graphics.drawable.LayerDrawable
import android.text.style.ForegroundColorSpan
import org.json.JSONArray
import org.json.JSONObject

internal const val TEAM_RETURN_NOTICE =
    "Dacă revine în echipă, colegul poate vedea din nou sarcinile private rămase pe numele său, inclusiv cele încheiate."

private val teamRights = linkedMapOf(
    "Plan" to linkedMapOf("planning.read" to "Vezi planul", "task.read" to "Vezi sarcini",
        "task.write" to "Editezi sarcini", "task.assign" to "Atribui sarcini", "calendar.read" to "Vezi calendarul",
        "calendar.write" to "Editezi calendarul",
        "task.read_private" to "Vezi și sarcinile private ale altor colegi"),
    "Participanți" to linkedMapOf("guest.read" to "Vezi lista", "guest.write" to "Editezi lista",
        "guest.read_pii" to "Vezi date de contact", "rsvp.read" to "Vezi confirmările"),
    "Buget" to linkedMapOf("budget.read" to "Vezi bugetul", "budget.write" to "Editezi bugetul",
        "expense.read" to "Vezi cheltuielile", "expense.write" to "Editezi cheltuielile",
        "payment.read" to "Vezi plățile", "payment.write" to "Înregistrezi plăți",
        "payment.confirm" to "Confirmi, contești sau anulezi plăți și înregistrezi rambursări",
        "budget.export" to "Exporți bugetul și scadențele"),
    "Documente" to linkedMapOf("document.read" to "Vezi documente", "document.upload" to "Încarci documente",
        "document.download" to "Descarci documente", "contract.read" to "Vezi contracte"),
    "Invitații" to linkedMapOf("invitation.read" to "Vezi invitația", "invitation.write" to "Editezi invitația",
        "invitation.publish" to "Publici invitația", "rsvp.configure" to "Configurezi formularul",
        "invitation.manage_recipients" to "Gestionezi destinatarii"),
    "Coordonare" to linkedMapOf("wedding_day.read" to "Vezi programul", "check_in.read" to "Vezi prezența",
        "incident.read" to "Vezi incidentele", "announcement.read" to "Vezi anunțurile"),
    "Logistică" to linkedMapOf("menu.read" to "Vezi meniurile", "menu.write" to "Editezi meniurile",
        "seating.read" to "Vezi așezarea", "seating.assign" to "Atribui locuri",
        "transport.read" to "Vezi transportul", "accommodation.read" to "Vezi cazarea")
)

private fun JSONArray.rights() = List(length(), ::getString).toSet()

private fun rightSymbol(section: String) = when (section) {
    "Plan" -> R.drawable.calendar
    "Participanți" -> R.drawable.workspace_people
    "Buget" -> R.drawable.workspace_budget
    "Documente" -> R.drawable.team_document
    "Invitații" -> R.drawable.studio_mail
    "Coordonare" -> R.drawable.plan_task_bell
    else -> R.drawable.people_directory_ride
}

private fun WorkspaceFlow.rightPresentation(section: String, enabled: List<String>, primary: Boolean)
        : Triple<String, android.text.SpannableString, LayerDrawable> {
    val summary = when {
        enabled.isEmpty() -> "Fără acces"
        enabled.any { it.endsWith(".write") || it.endsWith(".configure") } -> "Editare"
        enabled.any { !it.substringAfter('.').startsWith("read") } -> "Acces personalizat"
        else -> "Doar citire"
    }
    val denied = enabled.isEmpty()
    val warning = if (ui.dark) 0xffffb4ae.toInt() else 0xffba151c.toInt()
    val label = android.text.SpannableString("$section\n\uFFFC $summary")
    val marker = if (denied) ui.inlineIcon(R.drawable.team_denied, 26).apply { setTint(warning) }
        else ui.inlineIcon(R.drawable.rsvp_checked, 26)
    label.setSpan(android.text.style.ImageSpan(marker, android.text.style.DynamicDrawableSpan.ALIGN_CENTER),
        section.length + 1, section.length + 2, 0)
    label.setSpan(android.text.style.RelativeSizeSpan(.83f), section.length + 2, label.length, 0)
    label.setSpan(ForegroundColorSpan(ui.directoryMuted),
        section.length + 1, label.length, 0)
    val tint = when {
        denied -> if (ui.dark) 0xff4b2824.toInt() else 0xfffde1de.toInt()
        section == "Documente" -> if (ui.dark) 0xff443545.toInt() else 0xffdaead3.toInt()
        else -> ui.directoryTint
    }
    val glyph = requireNotNull(activity.getDrawable(rightSymbol(section))).mutate().apply {
        setTint(if (denied) warning else ui.ink)
    }
    val edge = ui.iconPx(if (primary) 84 else 72)
    val inset = (edge - ui.iconPx(if (primary) 42 else 36)) / 2
    val icon = LayerDrawable(arrayOf(ui.box(tint, radius = 42), glyph)).apply {
        setLayerInset(1, inset, inset, inset, inset)
        setBounds(0, 0, edge, edge)
    }
    return Triple(summary, label, icon)
}

internal fun WorkspaceFlow.memberRightsSummary(member: JSONObject) {
    val enabled = member.getJSONArray("capabilities").rights()
    peopleRow(member.getString("name"), member.getString("email"), person = true)
    for ((section, entries) in teamRights.entries.take(4)) {
        val (summary, label, icon) = rightPresentation(section, entries.keys.filter { it in enabled }, true)
        add(ui.text("", 22, 630).apply {
            text = label
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            contentDescription = "$section · $summary"
            setCompoundDrawablesRelative(icon, null, null, null)
            compoundDrawablePadding = ui.px(23)
            minimumHeight = ui.controlHeight(108)
            setPaddingRelative(ui.gap(12), ui.gap(6), ui.gap(12), ui.gap(6))
        }, 0)
        directoryDivider()
    }
    if ("team.invite" in enabled) text("Invitare colegi")
}

internal fun WorkspaceFlow.reviewRights(member: JSONObject?, recipient: String, role: String,
                                       retained: TeamRightsState? = null) {
    val catalog = activity.assets.open("role-templates.json").bufferedReader().use { JSONObject(it.readText()) }
    val defaults = catalog.getJSONObject("roles").getJSONArray(role).rights()
    val reserved = catalog.getJSONArray("reserved").rights()
    val actual = member?.getJSONArray("capabilities")?.rights()
    val sameRole = member?.getString("role") == role
    val currentDefaults = member?.let {
        catalog.getJSONObject("roles").getJSONArray(it.getString("role")).rights()
    }
    sectionPage("Permisiuni", { editMember(member, recipient, role) })
    protectPrivateForm(blockCapture = false)
    teamRecipient(member?.planString("name") ?: recipient, "${roleNames.getValue(role)} · ${event.title}")
    if (member != null) text(recipient)
    val preserve = if (actual != null) {
        text("Dacă debifezi, la salvare se șterg excepțiile existente din toate modulele.")
        check("Păstrează excepțiile existente", true)
    } else null
    val controls = linkedMapOf<String, android.widget.CheckBox>()
    val expandedSections = retained?.expanded.orEmpty().toMutableSet()
    // Keep the seven invitation groups on a common grid in either phone orientation.
    val aligned = member == null && minOf(ui.width, ui.height) / ui.density in 360f..440f &&
        activity.resources.configuration.fontScale <= 1.15f
    for ((order, group) in teamRights.entries.withIndex()) {
        val (section, entries) = group
        val primary = order < 4
        // The recipient row already ends with a divider on new invitations.
        if (member != null || controls.isNotEmpty()) directoryDivider()
        var expanded = section in expandedSections
        lateinit var header: android.widget.Button
        fun update() {
            val enabled = entries.keys.filter { controls[it]?.isChecked == true }
            val (summary, label, icon) = rightPresentation(section, enabled, aligned || primary)
            header.text = label
            val arrowSize = if (aligned) 42 else 25
            val arrow = android.graphics.drawable.RotateDrawable().apply {
                drawable = ui.setupIcon("chevron", arrowSize, ui.ink)
                fromDegrees = 0f
                toDegrees = 180f
                setBounds(0, 0, ui.iconPx(arrowSize), ui.iconPx(arrowSize))
                level = if (expanded) 10000 else 0
            }
            header.setCompoundDrawablesRelative(icon, null, arrow, null)
            header.contentDescription = "$section · $summary · " + if (expanded) "Restrânge" else "Extinde"
            header.stateDescription = if (expanded) "Extins" else "Restrâns"
            entries.keys.forEach { controls[it]?.visibility = if (expanded) android.view.View.VISIBLE else android.view.View.GONE }
        }
        header = button(section, false) {
            expanded = !expanded
            if (expanded) expandedSections.add(section) else expandedSections.remove(section)
            update()
        }.apply {
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            minHeight = ui.controlHeight(if (aligned) 112 else if (primary) 128 else 90)
            background = null
            compoundDrawablePadding = ui.px(23)
            (layoutParams as android.widget.LinearLayout.LayoutParams).topMargin = ui.px(3)
            setTextColor(ui.ink)
        }
        for ((key, label) in entries) {
            val control = check(label, key in defaults)
            if (key == entries.keys.last() && activity.resources.configuration.fontScale > 1.4f) {
                (control.layoutParams as android.widget.LinearLayout.LayoutParams).bottomMargin = ui.gap(6)
            }
            control.isEnabled = key in event.capabilities && key !in reserved
            controls[key] = control
            control.setOnCheckedChangeListener { _, _ -> update() }
        }
        update()
    }
    directoryDivider()
    val apply = if (member == null) "Trimite invitația" else "Salvează drepturile"
    if (preserve != null) {
        fun toggle(keep: Boolean) {
            controls.forEach { (key, control) ->
                control.isEnabled = !keep && key in event.capabilities && key !in reserved
                // The directory exposes effective grants, not individual overrides.
                // With identical role defaults a retained exception still applies.
                val unchangedDefault = (key in requireNotNull(currentDefaults)) == (key in defaults)
                control.isChecked = if (keep && unchangedDefault) key in requireNotNull(actual) else key in defaults
            }
        }
        toggle(true)
        preserve.setOnCheckedChangeListener { _, keep -> toggle(keep) }
        if (retained?.preserve == false) preserve.isChecked = false
    }
    retained?.edits?.forEach { (key, value) ->
        controls[key]?.takeIf { it.isEnabled }?.isChecked = value
    }
    val reference = member?.let { TeamMemberRef(it) }
    saveForm = {
        val changed = controls.filter { (key, field) -> field.isEnabled && (key in defaults) != field.isChecked }
        TeamDraft(reference, role, if (member == null) recipient else "",
            TeamRightsState(preserve?.isChecked == true, expandedSections.toSet(), changed.mapValues { it.value.isChecked }))
    }
    text(when {
        member != null && !sameRole -> "Previzualizare. Pentru drepturile care diferă între roluri vezi setările noului rol. Verifică accesul după salvare."
        else -> "Accesul depinde de abonament. Verifică drepturile după salvare."
    })
    if (member == null) text(TEAM_RETURN_NOTICE)
    peopleStretch()
    teamFormAction(member == null, apply) {
        val changed = controls.filter { (key, field) -> field.isEnabled && (key in defaults) != field.isChecked }
        if (sameRole && preserve?.isChecked == true) return@teamFormAction message("Nu ai schimbat rolul sau permisiunile.")
        val payload = body("roleTemplate" to role)
        if (member == null) payload.put("email", recipient) else payload.put("version", member.planVersion())
        val replace = member == null || preserve?.isChecked == false
        if (replace) {
            val next = defaults.toMutableSet()
            for ((key, field) in changed) if (field.isChecked) next.add(key) else next.remove(key)
            val overrides = JSONArray()
            for (key in (defaults + next) - reserved) {
                if ((key in next) == (key in defaults)) continue
                overrides.put(body("capability" to key, "effect" to if (key in next) "allow" else "deny"))
            }
            payload.put("capabilityOverrides", overrides)
        }
        val detail = buildString {
            appendLine(recipient)
            appendLine("${roleNames.getValue(role)} · ${event.title}")
            if (member != null) appendLine(if (replace)
                "Toate excepțiile anterioare vor fi eliminate. Se vor aplica rolul standard și modificările selectate." else "Se păstrează excepțiile existente.")
            for ((_, field) in changed) appendLine((if (field.isChecked) "Permite" else "Retrage") + " · " + field.text)
        }
        teamConfirm(apply, detail.trim(), apply) {
            if (member == null) teamChange(path("/team-invitations"),"POST",payload)
            else teamChange(path("/members/${member.planId()}"),"PATCH",payload)
        }
    }
}

internal fun WorkspaceFlow.removalReview(member: JSONObject, retained: TeamTransferState? = null,
                                         draft: TeamDraft? = null) {
    if (event.status != "active" || "team.remove" !in event.capabilities) return restricted()
    val target = member.planId()
    val base = path("")
    val canRead = "task.read" in event.capabilities
    val canMove = canRead && event.capabilities.containsAll(listOf("task.write", "task.assign"))
    fun SarbatoApi.openAssignments() = if (canRead) allPlanTasks(base).filter {
        it.planString("assigneeMembershipId") == target && it.getString("status") !in setOf("completed", "archived")
    } else emptyList()
    fun SarbatoApi.activeMembers() = (fetch("$base/members") as JSONObject).planItems("members")
        .filter { it.optString("status") == "active" }
    fun SarbatoApi.checkMember(moving: Boolean = false): List<JSONObject> {
        val members = activeMembers()
        val actor = members.singleOrNull { it.planId("userId") == access.identity.userId }
            ?: throw ApiError("FORBIDDEN", 403)
        val grants = actor.getJSONArray("capabilities").rights()
        if ("team.read" !in grants) throw ApiError("FORBIDDEN", 403)
        if ("team.remove" !in grants || ("task.read" in grants) != canRead ||
            (moving || canMove) && !grants.containsAll(listOf("task.write", "task.assign")))
            throw ApiError("TEAM_ACCESS_CHANGED", 403)
        val current = members.singleOrNull { it.planId() == target }
        if (current == null || current.planVersion() != member.planVersion() ||
            current.planId("userId") != member.planId("userId") ||
            current.planId("userId") == access.identity.userId || current.getString("role") == "couple_owner")
            throw ApiError("",412)
        return members
    }
    val restoreFailure: ((Throwable) -> Unit)? = draft?.let { pending ->
        { error ->
            when {
                error.temporaryAccessFailure() -> {
                    pending.retryScreen(this)
                    message("Nu am putut verifica sarcinile. Încearcă din nou.")
                }
                error is ApiError && error.status in listOf(409, 412) -> team()
                else -> restricted(teamAccessChanged = (error as? ApiError)?.code == "TEAM_ACCESS_CHANGED")
            }
        }
    }
    request(call = {
        val remaining = checkMember().filter { it.planId() != target && "task.read" in it.getJSONArray("capabilities").rights() }
        val tasks = openAssignments()
        remaining to tasks
    }, failure = restoreFailure) { (remaining, tasks) ->
        val offerTransfer = canMove && tasks.isNotEmpty() && remaining.isNotEmpty()
        val panel = TeamRemovalPanel(this, offerTransfer, tasks.any { it.getBoolean("isPrivate") })
        val parentForm = saveForm
        val reference = TeamMemberRef(member)
        val role = (parentForm?.invoke() as? TeamDraft)?.role ?: member.getString("role")
        val emptySelection = TeamTransferState(null, emptyMap())
        saveForm = { TeamDraft(reference, role, transfer = emptySelection) }
        fun taskLabel(row: JSONObject) =
            row.getString("title") + if (row.getBoolean("isPrivate")) " · Privată" else ""
        panel.context(member.getString("email"), event.title, offerTransfer && remaining.size > 1)
        panel.note("Sarcinile rămân în plan cu același responsabil.")
        val taskCount = "Sarcini active vizibile · ${tasks.size}"
        if (!canRead) panel.note("Nu ai acces la sarcinile acestui coleg.")
        else if (!offerTransfer) panel.note(taskCount, true)
        if (!offerTransfer && !retained?.selected.isNullOrEmpty())
            panel.invalid("Datele s-au schimbat. Verifică responsabilul și sarcinile.")
        if (tasks.isNotEmpty() && (!canMove || remaining.isEmpty())) {
            tasks.forEach { panel.note(taskLabel(it)) }
            panel.note(if (!canMove) "Nu ai dreptul de a reatribui sarcinile." else "Nu există alt responsabil cu acces la sarcini.")
        }
        if (offerTransfer) {
            val choices = remaining.map { person ->
                val name = person.planString("name")
                if (person.planString("userId") == access.identity.userId) (name ?: person.getString("email")) + " (tu)"
                else if (name == null) person.getString("email")
                else if (member.planString("name") == name || remaining.count { it.planString("name") == name } > 1)
                    name + " · " + person.getString("email")
                else name
            }
            // A single eligible recipient is the signed-in member. Name the action
            // directly and keep the full identity in the confirmation.
            val onlyMe = remaining.singleOrNull()?.planId("userId") == access.identity.userId
            val selector = if (onlyMe) {
                panel.note(taskCount, true)
                null
            } else panel.assignee(choices, taskCount)
            fun chosenIndex() = selector?.selectedItemPosition ?: 0
            val selected = tasks.map { panel.task(taskLabel(it)) }
            val recipients = remaining.map { TeamMemberRef(it) }
            retained?.assignee?.let { previous ->
                val index = recipients.indexOf(previous)
                val matches = retained.selected.all { (id, version) ->
                    tasks.any { it.planId() == id && it.planVersion() == version }
                }
                if (index >= 0 && matches) {
                    selector?.setSelection(index)
                    tasks.forEachIndexed { i, row -> selected[i].isChecked = row.planId() in retained.selected }
                } else panel.invalid("Datele s-au schimbat. Verifică responsabilul și sarcinile.")
            }
            saveForm = {
                val assignments = tasks.filterIndexed { i, _ -> selected[i].isChecked }
                    .associate { it.planId() to it.planVersion() }
                TeamDraft(reference, role, transfer = TeamTransferState(
                    recipients.getOrNull(chosenIndex()), assignments))
            }
            panel.action(if (onlyMe) "Preiau sarcinile bifate" else "Reatribuie selecția") {
                val rows = tasks.filterIndexed { i,_ -> selected[i].isChecked }
                if (rows.isEmpty()) return@action panel.invalid("Alege cel puțin o sarcină.")
                val position = chosenIndex()
                if (position !in remaining.indices) return@action panel.invalid("Alege un responsabil.")
                val recipient = remaining[position].planId()
                val chosen = if (rows.size == 1) rows.single().getString("title") else "${rows.size} sarcini"
                val privateTasks = rows.count { it.getBoolean("isPrivate") }
                val disclosure = if (privateTasks == 0) "" else
                    "\nNoul responsabil va putea vedea și sarcinile private selectate ($privateTasks)."
                panel.confirm("Reatribui sarcinile?", "$chosen → ${choices[position]}$disclosure\nAccesul rămâne activ până la retragerea explicită. Noul responsabil poate primi o notificare.", "Reatribuie") {
                    saveForm = parentForm
                    var confirmed = 0
                    retainDuringRestore(TeamChangeReturn)
                    request(call = {
                        for (row in rows) {
                            val route = "$base/tasks/${row.planId()}"
                            val current = fetch(route) as JSONObject
                            check(current.planId() == row.planId() && current.planVersion() == row.planVersion() &&
                                current.planString("assigneeMembershipId") == target &&
                                current.getString("status") !in setOf("completed", "archived"))
                            check(checkMember(moving = true).any { it.planId() == recipient &&
                                it.planId("userId") == remaining[position].planId("userId") &&
                                it.planVersion() == remaining[position].planVersion() &&
                                "task.read" in it.getJSONArray("capabilities").rights() })
                            val saved = fetch(route, "PATCH", body("assigneeMembershipId" to recipient),
                                row.planVersion()) as JSONObject
                            val actual = fetch(route) as JSONObject
                            check(listOf(saved, actual).all { it.planId() == row.planId() &&
                                it.planVersion() == row.planVersion() + 1 &&
                                it.planString("assigneeMembershipId") == recipient })
                            confirmed++
                        }
                    }, failure = { error ->
                        if (error is ApiError && error.status == 403) {
                            if (confirmed > 0) TeamChangeReturn.restore(this)
                            else restricted(teamAccessChanged = error.code == "TEAM_ACCESS_CHANGED")
                        }
                        else teamConfirm("Reatribuire incompletă", "Modificări confirmate · $confirmed din ${rows.size}. Verifică lista actualizată înainte de a continua.", "Verifică") {
                            removalReview(member)
                        }
                    }) { removalReview(member) }
                }
            }
        }
        panel.action("Retrage accesul", destructive = true) {
            val warning = buildString {
                if (tasks.isNotEmpty()) append("\nSarcini active vizibile care rămân atribuite · ${tasks.size}")
                if (offerTransfer) append("\nRetragerea nu transferă sarcinile bifate.")
                append("\n$TEAM_RETURN_NOTICE")
            }
            panel.confirm("Retragi accesul?", "${member.getString("email")} va pierde accesul la ${event.title}.$warning", "Retrage") {
                saveForm = parentForm
                retainDuringRestore(TeamChangeReturn)
                request(call = {
                    val reviewed = tasks.associate { it.planId() to it.planVersion() }
                    fun SarbatoApi.unchanged() = openAssignments().associate { it.planId() to it.planVersion() } == reviewed
                    if (!unchanged()) throw ApiError("TASKS_CHANGED", 409)
                    checkMember()
                    fetch("$base/members/$target", "DELETE")
                    check(activeMembers().none { it.planId() == target || it.planId("userId") == member.planId("userId") })
                    if (canRead) {
                        val verified = try { unchanged() } catch (error: Exception) {
                            if (error is ApiError && (error.sessionExpired || error.status == 403 || error.status == 423)) throw error
                            false
                        }
                        if (!verified) throw ApiError("REMOVED_TASKS_UNVERIFIED", 409)
                    }
                },failure = { error ->
                    if (error is ApiError && error.status == 403)
                        restricted(teamAccessChanged = error.code == "TEAM_ACCESS_CHANGED")
                    else if (error is ApiError && error.code == "REMOVED_TASKS_UNVERIFIED") {
                        teamConfirm("Acces retras", "Lista sarcinilor nu a putut fi confirmată după retragere. Verifică responsabilii în plan.", "Vezi sarcinile") { this@removalReview.tasks() }
                    } else if (error is ApiError && error.code == "TASKS_CHANGED") {
                        teamConfirm("Sarcinile s-au schimbat", "Verifică lista nouă înainte de a retrage accesul.", "Verifică") { removalReview(member) }
                    } else teamConfirm("Verifică echipa", "Retragerea accesului nu a fost confirmată. Recitește lista membrilor.", "Verifică") { team() }
                }) { team() }
            }
        }
        panel.open {
            saveForm = parentForm
            checkpointEditor()
        }
    }
}
