package ro.sarbato.mobile

import android.net.Uri
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import org.json.JSONArray
import org.json.JSONObject

internal const val SESSIONS = "/check-in/sessions"

internal fun PlanSession.sessions() {
    readOperation(SESSIONS) { result ->
        with(flow) {
            page("Prezență", { operationsMenu() }, event.title)
            if (can("check_in.manage_sessions") && can("wedding_day.read")) button("Sesiune nouă") {
                readOperation(CENTER) { center ->
                    chooseEvent(center.planItems("availableEvents")) { selected -> createSession(selected) }
                }
            }
            if (result.planItems().isEmpty()) text("Nu există sesiuni de prezență.")
            result.planItems().forEach { row ->
                card(row.getString("name"), row.stateLabel() + " · " + date(row.planAt("opensAt"))) {
                    attendance(row.planId())
                }
            }
        }
    }
}

private fun PlanSession.createSession(selected: JSONObject) {
    with(flow) {
        page("Sesiune nouă", { sessions() }, selected.getString("title"))
        val name = input("Nume", selected.getString("title"), limit = 180)
        var start = selected.planAt("startAt")
        var end = selected.planAt("endAt")
        val begin = button("Început · " + date(start), false) {}
        val finish = button("Sfârșit · " + date(end), false) {}
        begin.setOnClickListener { pickInstant(start) { start = it; begin.text = "Început · " + date(it) } }
        finish.setOnClickListener { pickInstant(end) { end = it; finish.text = "Sfârșit · " + date(it) } }
        val groups = check("Permite sosirea grupurilor", true)
        val manual = check("Permite înregistrarea manuală", true)
        button("Creează sesiunea") {
            val label = name.requiredText() ?: return@button
            val from = start
            val until = end
            if (from == null || until == null || !until.isAfter(from)) return@button message("Verifică intervalul.")
            saveOperation(SESSIONS, body("weddingEventId" to selected.planId(), "name" to label,
                "opensAt" to from.toString(), "closesAt" to until.toString(),
                "allowHouseholdCheckIn" to groups.isChecked, "allowManualLookup" to manual.isChecked)) {
                attendance(it.planId())
            }
        }
    }
}

internal fun PlanSession.attendance(id: String, report: String? = null) {
    val endpoint = "$SESSIONS/$id"
    load({ base ->
        val session = fetch(base + endpoint) as JSONObject
        val counts = fetch("$base$endpoint/attendance") as JSONObject
        require(session.planId() == id && session.planId("workspaceId") == workspaceId &&
            counts.planItems("byEvent").single().planId("eventId") == session.planId("weddingEventId"))
        session to counts
    }) { (session, counts) ->
        with(flow) {
            page(session.getString("name"), attendanceReturn ?: { sessions() }, session.stateLabel())
            report?.let { text(it, true) }
            val arrived = counts.getInt("checkedInGuests")
            val expected = counts.getInt("expectedGuests")
            add(ui.text("$arrived din $expected", 50, 780, true).apply { gravity = android.view.Gravity.START })
            if (expected > 0) setupProgress((arrived * 100 / expected).coerceIn(0,100))
            card("Prezenți · $arrived   Așteptați · $expected",
                "Nesosiți · ${counts.getInt("notArrivedGuests")}\nGrupuri sosite · ${counts.getInt("householdsArrived")}\n" +
                    "Plecați · ${counts.getInt("checkedOutGuests")}")
            if (session.state() == "OPEN" && session.getBoolean("allowManualLookup") &&
                can("check_in.write") && can("guest.read")) {
                button("Înregistrează sosirea") { arriving(session, false) }
                button("Înregistrează plecarea", false) { arriving(session, true) }
            }
            if (session.state() == "OPEN" && can("check_in.write") && can("check_in.read")) {
                button("Verifică un cod de acces", !session.getBoolean("allowManualLookup")) {
                    credentialLookup(session, counts)
                }
                if (session.optBoolean("allowManualLookup") && session.optBoolean("allowHouseholdCheckIn") &&
                    can("guest.read")) button("Sosire grup", false) {
                    householdArrivals(session, counts.planItems("byEvent").single().getString("title"))
                }
            }
            if (can("check_in.manage_sessions")) {
                fun change(code: String, label: String, vararg from: String) {
                    if (session.state() in from) button(label, false) {
                        confirm(label, session.getString("name"), "Confirmă") {
                            saveOperation("$endpoint/transitions", body("transition" to code), session.planVersion(), false) {
                                attendance(id)
                            }
                        }
                    }
                }
                change("MARK_READY", "Pregătește sesiunea", "DRAFT")
                change("OPEN", "Deschide sesiunea", "READY")
                change("PAUSE", "Pune pe pauză", "OPEN")
                change("RESUME", "Reia", "PAUSED")
                change("CLOSE", "Închide sesiunea", "OPEN", "PAUSED")
                change("ARCHIVE", "Arhivează sesiunea", "CLOSED")
            }
            button("Reîncarcă", false) { attendance(id) }
        }
    }
}

