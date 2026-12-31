package ro.sarbato.mobile

import org.json.JSONObject

internal fun WorkspaceFlow.budgetBooking(id: String, backTo: () -> Unit) {
    if ("booking.read" !in event.capabilities) return restricted()
    request(call = {
        (fetch(path("/bookings/${java.util.UUID.fromString(id)}")) as JSONObject).also {
            check(it.planId() == id)
            it.checkBookingParties(event.id)
        }
    }) { row ->
        sectionPage("Rezervare", backTo)
        card(row.getString("title"), row.vendorTitle() + " · " + row.commercialStatus())
        row.planAt("serviceStartAt")?.let { text("Început · " + it.officeDate()) }
        row.planAt("serviceEndAt")?.let { text("Sfârșit · " + it.officeDate()) }
        for ((key, title) in mapOf("totalMinor" to "Preț convenit", "depositMinor" to "Avans",
            "paidTotalMinor" to "Achitat", "outstandingTotalMinor" to "Rămas"))
            if (!row.isNull(key)) text("$title · " + row.vendorPrice(key))
        text("Plățile se efectuează direct între organizator și furnizor.")
        if ("contract.read" in event.capabilities) row.optJSONObject("contract")?.let { contract ->
            button("Deschide contractul", false) { budgetContract(contract.planId()) }
        }
        if ("budget.read" in event.capabilities) button("Poziția din buget", false) {
            openBudget {
                val line = items.singleOrNull { it.planString("sourceChainKey") == "offer:" + row.planId("offerId") }
                if (line != null) item(line) else flow.message("Rezervarea nu are o poziție activă în buget.")
            }
        }
        documentAttachment("BOOKING", id)
    }
}

private val termLabels = mapOf("parties" to "Părți", "wedding" to "Organizator", "vendor" to "Furnizor",
    "event" to "Eveniment", "services" to "Servicii", "scope" to "Obiect", "exclusions" to "Excluderi",
    "dates" to "Date", "location" to "Locație", "total" to "Valoare", "deposit" to "Avans",
    "paymentSchedule" to "Calendarul plăților", "cancellation" to "Anulare", "rescheduling" to "Reprogramare",
    "responsibilities" to "Responsabilități", "forceMajeure" to "Forță majoră", "dataPrivacy" to "Protecția datelor",
    "customClauses" to "Clauze suplimentare", "name" to "Denumire", "quantity" to "Cantitate",
    "description" to "Descriere", "unit" to "Unitate", "dueAt" to "Scadență", "title" to "Titlu",
    "currency" to "Monedă", "eventDate" to "Data evenimentului", "serviceDate" to "Data serviciului",
    "displayName" to "Nume", "legalName" to "Denumire legală", "country" to "Țară",
    "totalMinor" to "Total", "amountMinor" to "Sumă", "depositMinor" to "Avans", "unitPriceMinor" to "Preț unitar",
    "city" to "Oraș", "address" to "Adresă", "label" to "Titlu", "notes" to "Notițe")

internal fun WorkspaceFlow.readTerms(contract: JSONObject, version: JSONObject) {
    val id = contract.planId()
    val number = version.getInt("versionNumber")
    sectionPage("Versiunea $number", { budgetContract(id) })
    text(version.getString("summary"), true)
    val document = version.getJSONObject("document")
    val currency = document.optJSONObject("total")?.planString("currency").orEmpty()
    fun display(title: String, value: Any?) {
        val content = contractValue(value, currency)
        if (content.isNotBlank()) card(title, content)
    }
    display("Părțile contractului", version.opt("partySnapshots"))
    document.keys().asSequence().forEach { display(termLabels[it] ?: it, document.opt(it)) }
    display("Servicii convenite", version.opt("serviceScope"))
    display("Condiții de plată", version.opt("paymentTerms"))
    display("Condiții de anulare", version.opt("cancellationTerms"))
    contract.planString("disclaimer")?.let { text(it) }
    val acknowledged = contract.planItems("acknowledgements").any { it.optString("partyType") == "WEDDING" }
    if (contract.getString("status") == "READY_FOR_ACKNOWLEDGEMENT" && peopleCan("contract.acknowledge") && !acknowledged) {
        val person = input("Nume complet", limit = 180)
        val accepted = check("Am citit și confirm versiunea $number pentru organizator.")
        text("Confirmarea în Sarbato este separată de semnarea electronică. După confirmarea ambelor părți, bugetul și tranșele se pot actualiza.")
        button("Confirmă în Sarbato") {
            val name = person.requiredText() ?: return@button
            if (!accepted.isChecked) return@button message("Bifează confirmarea după citirea versiunii.")
            val hash = version.getString("contentHash")
            confirm("Confirmi versiunea $number?", listOfNotNull("$name · ${event.title}", contract.contractProvider(),
                version.getString("summary")).joinToString("\n"), "Confirm") {
                contractWrite(contract, "acknowledgements", body("typedName" to name,
                    "statementVersion" to "weddingos-contract-ack-v1", "contentHash" to hash))
            }
        }
    }
}

