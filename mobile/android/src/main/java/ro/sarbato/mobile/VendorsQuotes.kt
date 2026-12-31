package ro.sarbato.mobile

import android.net.Uri
import android.text.InputType
import org.json.JSONArray
import org.json.JSONObject
import java.math.BigDecimal
import java.time.Instant
import java.time.LocalDate

private const val RFQ_CHANGED = "Cererea sau răspunsurile s-au modificat. Verifică din nou destinatarii."

// Replacing recipients deletes their snapshots and linked offers in Nest.
private fun JSONObject.pendingQuote() = isNull("sentAt") && isNull("awardedOfferId") &&
    getInt("offerCount") == 0 && peopleItems("recipients").all { it.getString("status") == "PENDING" }

private data class QuoteReview(val rfq: JSONObject, val recipients: List<JSONObject>, val canSend: Boolean) {
    fun matches(other: QuoteReview) = sameStudioValue(rfq, other.rfq) && canSend == other.canSend &&
        recipients.size == other.recipients.size && recipients.indices.all { i ->
            val first = recipients[i]
            val second = other.recipients[i]
            first.vendorId == second.vendorId && first.planId("recipientId") == second.planId("recipientId") &&
                first.optBoolean("deliverable") == second.optBoolean("deliverable") &&
                first.vendorLabel() == second.vendorLabel() &&
                first.optJSONObject("vendor")?.planString("slug") == second.optJSONObject("vendor")?.planString("slug")
        }
}

private fun SarbatoApi.quoteReview(endpoint: String, workspace: String, id: String): QuoteReview {
    val rfq = fetch(endpoint) as JSONObject
    val preview = fetch("$endpoint/recipient-preview") as JSONObject
    val current = preview.getJSONObject("rfq")
    val rows = rfq.peopleItems("recipients")
    val items = preview.peopleItems()
    val byId = items.associateBy { it.planId("recipientId") }
    if (rfq.planId() != id || rfq.planId("workspaceId") != workspace || current.planId() != id ||
        current.planId("workspaceId") != workspace || current.recordVersion != rfq.recordVersion ||
        current.getString("status") != rfq.getString("status") || rows.size != items.size ||
        byId.size != items.size || rows.map { it.vendorId }.distinct().size != rows.size)
        throw ApiError("VERSION_CONFLICT", 412)
    // recipient-preview has no ordering guarantee. Use the positions in the actual RFQ.
    val ordered = rows.map { row ->
        val item = byId[row.planId()] ?: throw ApiError("VERSION_CONFLICT", 412)
        val profile = item.optJSONObject("vendor")
        if (row.planId("rfqId") != id || row.planId("workspaceId") != workspace || row.vendorId != item.vendorId ||
            (profile != null && profile.vendorId != row.vendorId)) throw ApiError("VERSION_CONFLICT", 412)
        item
    }
    val valid = preview.getBoolean("canSend") && ordered.size in 1..50 && ordered.all {
        it.optBoolean("deliverable") && it.optJSONObject("vendor")?.planString("headline") != null
    }
    return QuoteReview(rfq, ordered, valid)
}

internal fun JSONObject.commercialStatus() = when (optString("status")) {
    "DRAFT" -> "Schiță"
    "READY" -> "Gata de trimis"
    "SENT" -> "Trimisă"
    "PARTIALLY_RESPONDED" -> "Răspunsuri parțiale"
    "RESPONDED" -> "Răspunsuri primite"
    "CLOSED" -> "Închisă"
    "CANCELLED" -> "Anulată"
    "ARCHIVED", "SUPERSEDED" -> "Arhivată"
    "SUBMITTED" -> "Ofertă primită"
    "UNDER_REVIEW" -> "În analiză"
    "REVISION_REQUESTED" -> "Revizie solicitată"
    "ACCEPTED" -> "Acceptată"
    "REJECTED" -> "Respinsă"
    "PENDING_CONTRACT" -> "În așteptarea contractului"
    "CONFIRMED" -> "Confirmată"
    "DISPUTED" -> "Contestată"
    "IN_PROGRESS" -> "În curs"
    "COMPLETED" -> "Finalizată"
    "EXPIRED" -> "Expirată"
    "WITHDRAWN" -> "Retrasă"
    else -> "Verifică starea"
}

