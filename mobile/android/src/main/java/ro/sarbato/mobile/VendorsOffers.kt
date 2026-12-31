package ro.sarbato.mobile

import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONObject
import java.time.Instant

internal fun answerText(value: Any?): String = when (value) {
    is Boolean -> if (value) "Da" else "Nu"
    is Number, is String -> value.toString()
    is org.json.JSONArray -> (0 until value.length()).joinToString(", ") { answerText(value.opt(it)) }
    else -> "Răspuns indisponibil"
}

// Accepted offers can outlive a public profile. Use the private booking name
// only when the workspace, supplier, RFQ and exact accepted revision agree.
private fun SarbatoApi.acceptedNames(workspace: String, offers: List<JSONObject>): Map<String, String> {
    val missing = offers.filter { it.planString("status") == "ACCEPTED" &&
        it.optJSONObject("vendor")?.planString("headline") == null }.associateBy { it.planId() }
    if (missing.isEmpty()) return emptyMap()
    val bookings = try {
        (fetch("/workspaces/$workspace/bookings") as JSONObject).peopleItems()
    } catch (error: ApiError) {
        if (error.status == 403 || error.status == 404) return emptyMap()
        throw error
    }
    return bookings.groupBy { it.planString("offerId") }.mapNotNull { (id, rows) ->
        if (id == null) return@mapNotNull null
        val offer = missing[id] ?: return@mapNotNull null
        val row = rows.singleOrNull() ?: return@mapNotNull null
        val revision = offer.getJSONObject("currentVersion")
        if (row.planId("workspaceId") != workspace || offer.planId("workspaceId") != workspace ||
            row.vendorId != offer.vendorId || row.planId("rfqId") != offer.planId("rfqId") ||
            row.planId("acceptedOfferVersionId") != revision.planId() || revision.planId("offerId") != id ||
            row.getInt("acceptedOfferVersion") != offer.getInt("currentVersionNumber")) return@mapNotNull null
        val snapshot = row.optJSONObject("vendorSnapshot") ?: return@mapNotNull null
        if (!snapshot.isNull("id") && snapshot.planId() != offer.vendorId) return@mapNotNull null
        snapshot.planString("displayName")?.let { id to it }
    }.toMap()
}

internal fun WorkspaceFlow.receivedOffers(quoteId: String? = null, filter: String = "", focus: String? = null) {
    val endpoint = if (quoteId != null) "/rfqs/$quoteId/offer-comparison"
        else if (filter.isEmpty()) "/offers" else "/offers?status=" + android.net.Uri.encode(filter)
    request(call = {
        val result = fetch(path(endpoint)) as JSONObject
        val items = result.peopleItems()
        require(items.all { it.planId("workspaceId") == event.id })
        if (quoteId != null) require(result.planId("rfqId") == quoteId && items.all { it.planId("rfqId") == quoteId })
        val quote = if (quoteId != null && items.isNotEmpty() && "rfq.read" in event.capabilities) {
            (fetch(path("/rfqs/$quoteId")) as JSONObject).also {
                require(it.planId() == quoteId && it.planId("workspaceId") == event.id)
            }
        } else null
        val names = if (quoteId == null && "booking.read" in event.capabilities)
            acceptedNames(event.id, items) else emptyMap()
        Triple(items, quote, names)
    }) { (offers, quote, names) ->
        if (quoteId != null) {
            sectionPage("Compară ofertele", { quoteRequest(quoteId) })
            if (offers.isEmpty()) text("Nu ai primit încă oferte.")
            else {
                if (quote != null) {
                    text(listOfNotNull(quote.planString("title"), quote.planString("eventDate")?.let {
                        java.time.LocalDate.parse(it.take(10)).planDate()
                    }, quote.optJSONObject("locationSnapshot")?.planString("name")).joinToString(" · "), true)
                    if (!quote.isNull("awardedOfferId")) text("Cererea a fost deja atribuită.")
                }
                if (offers.map { it.optString("currency") }.distinct().size > 1)
                    text("Ofertele sunt în monede diferite. Sumele nu sunt convertite.")
                var selection = focus
                vendorComparison(offers, true, focus = focus, onFocus = { selection = it },
                    questions = quote?.peopleItems("questions").orEmpty()) {
                    offerDetails(it.operationId, quoteId)
                }
                button("Actualizează ofertele", false) { receivedOffers(quoteId, focus = selection) }
            }
            return@request
        }
        sectionPage("Oferte primite", { vendors() })
        val statuses = listOf("", "SUBMITTED", "UNDER_REVIEW", "REVISION_REQUESTED", "ACCEPTED", "REJECTED",
            "WITHDRAWN", "EXPIRED", "SUPERSEDED")
        val state = peopleChoice("Starea ofertei", statuses.map {
            if (it.isEmpty()) "Toate" else body("status" to it).commercialStatus()
        }, statuses.indexOf(filter))
        button("Aplică filtrul", false) { receivedOffers(filter = statuses[state.selectedItemPosition]) }
        if (offers.isEmpty()) text(if (filter.isEmpty()) "Nu ai primit încă oferte." else "Nu ai oferte în această stare.")
        for (row in offers) {
            val details = listOfNotNull(row.commercialStatus(), "Total · " + row.vendorPrice("totalMinor"),
                "Avans · " + row.vendorPrice("depositMinor"), row.optJSONObject("currentVersion")?.planString("deliveryTimeline"),
                row.planString("validUntil")?.take(10)?.let { "Valabilă până la $it" })
            card(names[row.planId()] ?: row.vendorLabel(), details.joinToString("\n")) { offerDetails(row.operationId, quoteId, filter) }
        }
    }
}

