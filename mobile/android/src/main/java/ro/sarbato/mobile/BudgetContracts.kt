package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONObject
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.UUID

internal val contractStates = mapOf("DRAFT" to "Schiță", "IN_REVIEW" to "În verificare",
    "CHANGES_REQUESTED" to "Modificări cerute", "READY_FOR_ACKNOWLEDGEMENT" to "De confirmat",
    "ACKNOWLEDGED" to "Confirmat", "CANCELLED" to "Anulat", "ARCHIVED" to "Arhivat")

private fun JSONObject.contractLabel() = optJSONObject("currentVersion")?.planString("summary")
    ?: "Contract · versiunea ${getInt("currentVersionNumber")}"

internal fun JSONObject.contractProvider(): String? {
    val vendor = optJSONObject("currentVersion")?.optJSONObject("partySnapshots")?.optJSONObject("vendor")
    return vendor?.planString("displayName") ?: vendor?.planString("legalName")
}

// The contract's optimistic lock and the immutable document revision are independent.
internal fun JSONObject.checkContract(workspace: String, expected: JSONObject? = null) {
    val id = planId()
    val org = planId("vendorOrganizationId")
    val booking = planId("bookingId")
    check(planId("workspaceId") == workspace)
    planVersion()
    if (expected != null) check(id == expected.planId() && org == expected.planId("vendorOrganizationId") &&
        booking == expected.planId("bookingId"))
    val history = planItems("versions")
    for (row in history) {
        for (ack in row.planItems("acknowledgements")) {
            check(ack.planId("contractVersionId") == row.planId() && ack.planId("contractId") == id &&
                ack.planId("workspaceId") == workspace && ack.planId("vendorOrganizationId") == org &&
                ack.getString("contentHash") == row.getString("contentHash"))
        }
    }
    val current = optJSONObject("currentVersion") ?: return
    val revision = history.single { it.getInt("versionNumber") == getInt("currentVersionNumber") }
    val confirmed = revision.planItems("acknowledgements").associateBy { it.planId() }
    val currentAcks = planItems("acknowledgements")
    check(currentAcks.size == confirmed.size && currentAcks.all { ack ->
        val same = confirmed[ack.planId()]
        same != null && listOf("contractVersionId", "partyType", "contentHash", "typedName", "userId").all {
            key -> same.getString(key) == ack.getString(key)
        }
    })
    check(current.planId("workspaceId") == workspace && current.planId("contractId") == id &&
        current.planId("vendorOrganizationId") == org && current.planId() == revision.planId() &&
        current.getInt("versionNumber") == revision.getInt("versionNumber") &&
        current.getString("contentHash") == revision.getString("contentHash"))
    val snapshot = current.getJSONObject("partySnapshots")
    check(snapshot.getJSONObject("wedding").planId("workspaceId") == workspace &&
        snapshot.getJSONObject("vendor").planId("vendorOrganizationId") == org)
    val parties = current.getJSONObject("document").getJSONObject("parties")
    if (parties.has("weddingWorkspaceId")) check(parties.planId("weddingWorkspaceId") == workspace)
    if (parties.has("vendorOrganizationId")) check(parties.planId("vendorOrganizationId") == org)
}

internal fun JSONObject.checkBookingParties(workspace: String) {
    val org = planId("vendorOrganizationId")
    check(planId("workspaceId") == workspace)
    optJSONObject("vendorSnapshot")?.planString("id")?.let { check(it == org) }
    optJSONObject("contract")?.let {
        check(it.planId("workspaceId") == workspace && it.planId("bookingId") == planId() &&
            it.planId("vendorOrganizationId") == org)
    }
}

internal fun JSONObject.contractAmount() =
    "${NumberFormat.getNumberInstance(planRo).format(BigDecimal.valueOf(amount(), 2))} ${getString("currency")}"

internal fun WorkspaceFlow.documentTabs(index: Int, fromBudget: Boolean) {
    segmentSelector(listOf("Contracte", "Documente"), index, prominent = true) { choice ->
        if (choice == 0) contracts(fromBudget) else documents(fromBudget)
    }
}

private data class ContractListDraft(val fromBudget: Boolean, val query: String) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        flow.resumeReadOnReturn(this) { flow.contracts(fromBudget, query) }
        return true
    }
}

internal fun WorkspaceFlow.contracts(fromBudget: Boolean = false, query: String = "") {
    if ("contract.read" !in event.capabilities) {
        restricted()
        return
    }
    request(call = {
        val records = (fetch(path("/contracts")) as JSONObject).planItems().onEach {
            it.checkContract(event.id)
        }
        val providers = if ("booking.read" !in event.capabilities) emptyMap() else
            (fetch(path("/bookings")) as JSONObject).planItems().onEach { it.checkBookingParties(event.id) }
                .associateBy { it.planId() }
        records to records.mapNotNull { contract ->
            val id = contract.planId("bookingId")
            val booking = providers[id]
            if (booking != null) check(booking.planId("vendorOrganizationId") == contract.planId("vendorOrganizationId") &&
                booking.getJSONObject("contract").planId() == contract.planId())
            (contract.contractProvider() ?: booking?.vendorTitle())?.let { id to it }
        }.toMap()
    }) { (records, providers) -> contractList(records, providers, query, fromBudget) }
}

