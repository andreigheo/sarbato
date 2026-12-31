package ro.sarbato.mobile

import android.net.Uri
import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONObject

// A search hit supplies the group name and ID. Resolve the summary by ID even if
// several names match. Member details come from the permission-filtered guest list.
private fun SarbatoApi.groupSummary(base: String, id: String, name: String): JSONObject? {
    val url = "$base/households?search=" + Uri.encode(name)
    val visited = mutableSetOf<String>()
    var cursor: String? = null
    do {
        val result = fetch(url + (cursor?.let { "&cursor=" + Uri.encode(it) } ?: "")) as JSONObject
        val group = result.peopleItems().singleOrNull { it.planId() == id }
        if (group != null) return group
        cursor = result.planString("nextCursor")
        check(cursor == null || visited.add(cursor))
    } while (cursor != null)
    return null
}

private fun SarbatoApi.requireGroupAccess(event: WorkspaceSummary, permission: String, contacts: Boolean = false) {
    val context = fetch("/workspaces/${event.id}/bootstrap") as JSONObject
    val workspace = context.getJSONObject("workspace")
    val member = context.getJSONObject("membership")
    val list = member.getJSONArray("capabilities")
    val grants = List(list.length(), list::getString).toSet()
    if (workspace.planId() != event.id || workspace.planString("status") != "active" ||
        member.planString("roleTemplate") != event.role || "guest.read" !in grants || permission !in grants ||
        contacts && "guest.read_pii" !in grants) throw ApiError("", 403)
}

// Adding a guest does not increment the household version. Check both the
// current summary and the independently filtered list after confirmation.
private fun SarbatoApi.archiveEmptyGroup(event: WorkspaceSummary, group: JSONObject): Int? {
    requireGroupAccess(event, "guest.archive")
    val base = "/workspaces/${event.id}"
    val id = group.planId()
    val name = group.getString("name")
    val fresh = groupSummary(base, id, name) ?: return null
    if (fresh.planId("workspaceId") != event.id || fresh.planId() != id || fresh.getString("name") != name ||
        fresh.planVersion() != group.planVersion() || !fresh.has("deletedAt") || !fresh.isNull("deletedAt") ||
        fresh.getInt("guestsCount") != 0 || arrivalMembers(base, event.id, id).isNotEmpty()) return null
    val saved = fetch("$base/households/$id", "DELETE", version = fresh.planVersion()) as JSONObject
    require(saved.getBoolean("archived") && saved.planId("householdId") == id &&
        saved.planVersion() == fresh.planVersion() + 1)
    // The service only checks If-Match, so a last-moment addition is still possible.
    return saved.getInt("affectedGuests").also { check(it >= 0) }
}

private class HouseholdPage(val group: JSONObject, val active: List<JSONObject>,
                            val members: Map<String, JSONObject>, val tables: Map<String, String>)