private fun WorkspaceFlow.offerTerm(label: String, detail: String, icon: String) {
    val stacked = detail.length > 16 || label.length > 18 || activity.resources.configuration.fontScale > 1.15f
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(78)
        setPadding(0, ui.gap(12), 0, ui.gap(12))
    }
    row.addView(android.widget.ImageView(activity).apply {
        when (icon) {
            "deliveryTimeline" -> setImageResource(R.drawable.reset_clock)
            "cancellationTerms" -> setImageResource(R.drawable.form_error)
            else -> setImageDrawable(ui.setupIcon(icon, 33, ui.ink))
        }
        setColorFilter(ui.ink)
        ui.fitIcon(this, 33, ui.gap(33))
        importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, ui.gap(33), ui.gap(33))
    val values = LinearLayout(activity).apply {
        orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
    }
    val title = ui.text(label, 25, 550).apply { gravity = Gravity.START }
    if (stacked) values.addView(title, -1, -2)
    else values.addView(title, LinearLayout.LayoutParams(0, -2, 1f))
    values.addView(ui.text(detail, 25, 680, true).apply {
        gravity = if (stacked) Gravity.START else Gravity.END
        if (!stacked) maxWidth = ui.px(177)
    })
    row.addView(values, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = ui.gap(20) })
    ui.add(row, ui.px(440))
    directoryDivider()
}

internal fun WorkspaceFlow.offerFromSearch(result: JSONObject, back: () -> Unit) {
    val id = result.vendorSearchId("offer") ?: return message("Oferta nu mai este disponibilă.")
    offerDetails(id, null, returnToSearch = back)
}

