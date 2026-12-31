package ro.sarbato.mobile

import org.json.JSONObject
import org.json.JSONArray

private const val directPayments = "Organizatorul plătește direct furnizorului. Sumele din evidență, inclusiv cele simulate, nu dovedesc un transfer bancar."

private fun JSONObject.totals() = mapOf("totalMinor" to "Preț convenit", "depositMinor" to "Avans",
    "paidTotalMinor" to "Înregistrat", "outstandingTotalMinor" to "Rest").filterKeys { !isNull(it) }
    .map { (key, label) -> "$label · " + vendorPrice(key) }.joinToString("\n")

private fun JSONObject.balanceLabel() = when {
    planString("status") == "CANCELLED" -> "Rezervare anulată"
    getLong("paidTotalMinor") > getLong("totalMinor") -> "Înregistrat peste prețul convenit"
    getLong("outstandingTotalMinor") > 0L -> "Rest de încasat"
    else -> "Fără rest în evidență"
}

internal fun VendorOffice.officeBookings(direct: Boolean = false, outstanding: Boolean = false) {
    rows("/bookings") { records ->
        with(flow) {
            agreementPage(if (direct) "Plăți directe" else "Rezervări") { if (direct) menu() else this@officeBookings.home() }
            val shown = if (outstanding) records.filter { it.getLong("outstandingTotalMinor") > 0L } else records
            if (direct) {
                directNotice(directPayments)
                shown.groupBy { it.getString("currency") }.forEach { (currency, group) ->
                    fun sum(field: String) = group.sumOf { java.math.BigDecimal.valueOf(it.getLong(field), 2) }
                        .toPlainString().replace('.', ',') + " " + currency
                    card("Solduri · $currency", "Înregistrat net · " + sum("paidTotalMinor") +
                        "\nRest de încasat · " + sum("outstandingTotalMinor"))
                }
                if (records.isNotEmpty()) button(if (outstanding) "Toate rezervările" else "Doar cu rest de încasat", false) {
                    officeBookings(true, !outstanding)
                }
                button("Actualizează soldurile", false) { officeBookings(true, outstanding) }
            }
            if (records.isEmpty()) text("Nu ai rezervări.")
            else if (shown.isEmpty()) text("Nu ai resturi de încasat.")
            for (record in shown) card(record.getString("title"), record.commercialStatus() + "\n" +
                if (direct) record.balanceLabel() + "\n" + record.totals() else record.vendorPrice("totalMinor")) { officeBooking(record.planId(), direct) }
        }
    }
}

