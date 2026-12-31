package ro.sarbato.mobile

import android.net.Uri
import org.json.JSONObject
import java.time.Instant

private enum class Inbox(val label: String) {
    ALL("Toate cererile"), NEW("Cereri noi"), OPEN("De ofertat"), OFFER("Cu ofertă"),
    DECLINED("Refuzate"), ENDED("Expirate sau închise")
}

private fun JSONObject.ended() = planAt("responseDeadline")?.isAfter(Instant.now()) != true ||
    optString("status") in setOf("CLOSED", "CANCELLED", "ARCHIVED")

internal fun VendorOffice.incoming(newOnly: Boolean = false) = inbox(if (newOnly) Inbox.NEW else Inbox.ALL)

private fun VendorOffice.inbox(filter: Inbox, query: String = "") {
    rows("/rfqs") { list ->
        with(flow) {
            sectionPage("Cereri primite", { this@inbox.home() })
            val tabs = android.widget.LinearLayout(activity)
            fun tab(label: String, option: Inbox) {
                val control = ui.action(label,filter == option) { inbox(option,query) }
                control.isSelected = filter == option
                control.minimumHeight = ui.minTouch
                tabs.addView(control,android.widget.LinearLayout.LayoutParams(0,-2,1f))
            }
            tab("Doar cereri noi",Inbox.NEW)
            tab("Toate cererile",Inbox.ALL)
            add(tabs,16)
            officeRule()
            if (list.isNotEmpty()) {
                val search = input("Caută în cereri", query, limit = 180)
                val types = Inbox.values()
                val state = peopleChoice("Filtrează", types.map { it.label }, filter.ordinal)
                button("Aplică filtrele", false) { inbox(types[state.selectedItemPosition], search.clean()) }
                if (filter != Inbox.ALL || query.isNotEmpty()) button("Șterge filtrele", false) { incoming() }
            }
            val shown = list.filter { pair ->
                val recipient = pair.getJSONObject("recipient")
                val request = pair.getJSONObject("rfq")
                val status = recipient.planString("status")
                recipient.vendorId == this@inbox.id && recipient.planId("rfqId") == request.planId() &&
                    listOfNotNull(request.planString("title"), request.planString("description"),
                        request.optJSONObject("locationSnapshot")?.planString("name"),request.officePlace(),
                        vendorCategories[request.planString("category")]).any { it.contains(query, true) } &&
                    when (filter) {
                        Inbox.ALL -> true
                        Inbox.NEW -> status == "SENT"
                        Inbox.OPEN -> status in setOf("SENT", "OPENED") && !request.ended() && request.isNull("existingOfferId")
                        Inbox.OFFER -> !request.isNull("existingOfferId")
                        Inbox.DECLINED -> status == "DECLINED"
                        Inbox.ENDED -> status == "EXPIRED" || request.ended()
                    }
            }.sortedBy { it.getJSONObject("rfq").planAt("responseDeadline") }
            if (shown.isEmpty()) text(when {
                list.isEmpty() -> "Nu ai cereri primite."
                filter == Inbox.NEW -> "Nu ai cereri noi."
                else -> "Nu există cereri pentru aceste filtre."
            })
            for (record in shown) {
                val recipient = record.getJSONObject("recipient")
                val request = record.getJSONObject("rfq")
                val status = when (recipient.optString("status")) {
                    "SENT" -> "Nouă"
                    "DECLINED" -> "Refuzată"
                    "OPENED" -> "Citită"
                    "RESPONDED" -> "Ai trimis oferta"
                    else -> recipient.commercialStatus()
                }
                val offerStarted = !request.isNull("existingOfferId") && recipient.planString("status") in setOf("SENT", "OPENED")
                val entry = card(request.getString("title"), listOfNotNull(status, if (offerStarted) "Ofertă începută" else null, vendorCategories[request.planString("category")],request.officePlace(),
                    if (request.ended()) "Termen încheiat" else request.planAt("responseDeadline")?.officeDate(),
                    request.planString("eventDate")?.let { "Eveniment · " + java.time.LocalDate.parse(it.take(10)).format(entryDateFormat) },
                    request.moneyValue("guestCount")?.let { "Participanți · $it" }).joinToString(" · ")) {
                    val key = request.planId()
                    fun showRequest() = quote(key) { inbox(filter, query) }
                    if (recipient.optString("status") == "SENT") save("/rfqs/$key/open", keyed = false) { showRequest() }
                    else showRequest()
                }
                entry.background = null
                entry.setPadding(ui.px(5),ui.px(8),ui.px(5),ui.px(8))
                ui.style(entry.getChildAt(0) as android.widget.TextView,34,740,true,ui.brandColor)
                entry.addView(ui.text(request.getString("description"),22,480).apply {
                    gravity = android.view.Gravity.START
                    maxLines = 3
                    ellipsize = android.text.TextUtils.TruncateAt.END
                    setPadding(0,ui.px(12),0,ui.px(10))
                },-1,-2)
                officeRule()
            }
        }
    }
}