private fun WorkspaceFlow.offerDetails(id: String, quoteId: String?, filter: String = "",
                                       returnToSearch: (() -> Unit)? = null) {
    planning {
        if (!requireAccess("offer.read") || (returnToSearch != null && !requireAccess("planning.read"))) return@planning
        val session = this
        load({ root ->
            val offer = fetch("$root/offers/$id") as JSONObject
            check(offer.operationId == id && offer.planId("workspaceId") == event.id)
            val revision = offer.getJSONObject("currentVersion")
            check(revision.planId("offerId") == id && revision.planId("workspaceId") == session.workspaceId &&
                revision.vendorId == offer.vendorId && revision.getInt("versionNumber") == offer.getInt("currentVersionNumber"))
            offer.optJSONObject("vendor")?.let { check(it.vendorId == offer.vendorId) }
            check((offer.peopleItems("lineItems") + offer.peopleItems("answers")).all {
                it.planId("workspaceId") == session.workspaceId && it.vendorId == offer.vendorId &&
                    it.planId("offerVersionId") == revision.planId()
            })
            val rfqId = offer.planId("rfqId")
            check(quoteId == null || quoteId == rfqId)
            val questions = if (session.can("rfq.read") && offer.peopleItems("answers").isNotEmpty()) {
                try {
                    val quote = fetch("$root/rfqs/$rfqId") as JSONObject
                    check(quote.operationId == rfqId && quote.planId("workspaceId") == event.id)
                    quote.peopleItems("questions").associate { it.operationId to it.getString("question") }
                } catch (error: ApiError) {
                    if (error.status != 404) throw error
                    emptyMap()
                }
            } else emptyMap()
            val name = if (session.can("booking.read")) acceptedNames(session.workspaceId, listOf(offer))[id] else null
            Triple(offer, questions, name ?: offer.vendorLabel())
        }) { (offer, questions, supplier) ->
            val version = offer.getJSONObject("currentVersion")
            val status = offer.getString("status")
            val until = offer.planAt("validUntil")
            sectionPage("Ofertă primită", returnToSearch ?: { receivedOffers(quoteId, filter, id) })
            val profile = offer.optJSONObject("vendor")
            val cover = profile?.vendorCover()
            val compact = ui.height < ui.px(940) || activity.resources.configuration.fontScale > 1.15f
            val edge = ui.gap(if (compact || cover == null) 108 else 140)
            val header = LinearLayout(activity).apply {
                gravity = Gravity.CENTER_VERTICAL
                addView(vendorPicture(supplier, cover, compact = true, initialsLimit = edge).apply {
                    importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
                }, edge, edge)
                val info = LinearLayout(activity).apply {
                    orientation = LinearLayout.VERTICAL
                    setPadding(ui.gap(17),0,0,0)
                    addView(ui.text(supplier, 32, 740, true).apply { gravity = Gravity.START })
                    profile?.optJSONArray("categories")?.optString(0)?.let { vendorCategories[it] }?.let {
                        addView(ui.text(it, 23).apply { gravity = Gravity.START })
                    }
                }
                addView(info, LinearLayout.LayoutParams(0,-2,1f))
            }
            header.setPadding(0,0,0,ui.gap(8))
            add(header,12)
            directoryDivider()
            add(ui.text("Total · " + offer.vendorPrice("totalMinor"), 50, 760, true).apply {
                gravity = Gravity.START
            })
            text(offer.commercialStatus() + " · Versiunea " + offer.getInt("currentVersionNumber"), true)
            if (until != null) text("Valabilă până la " + date(until) + " · " + zone.id)
            directoryDivider()
            for (row in offer.peopleItems("lineItems")) {
                val currency = offer.getString("currency")
                val option = if (row.optBoolean("optional") && !row.optBoolean("selected"))
                    "Opțional · neinclus în total" else "Inclus · " + row.vendorPrice("lineTotalMinor", currency)
                val quantity = listOfNotNull(row.getString("quantity"),row.planString("unit")).joinToString(" ")
                offerTerm(row.operationName, quantity + " × " +
                    row.vendorPrice("unitPriceMinor", currency) + "\n" + option +
                    (row.planString("description")?.let { "\n$it" } ?: ""), "guestlist")
            }
            for ((key, label) in listOf("discountMinor" to "Reducere", "taxMinor" to "Taxe", "depositMinor" to "Avans")) {
                if (key == "depositMinor" || offer.moneyValue(key) != 0L)
                    offerTerm(label, offer.vendorPrice(key), "wallet")
            }
            paymentTerms(offer, session)
            for ((key, label) in listOf("pricingNotes" to "Preț", "availabilityConfirmation" to "Disponibilitate",
                "deliveryTimeline" to "Livrare", "cancellationTerms" to "Anulare")) {
                val icon = when (key) {
                    "pricingNotes" -> "wallet"
                    "availabilityConfirmation" -> "calendar"
                    else -> key
                }
                version.planString(key)?.let { offerTerm(label, it, icon) }
            }
            for (answer in offer.peopleItems("answers")) {
                card(questions[answer.planId("questionId")] ?: "Răspunsul furnizorului", answerText(answer.opt("value")))
            }
            fun reload() = offerDetails(id, quoteId, filter, returnToSearch)
            if (status == "ACCEPTED" && can("booking.read")) button("Vezi rezervarea") {
                load({ root ->
                    (fetch("$root/bookings") as JSONObject).peopleItems().singleOrNull {
                        it.planId("workspaceId") == event.id && it.planString("offerId") == id && it.vendorId == offer.vendorId
                    }
                }) { booking ->
                    if (booking == null) message("Rezervarea asociată nu este disponibilă.")
                    else bookingDetails(booking.operationId)
                }
            }
            if (quoteId == null && can("rfq.read")) button("Compară ofertele", false) {
                receivedOffers(offer.planId("rfqId"), focus = id)
            }
            button("Negociere", false) { negotiation(offer, supplier, ::reload) }
            if (can("rfq.read")) button("Vezi cererea", false) { quoteRequest(offer.planId("rfqId")) }
            if (!can("offer.review")) return@load
            val endpoint = "/offers/$id/transitions"
            fun transition(action: String, reason: String? = null) {
                val payload = body("transition" to action)
                if (reason != null) payload.put("reason", reason)
                operationWrite(endpoint, payload, version = offer.recordVersion, replayable = false) { reload() }
            }
            if (status == "REJECTED") button("Arhivează oferta", false) {
                confirm("Arhivezi oferta respinsă?", supplier + " · " + offer.vendorPrice("totalMinor"), "Arhivează") {
                    transition("ARCHIVE")
                }
            }
            if (status !in setOf("SUBMITTED", "UNDER_REVIEW")) return@load
            if (status == "SUBMITTED") button("Începe analiza", false) { transition("START_REVIEW") }
            if (can("offer.request_revision") || can("offer.reject")) {
                val reason = input("Motiv", limit = 2000)
                if (can("offer.request_revision")) button("Solicită revizuire", false) {
                    val value = reason.requiredText(3) ?: return@button
                    confirm("Ceri o revizuire?", value, "Trimite") { transition("REQUEST_REVISION", value) }
                }
                if (can("offer.reject")) button("Respinge oferta", false) {
                    confirm("Respingi oferta?", supplier + " · " + offer.vendorPrice("totalMinor"), "Respinge") {
                        transition("REJECT", reason.entryValue.ifEmpty { null })
                    }
                }
            }
            if (can("offer.accept") && can("rfq.read")) {
                if (until != null && until <= Instant.now()) text("Oferta a expirat.")
                else button("Verifică rezervarea") { checkBooking(session, offer, ::reload) }
            }
        }
    }
}