internal fun VendorOffice.officeBooking(key: String, direct: Boolean) {
    val route = "/bookings/$key"
    get(route) { row ->
        if (row.planId() != key || row.vendorId != id) return@get home()
        val status = row.getString("status")
        val currency = row.getString("currency")
        with(flow) {
            agreementPage("Rezervare") { officeBookings(direct) }
            bookingPanel(row)
            row.planAt("confirmedAt")?.let { text("Confirmată · " + it.officeDate()) }
            row.planAt("cancelledAt")?.let { text("Anulată · " + it.officeDate()) }
            row.planString("cancellationReason")?.let { text(it) }
            card("Plăți directe", row.balanceLabel() + "\n" + row.totals())
            directNotice(directPayments)
            if (direct) {
                button("Actualizează soldul", false) { officeBooking(key, true) }
                button("Vezi rezervarea", false) { officeBooking(key, false) }
            }
            if (can("rfq.read") && !row.isNull("rfqId")) button("Locație și cerere",false) {
                val rfqId = row.planId("rfqId")
                get("/rfqs/$rfqId") details@ { data ->
                    val request = data.getJSONObject("rfq")
                    val recipient = data.getJSONObject("recipient")
                    if (recipient.vendorId != this@officeBooking.id || recipient.planId("rfqId") != rfqId ||
                        request.planId() != rfqId || request.planString("existingOfferId") != row.planString("offerId"))
                        return@details this@officeBooking.home()
                    agreementPage("Cererea rezervării") { officeBooking(key,direct) }
                    requestHeading(request)
                    val location = request.optJSONObject("locationSnapshot")
                    val address = listOf("name","address","city","county","country")
                        .mapNotNull { location?.planString(it) }.distinct().joinToString(", ")
                    text(address.ifBlank { "Locația nu este specificată în cerere." },true)
                    text(request.getString("description"))
                    request.moneyValue("guestCount")?.let { text("Participanți · $it") }
                }
            }
            text("Servicii · Oferta acceptată, versiunea " + row.getInt("acceptedOfferVersion"), true)
            for (item in row.peopleItems()) card(item.getString("name"),
                listOfNotNull(item.planString("description"),
                    "${item.getInt("quantity")} × ${item.vendorPrice("unitPriceMinor", currency)}",
                    "Total · " + item.vendorPrice("totalMinor", currency)).joinToString("\n"))
            row.optJSONObject("commercialSnapshot")?.let { snapshot ->
                for ((field, title) in mapOf("subtotalMinor" to "Subtotal", "discountMinor" to "Reducere", "taxMinor" to "Taxă"))
                    if (!snapshot.isNull(field)) text("$title · " + snapshot.vendorPrice(field, currency))
                snapshot.planString("availabilityConfirmation")?.let { card("Disponibilitate convenită",it) }
                snapshot.planString("cancellationTerms")?.let { card("Condiții de anulare", it) }
            }
            for (step in row.peopleItems("milestones")) {
                val state = when (step.planString("status")) {
                    "COMPLETED" -> "Finalizată"
                    "CANCELLED" -> "Anulată"
                    "PENDING" -> "În așteptare"
                    else -> null
                }
                card(step.planString("name") ?: "Etapă", listOfNotNull(state, step.planAt("dueAt")?.let { "Termen · " + it.officeDate() },
                    step.planAt("completedAt")?.let { "Finalizată · " + it.officeDate() },
                    step.moneyValue("amountMinor")?.let { step.vendorPrice("amountMinor", currency) }).joinToString("\n"))
            }
            if (can("offer.read") && !row.isNull("offerId")) {
                button("Oferta acceptată", false) { track(row.planId("offerId")) }
                if (direct) text("Dacă sumele diferă, verifică evidența împreună cu organizatorul.")
                button("Contact organizator", false) {
                    negotiation(row.planId("offerId"), "ACCEPTED") { officeBooking(key, direct) }
                }
            }
            if (can("contract.read")) row.optJSONObject("contract")?.let { contract ->
                if (contract.vendorId != this@officeBooking.id || contract.planId("bookingId") != key ||
                    contract.planId("workspaceId") != row.planId("workspaceId")) return@with this@officeBooking.home()
                text("Contract · " + contract.contractStatus())
                button("Vezi contractul") { officeContract(contract.planId()) }
                button("Compară sumele", false) { compareAgreement(key, contract.planId(), direct) }
            }
            if (can("booking.transition")) {
                val actions = when (status) {
                    "CONFIRMED" -> listOf("START", "DISPUTE")
                    "IN_PROGRESS" -> listOf("COMPLETE", "DISPUTE")
                    "PENDING_CONTRACT", "COMPLETED" -> listOf("DISPUTE")
                    "DISPUTED" -> listOf("START")
                    else -> emptyList()
                }
                transitions(row, route, actions) { officeBooking(key, direct) }
            }
        }
    }
}

