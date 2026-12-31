package ro.sarbato.mobile

import org.json.JSONArray
import org.json.JSONObject

internal fun WorkspaceFlow.guestCampaigns(ids: List<String>, cursor: String? = null, back: () -> Unit) {
    request(call = { fetch(path("/campaigns".distributionCursor(cursor))) as JSONObject }) { result ->
        sectionPage("Adaugă în campanie", back)
        text("Persoane selectate · ${ids.size}. Poți actualiza doar campaniile în stadiu de schiță.")
        val drafts = result.peopleItems().filter { it.optString("status") == "draft" }
        if (drafts.isEmpty()) text("Nu există schițe pe această pagină.")
        for (draft in drafts) {
            card(draft.getString("name"), "Adaugă selecția") {
                prepareGuestAction(ids, "ADD_TO_CAMPAIGN", draft)
            }
        }
        result.planString("nextCursor")?.let { next ->
            button("Pagina următoare", false) { guestCampaigns(ids, next, back) }
        }
        if (cursor != null) button("Prima pagină", false) { guestCampaigns(ids, back = back) }
    }
}

internal fun WorkspaceFlow.prepareGuestAction(ids: List<String>, command: String, campaign: JSONObject? = null) {
    if (!peopleCan("guest.write") || ids.size !in 1..500 || ids.distinct().size != ids.size) return restricted()
    val explanation = when (command) {
        "ADD_TO_CAMPAIGN" -> "Selecția se adaugă la destinatarii campaniei „${campaign?.getString("name")}”."
        "SEND_RSVP_REMINDER" -> "Se creează o schiță de reamintire pentru invitația publicată."
        "CREATE_INVITATION_RECIPIENTS" -> "Persoanele din același grup pot primi un singur link comun pentru toți membrii."
        else -> return
    }
    confirm("Pregătești destinatarii?", "Persoane selectate · ${ids.size}\n$explanation\nNu se trimite niciun mesaj acum.", "Continuă") {
        val endpoint = path("/guest-bulk-commands")
        val data = body("command" to command, "guestIds" to JSONArray(ids))
        if (campaign != null) data.put("campaignId", campaign.planId())
        val intent = EventEntryIntent(activity, access.identity.userId, endpoint, data)
        request(call = {
            val result = fetch(endpoint, "POST", data, key = intent.key()) as JSONObject
            if (command == "CREATE_INVITATION_RECIPIENTS") {
                val count = result.getJSONArray("recipientIds").length()
                require(count in 1..ids.size && result.getInt("created") in 0..count)
            } else {
                val saved = result.getJSONObject("campaign")
                require(saved.planId("workspaceId") == event.id && saved.optString("status") == "draft")
                if (campaign != null) require(saved.planId() == campaign.planId() && result.getInt("affected") == ids.size)
            }
            result
        }, failure = { error ->
            when ((error as? ApiError)?.status) {
                403 -> restricted()
                400, 404, 422 -> message("Verifică invitația publicată, starea campaniei și persoanele selectate.")
                else -> message("Rezultatul nu a fost confirmat. Verifică destinatarii înainte de a relua.")
            }
        }) { result ->
            intent.complete()
            sectionPage("Destinatari pregătiți", { people() })
            result.optJSONObject("campaign")?.let { text(it.getString("name"), true) }
            result.optJSONObject("audience")?.let {
                text("Destinatari valizi · " + it.getInt("valid") + "\nDe verificat · " + it.getInt("invalid"))
            }
            result.optJSONArray("recipientIds")?.let {
                text("Destinatari · " + it.length() + "\nLinkuri noi · " + result.getInt("created"))
            }
            text("Nu s-a trimis niciun mesaj.")
            button("Vezi distribuirea") { distribution() }
            button("Înapoi la listă", false) { people() }
        }
    }
}

internal fun WorkspaceFlow.peopleTagFilter(back: () -> Unit, select: (String) -> Unit) {
    request(call = { (fetch(path("/guest-tags")) as JSONObject).peopleItems() }) { tags ->
        sectionPage("Filtrează după etichetă", back)
        if (tags.isEmpty()) text("Nu sunt încă etichete. Le poți adăuga din fișa unei persoane.")
        tags.forEach { tag ->
            peopleRow(tag.getString("name"), "Persoane · " + tag.getInt("assignedGuests")) { select(tag.planId()) }
        }
    }
}

