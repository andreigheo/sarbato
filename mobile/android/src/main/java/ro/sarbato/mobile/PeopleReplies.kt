package ro.sarbato.mobile

import android.net.Uri
import org.json.JSONArray
import org.json.JSONObject

internal fun WorkspaceFlow.peopleReplies(groupId: String? = null, search: String = "", cursor: String? = null,
                                         filter: String? = null, backToGroup: (() -> Unit)? = null) {
    if ("rsvp.read" !in event.capabilities) return restricted()
    val endpoint = path("/rsvp-dashboard?limit=50&search=" + Uri.encode(search)) +
        (cursor?.let { "&cursor=" + Uri.encode(it) } ?: "") + (filter?.let { "&status=" + Uri.encode(it) } ?: "")
    request(call = { fetch(endpoint) as JSONObject }) { result ->
        val overview = groupId == null && cursor == null && search.isBlank() && filter == null &&
            "guest.read" in event.capabilities
        val title = if (peopleFamily) "Invitați" else "Participanți"
        if (overview) replyOverview(result.getJSONObject("summary"), title)
        else sectionPage("Confirmări", { when {
            backToGroup != null -> backToGroup()
            groupId != null -> household(groupId)
            cursor != null || search.isNotBlank() || filter != null -> peopleReplies()
            else -> logistics()
        } })
        val moments = result.peopleItems("events")
        val rows = result.peopleItems().filter { groupId == null || it.getString("householdId") == groupId }
        val reload: (() -> Unit)? = if (backToGroup == null) null else ({
            peopleReplies(groupId, search, cursor, filter, backToGroup)
        })
        if (groupId == null) {
            val query = input("Caută persoana sau grupul", search, limit = 180)
            val states = listOf(null, "confirmed", "declined", "unsure", "mixed", "incomplete", "no_response")
            val choices = peopleChoice("Starea grupului", states.map { it?.let(::attendanceLabel) ?: "Toate grupurile" },
                states.indexOf(filter))
            button("Caută", false) { peopleReplies(search = query.clean(), filter = states[choices.selectedItemPosition]) }
        }
        if (rows.isEmpty()) text("Nu am găsit răspunsuri pe această pagină.")
        for (row in rows) {
            val name = row.getString("householdName")
            val detail = row.peopleItems("members").joinToString("\n") {
                it.getString("name") + " · " + attendanceLabel(it.optString("status"))
            }
            peopleRow(name, detail, true) { responseDetails(row, moments, reload) }
            if (groupId != null) responseControls(row, moments, reload)
        }
        (result.opt("nextCursor") as? String)?.let { next ->
            if (groupId == null || rows.isEmpty()) button("Pagina următoare", false) {
                peopleReplies(groupId, search, next, filter, backToGroup)
            }
        }
        if (overview) directoryNavigation(title)
    }
}

private fun WorkspaceFlow.responseDetails(group: JSONObject, moments: List<JSONObject>, reload: (() -> Unit)?) {
    sectionPage(group.getString("householdName"), reload ?: { peopleReplies() })
    for (guest in group.peopleItems("members")) {
        val answers = guest.peopleItems("responses").associate { it.getString("eventId") to attendanceLabel(it.optString("attendance")) }
        val details = buildList {
            for (moment in moments) add(moment.getString("title") + " · " + (answers[moment.getString("id")] ?: "Fără răspuns"))
            if ("menu.read" in event.capabilities) (guest.opt("menuName") as? String)?.let { add("Meniu · " + it) }
            if ("transport.read" in event.capabilities && guest.getBoolean("needsTransport")) add("Transport solicitat")
            if ("accommodation.read" in event.capabilities && guest.getBoolean("needsAccommodation")) add("Cazare solicitată")
        }
        peopleRow(guest.getString("name"), details.joinToString("\n"), true,
            if ("guest.read" in event.capabilities) ({ participant(guest.planId("guestId"), reload) }) else null)
    }
    responseControls(group, moments, reload)
}