internal fun WorkspaceFlow.quoteRequests(cursor: String? = null, status: String = "", category: String = "") {
    val endpoint = Uri.Builder().path("/rfqs").apply {
        if (cursor != null) appendQueryParameter("cursor", cursor)
        if (status.isNotEmpty()) appendQueryParameter("status", status)
        if (category.isNotEmpty()) appendQueryParameter("category", category)
    }.build().toString()
    request(call = {
        fetch(path(endpoint)) as JSONObject
    }) { result ->
        page("Cereri de ofertă", back = { vendors() }, subtitle = event.title)
        if (peopleCan("rfq.write")) button("Cerere nouă") { newQuote(emptyList(), { quoteRequests() }) }
        val statuses = listOf("", "DRAFT", "READY", "SENT", "PARTIALLY_RESPONDED", "RESPONDED", "CLOSED", "CANCELLED", "ARCHIVED")
        val categories = listOf("") + vendorCategories.keys
        val state = peopleChoice("Starea cererii", statuses.map {
            if (it.isEmpty()) "Toate" else body("status" to it).commercialStatus()
        }, statuses.indexOf(status))
        val service = peopleChoice("Serviciu", listOf("Toate") + vendorCategories.values, categories.indexOf(category))
        button("Aplică filtrele", false) { quoteRequests(null, statuses[state.selectedItemPosition], categories[service.selectedItemPosition]) }
        if (cursor != null || status.isNotEmpty() || category.isNotEmpty())
            button("Toate cererile", false) { quoteRequests() }
        if (result.peopleItems().isEmpty()) text(if (category.isEmpty() && status.isEmpty()) "Nu ai cereri de ofertă."
            else "Nu ai cereri care corespund filtrelor.")
        result.peopleItems().forEach { row ->
            card(row.getString("title"), row.commercialStatus() + " · Oferte " + row.optInt("offerCount")) {
                quoteRequest(row.operationId)
            }
        }
        result.planString("nextCursor")?.let { next -> button("Pagina următoare", false) { quoteRequests(next, status, category) } }
    }
}

internal fun WorkspaceFlow.newQuote(profiles: List<JSONObject>, back: () -> Unit, service: JSONObject? = null) {
    planning {
        val session = this
        if (!requireAccess("rfq.write")) return@planning
        if (profiles.size > 50 || profiles.map { it.vendorId }.toSet().size != profiles.size) {
            message("Alege cel mult 50 de furnizori diferiți.")
            return@planning
        }
        load({ root -> (fetch("$root/bootstrap") as JSONObject).getJSONObject("workspace").getString("currency") }) { currency ->
            quoteForm(session, profiles, currency, null, back, service)
        }
    }
}