private fun VendorOffice.compareAgreement(key: String, contractId: String, direct: Boolean) {
    load({
        val booking = fetch("$base/bookings/$key") as JSONObject
        val contract = fetch("$base/contracts/$contractId") as JSONObject
        require(booking.vendorId == id && contract.vendorId == id && booking.planId() == key &&
            contract.planId() == contractId && contract.planId("bookingId") == key &&
            booking.getJSONObject("contract").planId() == contractId && booking.planId("workspaceId") == contract.planId("workspaceId"))
        contract.checkContract(booking.planId("workspaceId"))
        booking.checkBookingParties(contract.planId("workspaceId"))
        if (booking.getJSONObject("contract").planVersion() != contract.planVersion()) throw ApiError("VERSION_CONFLICT", 412)
        booking to contract
    }) { (booking, contract) ->
        with(flow) {
            screen("Compară sumele") { officeBooking(key, direct) }
            card(booking.getString("title"), booking.commercialStatus() + "\n" + booking.totals())
            text("Contract · " + contract.contractStatus() + " · Versiunea " + contract.getInt("currentVersionNumber"), true)
            val version = contract.optJSONObject("currentVersion")
            val document = version?.optJSONObject("document")
            if (version == null || document == null) {
                text("Versiunea curentă nu este disponibilă.")
                return@with
            }
            if (version.planId() != contract.planString("agreedVersionId"))
                text("Versiunea curentă nu este confirmată de ambele părți.", true)
            for ((field, label) in mapOf("total" to "Preț convenit", "deposit" to "Avans")) {
                val value = document.optJSONObject(field)
                val minor = field + "Minor"
                val verdict = when {
                    booking.isNull(minor) || value == null || value.isNull("amountMinor") -> "Date insuficiente pentru comparație"
                    booking.planString("currency") != value.planString("currency") -> "Monede diferite"
                    booking.getLong(minor) == value.getLong("amountMinor") -> "Sumele coincid"
                    else -> "Sume diferite · Verifică împreună cu organizatorul"
                }
                card(label, "Rezervare · " + booking.vendorPrice(minor) +
                    "\nContract · " + (value?.vendorPrice("amountMinor") ?: "Nespecificat") + "\n" + verdict)
            }
            text(directPayments)
            if (can("offer.read")) button("Contact organizator", false) {
                negotiation(booking.planId("offerId"), "ACCEPTED") { compareAgreement(key, contractId, direct) }
            }
        }
    }
}

private fun VendorOffice.transitions(row: JSONObject, route: String, actions: List<String>, refresh: () -> Unit) {
    val labels = mapOf("START" to "Începe prestarea", "COMPLETE" to "Încheie prestarea", "DISPUTE" to "Contestă rezervarea",
        "SUBMIT_FOR_REVIEW" to "Trimite la verificare", "MARK_READY" to "Marchează pentru confirmare",
        "REQUEST_CHANGES" to "Cere modificări", "CANCEL" to "Anulează contractul", "START_AMENDMENT" to "Începe act adițional")
    val needsReason = setOf("CANCEL", "REQUEST_CHANGES", "DISPUTE")
    val reason = if (actions.any { it in needsReason }) flow.officeNote("Motiv pentru contestare, anulare sau modificări", limit = 2000) else null
    for (action in actions) {
        val label = labels.getValue(action)
        flow.button(label, false) {
            val payload = body("transition" to action)
            if (action in needsReason) payload.put("reason", reason?.requiredText(1) ?: return@button)
            val context = listOfNotNull(name, row.planString("title"),
                row.optJSONObject("currentVersion")?.planString("summary"),
                if (row.has("currentVersionNumber")) "Versiunea " + row.getInt("currentVersionNumber") else null,
                if (action in needsReason) reason?.clean() else null).joinToString("\n")
            flow.confirm(label, context, "Confirm") {
                if (row.has("currentVersionNumber")) flow.contractWrite(row, "transitions", payload, this, refresh)
                else save("$route/transitions", payload, row) { refresh() }
            }
        }
    }
}

private fun JSONObject.contractStatus() = when (optString("status")) {
    "DRAFT" -> "Schiță"
    "IN_REVIEW" -> "În verificare"
    "CHANGES_REQUESTED" -> "Modificări cerute"
    "READY_FOR_ACKNOWLEDGEMENT" -> "De confirmat"
    "ACKNOWLEDGED" -> "Confirmat"
    "CANCELLED" -> "Anulat"
    else -> "Arhivat"
}

internal fun VendorOffice.officeContracts() {
    rows("/contracts") { list ->
        with(flow) {
            screen("Contracte") { menu() }
            if (list.isEmpty()) text("Nu ai contracte.")
            for (row in list) card(row.optJSONObject("currentVersion")?.planString("summary") ?: "Contract",
                row.contractStatus() + " · Versiunea " + row.getInt("currentVersionNumber")) { officeContract(row.planId()) }
        }
    }
}

