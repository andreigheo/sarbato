package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate

// Only existing QA fixtures. Creation routes may call a configured external provider.
private fun JSONObject.testFixture(workspace: String) = planString("provider") == "fake" &&
    planString("workspaceId") == workspace && planAt("expiresAt")?.isAfter(Instant.now()) == true

private fun WorkspaceFlow.simulationPage(title: String, back: () -> Unit) {
    sectionPage(title, back)
    val badge = LinearLayout(activity).apply {
        gravity = Gravity.START
        addView(ui.text("Simulare", 23, 720).apply {
            background = ui.box(if (ui.dark) 0xff54320c.toInt() else 0xfffce9cd.toInt(), radius = 22)
            setTextColor(if (ui.dark) 0xffffdfab.toInt() else 0xff8a4b03.toInt())
            setPadding(ui.gap(18), ui.gap(8), ui.gap(18), ui.gap(8))
        })
    }
    add(badge, 16)
    add(ui.text(event.title, 48, 780, true).apply { gravity = Gravity.START }, 20)
    text(listOfNotNull(event.eventDate?.let { LocalDate.parse(it).planDate() },
        event.location ?: event.eventTypeLabel).joinToString("   ·   "))
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryTint) }, ui.px(444), maxOf(1, ui.px(2)), ui.gap(22))
}

private fun WorkspaceFlow.simulationError(error: Throwable, reload: () -> Unit) {
    if (error is ApiError && error.status == 403) restricted()
    else confirm("Verifică simularea", "Starea nu poate fi confirmată. Reîncarcă datele înainte de a continua.",
        "Reîncarcă", reload)
}

private fun JSONObject.activeEnvelope(workspace: String, contractId: String, versionId: String) =
    testFixture(workspace) && planString("signatureLevel") == "TEST" &&
        planString("contractId") == contractId && planString("contractVersionId") == versionId &&
        planString("status") in setOf("SENT", "VIEWED", "PARTIALLY_SIGNED")

private fun JSONObject.testSigner(workspace: String, user: String) = planItems("signers").singleOrNull {
    it.planString("userId") == user && it.planString("envelopeId") == planId() &&
        it.planString("workspaceId") == workspace && it.planString("partyId") == workspace &&
        it.planString("partyType") == "WEDDING"
}