private fun WorkspaceFlow.negotiation(offer: JSONObject, supplier: String, back: () -> Unit) {
    val id = offer.planId()
    val workspace = event.id
    if (offer.planString("workspaceId") != workspace || "offer.read" !in event.capabilities) return restricted()
    val endpoint = path("/offers/$id/negotiation/messages")
    fun SarbatoApi.readThread(): List<JSONObject> {
        val result = fetch(endpoint) as JSONObject
        val thread = result.optJSONObject("thread")
        val items = result.peopleItems()
        if (thread == null) check(items.isEmpty())
        else {
            check(thread.planId("workspaceId") == workspace && thread.planId("offerId") == id &&
                thread.vendorId == offer.vendorId)
            check(items.all { it.planId("workspaceId") == workspace && it.vendorId == offer.vendorId &&
                it.planId("threadId") == thread.planId() })
        }
        return items
    }
    request(call = { readThread() }) { messages ->
        sectionPage("Negociere", back)
        text(supplier,true)
        val summary = "Versiunea " + offer.getInt("currentVersionNumber") + " · " + offer.vendorPrice("totalMinor")
        text(summary)
        if (messages.isEmpty()) text("Conversația este goală.")
        for (row in messages) {
            val actor = if (row.optString("senderType") == "VENDOR") "Furnizor" else "Organizator"
            card(actor + " · " + row.optString("createdAt").take(10), row.optString("body"))
        }
        if (peopleCan("offer.request_revision")) {
            val draft = input("Mesaj", limit = 5000)
            button("Trimite mesajul") {
                val content = draft.requiredText(1) ?: return@button
                confirm("Trimiți mesajul furnizorului?", supplier + "\n" + summary + "\n\n" + content, "Trimite") {
                    // This controller has no idempotency support. Re-read after loss instead of replaying.
                    request(call = send@{
                        val latest = fetch("/workspaces/$workspace/offers/$id") as JSONObject
                        if (latest.planId() != id || latest.planId("workspaceId") != workspace ||
                            latest.vendorId != offer.vendorId || latest.recordVersion != offer.recordVersion ||
                            latest.getJSONObject("currentVersion").planId() != offer.getJSONObject("currentVersion").planId())
                            return@send false
                        val sent = fetch(endpoint, "POST", body("body" to content)) as JSONObject
                        check(readThread().any { row -> row.planId() == sent.planId() && row.planString("body") == content &&
                            row.planString("senderType") == "WEDDING" && row.planId("senderUserId") == access.identity.userId })
                        true
                    }, failure = {
                        page("Mesaj neconfirmat", back)
                        text("Verifică discuția înainte de a trimite din nou.")
                        card("Mesajul tău", content)
                        button("Recitește conversația") { negotiation(offer, supplier, back) }
                    }) { sent ->
                        if (sent) negotiation(offer, supplier, back)
                        else {
                            sectionPage("Oferta s-a modificat",back)
                            text("Mesajul nu a fost trimis. Verifică noua versiune înainte să continui.")
                            card("Mesajul tău",content)
                            button("Recitește oferta",click=back)
                        }
                    }
                }
            }
        }
    }
}