internal fun WorkspaceFlow.contractHistory(contract: JSONObject) {
    val id = contract.planId()
    sectionPage("Istoricul contractului", { budgetContract(id) })
    for (row in contract.planItems("versions")) {
        val label = if (row.optString("kind") == "AMENDMENT") "Act adițional" else "Contract"
        val number = row.getInt("versionNumber")
        val detail = listOfNotNull(row.planAt("createdAt")?.officeDate(),
            if (number == contract.getInt("currentVersionNumber")) "Versiune curentă" else null,
            if (row.planId() == contract.planString("agreedVersionId")) "Agreată de ambele părți" else null,
            row.planAt("effectiveAt")?.let { "În vigoare din " + it.officeDate() },
            row.planAt("supersededAt")?.let { "Înlocuită · " + it.officeDate() })
        card("$label · versiunea $number", detail.joinToString("\n"))
        for (ack in row.planItems("acknowledgements")) {
            val party = if (ack.optString("partyType") == "WEDDING") "Organizator" else "Furnizor"
            text(listOfNotNull(party, ack.planString("typedName"), ack.planAt("acknowledgedAt")?.officeDate()).joinToString(" · "))
        }
        if (peopleCan("contract.export")) button("Exportă versiunea $number PDF", false) {
            commercialFile(path("/contracts/$id/exports"), body("format" to "pdf", "contractVersionId" to row.planId()), "pdf")
        }
    }
}

private val transitions = linkedMapOf("SUBMIT_FOR_REVIEW" to "Trimite la verificare",
    "REQUEST_CHANGES" to "Cere modificări", "MARK_READY" to "Pregătește pentru confirmare",
    "START_AMENDMENT" to "Începe un act adițional", "CANCEL" to "Anulează contractul")

internal fun WorkspaceFlow.contractActions(contract: JSONObject, version: JSONObject) {
    val status = contract.getString("status")
    val editable = status in setOf("DRAFT", "CHANGES_REQUESTED", "IN_REVIEW")
    if (editable && peopleCan("contract.write")) button("Editează contractul", false) { editTerms(contract, version) }
    if (status == "READY_FOR_ACKNOWLEDGEMENT") {
        val parties = contract.planItems("acknowledgements").map { it.getString("partyType") }
        text(if ("VENDOR" in parties) "Furnizorul a confirmat." else "Se așteaptă confirmarea furnizorului.")
        if ("WEDDING" in parties) text("Organizatorul a confirmat.")
        else if (peopleCan("contract.acknowledge")) button("Citește și confirmă") { readTerms(contract, version) }
    }
    if (!peopleCan("contract.review")) return
    val choices = when (status) {
        "DRAFT", "CHANGES_REQUESTED" -> listOf("SUBMIT_FOR_REVIEW", "MARK_READY", "CANCEL")
        "IN_REVIEW" -> listOf("REQUEST_CHANGES", "MARK_READY", "CANCEL")
        "READY_FOR_ACKNOWLEDGEMENT" -> listOf("REQUEST_CHANGES", "CANCEL")
        "ACKNOWLEDGED" -> listOf("START_AMENDMENT")
        else -> return
    }
    val reason = if ("CANCEL" in choices) input("Motiv pentru modificări sau anulare", limit = 2000) else null
    for (choice in choices) {
        val label = transitions.getValue(choice)
        button(label, false) {
            val data = body("transition" to choice)
            if (choice in setOf("CANCEL", "REQUEST_CHANGES"))
                data.put("reason", reason?.requiredText(1) ?: return@button)
            val effect = when (choice) {
                "START_AMENDMENT" -> "Versiunea agreată rămâne în vigoare până la confirmarea actului adițional."
                "CANCEL" -> "Contractul va fi anulat. Rezervarea se gestionează separat."
                else -> "Schimbarea stării va fi vizibilă și furnizorului."
            }
            confirm(label, listOfNotNull("Versiunea ${version.getInt("versionNumber")} · ${event.title}", effect,
                contract.contractProvider(), data.planString("reason")).joinToString("\n"), "Confirmă") {
                contractWrite(contract, "transitions", data)
            }
        }
    }
}