private fun WorkspaceFlow.responseControls(group: JSONObject, moments: List<JSONObject>, reload: (() -> Unit)?) {
    val submission = group.optJSONObject("submission")
    if (submission == null) {
        text("Grupul nu a trimis un răspuns. Poți corecta doar o confirmare existentă.")
        return
    }
    val source = if (submission.optString("source") == "admin_override") "Organizator" else "Participant"
    text("Sursa răspunsului · $source")
    (submission.opt("lastModifiedAt") as? String ?: submission.opt("submittedAt") as? String)?.let {
        text("Ultima actualizare · " + it.take(10))
    }
    submission.planString("message")?.let { card("Mesajul grupului", it) }
    if (peopleCan("rsvp.override") && moments.isNotEmpty())
        button("Confirmare manuală") { overrideReplies(group, moments, submission, reload) }
    if ("workspace.read" in event.capabilities)
        button("Istoricul confirmărilor", false) { history(category = "rsvp") }
}

private fun WorkspaceFlow.overrideReplies(group: JSONObject, moments: List<JSONObject>, submission: JSONObject,
                                          reload: (() -> Unit)?) {
    sectionPage("Confirmare manuală", { responseDetails(group, moments, reload) })
    val refresh = reload ?: { peopleReplies(group.planId("householdId"), group.getString("householdName")) }
    val options = listOf("", "confirmed", "declined", "unsure")
    val guests = group.peopleItems("members").associateBy { it.planId("guestId") }
    val titles = moments.associate { it.planId() to it.getString("title") }
    val rows = guests.mapValues { (_, guest) ->
        peopleRow(guest.getString("name"), group.getString("householdName"), true)
        val current = guest.peopleItems("responses").associate { it.getString("eventId") to it.optString("attendance") }
        val responses = moments.associate { moment ->
            val id = moment.getString("id")
            id to peopleChoice(moment.getString("title"), options.map { if (it.isEmpty()) "Alege răspunsul" else attendanceLabel(it) },
                options.indexOf(current[id]))
        }
        if ("menu.read" in event.capabilities) peopleRow("Meniu", guest.planString("menuName") ?: "Neselectat")
        if ("transport.read" in event.capabilities) peopleRow("Transport", if (guest.optBoolean("needsTransport")) "Solicitat" else "Nesolicitat")
        if ("accommodation.read" in event.capabilities) peopleRow("Cazare", if (guest.optBoolean("needsAccommodation")) "Solicitată" else "Nesolicitată")
        responses
    }
    val sources = listOf("Alege sursa", "Telefon", "Mesaj", "Email", "În persoană", "Altă sursă")
    val source = peopleChoice("Sursă", sources)
    val reason = input("Motivul corecției", limit = 970)
    peopleStretch()
    button("Salvează răspunsul") save@{
        if (source.selectedItemPosition <= 0) return@save message("Alege sursa răspunsului.")
        val explanation = reason.requiredText(3) ?: return@save
        val provenance = sources[source.selectedItemPosition] + " · " + explanation
        val members = JSONArray()
        val changes = mutableListOf<String>()
        val clearing = mutableListOf<String>()
        for ((guestId, answers) in rows) {
            val guest = guests.getValue(guestId)
            val name = guest.getString("name")
            val previous = guest.peopleItems("responses").associate { it.planId("eventId") to it.planString("attendance") }
            val before = changes.size
            val events = JSONArray()
            var confirmed = false
            for ((eventId, field) in answers) {
                val value = options.getOrNull(field.selectedItemPosition).orEmpty()
                if (value.isBlank()) {
                    message("Completează răspunsul fiecărei persoane la fiecare moment.")
                    return@save
                }
                if (value == "confirmed") confirmed = true
                val old = previous[eventId].orEmpty()
                if (old != value) {
                    changes += "$name · ${titles.getValue(eventId)}\n${attendanceLabel(old)} → ${attendanceLabel(value)}"
                }
                events.put(body("eventId" to eventId, "attendance" to value.uppercase()))
            }
            if (!confirmed) {
                // Nest clears these options on every unconfirmed member, even
                // when only another member's attendance was edited.
                if (before == changes.size && (guest.planString("menuId") != null ||
                        guest.optBoolean("needsTransport") || guest.optBoolean("needsAccommodation"))) {
                    return@save message("Salvarea ar șterge opțiuni pentru $name, deși nu ai schimbat răspunsul acestei persoane. Verifică opțiunile din grup.")
                }
                clearing += name
            }
            members.put(body("guestId" to guestId, "events" to events))
        }
        if (changes.isEmpty()) return@save message("Nu ai schimbat niciun răspuns.")
        val details = buildString {
            append(changes.joinToString("\n\n"))
            append("\n\nSursă · ").append(sources[source.selectedItemPosition])
            if (clearing.isNotEmpty()) {
                append("\n\nPersoanele care nu confirmă niciun moment își pierd opțiunile de meniu, transport și cazare.")
                append("\n").append(clearing.joinToString(", "))
            }
        }
        confirm("Corectezi confirmările?", details, "Salvează") {
            val endpoint = path("/rsvp-submissions/" + Uri.encode(submission.getString("id")))
            val version = submission.getInt("version")
            val payload = body("reason" to provenance, "members" to members)
            val intent = EventEntryIntent(activity, access.identity.userId, "$endpoint:$version", payload)
            request(call = {
                val saved = fetch(endpoint, "PATCH", payload, version, intent.key()) as JSONObject
                require(saved.planId() == submission.planId() && saved.planVersion() > version &&
                    saved.optString("source") == "admin_override")
                val actual = saved.peopleItems("responses").associate { response ->
                    (response.planId("guestId") to response.planId("eventId")) to response.getString("attendance")
                }
                for (member in payload.peopleItems("members")) {
                    for (answer in member.peopleItems("events")) {
                        val key = member.planId("guestId") to answer.planId("eventId")
                        require(actual[key].equals(answer.getString("attendance"), true))
                    }
                }
            }, failure = { error ->
                when ((error as? ApiError)?.status) {
                    403 -> restricted()
                    409, 412 -> confirm("Răspuns modificat", "Verifică ultima versiune înainte de a corecta din nou.",
                        "Redeschide", refresh)
                    400, 422 -> message("Verifică dacă membrii, momentele și formularul publicat sunt încă actuale.")
                    else -> message("Nu am putut confirma rezultatul. Verifică răspunsurile grupului înainte de a încerca din nou.")
                }
            }) {
                intent.complete()
                refresh()
            }
        }
    }
}