internal fun WorkspaceFlow.editPeopleTag(tag: JSONObject, back: () -> Unit) {
    if (!peopleCan("guest.write")) return restricted()
    sectionPage("Editează eticheta", back)
    val endpoint = path("/guest-tags/" + tag.planId())
    val name = input("Nume", tag.getString("name"), limit = 80)
    val color = input("Culoare opțională, de exemplu #481138", tag.planString("color").orEmpty(), limit = 7)
    text("Modificările etichetei se aplică tuturor persoanelor care o folosesc.")
    button("Salvează") {
        val title = name.requiredText(1) ?: return@button
        val hex = color.clean()
        if (hex.isNotEmpty() && !hex.matches(Regex("#[0-9a-fA-F]{6}")))
            return@button activity.editError(color, "Scrie # și șase cifre hexazecimale.")
        val data = body("name" to title, "color" to (hex.ifEmpty { null } ?: JSONObject.NULL))
        request(call = {
            val saved = fetch(endpoint, "PATCH", data, tag.planVersion()) as JSONObject
            require(saved.planId() == tag.planId() && saved.planId("workspaceId") == event.id && saved.getString("name") == title)
        }) { back() }
    }
    button("Șterge eticheta", false) {
        confirm("Ștergi eticheta?", "Eticheta va fi eliminată de la toate persoanele. Număr afectat · " +
            tag.getInt("assignedGuests") + ". Persoanele rămân în listă.", "Șterge") {
            request(call = {
                val saved = fetch(endpoint, "DELETE", version = tag.planVersion()) as JSONObject
                require(saved.getBoolean("deleted") && saved.planId("tagId") == tag.planId())
            }) { back() }
        }
    }
}

internal fun WorkspaceFlow.peopleSummary(summary: JSONObject, back: () -> Unit) {
    sectionPage("Rezumatul listei", back)
    val grants = event.capabilities
    text(event.title)
    card("Persoane · " + summary.getInt("totalGuests"), "Grupuri · " + summary.getInt("totalHouseholds"))
    val people = summary.getJSONObject("people")
    card("Adulți și copii", "Adulți · " + people.getInt("adults") + "\nCopii · " + people.getInt("children") +
        "\nÎnsoțitori · " + people.getInt("plusOnes"))
    if ("rsvp.read" in grants) {
        val replies = summary.getJSONObject("rsvp")
        card("Confirmări", listOf("Participă · " + replies.getInt("confirmed"), "Nu participă · " + replies.getInt("declined"),
            "Nehotărâți · " + replies.getInt("unsure"), "Fără răspuns · " + replies.getInt("noResponse")).joinToString("\n")) {
            peopleReplies()
        }
    }
    if ("menu.read" in grants) {
        val menu = summary.getJSONObject("menu")
        card("Meniuri", "Alese · " + menu.getInt("complete") + "\nDe completat · " + menu.getInt("incomplete"))
    }
    val trips = summary.getJSONObject("logistics")
    if ("transport.read" in grants) card("Transport", "Solicitări · " + trips.getInt("transportRequested")) { transportPlans() }
    if ("accommodation.read" in grants) card("Cazare", "Solicitări · " + trips.getInt("accommodationRequested")) { accommodation() }
}

internal fun WorkspaceFlow.exportPeople(ids: List<String>?, back: () -> Unit) {
    if (!peopleCan("guest.export") || ids?.isEmpty() == true) return restricted()
    sectionPage("Exportă persoane", back)
    val scope = if (ids == null) "Toate persoanele active din eveniment, indiferent de filtre." else "Persoane selectate · ${ids.size}"
    text(event.title, true)
    text(scope)
    val format = peopleChoice("Formatul fișierului", listOf("XLSX", "CSV"))
    text("Fișierul include numele, grupul, categoria, tipul persoanei și solicitările de transport și cazare. Alege ce alte date vrei să adaugi.")
    val fields = linkedMapOf<String, android.widget.CheckBox>()
    val grants = event.capabilities
    if ("guest.read_pii" in grants) fields["includeContactData"] = check("Email și telefon")
    if ("rsvp.read" in grants) fields["includeRsvp"] = check("Confirmări")
    if ("menu.read" in grants) fields["includeMenu"] = check("Meniuri")
    if ("guest.read_sensitive" in grants) fields["includeAllergies"] = check("Alergii")
    button("Pregătește exportul") {
        val extension = if (format.selectedItemPosition == 1) "csv" else "xlsx"
        val payload = body("format" to extension, "includeLogistics" to true)
        if (ids != null) payload.put("selectedGuestIds", JSONArray(ids))
        for (key in listOf("includeContactData", "includeRsvp", "includeMenu", "includeAllergies"))
            payload.put(key, fields[key]?.isChecked == true)
        confirm("Generezi fișierul ${extension.uppercase()}?", "$scope\nSalvează fișierul într-un loc privat.", "Generează") {
            commercialFile(path("/guest-exports"), payload, extension)
        }
    }
}