// Initial contracts can have a null RFQ location. The update schema requires a record.
internal fun WorkspaceFlow.editableContractDocument(version: JSONObject): JSONObject? {
    val doc = JSONObject(version.getJSONObject("document").toString())
    if (doc.isNull("location")) doc.put("location", JSONObject())
    if (doc.optJSONObject("location") == null) {
        message("Formatul locației nu permite editarea fără pierdere de date.")
        return null
    }
    val longText = listOf("summary", "cancellationTerms").any { version.optString(it).length > 10000 } ||
        listOf("cancellation", "rescheduling", "forceMajeure", "dataPrivacy").any { doc.optString(it).length > 10000 }
    if (longText) {
        message("Un text existent depășește 10.000 de caractere. Nu îl putem deschide pentru editare fără să îl scurtăm.")
        return null
    }
    for ((field, limit) in mapOf("scope" to 2000, "exclusions" to 2000, "responsibilities" to 3000, "customClauses" to 10000)) {
        val values = doc.optJSONArray(field)
        if (values == null || (0 until values.length()).any { index ->
                val value = values.opt(index)
                value !is String || value.length > limit
            }) {
            message("Verifică secțiunea „${termLabels[field]}”. Fiecare text poate avea cel mult $limit de caractere.")
            return null
        }
    }
    return doc
}

private fun WorkspaceFlow.editTerms(contract: JSONObject, version: JSONObject) {
    val document = editableContractDocument(version) ?: return
    sectionPage("Editează contractul", { budgetContract(contract.planId()) })
    val summary = officeNote("Rezumat", version.getString("summary"), 10000)
    val cancellation = officeNote("Condiții de anulare", version.getString("cancellationTerms"), 10000)
    val fields = listOf("cancellation", "rescheduling", "forceMajeure", "dataPrivacy").associateWith {
        officeNote(termLabels.getValue(it), document.planString(it).orEmpty(), 10000)
    }
    val clause = officeNote("Clauză suplimentară", limit = 10000)
    button("Salvează versiunea") {
        val next = JSONObject(document.toString())
        fields.forEach { (key, field) -> next.put(key, field.clean()) }
        if (clause.clean().isNotEmpty()) next.getJSONArray("customClauses").put(clause.clean())
        val data = body("document" to next, "summary" to (summary.requiredText(1) ?: return@button),
            "cancellationTerms" to cancellation.clean(), "paymentTerms" to version.getJSONObject("paymentTerms"),
            "serviceScope" to version.getJSONObject("serviceScope"))
        val context = listOfNotNull(event.title, contract.contractProvider(), "Versiunea ${version.getInt("versionNumber") + 1}")
        confirm("Creezi o versiune nouă?", context.joinToString(" · ") +
            "\nContractul revine la starea de schiță. Furnizorul va vedea modificările.", "Salvează") {
            contractWrite(contract, "draft", data)
        }
    }
}