private fun VendorOffice.quote(key: String, backToInbox: () -> Unit = { incoming() }) {
    get("/rfqs/$key") { record ->
        val recipient = record.getJSONObject("recipient")
        val rfq = record.getJSONObject("rfq")
        if (recipient.vendorId != id || recipient.planId("rfqId") != key || rfq.planId() != key) return@get home()
        with(flow) {
            sectionPage("Cereri primite",backToInbox)
            requestHeading(rfq)
            text("Mesaj",true)
            text(rfq.getString("description")).apply {
                background = ui.box(android.graphics.Color.TRANSPARENT,ui.directoryRule,16)
                val pad = ui.gap(23)
                setPadding(pad,pad,pad,pad)
                minimumHeight = minOf(ui.gap(172), ui.height / 6)
            }
            val availability = rfq.planString("availabilityStatus")
            text(when (availability) {
                "AVAILABLE" -> "Data disponibilă"
                "BOOKED" -> "Rezervat"
                else -> officeAvailability[availability] ?: "Disponibilitate neconfirmată"
            },true).apply {
                if (availability == "AVAILABLE") {
                    setTextColor(if (ui.dark) 0xff9edb93.toInt() else 0xff426f35.toInt())
                    val mark = ui.inlineIcon(R.drawable.plan_task_tick, 38)
                    setCompoundDrawables(mark, null, null, null)
                    compoundDrawableTintList = android.content.res.ColorStateList.valueOf(currentTextColor)
                    compoundDrawablePadding = ui.gap(14)
                }
            }
            rfq.moneyValue("guestCount")?.let { text("Participanți · $it") }
            rfq.optJSONObject("locationSnapshot")?.let { location ->
                val data = listOf("name", "address", "city", "county", "country").mapNotNull { location.planString(it) }
                    .distinct().joinToString(", ")
                if (data.isNotEmpty() && data != rfq.officePlace()) text(data)
            }
            if (!rfq.isNull("budgetRangeMinMinor")) text("Buget minim · " + rfq.vendorPrice("budgetRangeMinMinor"))
            if (!rfq.isNull("budgetRangeMaxMinor")) text("Buget maxim · " + rfq.vendorPrice("budgetRangeMaxMinor"))
            val deadline = rfq.planAt("responseDeadline")!!
            text((if (rfq.ended()) "Termen de răspuns · " else "Răspunde până la ") + deadline.officeDate(), true)
            for (item in rfq.peopleItems("requirements")) card(item.getString("label"),
                listOfNotNull(if (item.optBoolean("required")) "Obligatoriu" else null, item.planString("description")).joinToString("\n"))
            for (item in rfq.peopleItems("questions")) text(item.getString("question") +
                if (item.optBoolean("required")) " · Răspuns obligatoriu" else "")
            when {
                !rfq.isNull("existingOfferId") -> if (can("offer.read")) button("Vezi oferta") {
                    track(rfq.planId("existingOfferId")) { quote(key, backToInbox) }
                }
                    else text("Există deja o ofertă pentru această cerere.")
                recipient.optString("status") !in setOf("SENT", "OPENED") || rfq.ended() -> text("Cererea nu mai acceptă oferte.")
                else -> {
                    if (can("offer.write")) button("Creează ofertă") { startOffer(rfq) { quote(key, backToInbox) } }
                    if (can("rfq.decline")) button("Refuză cererea", false) {
                        confirm("Refuzi cererea?", rfq.getString("title"), "Refuză") {
                            save("/rfqs/$key/decline", keyed = false) { backToInbox() }
                        }
                    }
                }
            }
            officeRule()
            listOf("sentAt" to "Primită", "openedAt" to "Deschisă", "respondedAt" to "Ofertată",
                "declinedAt" to "Refuzată").forEach { (field, title) ->
                recipient.planAt(field)?.let { text("$title · " + it.officeDate()) }
            }
        }
    }
}