private fun PlanSession.arriving(session: JSONObject, checkout: Boolean,
    selected: MutableMap<String, String> = linkedMapOf(), query: String = "", cursor: String? = null) {
    val id = session.planId()
    val params = listOfNotNull(query.takeIf(String::isNotEmpty)?.let { "search=" + Uri.encode(it) },
        cursor?.let { "cursor=" + Uri.encode(it) })
    readOperation("/guests" + if (params.isEmpty()) "" else "?" + params.joinToString("&")) { result ->
        with(flow) {
            val title = if (checkout) "Plecare" else "Sosire"
            page(title, { attendance(id) }, session.getString("name"))
            val search = input("Caută persoana", query, limit = 180)
            val find = button("Caută", false) { arriving(session, checkout, selected, search.clean()) }
            search.isSingleLine = true
            search.imeOptions = EditorInfo.IME_ACTION_SEARCH
            search.setOnEditorActionListener { _, action, _ ->
                if (action == EditorInfo.IME_ACTION_SEARCH) find.performClick() else false
            }
            if (query.isNotBlank()) button("Șterge căutarea", false) { arriving(session, checkout, selected) }
            val max = if (session.getBoolean("allowHouseholdCheckIn")) 20 else 1
            val counter = text("Selectați · ${selected.size}/$max", true)
            button("Verifică selecția") {
                if (selected.isEmpty()) return@button message("Alege o persoană.")
                page(title, { arriving(session, checkout, selected, query, cursor) }, session.getString("name"))
                val names = selected.values.joinToString("\n")
                text(names, true)
                text("Înregistrarea manuală poate trece peste un refuz. Verifică identitatea și acordul persoanelor.")
                val reason = input("Motivul înregistrării manuale", limit = 1000)
                button("Confirmă · ${selected.size}") submit@{
                    val value = reason.requiredText() ?: return@submit
                    submitAttendance(session, checkout, selected.toMap(), reason = value)
                }
            }
            if (selected.isNotEmpty()) button("Elimină selecția", false) {
                arriving(session, checkout, linkedMapOf(), query, cursor)
            }
            val guests = result.planItems().filter { it.state() == "ACTIVE" && it.planString("workspaceId") == workspaceId }
            if (guests.isEmpty()) text("Nu există persoane pentru această căutare.")
            guests.groupBy {
                it.planString("householdId") ?: it.planId()
            }.values.forEach { group ->
                group.first().planString("householdName")?.let { name ->
                    add(ui.text(name, 37, 770, true).apply { gravity = Gravity.START; isAccessibilityHeading = true })
                }
                group.forEach { guest ->
                    val key = guest.planId()
                    // /guests.rsvpStatus is the latest response across all moments.
                    val label = listOfNotNull(guest.personName(), guest.planString("householdName")).joinToString(" · ")
                    check(label, key in selected).setOnCheckedChangeListener { control, checked ->
                        if (!checked) selected.remove(key)
                        else if (selected.size < max) selected[key] = label
                        else { control.isChecked = false; message("Poți selecta cel mult $max persoane.") }
                        counter.text = "Selectați · ${selected.size}/$max"
                    }
                }
            }
            result.planString("nextCursor")?.let { button("Următoarele", false) { arriving(session, checkout, selected, query, it) } }
        }
    }
}