internal fun WorkspaceFlow.contractError(id: String, error: Throwable, vendor: Boolean = false,
                                         reload: () -> Unit = { budgetContract(id) }) {
    val api = error as? ApiError
    when {
        vendor && (api?.status == 403 || api?.status == 404) -> {
            page("Acces indisponibil", back = { organizations() })
            text("Contractul nu mai este disponibil pentru această organizație.")
            button("Verifică organizațiile") { organizations() }
        }
        api?.status == 403 -> restricted()
        api?.status == 404 -> confirm("Contract indisponibil", "Contractul sau rezervarea nu mai este disponibilă.",
            "Vezi contractele") { contracts() }
        api?.status == 402 -> message("Verifică funcțiile și limitele abonamentului.")
        api?.status == 400 || api?.status == 422 ->
            message("Nu s-au acceptat datele contractului. Verifică textele, câmpurile obligatorii și limitele de caractere.")
        api != null && (api.status == 429 || api.code == "RECENT_AUTH_REQUIRED") -> message(api.explanation)
        else -> {
            val detail = when {
                api?.code == "IDEMPOTENCY_CONFLICT" -> "Există deja o cerere diferită pentru această confirmare."
                api?.status == 412 -> "Versiunea sau conținutul contractului s-a schimbat. Verifică modificările ambelor părți."
                api?.status == 409 -> "Starea actuală a contractului nu mai permite această operație."
                else -> "Nu am putut confirma rezultatul. Recitește contractul înainte să continui."
            }
            confirm("Verifică ultima versiune", detail, "Reîncarcă", reload)
        }
    }
}

internal fun WorkspaceFlow.contractWrite(contract: JSONObject, action: String, data: JSONObject,
                                         vendor: VendorOffice? = null, reload: () -> Unit = { budgetContract(contract.planId()) }) {
    val id = contract.planId()
    val workspace = contract.planId("workspaceId")
    val route = if (vendor != null) {
        if (vendor.id != contract.planId("vendorOrganizationId")) return vendor.home()
        "${vendor.base}/contracts/$id"
    } else {
        if (event.id != workspace) return restricted()
        path("/contracts/$id")
    }
    val party = if (vendor == null) "WEDDING" else "VENDOR"
    val version = contract.planVersion()
    val original = contract.getJSONObject("currentVersion")
    val account = access.identity.userId
    val intent = if (action == "acknowledgements")
        EventEntryIntent(activity, account, "$route/$action:$version", data) else null
    request(call = {
        val before = fetch(route) as JSONObject
        before.checkContract(workspace, contract)
        val current = before.getJSONObject("currentVersion")
        if (before.planVersion() != version || before.state() != contract.state() || current.planId() != original.planId() ||
            current.getString("contentHash") != original.getString("contentHash") ||
            intent != null && before.planItems("acknowledgements").any { it.getString("partyType") == party })
            throw ApiError("VERSION_CONFLICT", 412)
        val result = fetch("$route/$action", if (action == "draft") "PUT" else "POST", data, version, intent?.key()) as JSONObject
        result.checkContract(workspace, contract)
        val saved = result.getJSONObject("currentVersion")
        val createsRevision = action == "draft" || data.planString("transition") == "START_AMENDMENT"
        if (createsRevision) {
            check(saved.getInt("versionNumber") == original.getInt("versionNumber") + 1 &&
                saved.planId() != original.planId() && result.state() == "DRAFT")
            if (action == "draft") check(saved.getString("summary") == data.getString("summary"))
            else check(saved.planId("baseVersionId") == contract.planId("agreedVersionId"))
        } else check(saved.planId() == original.planId() && saved.getString("contentHash") == original.getString("contentHash"))
        val fresh = fetch(route) as JSONObject
        fresh.checkContract(workspace, contract)
        check(result.planVersion() > version && fresh.planVersion() >= result.planVersion())
        val revision = fresh.planItems("versions").single { it.planId() == saved.planId() }
        check(revision.getString("contentHash") == saved.getString("contentHash"))
        if (intent != null) check(revision.planItems("acknowledgements").any {
            it.getString("partyType") == party && it.planId("userId") == account &&
                it.getString("contentHash") == data.getString("contentHash") &&
                it.getString("typedName") == data.getString("typedName")
        })
        intent?.complete()
    }, failure = { contractError(id, it, vendor != null, reload) }) { reload() }
}
