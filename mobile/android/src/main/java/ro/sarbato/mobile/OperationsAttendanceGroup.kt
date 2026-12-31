package ro.sarbato.mobile

import android.net.Uri
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.CheckBox
import org.json.JSONObject

/** The group route must not inherit a partial page or a previous manual selection. */
internal fun SarbatoApi.arrivalMembers(base: String, workspace: String, household: String): List<JSONObject> {
    val result = mutableListOf<JSONObject>()
    val seen = mutableSetOf<String>()
    var cursor: String? = null
    do {
        val page = fetch("$base/guests?household=$household&limit=100" +
            (cursor?.let { "&cursor=" + Uri.encode(it) } ?: "")) as JSONObject
        result.addAll(page.planItems())
        cursor = page.planString("nextCursor")
        check(cursor == null || seen.add(cursor))
    } while (cursor != null)
    check(result.all { it.planString("workspaceId") == workspace && it.planString("householdId") == household &&
        it.state() == "ACTIVE" } && result.distinctBy { it.planId() }.size == result.size)
    return result
}

private fun SarbatoApi.arrivalTables(base: String, workspace: String, moment: String): Map<String, String> {
    // Draft assignments and a newer unpublished revision are not a seating instruction.
    val row = (fetch("$base/seating-plans") as JSONObject).planItems().singleOrNull {
        it.planString("workspaceId") == workspace && it.planString("weddingEventId") == moment &&
            it.state() == "PUBLISHED" && it.planString("publishedSnapshotId") != null
    } ?: return emptyMap()
    val plan = fetch("$base/seating-plans/${row.planId()}") as JSONObject
    if (plan.planId() != row.planId() || plan.planString("workspaceId") != workspace ||
        plan.planString("weddingEventId") != moment || plan.state() != "PUBLISHED" ||
        plan.optBoolean("hasUnpublishedChanges", true) ||
        plan.planString("publishedSnapshotId") != row.planString("publishedSnapshotId")) return emptyMap()
    val tables = plan.planItems("tables").associate { it.planId() to it.operationName }
    return plan.planItems("assignments").filter { it.state() == "ACTIVE" }
        .groupBy { it.planId("guestId") }.mapNotNull { (guest, rows) ->
            val assigned = rows.singleOrNull() ?: return@mapNotNull null
            tables[assigned.planId("seatingTableId")]?.let { guest to it }
        }.toMap()
}

internal fun PlanSession.householdArrivals(session: JSONObject, momentTitle: String,
                                          query: String = "", cursor: String? = null) {
    val id = session.planId()
    val moment = session.planId("weddingEventId")
    if (!can("guest.read") || !can("check_in.read") || !can("check_in.write") ||
        session.planString("workspaceId") != workspaceId || session.state() != "OPEN" ||
        !session.optBoolean("allowManualLookup") || !session.optBoolean("allowHouseholdCheckIn"))
        return flow.restricted()
    val replies = can("rsvp.read")
    val endpoint = if (replies) "/rsvp-dashboard" else "/households"
    readOperation("$endpoint?limit=50&search=" + Uri.encode(query) +
        (cursor?.let { "&cursor=" + Uri.encode(it) } ?: "")) { page ->
        with(flow) {
            sectionPage("Sosiri", { attendance(id) })
            text(session.getString("name") + " · " + momentTitle, true)
            val field = input(if (replies) "Caută persoana sau grupul" else "Caută grupul", query, limit = 180)
            val search = button("Caută", false) { householdArrivals(session, momentTitle, field.clean()) }
            field.isSingleLine = true
            field.imeOptions = EditorInfo.IME_ACTION_SEARCH
            field.setOnEditorActionListener { _, action, _ ->
                if (action == EditorInfo.IME_ACTION_SEARCH) search.performClick() else false
            }
            if (query.isNotBlank()) button("Șterge căutarea", false) { householdArrivals(session, momentTitle) }
            val groups = page.planItems().filter { replies || it.optInt("guestsCount") > 0 }
            if (groups.isEmpty()) text("Nu am găsit grupuri pe această pagină.")
            for (row in groups) {
                val key = row.planId(if (replies) "householdId" else "id")
                val name = row.getString(if (replies) "householdName" else "name")
                val members = if (replies) row.planItems("members") else emptyList()
                val answer = if (replies && page.planItems("events").any { it.planId() == moment })
                    members.associate { person ->
                        val response = person.planItems("responses").singleOrNull { it.planString("eventId") == moment }
                        person.planId("guestId") to (response?.planString("attendance") ?: "no_response")
                    } else emptyMap()
                val detail = if (replies) members.joinToString(", ") { it.getString("name") }
                    else "Persoane · " + row.getInt("guestsCount")
                card(name, detail) {
                    load({ base ->
                        val active = arrivalMembers(base, workspaceId, key)
                        val places = if (can("seating.read")) arrivalTables(base, workspaceId, moment) else emptyMap()
                        active to places
                    }) { (active, places) ->
                        if (active.isEmpty()) message("Grupul nu mai are persoane active.")
                        else arrivalSelection(session, momentTitle, name, key, active, answer, places) {
                            householdArrivals(session, momentTitle, query, cursor)
                        }
                    }
                }
            }
            page.planString("nextCursor")?.let { next ->
                button("Următoarele", false) { householdArrivals(session, momentTitle, query, next) }
            }
        }
    }
}