private fun JSONObject.offerState() = when (optString("status")) {
    "SUBMITTED" -> "Trimisă"
    "REVISED" -> "Revizuită · netrimisă"
    else -> commercialStatus()
}

internal fun VendorOffice.sentOffers(cursor: String? = null, filter: String? = null) {
    load({
        val result = fetch("$base/offers" + (cursor?.let { "?cursor=" + Uri.encode(it) } ?: "")) as JSONObject
        val titles = if (can("rfq.read") && result.peopleItems().isNotEmpty())
            (fetch("$base/rfqs") as JSONObject).peopleItems().mapNotNull { item ->
                val recipient = item.getJSONObject("recipient")
                val rfq = item.getJSONObject("rfq")
                require(recipient.vendorId == id && recipient.planId("rfqId") == rfq.planId())
                rfq.planString("existingOfferId")?.let { it to rfq.getString("title") }
            }.toMap() else emptyMap()
        result to titles
    }) { (result, titles) ->
        with(flow) {
            screen("Ofertele mele") { if (cursor != null) sentOffers() else this@sentOffers.home() }
            val offers = result.peopleItems()
            if (offers.isEmpty()) text("Nu ai oferte.")
            val states = offers.map { it.offerState() }.distinct()
            if (states.size > 1 || filter != null) {
                val options = listOf("Toate") + states
                val choice = peopleChoice("Starea ofertelor din pagină", options, options.indexOf(filter.orEmpty()).coerceAtLeast(0))
                button("Aplică filtrul", false) { sentOffers(cursor, options[choice.selectedItemPosition].takeUnless { it == "Toate" }) }
            }
            val shown = offers.filter { filter == null || it.offerState() == filter }
            if (shown.isEmpty() && offers.isNotEmpty()) text("Nicio ofertă cu această stare în pagină.")
            for (row in shown) {
                val price = row.vendorPrice("totalMinor")
                val title = titles[row.planId()]
                card(title ?: price, listOfNotNull(row.offerState(), "Versiunea " + row.getInt("currentVersionNumber"),
                    price.takeIf { title != null }).joinToString(" · ")) { track(row.planId()) { sentOffers(cursor, filter) } }
            }
            result.planString("nextCursor")?.let { next -> button("Pagina următoare", false) { sentOffers(next) } }
        }
    }
}