private fun VendorOffice.officeContract(key: String) {
    val route = "/contracts/$key"
    load({
        (fetch(base + route) as JSONObject).also {
            require(it.vendorId == id && it.planId() == key)
            it.checkContract(it.planId("workspaceId"))
        }
    }) { row ->
        with(flow) {
            if (row.vendorId != this@officeContract.id || row.planId() != key) return@with this@officeContract.home()
            agreementPage("Contract") { officeContracts() }
            val version = row.optJSONObject("currentVersion")
            if (version == null) {
                text("Versiunea lipsește.")
                return@with
            }
            if (version.vendorId != this@officeContract.id || version.planId("contractId") != key ||
                version.planId("workspaceId") != row.planId("workspaceId") ||
                version.getInt("versionNumber") != row.getInt("currentVersionNumber")) return@with this@officeContract.home()
            contractPanel(version, row.contractStatus() + " · Versiunea " + row.getInt("currentVersionNumber"))
            val doc = version.getJSONObject("document")
            for ((field, label) in mapOf("total" to "Valoare", "deposit" to "Avans"))
                doc.optJSONObject(field)?.takeIf { !it.isNull("amountMinor") }?.let { agreementDatum(label,it.vendorPrice("amountMinor"),R.drawable.workspace_budget) }
            row.planAt("readyAt")?.let { agreementDatum("Pregătit",it.officeDate(),R.drawable.calendar) }
            row.planAt("acknowledgedAt")?.let { agreementDatum("Confirmat",it.officeDate(),R.drawable.calendar) }
            row.planAt("electronicallySignedAt")?.let { agreementDatum("Semnat electronic",it.officeDate(),R.drawable.calendar) }
            row.planAt("cancelledAt")?.let { agreementDatum("Anulat",it.officeDate(),R.drawable.calendar) }
            if (!row.isNull("agreedVersionId") && row.planString("agreedVersionId") != version.planId())
                text("Confirmările anterioare se referă la o altă versiune a contractului.",true)
            button("Vezi conținutul integral") {
                screen("Versiunea ${row.getInt("currentVersionNumber")}") { officeContract(key) }
                contractSections(version, doc)
            }
            for ((field, label) in mapOf("scope" to "Servicii", "exclusions" to "Excluderi", "responsibilities" to "Responsabilități",
                "customClauses" to "Clauze")) doc.officeStrings(field).takeIf { it.isNotEmpty() }?.let { card(label, it.joinToString("\n")) }
            for ((field, label) in mapOf("cancellation" to "Anulare", "rescheduling" to "Reprogramare", "forceMajeure" to "Forță majoră",
                "dataPrivacy" to "Protecția datelor")) doc.planString(field)?.let { card(label, it) }
            version.planString("cancellationTerms")?.let { card("Condiții de anulare", it) }
            if (can("booking.read")) button("Verifică rezervarea și plățile directe", false) {
                officeBooking(row.planId("bookingId"), true)
            }
            val versions = row.peopleItems("versions")
            button("Istoricul versiunilor (${versions.size})", false) {
                screen("Istoricul contractului") { officeContract(key) }
                for (revision in versions) {
                    val current = revision.planId() == version.planId()
                    card("Versiunea " + revision.getInt("versionNumber") + if (current) " · curentă" else "",
                        listOfNotNull(revision.planAt("createdAt")?.let { "Creată · " + it.officeDate() },
                            revision.planAt("effectiveAt")?.let { "În vigoare din " + it.officeDate() },
                            revision.planAt("supersededAt")?.let { "Înlocuită · " + it.officeDate() },
                            revision.peopleItems("acknowledgements").joinToString("\n") { ack ->
                                val party = if (ack.optString("partyType") == "VENDOR") "Furnizor" else "Organizator"
                                listOfNotNull(party, ack.planString("typedName"), ack.planAt("acknowledgedAt")?.officeDate()).joinToString(" · ")
                            }.ifEmpty { "Fără confirmări" }).joinToString("\n"))
                }
            }
            row.planString("disclaimer")?.let { text(it) }
            val signed = row.peopleItems("acknowledgements")
            for (item in signed) card(if (item.optString("partyType") == "VENDOR") "Furnizor" else "Organizator",
                listOfNotNull(item.planString("typedName"), item.planAt("acknowledgedAt")?.officeDate()).joinToString(" · "))
            val status = row.getString("status")
            if (status == "READY_FOR_ACKNOWLEDGEMENT" && can("contract.acknowledge") && signed.none { it.optString("partyType") == "VENDOR" }) {
                val person = input("Nume complet", limit = 180)
                val accept = check("Am citit și confirm această versiune în numele organizației.")
                button("Confirmă în Sarbato") {
                    val typed = person.requiredText() ?: return@button
                    if (!accept.isChecked) return@button message("Bifează confirmarea după citirea contractului.")
                    val summary = listOfNotNull("$typed · $name · Versiunea ${row.getInt("currentVersionNumber")}",
                        doc.optJSONObject("total")?.let { "Total · " + it.vendorPrice("amountMinor") },
                        doc.optJSONObject("deposit")?.let { "Avans · " + it.vendorPrice("amountMinor") }).joinToString("\n")
                    confirm("Confirmare în Sarbato", summary, "Confirm") {
                        contractWrite(row, "acknowledgements", body("typedName" to typed, "statementVersion" to "weddingos-contract-ack-v1",
                            "contentHash" to version.getString("contentHash")), this@officeContract) { officeContract(key) }
                    }
                }
            }
            if (can("contract.write")) {
                if (status in setOf("DRAFT", "CHANGES_REQUESTED", "IN_REVIEW")) button("Editează contractul", false) { editContract(row, version) }
                val actions = when (status) {
                    "DRAFT", "CHANGES_REQUESTED" -> listOf("SUBMIT_FOR_REVIEW", "MARK_READY", "CANCEL")
                    "IN_REVIEW" -> listOf("REQUEST_CHANGES", "MARK_READY", "CANCEL")
                    "READY_FOR_ACKNOWLEDGEMENT" -> listOf("REQUEST_CHANGES", "CANCEL")
                    "ACKNOWLEDGED" -> listOf("START_AMENDMENT")
                    else -> emptyList()
                }
                transitions(row, route, actions) { officeContract(key) }
            }
        }
    }
}