private fun WorkspaceFlow.contractList(records: List<JSONObject>, providers: Map<String, String>, query: String,
                                       fromBudget: Boolean) {
    val upload = "Adaugă un document contractual"
    val origin = ContractListDraft(fromBudget, query)
    val addDocument = if (canUploadDocument()) upload to { chooseUpload(null, null, origin) } else null
    sectionPage("Contracte", { if (fromBudget) budget() else more() },
        create = addDocument, createBackground = ui.directoryTint)
    saveForm = { origin }
    val tall = ui.height >= ui.width * 2
    add(directorySearch("Caută un contract", query, fieldHeight = 67) {
        contractList(records, providers, it, fromBudget)
    }.row, if (tall) 28 else 14)
    if ("document.read" in event.capabilities) documentTabs(0, fromBudget)
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) }, ui.px(444), maxOf(1, ui.px(1)), ui.gap(if (tall) 37 else 28))
    val matches = records.filter {
        it.contractLabel().contains(query, ignoreCase = true) ||
            providers[it.planId("bookingId")]?.contains(query, ignoreCase = true) == true
    }
    if (matches.isEmpty()) text(if (query.isBlank()) "Nu am găsit contracte. Contractele apar odată cu rezervările."
        else "Niciun contract nu corespunde căutării.")
    for (record in matches) {
        val total = record.optJSONObject("currentVersion")?.optJSONObject("document")?.optJSONObject("total")
        val amount = total?.takeIf { !it.isNull("amountMinor") && !it.isNull("currency") }?.contractAmount()
        val provider = providers[record.planId("bookingId")]
        val detail = listOfNotNull(record.contractLabel().takeIf { provider != null }, amount).joinToString(" · ")
        contractRow(provider ?: record.contractLabel(), detail, record.getString("status")) {
            budgetContract(record.planId()) { contracts(fromBudget, query) }
        }
    }
    if (addDocument != null) {
        peopleStretch()
        showAddIcon(budgetAction(upload, click = addDocument.second))
    }
}

private fun WorkspaceFlow.contractRow(title: String, detail: String, status: String, open: () -> Unit) {
    val tall = ui.height >= ui.width * 2
    val spaced = tall && ui.width >= ui.minTouch * 8 && activity.resources.configuration.fontScale <= 1.15f
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        isFocusable = true
        minimumHeight = ui.controlHeight(if (tall) 210 else 165)
        setPadding(0, ui.gap(12), 0, ui.gap(12))
        setOnClickListener { open() }
    }
    val side = ui.iconPx(96)
    row.addView(ImageView(activity).apply {
        background = ui.box(ui.directoryTint, radius = 16)
        setImageResource(R.drawable.contract_sheet)
        setColorFilter(ui.ink)
        ui.fitIcon(this, 51, side, side)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, LinearLayout.LayoutParams(side, side).apply { if (spaced) marginStart = ui.gap(16) })
    val lines = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPaddingRelative(ui.gap(if (spaced) 51 else 24), 0, ui.gap(10), 0)
        addView(ui.text(title, 26, 730, true).apply { gravity = Gravity.START })
        if (detail.isNotEmpty()) addView(ui.text(detail, 21, 480, explicitColor = ui.directoryMuted).apply {
            gravity = Gravity.START
        }, LinearLayout.LayoutParams(-1, -2).apply { if (spaced) topMargin = ui.gap(16) })
        addView(budgetStatusLabel(contractStates[status] ?: "Stare indisponibilă",
            status in setOf("IN_REVIEW", "READY_FOR_ACKNOWLEDGEMENT")),
            LinearLayout.LayoutParams(-2, -2).apply { topMargin = ui.gap(if (spaced) 23 else 7) })
    }
    row.addView(lines, LinearLayout.LayoutParams(0, -2, 1f))
    row.addView(ui.art(R.drawable.people_directory_next).apply {
        setColorFilter(ui.ink)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, ui.iconPx(28), ui.iconPx(28))
    add(row, 0)
    directoryDivider()
}

internal fun WorkspaceFlow.budgetContract(id: String) = budgetContract(id) { contracts() }

private data class ContractOverviewData(
    val contract: JSONObject, val booking: JSONObject?, val documents: List<JSONObject>, val currentPdf: Boolean
)

// The list alone cannot distinguish a PDF of an older revision from the current one.
private fun SarbatoApi.hasCurrentPdf(contract: JSONObject, docs: List<JSONObject>): Boolean {
    val version = contract.optJSONObject("currentVersion") ?: return false
    val candidate = docs.singleOrNull { it.state() == "AVAILABLE" } ?: return false
    val workspace = contract.planId("workspaceId")
    val document = try {
        readDocument(workspace, candidate.planId())
    } catch (error: ApiError) {
        if (error.status == 404) return false
        throw error
    }
    if (document.planString("workspaceId") != workspace || document.state() != "AVAILABLE" ||
        document.planString("documentType") != "CONTRACT") return false
    val file = document.planItems("versions").singleOrNull {
        it.planId() == document.planString("currentVersionId")
    } ?: return false
    return file.planString("contentType") == "application/pdf" && document.planItems("links").any {
        it.planString("workspaceId") == workspace && it.planString("resourceType") == "CONTRACT_VERSION" &&
            it.planString("resourceId") == version.planId()
    }
}