private fun WorkspaceFlow.paymentTerms(offer: JSONObject, session: PlanSession) {
    val terms = offer.optJSONObject("currentVersion")?.optJSONObject("terms") ?: return
    val raw = terms.optJSONArray("paymentSchedule") ?: return
    val schedule = (0 until raw.length()).mapNotNull { raw.optJSONObject(it) }
    if (schedule.isEmpty()) return
    text("Calendarul plăților", true)
    schedule.forEachIndexed { index, row ->
        val due = row.planString("dueAt")?.let { runCatching { session.date(Instant.parse(it)) }.getOrNull() }
        val amount = row.optString("amountMinor").toLongOrNull()?.let { row.vendorPrice("amountMinor", offer.getString("currency")) }
        card(row.planString("name") ?: "Tranșa ${index + 1}",
            listOfNotNull(amount, due ?: row.planString("dueAt")).joinToString(" · "))
    }
}

private fun WorkspaceFlow.checkBooking(session: PlanSession, previous: JSONObject, back: () -> Unit) {
    val id = previous.operationId
    request(call = {
        val offer = fetch(path("/offers/$id")) as JSONObject
        check(offer.operationId == id && offer.planId("workspaceId") == event.id && offer.vendorId == previous.vendorId)
        val quote = fetch(path("/rfqs/" + offer.planId("rfqId"))) as JSONObject
        check(quote.operationId == previous.planId("rfqId") && quote.planId("workspaceId") == event.id)
        val day = quote.planString("eventDate")?.take(10)
        val available = day != null && (fetch("/marketplace/vendors?ids=" + offer.vendorId + "&date=$day") as JSONObject)
            .peopleItems().any { it.vendorId == offer.vendorId && it.optString("availabilityStatus") == "AVAILABLE" }
        Triple(offer, quote, available)
    }) { (offer, quote, available) ->
        val date = quote.planString("eventDate")?.take(10)
        val until = offer.planAt("validUntil")
        val terms = offer.getJSONObject("currentVersion")
        val details = listOfNotNull(offer.vendorLabel(), quote.getString("title"), date,
            quote.optJSONObject("locationSnapshot")?.planString("name"),
            terms.planString("availabilityConfirmation")?.let { "Disponibilitate · $it" },
            terms.planString("deliveryTimeline")?.let { "Livrare · $it" },
            terms.planString("cancellationTerms")?.let { "Anulare · $it" },
            "Total · " + offer.vendorPrice("totalMinor"), "Avans · " + offer.vendorPrice("depositMinor"),
            until?.let { "Valabilă până la " + session.date(it) + " · " + session.zone.id }).joinToString("\n")
        page("Verifică rezervarea", back)
        text(details, true)
        val issue = when {
            offer.recordVersion != previous.recordVersion ||
                terms.planId() != previous.getJSONObject("currentVersion").planId() ->
                "Oferta s-a modificat. Recitește condițiile."
            terms.planString("offerId") != id || terms.planString("workspaceId") != event.id ||
                terms.optInt("versionNumber") != offer.optInt("currentVersionNumber") ||
                quote.planString("currency") != offer.planString("currency") ||
                terms.planString("currency") != offer.planString("currency") ||
                listOf("subtotalMinor", "discountMinor", "taxMinor", "totalMinor", "depositMinor").any {
                    terms.moneyValue(it) != offer.moneyValue(it)
                } -> "Sumele sau versiunea ofertei nu corespund. Verifică oferta înainte de rezervare."
            offer.optString("status") !in setOf("SUBMITTED", "UNDER_REVIEW") -> "Oferta nu mai poate fi acceptată."
            quote.planString("awardPolicy") != "SINGLE_AWARD" ||
                quote.optString("status") in setOf("CANCELLED", "ARCHIVED") || !quote.isNull("awardedOfferId") ->
                "Cererea nu mai poate fi atribuită."
            quote.peopleItems("recipients").none { it.operationId == offer.planString("rfqRecipientId") &&
                it.vendorId == offer.vendorId && it.optString("status") == "RESPONDED" } ->
                "Răspunsul furnizorului nu mai poate fi acceptat."
            until != null && until <= Instant.now() -> "Oferta a expirat."
            date == null -> "Cererea nu are o dată pentru verificarea disponibilității."
            !available -> "Disponibilitatea furnizorului nu este confirmată pentru această dată."
            else -> null
        }
        if (issue != null) {
            text(issue)
            button("Recitește oferta", false, back)
            return@request
        }
        paymentTerms(offer, session)
        val effect = "Acceptarea respinge celelalte oferte active pentru această cerere, creează rezervarea și contractul și adaugă costul în buget."
        text("Disponibilitate confirmată pentru data serviciului. $effect")
        button("Acceptă oferta") {
            confirm("Accepți oferta și rezervi serviciul?", details + "\n\n" + effect, "Acceptă") {
                if (until != null && until <= Instant.now()) message("Oferta a expirat.")
                else request(call = {
                    val latest = fetch(path("/rfqs/" + quote.planId())) as JSONObject
                    require(latest.planId() == quote.planId() && latest.planId("workspaceId") == event.id)
                    latest.recordVersion == quote.recordVersion && latest.isNull("awardedOfferId") &&
                        latest.planString("eventDate") == quote.planString("eventDate") &&
                        (fetch("/marketplace/vendors?ids=" + offer.vendorId + "&date=" + requireNotNull(date)) as JSONObject)
                            .peopleItems().any { it.vendorId == offer.vendorId && it.optString("availabilityStatus") == "AVAILABLE" }
                }) rechecked@ { unchanged ->
                    if (!unchanged || (until != null && until <= Instant.now())) {
                        message("Verifică din nou cererea, valabilitatea și disponibilitatea înainte de a rezerva.")
                        return@rechecked
                    }
                    operationWrite("/offers/$id/transitions", body("transition" to "ACCEPT"), version = offer.recordVersion) { result ->
                        val booking = result.optJSONObject("booking")
                        if (booking != null && session.can("booking.read") && booking.planString("offerId") == id &&
                            booking.planString("workspaceId") == event.id && booking.planString("vendorOrganizationId") == offer.vendorId)
                            bookingDetails(booking.operationId)
                        else back()
                    }
                }
            }
        }
        button("Recitește oferta", false, back)
    }
}