internal fun WorkspaceFlow.household(id: String, returnTo: (() -> Unit)? = null, lookupName: String? = null) {
    val endpoint = path("/households/" + Uri.encode(id))
    val selected = event
    val workspace = selected.id
    val base = path("")
    val grants = event.capabilities
    request(call = {
        val group = if (lookupName == null) fetch(endpoint) as JSONObject
            else groupSummary(base, id, lookupName) ?: return@request null
        require(group.planId("workspaceId") == workspace && group.planId() == id)
        if ("guest.read_pii" !in grants) {
            listOf("city", "country", "address").forEach { group.remove(it) }
        }
        val active = if (lookupName != null) arrivalMembers(base, workspace, id)
            else group.peopleItems("guests").filter { it.optString("status") == "active" }
        group.remove("guests")
        require(active.all { it.planId("workspaceId") == workspace && it.planId("householdId") == id })
        if (group.getInt("guestsCount") != active.size) return@request null
        val members = when {
            lookupName != null -> active
            active.isEmpty() || grants.none { it in setOf("rsvp.read", "menu.read") } -> emptyList()
            else -> arrivalMembers(base, workspace, id)
        }.associateBy { it.planId() }
        // The group screen never displays or edits individual contact details.
        for (person in active + members.values) {
            person.remove("email")
            person.remove("phone")
        }
        val tables = if ("rsvp.read" in grants && members.values.any { it.planString("rsvpStatus") == "confirmed" })
            householdTables(selected, id, active) else emptyMap()
        HouseholdPage(group, active, members, tables)
    }) { data ->
        if (event.id != workspace) return@request
        if (data == null) return@request (returnTo ?: { people() })()
        val group = data.group
        val active = data.active
        val members = data.members
        val name = group.getString("name")
        val backToGroup = { household(id, returnTo, lookupName) }
        val writable = peopleCan("guest.write") && group.isNull("deletedAt")
        val change: (() -> Unit)? = if (writable) ({
            request(call = {
                requireGroupAccess(event, "guest.write", "guest.read_pii" in grants)
            }) {
                editHousehold(group, active) { currentName ->
                    household(id, returnTo, lookupName?.let { currentName })
                }
            }
        }) else null
        sectionPage(name, returnTo ?: { people() }, change, titleSize = if (roomyPortrait) 75 else 32)
        val replies = "rsvp.read" in grants
        val organization = "invitation.read" in grants || "transport.read" in grants ||
            "accommodation.read" in grants || "seating.read" in grants
        val smallGroup = active.size in 1..2 && replies && organization && roomyPortrait &&
            activity.resources.configuration.fontScale <= 1.15f
        fun confirmed(person: JSONObject) = replies && members[person.planId()]?.planString("rsvpStatus") == "confirmed"
        if (active.isEmpty()) text("Grupul nu are încă membri.")
        else {
            val avatars = LinearLayout(activity).apply { gravity = Gravity.CENTER }
            val visible = active.take(4)
            val size = when {
                smallGroup -> 114
                visible.size > 3 -> 84
                else -> 114
            }
            val confirmedPair = smallGroup && active.size == 2 && active.all(::confirmed)
            for ((index, person) in visible.withIndex()) {
                // In a confirmed pair the shared checkmark and member labels
                // convey attendance. Give each set of initials its own colour.
                val avatar = directoryAvatar(person.personName(), size, confirmed(person) && (!confirmedPair || index != 0))
                if (smallGroup) {
                    val ring = if (index > 0) ui.px(5) else 0
                    val side = ui.px(size) + ring * 2
                    if (ring > 0) (avatar.background as android.graphics.drawable.GradientDrawable)
                        .setStroke(ring, ui.paper)
                    avatar.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(94))
                    avatar.fitInitials(ui.px(size))
                    avatar.layoutParams = LinearLayout.LayoutParams(side, side).apply {
                        if (index > 0) {
                            marginStart = -ui.px(12) - ring
                            marginEnd = -ring
                            topMargin = -ring
                            bottomMargin = -ring
                        }
                    }
                }
                avatars.addView(avatar)
            }
            if (active.size > visible.size) avatars.addView(ui.text("+${active.size - visible.size}", 25, 690))
            if (replies && !smallGroup) peopleStretch(.10f)
            if (smallGroup) ui.add(avatars, ui.px(444), top = ui.px(38)) else add(avatars, 22)
            val confirmedCount = active.count(::confirmed)
            val detail = when {
                !replies || members.size < active.size -> if (active.size == 1) "O persoană" else "${active.size} persoane"
                confirmedCount == active.size -> if (active.size == 1) "✓ O persoană confirmată" else "✓ $confirmedCount persoane confirmate"
                else -> "Confirmări · $confirmedCount din ${active.size}"
            }
            if (replies && !smallGroup) peopleStretch(.12f)
            add(ui.text(detail, if (smallGroup) 43 else 22, 590).apply {
                if (confirmedCount == active.size) setTextColor(if (ui.dark) 0xff9edb9a.toInt() else 0xff166512.toInt())
            }, if (smallGroup) 29 else 18)
            if (smallGroup) ui.add(android.widget.Space(activity), 1, ui.px(35))
            else if (replies) peopleStretch(.12f)
            directoryDivider()
            for (guest in active) {
                val row = members[guest.planId()]
                val details = listOfNotNull(
                    if (guest.optBoolean("isChild")) "Copil" else null,
                    if ("menu.read" in grants) row?.planString("menuName") else null,
                    if (confirmed(guest) && data.tables.containsKey(guest.planId())) data.tables[guest.planId()]
                    else if (replies) row?.planString("rsvpStatus")?.let(::attendanceLabel) else null
                )
                val detailText = details.joinToString(" · ")
                val open = { participant(guest.planId(), backToGroup) }
                if (smallGroup) householdLink(R.drawable.plan_task_assignee, guest.personName(), detailText, open)
                else peopleRow(guest.personName(), detailText, true, open)
            }
        }
        if (organization) {
            if (replies && active.isNotEmpty()) peopleStretch(if (smallGroup) .44f else .26f)
            val heading = text("ORGANIZARE", true)
            if (smallGroup) heading.apply {
                setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(34))
                isAccessibilityHeading = true
                setTextColor(ui.directoryMuted)
                letterSpacing = .1f
                setPaddingRelative(0, 0, 0, ui.gap(18))
            }
        }
        if ("invitation.read" in grants) {
            val status = when (group.optString("invitationStatus").uppercase()) {
                "OPENED" -> "Deschisă"
                "SENT" -> "Trimisă"
                "RESPONDED" -> "Cu răspuns"
                "PARTIALLY_RESPONDED" -> "Răspuns parțial"
                "PREPARED", "READY" -> "Pregătită"
                "QUEUED" -> "În așteptarea trimiterii"
                else -> "Nepregătită"
            }
            householdLink(R.drawable.mail, "Invitație", status) { distribution(backToGroup) }
        }
        if ("transport.read" in grants) householdLink(R.drawable.people_directory_ride,
            "Transport", "Solicitări · " + active.count { it.optBoolean("needsTransport") }) { transportPlans(backToGroup) }
        if ("accommodation.read" in grants) householdLink(R.drawable.people_directory_room,
            "Cazare", "Solicitări · " + active.count { it.optBoolean("needsAccommodation") }) { accommodation(backToGroup) }
        if (smallGroup && "seating.read" in grants && writable) {
            pairedActions("Mese", { peopleTables(backToGroup) }, "Adaugă persoană", { personEditor(id) })
        } else {
            if ("seating.read" in grants) householdLink(R.drawable.people_directory_table, "Mese") { peopleTables(backToGroup) }
            if (writable) button("Adaugă persoană", false) { personEditor(id) }
        }
        if (peopleCan("guest.archive") && active.isEmpty() && group.isNull("deletedAt")) button("Arhivează grupul", false) {
            confirm("Arhivează grupul", "$name\nGrupul trebuie să fie în continuare gol.", "Arhivează") {
                request(call = { archiveEmptyGroup(event, group) }) { affected ->
                    val leave = returnTo ?: { groups() }
                    when (affected) {
                        null -> confirm("Grupul s-a schimbat", "Nu am arhivat grupul. Verifică lista actualizată.",
                            "Verifică", leave)
                        0 -> leave()
                        else -> confirm("Grupul s-a schimbat",
                            "Între timp s-au adăugat persoane. Au fost arhivate împreună cu grupul · $affected.",
                            "Verifică", leave)
                    }
                }
            }
        }
        if (replies && active.isNotEmpty()) {
            peopleStretch(if (smallGroup) .56f else .40f)
            val responses = button("Vezi răspunsurile") {
                peopleReplies(groupId = id, search = name, backToGroup = backToGroup)
            }
            if (smallGroup) responses.apply {
                ui.content.setPadding(0, 0, 0, ui.px(7))
                setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(42))
                minimumHeight = ui.px(77)
                layoutParams = (layoutParams as LinearLayout.LayoutParams).apply { width = ui.px(462) }
                val arrow = ui.inlineIcon(R.drawable.rsvp_next, 36).apply { setTint(currentTextColor) }
                val gap = ui.gap(16)
                val label = kotlin.math.ceil(paint.measureText(text.toString())).toInt()
                val side = (ui.px(444) - label - arrow.bounds.width() - gap) / 2 - ui.gap(2)
                if (side >= paddingStart) {
                    setPaddingRelative(side, paddingTop, side, paddingBottom)
                    compoundDrawablePadding = gap
                    setCompoundDrawablesRelative(null, null, arrow, null)
                }
            }
        }
    }
}