private fun PlanSession.arrivalSelection(session: JSONObject, moment: String, name: String, household: String,
    members: List<JSONObject>, replies: Map<String, String>, tables: Map<String, String>, back: () -> Unit) {
    with(flow) {
        sectionPage("Sosiri", back)
        val context = session.getString("name") + " · " + moment
        text(context).setTextColor(ui.directoryMuted)
        add(ui.text(name, 48, 780, true).apply { gravity = Gravity.START; isAccessibilityHeading = true })
        val common = members.map { tables[it.planId()] }.distinct().singleOrNull()
        if (common != null) text(common, true)
        val selected = linkedMapOf<String, String>()
        val controls = linkedMapOf<String, CheckBox>()
        val canSelectAll = members.size <= 20 && members.all { replies[it.planId()] in setOf("confirmed", "unsure") }
        val selectAll = if (canSelectAll && members.size > 1) check("Selectează tot grupul") else null
        if (members.size > 20) text("Poți marca cel mult 20 de persoane într-o singură înregistrare.")
        directoryDivider()
        for (person in members) {
            val guest = person.planId()
            val label = person.personName()
            controls[guest] = check(label).apply {
                ui.style(this, 30, 720, true, ui.ink)
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                setPaddingRelative(ui.gap(15), 0, 0, 0)
                minimumHeight = ui.minTouch
            }
            val detail = listOfNotNull(if (common == null) tables[guest] else null,
                if (can("menu.read")) person.planString("menuName") else null, replies[guest]?.let(::attendanceLabel))
            if (detail.isNotEmpty()) {
                val control = controls.getValue(guest)
                add(ui.text(detail.joinToString(" · "), 21, 470, explicitColor = ui.directoryMuted).apply {
                    gravity = Gravity.START
                    setPaddingRelative(control.compoundPaddingStart, 0, 0, ui.gap(12))
                }, 0)
            }
            directoryDivider()
        }
        text("Verifică prezența și acordul fiecărei persoane. Sosirea se înregistrează doar pentru acest moment.")
        val reason = input("Motivul înregistrării manuale", limit = 1000)
        peopleStretch()
        val submit = button("Marchează sosirile") {
            val note = reason.requiredText() ?: return@button
            val chosen = selected.toMap()
            if (chosen.isEmpty() || chosen.size > 20) return@button message("Alege între 1 și 20 de persoane.")
            val names = chosen.map { (key, label) -> listOfNotNull(label, replies[key]?.let(::attendanceLabel)).joinToString(" · ") }
            confirm("Confirmi sosirea?", "$context\n$name\n" + names.joinToString("\n") +
                "\nRezultatul se verifică separat pentru fiecare persoană.", "Confirmă") {
                submitAttendance(session, false, chosen, reason = note, householdId = household)
            }
        }
        submit.isEnabled = false
        submit.accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        var updating = false
        fun update() {
            updating = true
            selectAll?.isChecked = selected.size == members.size
            submit.isEnabled = selected.isNotEmpty()
            submit.text = when (selected.size) {
                0 -> "Marchează sosirile"
                1 -> "Marchează o sosire"
                else -> "Marchează ${selected.size} sosiri"
            }
            updating = false
        }
        selectAll?.setOnCheckedChangeListener { _, yes ->
            if (!updating) {
                updating = true
                for ((guest, box) in controls) {
                    box.isChecked = yes
                    if (yes) selected[guest] = box.text.toString() else selected.remove(guest)
                }
                update()
            }
        }
        for ((key, control) in controls) control.setOnCheckedChangeListener { box, yes ->
            if (!updating) {
                if (!yes) selected.remove(key)
                else if (selected.size < 20) selected[key] = box.text.toString()
                else {
                    box.isChecked = false
                    message("Poți selecta cel mult 20 de persoane.")
                }
                update()
            }
        }
    }
}