private fun VendorOffice.editContract(row: JSONObject, version: JSONObject) {
    with(flow) {
        val key = row.planId()
        val doc = editableContractDocument(version) ?: return@with
        screen("Editează contractul") { officeContract(key) }
        val summary = officeNote("Rezumat", version.getString("summary"), 10000)
        val terms = officeNote("Condiții de anulare", version.getString("cancellationTerms"), 10000)
        val fields = mapOf("cancellation" to "Clauza de anulare", "rescheduling" to "Reprogramare", "forceMajeure" to "Forță majoră",
            "dataPrivacy" to "Protecția datelor").mapValues { (field, label) -> officeNote(label, doc.planString(field).orEmpty(), 10000) }
        val clauses = officeNote("Clauză suplimentară", limit = 10000)
        button("Salvează versiunea") {
            val updated = JSONObject(doc.toString())
            for ((field, edit) in fields) updated.put(field, edit.clean())
            if (clauses.clean().isNotEmpty()) updated.getJSONArray("customClauses").put(clauses.clean())
            val data = body("summary" to (summary.requiredText(1) ?: return@button), "cancellationTerms" to terms.clean(),
                "document" to updated, "serviceScope" to version.getJSONObject("serviceScope"), "paymentTerms" to version.getJSONObject("paymentTerms"))
            confirm("Creezi o versiune nouă?", "$name · Versiunea ${version.getInt("versionNumber") + 1}\n" +
                "Contractul revine la starea de schiță. Organizatorul va vedea modificările.", "Salvează") {
                contractWrite(row, "draft", data, this@editContract) { officeContract(key) }
            }
        }
    }
}