private fun PlanSession.credentialLookup(session: JSONObject, counts: JSONObject) {
    val id = session.planId()
    with(flow) {
        sectionPage("Prezență", { attendance(id) })
        text(session.getString("name"))
        val arrived = counts.getInt("checkedInGuests")
        val expected = counts.getInt("expectedGuests")
        add(ui.text("$arrived din $expected", 56, 780, true).apply { gravity = Gravity.START })
        if (expected > 0) setupProgress((arrived * 100 / expected).coerceIn(0,100))
        val secret = input("Cod de acces", type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD or
            InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS, limit = 512).apply {
            importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
            imeOptions = EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING or EditorInfo.IME_ACTION_DONE
        }
        val verify = button("Verifică accesul") verifyCode@{
            val token = secret.requiredText(32) ?: return@verifyCode
            secret.text.clear()
            load({ base ->
                fetch("$base$SESSIONS/$id/validate", "POST", body("token" to token)) as JSONObject
            }) validated@{ data ->
                val issue = when (data.optString("credentialStatus")) {
                    "ACTIVE", "USED" -> null
                    "EXPIRED" -> "Codul a expirat."
                    "REVOKED" -> "Codul a fost revocat."
                    else -> "Codul nu este valabil pentru această sesiune."
                }
                if (issue != null) return@validated message(issue)
                val guests = data.planItems("guests")
                if (guests.isEmpty()) return@validated message("Codul nu are persoane asociate.")
                val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
                sectionPage("Prezență", { attendance(id) }, titleSize = if (roomy) 62 else 32)
                add(ui.text("$arrived din $expected", if (roomy) 91 else 56, 780, true).apply {
                    gravity = Gravity.START
                }, if (roomy) 46 else 14)
                if (expected > 0) {
                    val bar = onboardingBar().apply {
                        max = 100
                        progress = (arrived * 100 / expected).coerceIn(0, 100)
                        contentDescription = "Progres"
                    }
                    ui.add(bar, ui.px(444), ui.gap(21), ui.gap(27))
                }
                add(ui.text(session.getString("name"), if (roomy) 33 else 22, 530).apply {
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    background = ui.box(ui.paper, ui.directoryRule, 18)
                    setPaddingRelative(ui.gap(22), ui.gap(12), ui.gap(18), ui.gap(12))
                    minHeight = ui.controlHeight(78)
                    setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.plan_task_day, 44).apply {
                        setTint(ui.ink)
                    }, null, null, null)
                    compoundDrawablePadding = ui.gap(20)
                }, if (roomy) 61 else 18)
                data.optJSONObject("household")?.planString("displayName")?.let {
                    add(ui.text(it, if (roomy) 78 else 46, 770, true).apply {
                        gravity = Gravity.START
                        isAccessibilityHeading = true
                        setPadding(0, 0, 0, ui.gap(20))
                    }, if (roomy) 46 else 16)
                }
                val max = if (session.getBoolean("allowHouseholdCheckIn")) 20 else 1
                val selected = linkedMapOf<String, String>()
                val departures = linkedMapOf<String, String>()
                directoryDivider()
                val rows = guests.map { guest ->
                    val name = guest.getString("displayName")
                    val key = guest.planId()
                    val state = guest.getString("checkInStatus")
                    val active = guest.optBoolean("eligible")
                    val status = when {
                        !active -> "Acces nepermis"
                        state == "CHECKED_IN" -> "Prezent"
                        state == "CHECKED_OUT" -> "Plecat"
                        state == "NOT_CHECKED_IN" -> "Nesosit"
                        else -> "Acces nepermis"
                    }
                    val info = listOfNotNull(name, guest.planString("tableLabel"), status).joinToString(" · ")
                    val control = check(info).apply {
                        isEnabled = active && state in setOf("CHECKED_IN", "CHECKED_OUT", "NOT_CHECKED_IN")
                        ui.style(this, if (roomy) 36 else 24, 630, false, INK)
                        if (!ui.dark) {
                            buttonTintList = null
                            buttonDrawable = activity.getDrawable(R.drawable.consent)
                        }
                        gravity = Gravity.START or Gravity.CENTER_VERTICAL
                        setPaddingRelative(ui.gap(25), ui.gap(10), ui.gap(10), ui.gap(10))
                        minHeight = if (roomy) maxOf(ui.minTouch, ui.px(102)) else ui.controlHeight(94)
                        minimumHeight = minHeight
                        setTextColor(ui.ink)
                    }
                    directoryDivider()
                    Triple(control, key to name, state == "CHECKED_IN")
                }
                button("Alt cod de acces", false) { credentialLookup(session, counts) }
                peopleStretch()
                val submit = button("Confirmă sosirea") confirmSelection@{
                    val checkout = departures.isNotEmpty()
                    val people = (if (checkout) departures else selected).toMap()
                    if (people.isEmpty()) return@confirmSelection message("Alege o persoană.")
                    confirm(if (checkout) "Confirmi plecarea?" else "Confirmi sosirea?",
                        people.values.joinToString("\n"), "Confirmă") {
                        submitAttendance(session, checkout, people, token = token)
                    }
                }
                if (roomy) {
                    submit.minHeight = maxOf(ui.minTouch, ui.px(78))
                    submit.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(39))
                }
                submit.isEnabled = false
                rows.forEach { (control, guest, present) ->
                    control.setOnCheckedChangeListener { toggle, checked ->
                        val group = if (present) departures else selected
                        val other = if (present) selected else departures
                        if (!checked) group.remove(guest.first)
                        else if (other.isNotEmpty() || group.size >= max) {
                            toggle.isChecked = false
                            message(if (other.isNotEmpty()) "Înregistrează separat sosirile și plecările."
                                else "Poți selecta cel mult $max persoane.")
                        } else group[guest.first] = guest.second
                        submit.isEnabled = departures.isNotEmpty() || selected.isNotEmpty()
                        submit.text = when {
                            departures.size > 1 -> "Confirmă ${departures.size} plecări"
                            departures.isNotEmpty() -> "Confirmă plecarea"
                            selected.size > 1 -> "Confirmă ${selected.size} sosiri"
                            else -> "Confirmă sosirea"
                        }
                    }
                }
            }
        }
        secret.setOnEditorActionListener { _, action, _ ->
            if (action == EditorInfo.IME_ACTION_DONE) verify.performClick() else false
        }
    }
}