internal fun WorkspaceFlow.signatureTest(contractId: String) {
    if (BuildConfig.BUILD_TYPE != "localQa" || event.status != "active" ||
        !event.capabilities.containsAll(listOf("signature.read", "signature.sign", "contract.read"))) return
    val workspace = event.id
    val signer = access.identity.userId
    val contractRoute = path("/contracts/$contractId")
    val pending = setOf("PENDING", "SENT", "VIEWED")
    fun SarbatoApi.readContract() = (fetch(contractRoute) as JSONObject).also {
        check(it.planId("workspaceId") == workspace && it.planId() == contractId)
    }
    request<Triple<JSONObject, JSONObject, JSONObject>?>(call = {
        val contract = readContract()
        val versionId = contract.optJSONObject("currentVersion")?.planId() ?: return@request null
        val envelopes = fetch("$contractRoute/signature-envelopes") as JSONArray
        for (i in 0 until envelopes.length()) {
            val row = envelopes.getJSONObject(i)
            if (!row.activeEnvelope(workspace, contractId, versionId)) continue
            val route = path("/signature-envelopes/${row.planId()}")
            val current = fetch(route) as JSONObject
            if (current.planId() != row.planId() || !current.activeEnvelope(workspace, contractId, versionId)) continue
            val party = current.testSigner(workspace, signer) ?: continue
            if (party.planString("status") in pending) return@request Triple(contract, current, party)
        }
        null
    }) { result ->
        if (result == null) {
            message("Nu ai o cerere de semnare simulată activă pentru acest contract.")
            return@request
        }
        val (contract, envelope, party) = result
        val versionId = contract.getJSONObject("currentVersion").planId()
        val route = path("/signature-envelopes/${envelope.planId()}")
        simulationPage("Semnare simulată") { budgetContract(contractId) }
        contractOverview(contract, null, "Fără efect juridic", compact = true)
        button("Verifică documentele contractului", false) { budgetContract(contractId) }
        fun act(action: String) {
            request(call = {
                val latest = readContract()
                val original = fetch(route) as JSONObject
                val current = original.testSigner(workspace, signer)
                require(latest.getJSONObject("currentVersion").planId() == versionId &&
                    latest.planVersion() == contract.planVersion() && original.planId() == envelope.planId() &&
                    original.activeEnvelope(workspace, contractId, versionId) &&
                    original.planVersion() == envelope.planVersion() && current != null &&
                    current.planId() == party.planId() && current.planVersion() == party.planVersion() &&
                    current.planString("status") in pending)
                fetch("$route/fake-actions", "POST", body("signerId" to party.planId(), "action" to action))
                val updated = fetch(route) as JSONObject
                require(updated.planId() == envelope.planId() && updated.testFixture(workspace) &&
                    updated.planString("contractVersionId") == versionId && updated.planString("signatureLevel") == "TEST")
                val signed = requireNotNull(updated.testSigner(workspace, signer))
                require(signed.planId() == party.planId())
                signed.getString("status")
            }, failure = { simulationError(it) { budgetContract(contractId) } }) { status ->
                simulationPage("Semnare simulată") { budgetContract(contractId) }
                text(when (status) {
                    "DECLINED" -> "Refuz simulat înregistrat."
                    "SIGNED" -> "Semnare simulată înregistrată."
                    else -> "Verifică starea semnării."
                }, true)
                text("Fără efect juridic.")
                button("Înapoi la contract") { budgetContract(contractId) }
            }
        }
        button("Simulează semnarea") { act("SIGN") }
        button("Refuză", false) { act("DECLINE") }
    }
}

private fun BudgetSession.availableForTest(schedule: JSONObject, records: List<JSONObject>): Long {
    if (schedule.planString("status") in setOf("CANCELLED", "PAID") ||
        schedule.planString("workspaceId") != workspace || schedule.planString("currency") != currency) return 0
    val reserved = records.filter { it.planString("workspaceId") == workspace &&
        it.planString("paymentScheduleEntryId") == schedule.planId() && it.planString("entryType") == "PAYMENT" &&
        it.planString("status") in setOf("RECORDED", "DISPUTED") }.sumOf { it.amount() }
    return (schedule.remaining() - reserved).coerceAtLeast(0)
}