private val contractFields = mapOf(
    "wedding" to "Organizator", "vendor" to "Furnizor", "title" to "Titlu", "displayName" to "Nume public",
    "legalName" to "Denumire legală", "country" to "Țară", "name" to "Nume", "amountMinor" to "Sumă",
    "currency" to "Monedă", "lineTotalMinor" to "Total serviciu", "totalMinor" to "Total", "depositMinor" to "Avans", "unitPriceMinor" to "Preț unitar",
    "paymentSchedule" to "Calendarul plăților", "serviceDate" to "Data serviciului", "eventDate" to "Data evenimentului",
    "city" to "Oraș", "address" to "Adresă", "label" to "Denumire", "venue" to "Locație",
    "dueAt" to "Scadență", "dueDate" to "Scadență", "description" to "Descriere", "quantity" to "Cantitate",
    "unit" to "Unitate", "total" to "Valoare", "deposit" to "Avans", "notes" to "Observații",
    "date" to "Data", "startAt" to "Început", "endAt" to "Sfârșit", "time" to "Ora", "type" to "Tip",
    "phone" to "Telefon", "email" to "Email", "addressLine1" to "Adresă", "addressLine2" to "Detalii adresă",
    "postalCode" to "Cod poștal", "county" to "Județ", "contact" to "Persoană de contact"
)

internal fun contractValue(value: Any?, currency: String, key: String = ""): String {
    if (value == null || value === JSONObject.NULL) return ""
    return when (value) {
        is JSONObject -> {
            val money = value.planString("currency") ?: currency
            val hasPrice = value.keys().asSequence().any { it.endsWith("Minor") && !value.isNull(it) }
            value.keys().asSequence().filterNot { field ->
                (field == "currency" && hasPrice) || field == "id" || field.endsWith("Id") || field.endsWith("Ids")
            }.mapNotNull { field ->
                val contents = contractValue(value.opt(field), money, field)
                if (contents.isBlank()) return@mapNotNull null
                val label = contractFields[field] ?: field.replace('_', ' ').replaceFirstChar { it.uppercase() }
                if (value.opt(field) is JSONObject || value.opt(field) is JSONArray) "$label\n$contents" else "$label · $contents"
            }.joinToString("\n")
        }
        is JSONArray -> (0 until value.length()).map { contractValue(value.opt(it), currency) }
            .filter { it.isNotBlank() }.joinToString("\n\n")
        is Boolean -> if (value) "Da" else "Nu"
        else -> {
            val raw = value.toString()
            when {
                key.endsWith("Minor") && raw.toLongOrNull() != null -> java.math.BigDecimal.valueOf(raw.toLong(), 2)
                    .toPlainString().replace('.', ',') + " " + currency
                key == "unit" -> mapOf("FIXED" to "Fix", "GUEST" to "Participant", "HOUR" to "Oră",
                    "DAY" to "Zi", "ITEM" to "Bucată", "PERCENT" to "Procent", "CUSTOM" to "Personalizată")[raw] ?: raw
                key.endsWith("At") -> runCatching { java.time.Instant.parse(raw).officeDate() }.getOrDefault(raw)
                key.endsWith("Date") || key == "date" -> runCatching {
                    java.time.LocalDate.parse(raw.take(10)).format(entryDateFormat)
                }.getOrDefault(raw)
                else -> raw
            }
        }
    }
}

private fun WorkspaceFlow.contractSections(version: JSONObject, document: JSONObject) {
    val currency = document.optJSONObject("total")?.planString("currency").orEmpty()
    fun section(label: String, value: Any?) {
        val content = contractValue(value, currency)
        if (content.isNotBlank()) card(label, content)
    }
    section("Rezumat", version.planString("summary"))
    section("Părți", version.optJSONObject("partySnapshots"))
    val sections = mapOf("parties" to "Părțile contractului", "event" to "Eveniment", "dates" to "Date",
        "location" to "Locație", "services" to "Servicii", "scope" to "Obiectul contractului", "exclusions" to "Excluderi",
        "total" to "Valoarea contractului", "deposit" to "Avans", "paymentSchedule" to "Calendarul plăților",
        "cancellation" to "Anulare", "rescheduling" to "Reprogramare", "responsibilities" to "Responsabilități",
        "forceMajeure" to "Forță majoră", "dataPrivacy" to "Protecția datelor", "customClauses" to "Clauze suplimentare")
    for ((field, label) in sections) section(label, document.opt(field))
    section("Servicii convenite", version.optJSONObject("serviceScope"))
    section("Condiții de plată", version.optJSONObject("paymentTerms"))
    section("Condiții de anulare", version.planString("cancellationTerms"))
}