// The dashboard status covers all moments. The guest list's RSVP filter matches
// any single moment, so it cannot reproduce these counts for mixed answers.
internal fun WorkspaceFlow.replyMembers(status: String, title: String, cursor: String? = null) {
    if ("rsvp.read" !in event.capabilities || "guest.read" !in event.capabilities) return restricted()
    val endpoint = path("/rsvp-dashboard?limit=50")
    request(call = {
        val visited = mutableSetOf<String>()
        val matches = mutableListOf<Pair<JSONObject, JSONObject>>()
        var next = cursor
        var pages = 0
        do {
            val suffix = next?.let { check(visited.add(it)); "&cursor=" + Uri.encode(it) }.orEmpty()
            val data = fetch(endpoint + suffix) as JSONObject
            for (household in data.peopleItems()) {
                for (person in household.peopleItems("members")) {
                    if (person.getString("status") == status) matches.add(person to household)
                }
            }
            next = data.planString("nextCursor")
            pages++
        } while (next != null && matches.isEmpty() && pages < 5)
        matches to next
    }) { (matches, next) ->
        sectionPage(title, { peopleReplies() })
        if (matches.isEmpty()) text(if (next == null) "Nu mai sunt persoane în această categorie."
            else "Nu am găsit persoane în grupurile verificate. Continuă cu pagina următoare.")
        for ((person, household) in matches) {
            peopleRow(person.getString("name"), household.getString("householdName"), true) {
                participant(person.planId("guestId"))
            }
        }
        next?.let { button("Pagina următoare", false) { replyMembers(status, title, it) } }
    }
}