internal fun VendorOffice.track(key: String, back: () -> Unit = { sentOffers() }) {
    val route = "/offers/$key"
    load<Pair<JSONObject, JSONObject?>>({
        val offer = fetch(base + route) as JSONObject
        val version = offer.getJSONObject("currentVersion")
        val rfqId = offer.planId("rfqId")
        require(offer.planId() == key && offer.vendorId == id && version.planId("offerId") == key && version.vendorId == id)
        val request = if (can("rfq.read")) {
            val result = try { fetch("$base/rfqs/$rfqId") as JSONObject } catch (error: ApiError) {
                if (error.sessionExpired || error.status != 404) throw error
                return@load offer to null
            }
            val recipient = result.getJSONObject("recipient")
            require(recipient.vendorId == id && recipient.planId("rfqId") == rfqId && recipient.planId() == offer.planId("rfqRecipientId"))
            result.getJSONObject("rfq").also { require(it.planId() == rfqId && it.planString("existingOfferId") == key) }
        } else null
        offer to request
    }) { (offer, request) ->
        val version = offer.getJSONObject("currentVersion")
        val status = offer.getString("status")
        val currency = offer.getString("currency")
        val rfqId = offer.planId("rfqId")
        with(flow) {
            sectionPage("Urmărire ofertă",back)
            val image = org.optJSONObject("profile")?.takeIf {
                can("profile.read") && it.vendorId == this@track.id && it.planString("publicationStatus") == "PUBLISHED"
            }?.vendorCover()
            if (request != null) requestHeading(request,image) else text(name,true)
            if (request == null && can("rfq.read")) text("Cererea inițială nu mai este disponibilă.")
            offerTimeline(offer,offer.offerState())
            lateinit var details: android.widget.TextView
            button("Vezi oferta") {
                ui.scroll.smoothScrollTo(0, (details.top - ui.px(18)).coerceAtLeast(0))
                details.performAccessibilityAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS, null)
            }
            if (status == "ACCEPTED" && can("booking.read")) button("Vezi rezervarea", false) {
                rows("/bookings") { records ->
                    val booking = records.singleOrNull { it.planString("offerId") == key && it.vendorId == this@track.id }
                    if (booking == null) message("Rezervarea nu este disponibilă.") else officeBooking(booking.planId(), false)
                }
            }
            if (status in setOf("DRAFT", "REVISION_REQUESTED") && can("offer.write") && request != null)
                button("Editează oferta", false) {
                    get("/rfqs/$rfqId") { data ->
                        if (data.getJSONObject("recipient").vendorId != this@track.id ||
                            data.getJSONObject("rfq").planId() != rfqId) this@track.home()
                        else composeOffer(data.getJSONObject("rfq"), offer) { track(key) }
                    }
                }
            val expired = offer.planAt("validUntil")?.let { it <= Instant.now() } == true
            if (status in setOf("DRAFT", "REVISED") && expired) text("Valabilitatea ofertei a expirat.", true)
            val summary = listOfNotNull(request?.planString("title"), "$name · Versiunea " + offer.getInt("currentVersionNumber"),
                "Total · " + offer.vendorPrice("totalMinor"),
                if (offer.isNull("depositMinor")) null else "Avans · " + offer.vendorPrice("depositMinor"),
                offer.planAt("validUntil")?.let { "Valabilă până la " + it.officeDate() }).joinToString("\n")
            if (status in setOf("DRAFT", "REVISED") && !expired && can("offer.submit")) button("Trimite oferta") {
                confirm("Trimiți oferta organizatorului?", summary, "Trimite") {
                    save("$route/submit", row = offer) { track(key,back) }
                }
            }
            if (status !in setOf("ACCEPTED", "REJECTED", "WITHDRAWN", "SUPERSEDED", "EXPIRED") && can("offer.write"))
                button("Retrage oferta", false) {
                    confirm("Retragi oferta?", "$summary\nOferta retrasă nu mai poate fi acceptată.", "Retrage") {
                        save("$route/withdraw", row = offer, keyed = false) { track(key,back) }
                    }
                }
            if (status !in setOf("DRAFT", "REVISED")) button("Negociere", false) { negotiation(key, status) { track(key, back) } }
            officeRule()
            details = text("Detaliile ofertei", true).apply { isAccessibilityHeading = true }
            for (line in offer.peopleItems("lineItems")) card(line.getString("name"),
                listOfNotNull(line.planString("description"),
                    "${line.getInt("quantity")} × ${line.vendorPrice("unitPriceMinor", currency)}",
                    if (!line.optBoolean("optional")) null else if (line.optBoolean("selected"))
                        "Opțional · inclus în total" else "Opțional · neinclus").joinToString("\n"))
            if (request != null && offer.planItems("answers").isNotEmpty())
                button("Răspunsurile ofertei", false) { reviewAnswers(offer) { track(key, back) } }
            for ((field, label) in mapOf("subtotalMinor" to "Subtotal", "discountMinor" to "Reducere", "taxMinor" to "Taxă", "depositMinor" to "Avans"))
                if (!offer.isNull(field) && (field == "subtotalMinor" || offer.moneyValue(field) != 0L)) text("$label · " + offer.vendorPrice(field))
            for ((field, label) in mapOf("availabilityConfirmation" to "Disponibilitate", "pricingNotes" to "Note",
                "deliveryTimeline" to "Livrare", "cancellationTerms" to "Anulare"))
                version.planString(field)?.let { card(label, it) }
            version.planAt("validUntil")?.let { text("Valabilă până la " + it.officeDate()) }
            if (request != null) button("Cererea inițială", false) { quote(rfqId) { track(key, back) } }
            button("Actualizează oferta", false) { track(key, back) }
        }
    }
}

private fun VendorOffice.reviewAnswers(offer: JSONObject, back: () -> Unit) {
    val rfqId = offer.planId("rfqId")
    get("/rfqs/$rfqId") { data ->
        val request = data.getJSONObject("rfq")
        if (data.getJSONObject("recipient").vendorId != id || request.planId() != rfqId) return@get home()
        val version = offer.getJSONObject("currentVersion").planId()
        val answers = offer.planItems("answers").filter {
            it.vendorId == id && it.planId("offerVersionId") == version
        }.associateBy { it.planId("questionId") }
        screen("Răspunsurile ofertei", back)
        flow.text(request.getString("title"), true)
        for (question in request.planItems("questions")) {
            val row = answers[question.planId()]
            val value = when (val answer = row?.opt("value")) {
                is Boolean -> if (answer) "Da" else "Nu"
                is org.json.JSONArray -> List(answer.length()) { answer.getString(it) }.joinToString(", ")
                is Number, is String -> answer.toString()
                else -> "Fără răspuns"
            }
            flow.card(question.getString("question"), value)
        }
    }
}