internal fun WorkspaceFlow.bookings() {
    if ("booking.read" !in event.capabilities) return restricted()
    request(call = { (fetch(path("/bookings")) as JSONObject).peopleItems().also { items ->
        require(items.all { it.planId("workspaceId") == event.id })
    } }) { rows ->
        sectionPage("Rezervări", { vendors() })
        text(event.title)
        if (rows.isEmpty()) text("Nu ai rezervări.")
        for (row in rows) card(row.getString("title"), listOfNotNull(
            row.optJSONObject("vendorSnapshot")?.planString("displayName"),
            row.planString("serviceStartAt")?.take(10), row.commercialStatus(), row.vendorPrice("totalMinor")).joinToString(" · ")) {
            bookingDetails(row.operationId)
        }
        button("Actualizează rezervările", false) { bookings() }
    }
}

private fun WorkspaceFlow.bookingDetails(id: String) {
    planning {
        load({ root ->
            (fetch("$root/bookings/$id") as JSONObject).also { row ->
                check(row.operationId == id && row.planId("workspaceId") == event.id)
            }
        }) { row ->
            val status = row.getString("status")
            val title = row.getString("title")
            val start = row.planAt("serviceStartAt")
            val end = row.planAt("serviceEndAt")
            sectionPage("Rezervare", { bookings() })
            val vendor = row.optJSONObject("vendorSnapshot")
            vendor?.optJSONObject("profile")?.vendorCover()?.let { cover ->
                val side = ui.gap(96)
                if (cover.logo) ui.add(vendorPicture(row.vendorTitle(), cover, compact = true, initialsLimit = side),
                    side, side, ui.gap(14))
                else ui.add(vendorPicture(row.vendorTitle(), cover), ui.px(454), ui.gap(234), ui.gap(14))
            }
            add(ui.text(row.vendorTitle(), 38, 760, true).apply { gravity = Gravity.START })
            val confirmed = status == "CONFIRMED"
            add(ui.text(row.commercialStatus(), 25, 690, explicitColor = if (!confirmed) null
                else if (ui.dark) 0xffc7efce.toInt() else 0xff214b2e.toInt()).apply {
                gravity = Gravity.START
                if (confirmed) {
                    setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.rsvp_checked, 36), null, null, null)
                    compoundDrawablePadding = ui.gap(12)
                }
            }, 8)
            if (title != row.vendorTitle()) text(title, true)
            text(when {
                start == null && end == null -> "Perioadă nestabilită"
                start == end -> java.time.LocalDate.parse(row.getString("serviceStartAt").take(10)).planDate()
                else -> date(start) + " — " + date(end) + " · " + zone.id
            }).apply {
                setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.plan_task_day, 32).apply {
                    setTint(ui.directoryMuted)
                }, null, null, null)
                compoundDrawablePadding = ui.gap(12)
                setTextColor(ui.directoryMuted)
                setPaddingRelative(0, 0, 0, ui.gap(12))
            }
            directoryDivider()
            text("Total · " + row.vendorPrice("totalMinor"), true)
            text("Avans · " + row.vendorPrice("depositMinor"))
            directoryDivider()
            val currency = row.getString("currency")
            for (item in row.peopleItems("items")) {
                val detail = item.getInt("quantity").toString() + " × " + item.vendorPrice("unitPriceMinor", currency)
                card(item.operationName, listOfNotNull(item.planString("description"), detail,
                    "Total · " + item.vendorPrice("totalMinor", currency)).joinToString("\n"))
            }
            for (step in row.peopleItems("milestones")) {
                val state = when (step.optString("status")) {
                    "COMPLETED" -> "Finalizată"
                    "CANCELLED" -> "Anulată"
                    else -> "În așteptare"
                }
                card(step.operationName, listOfNotNull(state, step.planAt("dueAt")?.let { date(it) },
                    if (!step.isNull("amountMinor")) step.vendorPrice("amountMinor", currency) else null).joinToString(" · "))
            }
            row.optJSONObject("commercialSnapshot")?.let { terms ->
                terms.planString("availabilityConfirmation")?.let { card("Disponibilitate la rezervare", it) }
                terms.planString("cancellationTerms")?.let { card("Condiții de anulare", it) }
            }
            for ((key, label) in listOf("paidTotalMinor" to "Achitat", "outstandingTotalMinor" to "Rămas")) text(label + " · " + row.vendorPrice(key))
            if (can("contract.read")) row.optJSONObject("contract")?.let { contract ->
                if (contract.planString("workspaceId") == event.id && contract.planString("bookingId") == id) {
                    contractStates[contract.optString("status")]?.let { text("Contract · $it", true) }
                    button("Vezi contractul") { budgetContract(contract.operationId) }
                }
            }
            val links = mutableListOf<android.widget.Button>()
            if (can("marketplace.read")) links += formButton("Profil și contact", false) {
                load({ publicVendors(listOf(row.vendorId), null).singleOrNull() }) { profile ->
                    if (profile == null) message("Profilul furnizorului nu mai este public.")
                    else vendorProfile(profile) { bookingDetails(id) }
                }
            }
            if (can("rfq.read")) links += formButton("Vezi cererea", false) { quoteRequest(row.planId("rfqId")) }
            if (can("offer.read")) links += formButton("Vezi oferta acceptată", false) { offerDetails(row.planId("offerId"), null) }
            if (can("budget.read") || can("document.read")) links += formButton("Buget și documente", false) {
                budgetBooking(id) { bookingDetails(id) }
            }
            vendorActions(links)
            val editable = can("booking.write") && status !in setOf("COMPLETED", "CANCELLED", "ARCHIVED")
            if (editable && start != null && end != null && end <= start)
                text("Stabilește intervalul serviciului înainte de a schimba titlul rezervării.")
            else if (editable) button("Redenumește rezervarea", false) {
                sectionPage("Redenumește rezervarea", { bookingDetails(id) })
                val field = input("Titlu", title, limit = 180)
                button("Salvează titlul") save@{
                    val name = field.requiredText(2) ?: return@save
                    confirm("Schimbi titlul rezervării?", name, "Salvează") {
                        operationWrite("/bookings/$id", body("title" to name), "PATCH", row.recordVersion) { bookingDetails(id) }
                    }
                }
            }
            if (editable) button("Modifică intervalul", false) {
                pickInstant(start) { from ->
                    pickInstant(end?.takeIf { it > from }, from.atZone(zone).toLocalDate()) { to ->
                        if (to <= from) message("Sfârșitul serviciului trebuie să fie după început.")
                        else confirm("Modifici intervalul?", date(from) + " — " + date(to), "Salvează") {
                            val payload = body("serviceStartAt" to from.toString(), "serviceEndAt" to to.toString())
                            operationWrite("/bookings/$id", payload, "PATCH", row.recordVersion) { bookingDetails(id) }
                        }
                    }
                }
            }
            if (status == "COMPLETED" && can("review.read")) {
                button("Recenzii", false) { reviews(id) { bookingDetails(id) } }
            }
            if (!can("booking.transition") || status == "ARCHIVED") return@load
            val reason = if (status != "CANCELLED") input("Motivul anulării sau contestației", limit = 2000) else null
            fun action(label: String, command: String) {
                button(label, false) {
                    val payload = body("transition" to command)
                    if (command != "ARCHIVE") payload.put("reason", reason?.requiredText(3) ?: return@button)
                    val warning = if (command == "ARCHIVE" && status == "COMPLETED")
                        "\nDupă arhivarea rezervării nu vei mai putea începe o recenzie nouă." else ""
                    confirm(label, title + warning + "\nAceastă acțiune nu anulează automat contractul sau plățile.", "Confirmă") {
                        operationWrite("/bookings/$id/transitions", payload, version = row.recordVersion, replayable = false) {
                            bookingDetails(id)
                        }
                    }
                }
            }
            if (status in setOf("PENDING_CONTRACT", "CONFIRMED", "DISPUTED")) action("Anulează rezervarea", "CANCEL")
            if (status in setOf("PENDING_CONTRACT", "CONFIRMED", "IN_PROGRESS", "COMPLETED")) action("Contestă rezervarea", "DISPUTE")
            if (status in setOf("COMPLETED", "CANCELLED")) action("Arhivează rezervarea", "ARCHIVE")
        }
    }
}