private fun WorkspaceFlow.quoteForm(session: PlanSession, profiles: List<JSONObject>, currency: String,
                                     current: JSONObject?, back: () -> Unit, service: JSONObject? = null) {
    sectionPage("Cerere de ofertă", back)
    if (profiles.isNotEmpty()) {
        val count = if (profiles.size == 1) "1 furnizor" else "${profiles.size} furnizori"
        add(ui.text(count, 40, 760, true).apply {
            gravity = android.view.Gravity.START
            isAccessibilityHeading = true
        }, 12)
        text(profiles.joinToString(", ") { it.vendorLabel() })
    }
    text("Schiță · " + event.title).setTextColor(ui.directoryMuted)
    val title = input("Titlu", current?.optString("title") ?: service?.operationName.orEmpty(), limit = 180)
    val category = peopleChoice("Serviciu", vendorCategories.values.toList(), vendorCategories.keys.indexOf(
        current?.optString("category") ?: profiles.firstOrNull()?.vendorCategory() ?: "OTHER"))
    val description = input("Ce ai nevoie", current?.optString("description").orEmpty(),
        InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE, 10000)
    var date = if (current == null) session.eventDate else current.planString("eventDate")?.take(10)?.let(LocalDate::parse)
    val day = formButton(date?.planDate() ?: "Alege data serviciului", false) {}.apply {
        setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.plan_task_day, 32).apply {
            setTint(ui.brandColor)
        }, null, null, null)
        compoundDrawablePadding = ui.gap(8)
    }
    day.setOnClickListener {
        session.pickDate(date ?: session.today) { date = it; day.text = it.planDate() }
    }
    val flexible = formButton("Data nu este stabilită", false) {
        date = null
        day.text = "Alege data serviciului"
    }
    vendorActions(listOf(day, flexible))
    val guests = input("Număr de participanți, opțional", current?.moneyValue("guestCount")?.toString().orEmpty(),
        InputType.TYPE_CLASS_NUMBER, 7)
    val location = input("Loc", current?.optJSONObject("locationSnapshot")?.planString("name") ?: event.location.orEmpty())
    fun amount(label: String, key: String) = decimalField("$label ($currency)",
        current?.moneyValue(key)?.let { BigDecimal.valueOf(it, 2).toPlainString() }.orEmpty())
    val minimum = amount("Buget minim", "budgetRangeMinMinor")
    val maximum = amount("Buget maxim", "budgetRangeMaxMinor")
    val requirements = current?.peopleItems("requirements").orEmpty() + listOfNotNull(service?.let {
        body("type" to "VENDOR_SERVICE", "label" to it.operationName, "value" to it.planId(), "required" to true)
    })
    val questions = current?.peopleItems("questions").orEmpty()
    val keepRequirements = requirements.map { check("Păstrează cerința · " + it.getString("label"), true) }
    val keepQuestions = questions.map { check("Păstrează întrebarea · " + it.getString("question"), true) }
    val multiline = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
    val needs = input("Cerințe noi, câte una pe rând", "", multiline, 18100)
    val mandatoryNeeds = check("Cerințele noi sunt obligatorii", true)
    val asks = input("Întrebări noi, câte una pe rând", "", multiline, 100100)
    val mandatoryAsks = check("Răspunsurile la întrebările noi sunt obligatorii", true)
    val answerTypes = linkedMapOf("TEXT" to "Text", "NUMBER" to "Număr", "BOOLEAN" to "Da sau nu",
        "DATE" to "Dată", "CHOICE" to "O singură opțiune", "MULTI_CHOICE" to "Mai multe opțiuni")
    val kind = peopleChoice("Tipul răspunsului pentru întrebările noi", answerTypes.values.toList())
    val choices = input("Opțiuni pentru întrebările cu alegere, câte una pe rând", "", multiline, 15050)
    var deadline = current?.planAt("responseDeadline")
    val whenDue = button(if (deadline == null) "Alege termenul de răspuns" else session.date(deadline), false) {}
    whenDue.setOnClickListener {
        session.pickInstant(deadline, session.today.plusDays(7)) { deadline = it; whenDue.text = session.date(it) }
    }
    text("Fus orar · " + session.zone.id)
    button("Salvează schița") save@{
        val value = title.requiredText(3) ?: return@save
        if (!validFields(description)) return@save
        val count = guests.entryValue.toIntOrNull()
        if (guests.entryValue.isNotBlank() && (count == null || count <= 0)) {
            activity.editError(guests, "Introdu un număr pozitiv.")
            return@save
        }
        val low = if (minimum.entryValue.isNotEmpty()) minimum.minor() ?: return@save else null
        val high = if (maximum.entryValue.isNotEmpty()) maximum.minor() ?: return@save else null
        if (low != null && high != null && low > high) {
            activity.editError(maximum, "Bugetul maxim trebuie să fie cel puțin egal cu minimul.")
            return@save
        }
        val due = deadline
        if (due == null || due <= Instant.now()) {
            message("Alege un termen de răspuns în viitor.")
            return@save
        }
        val snapshot = current?.optJSONObject("locationSnapshot")?.let { JSONObject(it.toString()) } ?: JSONObject()
        snapshot.put("name", location.entryValue)
        val data = body("title" to value, "category" to vendorCategories.keys.elementAt(category.selectedItemPosition),
            "description" to description.entryValue, "eventDate" to (date?.toString() ?: JSONObject.NULL),
            "guestCount" to (count ?: JSONObject.NULL), "locationSnapshot" to snapshot,
            "budgetRangeMinMinor" to (low ?: JSONObject.NULL), "budgetRangeMaxMinor" to (high ?: JSONObject.NULL),
            "currency" to currency, "responseDeadline" to due.toString())
        val newNeeds = needs.entryValue.lines().map { it.trim() }.filter { it.isNotBlank() }
        val newAsks = asks.entryValue.lines().map { it.trim() }.filter { it.isNotBlank() }
        val kindCode = answerTypes.keys.elementAt(kind.selectedItemPosition)
        val options = if (newAsks.isNotEmpty() && kindCode in setOf("CHOICE", "MULTI_CHOICE")) {
            val values = choices.entryValue.lines().map { it.trim() }.filter { it.isNotBlank() }.distinct()
            if (values.size !in 1..50 || values.any { it.length > 300 })
                return@save activity.editError(choices, "Scrie între 1 și 50 de opțiuni, fiecare de cel mult 300 de caractere.")
            values
        } else emptyList()
        val keptNeeds = requirements.filterIndexed { i, _ -> keepRequirements[i].isChecked }
        val keptAsks = questions.filterIndexed { i, _ -> keepQuestions[i].isChecked }
        if (newNeeds.any { it.length > 180 } || newNeeds.size + keptNeeds.size > 100)
            return@save activity.editError(needs, "Maximum 100 de cerințe, fiecare de cel mult 180 de caractere.")
        if (newAsks.any { it.length !in 2..1000 } || newAsks.size + keptAsks.size > 100)
            return@save activity.editError(asks, "Maximum 100 de întrebări, fiecare între 2 și 1.000 de caractere.")
        fun positioned(items: List<JSONObject>) = JSONArray(items.mapIndexed { i, item ->
            JSONObject(item.toString()).put("position", i)
        })
        if (service != null || newNeeds.isNotEmpty() || requirements.size != keptNeeds.size) {
            data.put("requirements", positioned(keptNeeds + newNeeds.map {
                body("type" to "CUSTOM", "label" to it, "required" to mandatoryNeeds.isChecked)
            }))
        }
        if (newAsks.isNotEmpty() || questions.size != keptAsks.size) {
            data.put("questions", positioned(keptAsks + newAsks.map {
                body("question" to it, "responseType" to kindCode, "options" to JSONArray(options), "required" to mandatoryAsks.isChecked)
            }))
        }
        if (current == null) {
            if (profiles.isNotEmpty()) data.put("vendorOrganizationIds", JSONArray(profiles.map { it.vendorId }))
            operationWrite("/rfqs", data) { quoteRequest(it.operationId) }
        } else {
            val pending = current.peopleItems("recipients")
            // PATCH of the deadline alone leaves expiresAt unchanged for every recipient.
            if (pending.any { it.planAt("expiresAt") != due }) {
                if (!current.pendingQuote()) return@save message("Termenul nu poate fi schimbat pentru destinatarii deja contactați.")
                data.put("vendorOrganizationIds", JSONArray(pending.map { it.vendorId }))
            }
            operationWrite("/rfqs/" + current.operationId, data, "PATCH", current.recordVersion) { quoteRequest(current.operationId) }
        }
    }
}