internal fun PlanSession.submitAttendance(session: JSONObject, checkout: Boolean, people: Map<String, String>,
                                         reason: String? = null, token: String? = null, householdId: String? = null) {
    if (!requireAccess("check_in.write")) return
    val id = session.planId()
    if (people.size !in 1..20 || (people.size > 1 && !session.optBoolean("allowHouseholdCheckIn")))
        return flow.message("Verifică numărul de persoane și permisiunea pentru grupuri.")
    val action = if (checkout) "check-outs" else "check-ins"
    val route = "$SESSIONS/$id/$action"
    val data = body("guestIds" to JSONArray(people.keys.sorted()), "override" to (token == null))
    if (token != null) data.put("credentialToken", token)
    else data.put("overrideReason", requireNotNull(reason))
    // Preserve the same command identity on retry. Only a payload fingerprint and UUID are stored.
    val intent = EventEntryIntent(flow.activity, flow.access.identity.userId, flow.path(route), data)
    load({ base ->
        val current = fetch("$base$SESSIONS/$id") as JSONObject
        if (current.planId() != id || current.planString("workspaceId") != workspaceId ||
            current.planId("weddingEventId") != session.planId("weddingEventId") ||
            current.planVersion() != session.planVersion() || current.state() != "OPEN" ||
            (token == null && !current.optBoolean("allowManualLookup")) ||
            ((householdId != null || people.size > 1) && !current.optBoolean("allowHouseholdCheckIn")))
            throw ApiError("VERSION_CONFLICT", 412)
        if (householdId != null) {
            val active = arrivalMembers(base, workspaceId, householdId).associateBy { it.planId() }
            if (people.any { (person, name) -> active[person]?.personName() != name })
                throw ApiError("VERSION_CONFLICT", 412)
        }
        val key = intent.key()
        val response = fetch(base + route, "POST", data.put("commandId", key), key = key) as JSONObject
        val results = response.planItems("results")
        require(results.size == people.size && results.map { it.planId("guestId") }.toSet() == people.keys)
        intent.complete()
        results
    }) { results ->
        val lines = results.joinToString("\n") { entry ->
            val outcome = when (entry.getString("outcome")) {
                "ACCEPTED" -> if (checkout) "Plecare înregistrată" else "Sosire înregistrată"
                "DUPLICATE" -> "Deja înregistrat"
                "DENIED" -> if (entry.planString("reasonCode") == "RSVP_DECLINED") "Refuzat · nu participă" else "Refuzat"
                else -> "Verifică starea"
            }
            "${people[entry.planId("guestId")]} · $outcome"
        }
        attendance(id, lines)
    }
}