private fun WorkspaceFlow.editHousehold(group: JSONObject, members: List<JSONObject>, reopen: (String) -> Unit) {
    val id = group.planId()
    sectionPage("Editează grupul", { reopen(group.getString("name")) })
    val label = input("Nume grup", group.getString("name"), limit = 180)
    val ids = listOf("") + members.map { it.planId() }
    val primary = peopleChoice("Persoană de contact", listOf("Fără persoană desemnată") + members.map { it.personName() },
        ids.indexOf(group.planString("primaryGuestId")))
    val language = input("Limba preferată", group.planString("preferredLanguage") ?: "ro", limit = 16)
    val category = input("Categorie", group.planString("category").orEmpty(), limit = 80)
    val details = if ("guest.read_pii" in event.capabilities) listOf("city" to "Oraș", "country" to "Țară", "address" to "Adresă")
        .associate { (key, title) -> key to input(title, group.planString(key).orEmpty(), limit = if (key == "address") 500 else 120) }
    else emptyMap()
    button("Salvează") {
        val data = body("name" to (label.requiredText(1) ?: return@button),
            "preferredLanguage" to (language.requiredText() ?: return@button))
        if (category.clean() != group.planString("category").orEmpty()) data.put("category", category.clean())
        val selected = ids[primary.selectedItemPosition]
        if (selected.isNotEmpty() || group.planString("primaryGuestId") in ids)
            data.put("primaryGuestId", selected.ifEmpty { null } ?: JSONObject.NULL)
        details.forEach { (key, field) ->
            if (field.clean() != group.planString(key).orEmpty()) data.put(key, field.clean().ifEmpty { null } ?: JSONObject.NULL)
        }
        request(call = {
            requireGroupAccess(event, "guest.write", details.isNotEmpty())
            val saved = fetch(path("/households/$id"), "PATCH", data, group.planVersion()) as JSONObject
            require(saved.planId() == id && saved.planId("workspaceId") == event.id &&
                saved.planVersion() == group.planVersion() + 1)
            saved.getString("name")
        }) { reopen(it) }
    }
}