internal fun WorkspaceFlow.replaceRecipients(rfq: JSONObject, vendors: List<String>) {
    if (!peopleCan("rfq.write") || rfq.planId("workspaceId") != event.id) return restricted()
    if (vendors.size !in 1..50 || vendors.distinct().size != vendors.size)
        return message("Alege între 1 și 50 de furnizori diferiți.")
    val id = rfq.operationId
    val endpoint = path("/rfqs/$id")
    request(call = {
        val latest = fetch(endpoint) as JSONObject
        if (!latest.pendingQuote() || !sameStudioValue(latest,rfq) ||
            latest.getString("status") !in setOf("DRAFT","READY")) throw ApiError("VERSION_CONFLICT",412)
        val result = fetch("$endpoint/recipients", "PUT", body("vendorOrganizationIds" to JSONArray(vendors)),
            rfq.recordVersion) as JSONObject
        check(result.recordVersion == rfq.recordVersion + 1 && result.peopleItems().map { it.vendorId } == vendors)
    }) { quoteRequest(id) }
}

internal fun WorkspaceFlow.quoteRequest(id: String, notice: String? = null) {
    val endpoint = "/rfqs/$id"
    planning {
        val session = this
        if (!requireAccess("rfq.read")) return@planning
        load({ root -> quoteReview(root + endpoint, workspaceId, id) }) { review ->
            val rfq = review.rfq
            val status = rfq.getString("status")
            val recipients = review.recipients
            val names = recipients.joinToString("\n") {
                listOfNotNull(it.vendorLabel(), it.optJSONObject("vendor")?.planString("slug")).joinToString(" · ")
            }
            val due = rfq.planAt("responseDeadline")!!
            val editable = status in setOf("DRAFT", "READY")
            val pending = rfq.pendingQuote()
            sectionPage(rfq.getString("title"), { quoteRequests() })
            text(rfq.commercialStatus())
            text(rfq.getString("description"))
            text("Data serviciului · " + (rfq.planString("eventDate")?.take(10) ?: "Nestabilită"))
            rfq.optJSONObject("locationSnapshot")?.planString("name")?.let { text("Loc · $it") }
            if (!rfq.isNull("guestCount")) text("Participanți · " + rfq.getInt("guestCount"))
            rfq.peopleItems("requirements").forEach {
                card(if (it.optBoolean("required")) "Cerință obligatorie" else "Cerință opțională",
                    listOfNotNull(it.planString("label"), it.planString("description")).joinToString("\n"))
            }
            rfq.peopleItems("questions").forEach {
                val options = it.optJSONArray("options") ?: JSONArray()
                val contents = listOf(it.getString("question")) + (0 until options.length()).map { i -> options.getString(i) }
                card(if (it.optBoolean("required")) "Întrebare obligatorie" else "Întrebare opțională", contents.joinToString("\n"))
            }
            text("Termen de răspuns · " + session.date(due) + " · " + session.zone.id)
            text("Minim · " + rfq.vendorPrice("budgetRangeMinMinor") + "\nMaxim · " + rfq.vendorPrice("budgetRangeMaxMinor"))
            text("Destinatari · " + recipients.size, true)
            val progress = rfq.peopleItems("recipients").associateBy { it.vendorId }
            val states = mapOf("PENDING" to "În așteptare", "QUEUED" to "În curs de trimitere", "SENT" to "Trimisă",
                "OPENED" to "Deschisă", "RESPONDED" to "A răspuns", "DECLINED" to "A refuzat", "FAILED" to "Trimitere eșuată",
                "EXPIRED" to "Expirată", "CANCELLED" to "Anulată")
            recipients.forEach {
                val detail = if (editable && !it.optBoolean("deliverable")) "Profil indisponibil"
                    else states[progress[it.vendorId]?.optString("status")] ?: "Stare necunoscută"
                text(it.vendorLabel() + " · " + detail)
            }
            val boundService = rfq.peopleItems("requirements").any { it.optString("type") == "VENDOR_SERVICE" }
            if (editable && !pending)
                text("Cererea are deja un istoric de livrare sau oferte. Creează o cerere nouă pentru alți destinatari.")
            if (editable && pending && can("rfq.write")) {
                button("Editează cererea", false) { quoteForm(session, recipients, rfq.getString("currency"), rfq, { quoteRequest(id) }) }
                if (boundService) text("Pentru a schimba furnizorul, elimină serviciul său din cerințe.")
                else if ("marketplace.read" in event.capabilities) button("Alege destinatarii", false) { changeRecipients(rfq, recipients) }
            }
            if (can("offer.read")) button("Compară ofertele", false) { receivedOffers(id) }
            if (can("rfq.write") && status in setOf("DRAFT", "ARCHIVED", "CANCELLED")) button("Șterge cererea", false) {
                confirm("Ștergi cererea?", rfq.getString("title") + "\nCererea va dispărea din lista evenimentului.", "Șterge") {
                    request(call = {
                        val removed = fetch(path(endpoint), "DELETE", version = rfq.recordVersion) as JSONObject
                        check(removed.operationId == id && removed.getBoolean("deleted"))
                    }) { quoteRequests() }
                }
            }
            if (notice != null) message(notice)
            if (!can("rfq.send")) return@load
            val resource = path(endpoint)
            val blocked = when {
                recipients.isEmpty() -> "Alege cel puțin un furnizor cu profil public."
                !pending -> "Cererea a mai fost trimisă. Creează o cerere nouă pentru o altă trimitere."
                !review.canSend -> "Înlocuiește destinatarii cu profil indisponibil înainte de trimitere."
                boundService && (recipients.size != 1 || rfq.peopleItems("requirements").count {
                    it.optString("type") == "VENDOR_SERVICE"
                } != 1) -> "Verifică serviciul ales și păstrează un singur furnizor."
                due <= Instant.now() -> "Termenul a expirat. Actualizează cererea."
                progress.values.any { it.planAt("expiresAt") != due } ->
                    "Termenul destinatarilor diferă. Editează și salvează cererea înainte de trimitere."
                else -> null
            }
            fun failure(error: Throwable) {
                when {
                    error is ApiError && error.status == 403 -> restricted()
                    error is ApiError && error.status in setOf(409,412,428) ->
                        quoteRequest(id, if (error.code == "VALIDATION_FAILED")
                            "Verifică termenul, serviciul și disponibilitatea furnizorilor înainte de a continua."
                            else RFQ_CHANGED)
                    error is ApiError && error.status == 404 -> quoteRequests()
                    else -> {
                        sectionPage("Verifică starea cererii", { quoteRequests() })
                        text("Nu am putut confirma rezultatul. Recitește cererea înainte de a repeta acțiunea.")
                        button("Actualizează") { quoteRequest(id) }
                    }
                }
            }
            fun transition(action: String, reason: String? = null) {
                val payload = body("transition" to action)
                if (reason != null) payload.put("reason", reason)
                val intent = if (action == "SEND") EventEntryIntent(activity, access.identity.userId,
                    "POST:$resource/transitions:${rfq.recordVersion}",payload) else null
                val expected = when (action) {
                    "MARK_READY" -> "READY"
                    "SEND" -> "SENT"
                    "CLOSE" -> "CLOSED"
                    "CANCEL" -> "CANCELLED"
                    "ARCHIVE" -> "ARCHIVED"
                    "REOPEN" -> if (status == "CLOSED") "SENT" else "DRAFT"
                    else -> return
                }
                request(call = {
                    // Offers and recipients may change without advancing the RFQ version.
                    val latest = quoteReview(resource, workspaceId, id)
                    if (!review.matches(latest)) throw ApiError("VERSION_CONFLICT", 412)
                    if (action in setOf("MARK_READY","SEND") && (blocked != null || due <= Instant.now()))
                        throw ApiError("VALIDATION_FAILED",409)
                    if (action == "CANCEL" && !latest.rfq.isNull("awardedOfferId"))
                        throw ApiError("VERSION_CONFLICT",412)
                    val written = fetch("$resource/transitions", "POST", payload, rfq.recordVersion, intent?.key()) as JSONObject
                    check(written.planId() == id && written.planId("workspaceId") == workspaceId &&
                        written.recordVersion == rfq.recordVersion + 1 && written.getString("status") == expected &&
                        written.peopleItems("recipients").map { it.planId() to it.vendorId } ==
                        rfq.peopleItems("recipients").map { it.planId() to it.vendorId })
                    if (action == "CANCEL") check(written.planString("cancellationReason") == reason)
                    if (action == "SEND") check(!written.isNull("sentAt") &&
                        written.peopleItems("recipients").all { it.getString("status") == "QUEUED" })
                    Unit
                }, failure = ::failure) {
                    intent?.complete()
                    quoteRequest(id)
                }
            }
            if (editable) {
                if (blocked != null) text(blocked)
                else if (status == "DRAFT") button("Pregătește pentru trimitere") { transition("MARK_READY") }
                else button("Trimite cererea") {
                    if (due <= Instant.now()) return@button message("Termenul a expirat. Actualizează cererea.")
                    confirm("Trimiți cererea?", rfq.getString("title") + "\n\nDestinatari · " + recipients.size +
                        "\n" + names + "\n\nTermen · " + session.date(due) + " · " + session.zone.id +
                        "\n\nFurnizorii selectați vor primi detaliile cererii, inclusiv bugetul și locația completate. " +
                        "După trimitere nu mai poți schimba destinatarii.", "Trimite") { transition("SEND") }
                }
            }
            if (status in setOf("DRAFT", "READY", "SENT", "PARTIALLY_RESPONDED") && rfq.isNull("awardedOfferId")) {
                val reason = input("Motivul retragerii", limit = 1000)
                button("Retrage cererea", false) {
                    val explanation = reason.requiredText(3) ?: return@button
                    request(call = { quoteReview(resource, workspaceId, id) }, failure = ::failure) { latest ->
                        if (!review.matches(latest) || !latest.rfq.isNull("awardedOfferId")) {
                            quoteRequest(id, RFQ_CHANGED)
                        } else {
                            val impact = if (editable && pending) "Cererea nu a fost trimisă. Destinatarii nu vor primi solicitarea."
                                else "Se oprește crearea de oferte noi. Mesajele deja trimise sau în curs nu se retrag. " +
                                    "Ofertele începute și contractele existente se păstrează."
                            confirmAtBottom("Retragi cererea?", listOf(rfq.getString("title"), names, impact, "Motiv · $explanation")
                                .filter { it.isNotBlank() }.joinToString("\n\n"), "Retrage") { transition("CANCEL", explanation) }
                        }
                    }
                }
            }
            if (status in setOf("SENT", "PARTIALLY_RESPONDED", "RESPONDED")) button("Închide cererea", false) {
                confirm("Închizi cererea?", "Furnizorii nu mai pot crea oferte noi. Ofertele începute se păstrează.", "Închide") { transition("CLOSE") }
            }
            if (status in setOf("RESPONDED", "CLOSED", "CANCELLED")) button("Arhivează cererea", false) {
                confirm("Arhivezi cererea?", rfq.getString("title") + "\nNu vei mai putea redeschide cererea.", "Arhivează") {
                    transition("ARCHIVE")
                }
            }
            if (status in setOf("CANCELLED", "CLOSED", "READY")) button("Redeschide cererea", false) {
                confirm("Redeschizi cererea?", when {
                    status == "CLOSED" && due <= Instant.now() -> "Termenul a expirat. Redeschiderea nu prelungește perioada de ofertare."
                    status == "CLOSED" -> "Cererea va fi activă din nou. Termenul rămâne neschimbat."
                    !pending -> "Cererea revine la schițe. Furnizorii deja contactați păstrează accesul. Mesajele nu se retrimit."
                    else -> "Cererea va reveni la schițe."
                },
                    "Redeschide") { transition("REOPEN") }
            }
            button("Actualizează", false) { quoteRequest(id) }
        }
    }
}