internal fun VendorOffice.negotiation(key: String, status: String, back: () -> Unit = { track(key) }) {
    val route = "/offers/$key/negotiation/messages"
    rows(route) { messages ->
        with(flow) {
            screen(if (status == "ACCEPTED") "Contact organizator" else "Negociere", back)
            if (messages.isEmpty()) text("Nu există mesaje.")
            for (message in messages) {
                val author = if (message.optString("senderType") == "VENDOR") "Furnizor" else "Organizator"
                card(listOfNotNull(author, message.planAt("createdAt")?.officeDate()).joinToString(" · "), message.getString("body"))
            }
            if (can("offer.write") && status in listOf("SUBMITTED", "UNDER_REVIEW", "REVISION_REQUESTED", "ACCEPTED")) {
                val reply = officeNote("Mesaj", limit = 5000)
                button("Trimite mesajul") {
                    val messageBody = reply.requiredText(1) ?: return@button
                    confirm("Trimiți mesajul organizatorului?", "$name\n$messageBody", "Trimite") {
                        save(route, body("body" to messageBody), keyed = false) { negotiation(key, status, back) }
                    }
                }
            }
        }
    }
}

private fun VendorOffice.startOffer(rfq: JSONObject, back: () -> Unit) {
    if (!can("services.read")) return composeOffer(rfq, null, back = back)
    rows("/services") { services ->
        val currency = rfq.getString("currency")
        val active = services.filter { it.optBoolean("active") && it.vendorId == id }
            .sortedByDescending { it.planString("category") == rfq.planString("category") }
        val eligible = active.filter { it.planString("currency") == currency }
        val packages = active.flatMap { service ->
            service.peopleItems("packages").filter { it.vendorId == id && it.planId("serviceId") == service.planId() &&
                it.optBoolean("active") && it.optString("currency") == currency }
        }
        if (packages.isEmpty() && eligible.isEmpty()) return@rows composeOffer(rfq, null, back = back)
        screen(if (packages.isEmpty()) "Alege serviciul" else "Alege pachetul", back)
        flow.card(rfq.getString("title"), rfq.getString("description"))
        for (row in eligible) {
            flow.card(row.operationName, row.vendorPrice("startingPriceMinor") + "\n" + row.getString("description")) {
                val unit = when (row.planString("pricingModel")) {
                    "PER_GUEST" -> "GUEST"
                    "PER_HOUR" -> "HOUR"
                    "PER_DAY" -> "DAY"
                    "CUSTOM" -> "CUSTOM"
                    else -> "FIXED"
                }
                val quantity = if (unit == "GUEST") rfq.optInt("guestCount", 1).coerceIn(1, 1000000) else 1
                val line = body("name" to row.operationName, "description" to row.getString("description").take(2000),
                    "quantity" to quantity, "type" to "SERVICE", "unit" to unit,
                    "unitPriceMinor" to (row.moneyValue("startingPriceMinor") ?: JSONObject.NULL))
                composeOffer(rfq, null, line) { startOffer(rfq, back) }
            }
        }
        for (row in packages) {
            flow.card(row.getString("name"), row.packageDetails()) {
                val line = body("name" to row.getString("name"), "description" to row.getString("description").take(2000),
                    "quantity" to 1, "type" to "PACKAGE", "unit" to "FIXED",
                    "unitPriceMinor" to (row.moneyValue("basePriceMinor") ?: JSONObject.NULL))
                fun usePackage() = composeOffer(rfq, null, line) { startOffer(rfq, back) }
                val limit = row.moneyValue("guestLimit")
                if (limit != null && rfq.optLong("guestCount") > limit)
                    flow.confirm("Verifică numărul de participanți", "Pachetul acoperă cel mult $limit persoane. Ajustează oferta înainte de trimitere.", "Continuă") { usePackage() }
                else usePackage()
            }
        }
        flow.button("Ofertă personalizată", false) { composeOffer(rfq, null) { startOffer(rfq, back) } }
    }
}