internal fun WorkspaceFlow.budgetContract(id: String, returnTo: () -> Unit) {
    if ("contract.read" !in event.capabilities) return restricted()
    val route = path("/contracts/${UUID.fromString(id)}")
    request(call = {
        val contract = fetch(route) as JSONObject
        require(contract.planId() == id)
        contract.checkContract(event.id)
        val booking = if ("booking.read" in event.capabilities)
            (fetch(path("/bookings/${contract.planId("bookingId")}")) as JSONObject).also {
                it.checkBookingParties(event.id)
                check(it.planId() == contract.planId("bookingId") && it.getJSONObject("contract").planId() == id &&
                    it.planId("vendorOrganizationId") == contract.planId("vendorOrganizationId"))
                if (it.getJSONObject("contract").planVersion() != contract.planVersion())
                    throw ApiError("VERSION_CONFLICT", 412)
            } else null
        val docs = if ("document.read" in event.capabilities)
            (fetch("$route/documents") as JSONObject).planItems() else emptyList()
        ContractOverviewData(contract, booking, docs, hasCurrentPdf(contract, docs))
    }, failure = { contractError(id, it) }) { (contract, booking, docs, currentPdf) ->
        val version = contract.optJSONObject("currentVersion")
        val document = version?.optJSONObject("document")
        val options = linkedMapOf<String, () -> Unit>()
        if (version != null) {
            options["Vezi conținutul integral"] = { readTerms(contract, version) }
            options["Istoricul contractului"] = { contractHistory(contract) }
        }
        if ("signature.read" in event.capabilities)
            options["Semnături electronice"] = { contractSignatures(contract) }
        options["Reîncarcă"] = { budgetContract(id, returnTo) }
        val more = "Opțiuni contract"
        sectionPage(booking?.planString("title")?.takeIf { it.length <= 45 } ?: "Contract", returnTo,
            options = more to { selectOption(more, options.keys.toList()) { options.values.elementAt(it).invoke() } })
        contractOverview(contract, booking, contractStates[contract.getString("status")] ?: "Stare indisponibilă",
            currentPdf = currentPdf)
        if (booking == null) contract.contractProvider()?.let { text("Furnizor · $it") }
        contract.planString("agreedVersionId")?.let { agreed ->
            if (version?.planId() != agreed) contract.planItems("versions").singleOrNull { it.planId() == agreed }?.let {
                text("Ambele părți au confirmat versiunea ${it.getInt("versionNumber")}. Versiunea curentă este diferită.")
            }
        }
        contractFiles(contract, docs)
        if (version != null) {
            budgetAction("Vezi conținutul integral", docs.isEmpty()) { readTerms(contract, version) }
            text("Versiunea ${version.getInt("versionNumber")} · ${version.planAt("createdAt")?.officeDate().orEmpty()}")
            budgetAction("Istoricul contractului", false) { contractHistory(contract) }
        } else text("Versiunea curentă nu este disponibilă.")
        if ("signature.read" in event.capabilities) budgetAction("Semnături electronice", false) { contractSignatures(contract) }
        booking?.let {
            budgetCard(it.getString("title"), it.vendorTitle()) { budgetBooking(it.planId()) { budgetContract(id) } }
        }
        (version?.planString("cancellationTerms") ?: document?.planString("cancellation"))?.let { budgetCard("Condiții de anulare", it) }
        if ("payment.read" in event.capabilities && "budget.read" in event.capabilities)
            budgetAction("Scadențele contractului", false) {
                openBudget {
                    val associated = schedules.filter { it.planString("contractId") == id && it.optString("status") != "CANCELLED" }
                    if (associated.isEmpty()) flow.message("Contractul nu are tranșe asociate.")
                    else {
                        flow.sectionPage("Scadențele contractului", { flow.budgetContract(id) })
                        associated.forEach { scheduleCard(it) { flow.budgetContract(id) } }
                    }
                }
            }
        contract.planString("disclaimer")?.let { text(it) }
        if (version != null) contractActions(contract, version)
        documentAttachment("CONTRACT", id)
        if (version != null && peopleCan("contract.export"))
            budgetAction("Exportă contractul PDF", false) {
                commercialFile("$route/exports", body("format" to "pdf", "contractVersionId" to version.planId()), "pdf")
            }
        if (BuildConfig.BUILD_TYPE == "localQa" && "signature.read" in event.capabilities &&
            "signature.sign" in event.capabilities && event.status == "active")
            budgetAction("Semnare simulată", false) { signatureTest(id) }
        budgetAction("Reîncarcă", false) { budgetContract(id) }
    }
}