internal fun BudgetSession.paymentTest(schedule: JSONObject) {
    if (BuildConfig.BUILD_TYPE != "localQa" || !can("payment.read") || !can("payment.write") ||
        !can("online_payment.read") || !can("online_payment.create_checkout")) return
    val line = items.singleOrNull { it.planId() == schedule.planId("budgetItemId") && it.optString("status") != "CANCELLED" }
        ?: return flow.message("Poziția nu mai este disponibilă.")
    val endpoint = flow.path("/payment-checkouts")
    val owner = flow.access.identity.userId
    val available = availableForTest(schedule, payments)
    fun JSONObject.matchesSchedule() = testFixture(workspace) && planString("createdById") == owner &&
        planString("paymentScheduleEntryId") == schedule.planId() && planString("budgetItemId") == line.planId() &&
        planString("currency") == currency && amount() in 1L..available
    fun SarbatoApi.readSchedule() = (fetch(flow.path("/payment-schedules")) as JSONObject).planItems()
        .single { it.planId() == schedule.planId() && it.planString("workspaceId") == workspace &&
            it.planString("currency") == currency && it.planString("budgetItemId") == line.planId() }
    fun paymentsPage() = flow.openBudget { paymentList() }
    flow.request(call = {
        val tests = fetch(endpoint) as JSONArray
        List(tests.length(), tests::getJSONObject).firstOrNull {
            it.matchesSchedule() && it.planString("status") == "OPEN"
        }
    }) { checkout ->
        if (checkout == null) {
            flow.message("Nu ai o sesiune de plată simulată activă pentru această tranșă.")
            return@request
        }
        val route = "$endpoint/${checkout.planId()}"
        val title = listOfNotNull(schedule.getString("name"), booking(line)?.vendorTitle()).joinToString(" · ")
        flow.simulationPage("Plată simulată", ::paymentsPage)
        val ui = flow.ui
        val symbolSize = ui.gap(if (ui.height < ui.px(940)) 124 else 153)
        ui.add(ui.art(R.drawable.workspace_budget).apply {
            setColorFilter(ui.brandColor)
            background = ui.box(ui.directoryTint, radius = 30)
            ui.fitIcon(this, 91, symbolSize)
        }, symbolSize, symbolSize, ui.gap(30))
        flow.add(ui.text(title, 35, 760, true))
        flow.add(ui.text(money(checkout.amount()), 56, 780, true))
        flow.text("Nu se transferă bani. Simularea modifică doar registrul de test.")
        fun simulate(action: String) {
            flow.request(call = {
                val before = readSchedule()
                val records = (fetch(flow.path("/payments")) as JSONObject).planItems()
                val current = fetch(route) as JSONObject
                require(before.planVersion() == schedule.planVersion() && before.remaining() == schedule.remaining() &&
                    current.matchesSchedule() && current.planId() == checkout.planId() &&
                    current.getString("status") == "OPEN" && current.amount() == checkout.amount() &&
                    current.amount() <= availableForTest(before, records) && current.planVersion() == checkout.planVersion())
                fetch("$route/fake-actions", "POST", body("action" to action))
                val updated = fetch(route) as JSONObject
                require(updated.matchesSchedule() && updated.planId() == checkout.planId() && updated.amount() == checkout.amount())
                updated.getString("status") to readSchedule()
            }, failure = { flow.simulationError(it, ::paymentsPage) }) { (status, fresh) ->
                val rest = fresh.remaining()
                val failed = status == "FAILED"
                val paid = status == "COMPLETED" && rest == schedule.remaining() - checkout.amount()
                flow.simulationPage("Plată simulată", ::paymentsPage)
                flow.add(ui.text(when {
                    paid -> "Plată simulată reușită"
                    failed -> "Plată simulată nereușită"
                    else -> "Verifică starea simulării"
                }, 35, 780, true).apply {
                    if (failed) {
                        background = ui.box(if (ui.dark) 0xff592c2a.toInt() else 0xfffce1da.toInt(), radius = 20)
                        setTextColor(if (ui.dark) 0xffffcfc6.toInt() else 0xffa33322.toInt())
                    }
                    setPadding(ui.gap(16), ui.gap(26), ui.gap(16), ui.gap(26))
                }, 26)
                val label = when {
                    fresh.planString("status") == "CANCELLED" -> "Anulată"
                    rest == 0L -> "Achitată"
                    fresh.getLong("paidMinor") > 0L -> "Achitată parțial"
                    else -> "Neplătită"
                }
                flow.card(fresh.getString("name"), "${money(checkout.amount())} · $label")
                flow.text("Rest de plată în mediul de test · ${money(rest)}")
                if (failed && fresh.planVersion() == schedule.planVersion() && rest == schedule.remaining())
                    flow.text("Soldul tranșei a rămas neschimbat.")
                if (failed && rest > 0L && fresh.planString("status") != "CANCELLED") {
                    flow.text("Poți reîncerca într-o altă sesiune de test deschisă.")
                    flow.button("Încearcă din nou") {
                        flow.openBudget {
                            val row = schedules.singleOrNull { it.planId() == schedule.planId() }
                            if (row == null || !can("payment.write") || !can("online_payment.read") ||
                                !can("online_payment.create_checkout")) paymentList() else paymentTest(row)
                        }
                    }
                }
                flow.button("Înapoi la plăți", false, ::paymentsPage)
            }
        }
        flow.button("Simulează plata") { simulate("CAPTURE") }
        flow.button("Simulează eșecul", false) { simulate("FAIL") }
        flow.button("Anulează", false, ::paymentsPage)
    }
}
