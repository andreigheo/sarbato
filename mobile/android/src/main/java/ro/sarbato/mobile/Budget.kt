package ro.sarbato.mobile

import android.text.InputType
import android.view.Gravity
import android.widget.EditText
import android.widget.LinearLayout
import org.json.JSONObject
import java.math.BigDecimal
import java.text.NumberFormat
import java.time.ZoneId

internal fun WorkspaceFlow.budget() = openBudget { overview() }

internal fun WorkspaceFlow.openBudget(show: BudgetSession.() -> Unit) {
    val workspace = event.id
    request(call = { loadBudget(this@openBudget, workspace) }) { it.show() }
}

internal fun SarbatoApi.loadSearchBudget(flow: WorkspaceFlow, selection: WorkspaceSummary, payment: Boolean): BudgetSession {
    val boot = fetch("/workspaces/${selection.id}/bootstrap") as JSONObject
    val grants = boot.searchGrants(selection)
    if ("planning.read" !in grants || "budget.read" !in grants || (payment && "payment.read" !in grants))
        throw ApiError("", 403)
    return loadBudget(flow, selection.id, boot)
}

private fun SarbatoApi.loadBudget(flow: WorkspaceFlow, workspace: String, bootstrap: JSONObject? = null): BudgetSession {
    val base = "/workspaces/$workspace"
    val boot = bootstrap ?: fetch("$base/bootstrap") as JSONObject
    val current = boot.getJSONObject("workspace")
    require(current.planId() == workspace)
    val flags = boot.getJSONObject("membership").getJSONArray("capabilities")
    val capabilities = List(flags.length(), flags::getString).toSet()
    if ("budget.read" !in capabilities) throw ApiError("", 403)
    val budget = fetch("$base/budget") as JSONObject
    val plan = budget.optJSONObject("plan")
    val currency = (plan ?: current).getString("currency")
    require(currency.matches(Regex("[A-Z]{3}")))
    fun list(suffix: String, capability: String): List<JSONObject> =
        if (capability !in capabilities || plan == null) emptyList()
        else (fetch("$base/$suffix") as JSONObject).planItems()
    val session = BudgetSession(flow, workspace, ZoneId.of(current.getString("timezone")),
        capabilities, current.getString("status") == "active", currency, plan,
        budget.optJSONObject("summary"), budget.planItems("categories"), budget.planItems(),
        list("expenses", "expense.read"), list("payment-schedules", "payment.read"),
        list("payments", "payment.read"), list("bookings", "booking.read"))
    for (record in session.records) {
        require(record.planId("workspaceId") == workspace)
        record.planId()
        record.planVersion()
    }
    require(session.payments.all { it.getString("currency") == currency } &&
        session.schedules.all { it.getString("currency") == currency })
    return session
}

internal fun JSONObject.moneyValue(key: String) = if (isNull(key)) null else getLong(key)
internal fun JSONObject.itemTotal() = moneyValue("committedMinor") ?: moneyValue("quotedMinor") ?: getLong("estimatedMinor")
internal fun JSONObject.amount() = getLong("amountMinor")
internal fun JSONObject.remaining() = (amount() - getLong("paidMinor")).coerceAtLeast(0)
internal fun EditText.clean() = text.toString().trim()

// Keep both decimal separators, including when Romanian amounts are restored
// on an English device. Never let a locale key filter drop the separator.
internal fun WorkspaceFlow.decimalField(label: String, initial: String): EditText =
    input(label, limit = 17).apply {
        keyListener = android.text.method.DigitsKeyListener.getInstance("0123456789.,")
        setRawInputType(InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL)
        setText(initial.replace('.', ','))
        setSelection(length())
    }

internal fun EditText.minorOrNull(positive: Boolean = false): Long? {
    val digits = clean().replace(',', '.')
    if (!Regex("""[0-9]{1,14}(\.[0-9]{1,2})?""").matches(digits)) return null
    val result = BigDecimal(digits).movePointRight(2).longValueExact()
    return result.takeIf { it <= 9007199254740991L && (!positive || it > 0) }
}

internal fun EditText.minor(positive: Boolean = false): Long? {
    minorOrNull(positive)?.let { return it }
    requestFocus()
    error = "Introdu o sumă validă, fără separatori de mii și cu cel mult două zecimale."
    return null
}

internal fun EditText.requiredText(minimum: Int = 2): String? {
    if (clean().length >= minimum) return clean()
    requestFocus()
    error = "Introdu cel puțin $minimum caractere."
    return null
}

internal class BudgetSession(
    val flow: WorkspaceFlow,
    val workspace: String,
    val zone: ZoneId,
    val flags: Set<String>,
    private val active: Boolean,
    val currency: String,
    val plan: JSONObject?,
    val totals: JSONObject?,
    val categories: List<JSONObject>,
    val items: List<JSONObject>,
    val expenses: List<JSONObject>,
    val schedules: List<JSONObject>,
    val payments: List<JSONObject>,
    val bookings: List<JSONObject>
) {
    val records get() = listOfNotNull(plan) + categories + items + expenses + schedules + payments + bookings
    private val format = NumberFormat.getNumberInstance(planRo).apply {
        minimumFractionDigits = 2
        maximumFractionDigits = 2
    }
    val controls = PlanSession(flow, workspace, zone, null, flags, active)
    fun can(capability: String) = capability in flags && (capability.endsWith(".read") ||
        (active && plan?.optString("status") !in setOf("LOCKED", "ARCHIVED")))
    fun money(minor: Long) = "${format.format(BigDecimal.valueOf(minor, 2))} $currency"
    fun sumInput(label: String, value: Long? = null) = flow.decimalField("$label ($currency)",
        value?.let { BigDecimal.valueOf(it, 2).toPlainString() }.orEmpty())
    fun amountTitle(value: Long, prominent: Boolean = false) = flow.add(flow.ui.text(money(value), 48, 780, true).apply {
        if (prominent && paint.measureText(text.toString()) * flow.ui.fontPx(66) / textSize <= flow.ui.px(444))
            flow.ui.style(this, 66, 780, true, flow.ui.brandColor)
        gravity = Gravity.START
    })
    fun booking(item: JSONObject): JSONObject? {
        val chain = item.planString("sourceChainKey") ?: return null
        return bookings.singleOrNull { "offer:${it.getString("offerId")}" == chain }
    }
    fun scheduleFor(item: JSONObject) = schedules.filter { it.planId("budgetItemId") == item.planId() &&
        it.getString("status") != "CANCELLED" }
    fun entries(item: JSONObject) = payments.filter { it.planId("budgetItemId") == item.planId() }

    /** Reconcile from the same workspace before showing any result or retiring the request key. */
    fun save(suffix: String, data: JSONObject, version: Int? = null, method: String = "POST",
             before: ((BudgetSession) -> Boolean)? = null,
             estimateMinor: Long? = null,
             done: BudgetSession.(String) -> Unit = { overview() }) {
        val endpoint = flow.path(suffix)
        val keyed = method == "PUT" || (method == "POST" && !suffix.endsWith("/transitions"))
        val intent = if (keyed) EventEntryIntent(flow.activity, flow.access.identity.userId,
            "$endpoint/${version ?: 0}", data) else null
        flow.request(call = {
            if (before != null && !before(loadBudget(flow, workspace))) throw ApiError("VERSION_CONFLICT", 412)
            val creatingPlan = suffix == "/budget" && method == "PUT" && version == null
            if (creatingPlan) verifyBudgetCreation(this@BudgetSession, estimateMinor)
            val result = fetch(endpoint, method, if (method == "DELETE") null else data, version, intent?.key()) as JSONObject
            val id = (result.optJSONObject("adjustment") ?: result).planId()
            val fresh = loadBudget(flow, workspace)
            if (method == "DELETE") {
                check(result.getBoolean("deleted") && endpoint.endsWith("/$id") &&
                    result.planVersion() > requireNotNull(version) && fresh.records.none { it.planId() == id })
            } else check(fresh.records.any { it.planId() == id })
            if (creatingPlan && (fresh.currency != currency ||
                fresh.plan?.planId() != id || fresh.totals?.moneyValue("targetTotalMinor") != data.getLong("targetTotalMinor")))
                throw BudgetDifference("Bugetul salvat are altă sumă sau altă monedă. Verifică bugetul actual înainte de orice modificare.")
            intent?.complete()
            fresh to id
        }, failure = { error ->
            when {
                error is BudgetDifference -> flow.confirm("Verifică bugetul", error.detail, "Reîncarcă") { flow.budget() }
                error is ApiError && error.status == 403 -> flow.restricted()
                error is ApiError && error.status in listOf(400, 422, 429) -> flow.message(error.explanation)
                else -> flow.confirm("Verifică bugetul",
                    "Rezultatul nu poate fi confirmat sau datele au fost modificate. Verifică ultima versiune înainte de a continua. Reîncărcarea înlocuiește modificările locale.",
                    "Reîncarcă") { flow.budget() }
            }
        }) { (fresh, id) -> fresh.done(id) }
    }
}

internal fun BudgetSession.removeRecord(label: String, title: String, route: String, row: JSONObject,
                                       grant: String, allowed: (BudgetSession) -> Boolean) {
    if (!can(grant) || !allowed(this)) return
    flow.button(label, false) {
        flow.confirm(label, "$title\nÎnregistrarea va fi eliminată din buget. Nu se transferă bani.", "Șterge") {
            save("$route/${row.planId()}", JSONObject(), row.planVersion(), "DELETE", before = { current ->
                current.can(grant) && current.records.any {
                    it.planId() == row.planId() && it.planVersion() == row.planVersion()
                } && allowed(current)
            })
        }
    }
}

internal fun BudgetSession.overview() {
    // Keep the first category action explicit in the empty state. Later, the
    // header offers an expense only when its picker has a usable position.
    val populated = plan != null && totals != null && categories.isNotEmpty()
    val addExpense = populated && can("expense.read") && can("expense.write") &&
        categories.any { categoryItems(it).isNotEmpty() }
    val addCategory = populated && can("budget.write")
    val create: Pair<String, () -> Unit>? = when {
        addExpense -> "Adaugă o cheltuială" to { chooseExpenseItem() }
        addCategory -> "Adaugă o categorie" to { editCategory(null) }
        else -> null
    }
    budgetHeading(create)
    val tabs = mutableListOf("Buget")
    if (can("payment.read") && plan != null) tabs.add("Plăți")
    if (can("contract.read") || can("document.read")) tabs.add("Acte")
    if (tabs.size > 1) flow.segmentSelector(tabs) { index ->
        when (tabs[index]) {
            "Plăți" -> paymentList()
            "Acte" -> flow.budgetFiles()
        }
    }
    if (plan == null || totals == null) {
        flow.text("Acest eveniment nu are încă un buget.")
        if (can("budget.write")) flow.budgetAction("Stabilește bugetul") { editTotal() }
        if (canEstimate()) offerEstimate()
        return
    }
    flow.add(flow.ui.text("Buget total", 22, 680).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, 13)
    val target = totals.getLong("targetTotalMinor")
    val paid = totals.getLong("paidMinor")
    val remaining = totals.getLong("remainingMinor")
    val available = target - totals.getLong("allocatedMinor")
    flow.add(flow.ui.text(money(target), if (tallOverview) 59 else 48, 780, true).apply { gravity = Gravity.START }, 4)
    budgetBar(target, paid, totals.getLong("outstandingMinor"), available)
    if (available < 0) flow.text("Alocări peste buget · ${money(-available)}", true)
    if (remaining < 0) flow.text("Depășire · ${money(-remaining)}", true)
    budgetRule(16)
    flow.add(flow.ui.text("CATEGORII", 18, 730, explicitColor = flow.ui.directoryMuted).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
        letterSpacing = .11f
    }, 16)
    if (categories.isEmpty()) {
        flow.text("Împarte bugetul în categorii pentru a urmări costurile.")
        if (can("budget.write")) flow.budgetAction("Adaugă o categorie") { editCategory(null) }
    }
    for (entry in categories) {
        val allocated = entry.getLong("allocatedMinor")
        val lines = categoryItems(entry)
        val cost = lines.sumOf { it.itemTotal() }
        val description = when {
            cost > allocated -> "Depășire · ${money(cost - allocated)}"
            lines.isNotEmpty() -> "Cost · ${money(cost)}"
            else -> null
        }
        categoryRow(entry.getString("name"), description, allocated) { category(entry) }
    }
    if (items.isNotEmpty()) {
        flow.budgetCard("Estimare și angajamente", listOf("Estimat" to "estimatedMinor", "Ofertat" to "quotedMinor",
            "Angajat" to "committedMinor", "Prognoză" to "forecastMinor").joinToString("\n") { (label, key) ->
            "$label · ${money(totals.getLong(key))}"
        })
    }
    if (can("budget.write")) flow.budgetAction("Ajustează bugetul", false) { editTotal() }
    if (addExpense && addCategory) flow.budgetAction("Adaugă o categorie") { editCategory(null) }
    if (can("budget.export")) flow.budgetAction("Exportă bugetul", false) { flow.budgetExport("budget") }
}

private class BudgetDifference(val detail: String) : IllegalStateException(detail)

private fun BudgetSession.canEstimate() = plan == null && totals == null && can("budget.write") &&
    can("planning.read") && can("workspace.update")

// The dashboard falls back to the onboarding projection only while no plan exists.
// Check the exact source amount too. Its decimal string can lose precision in the projection.
private fun SarbatoApi.readBudgetEstimate(session: BudgetSession): Long? {
    if (!session.canEstimate()) return null
    val base = "/workspaces/${session.workspace}"
    val commercial = (fetch("$base/dashboard") as JSONObject).getJSONObject("commercial")
    val projection = commercial.getJSONObject("budget")
    if (projection.getBoolean("configured")) throw BudgetDifference("Există deja un buget. Reîncarcă pentru a-l vedea.")
    val projected = projection.getLong("targetTotalMinor")
    if (projected <= 0L) return null
    val draft = readSetup(base, session.workspace)
    if (draft.getString("status") != "ready") return null
    val source = draft.getJSONObject("budget")
    if (!source.optBoolean("confirmed")) return null
    val currency = source.optString("currency")
    if (currency != session.currency || commercial.getString("currency") != session.currency) {
        throw BudgetDifference("Moneda estimării diferă de moneda evenimentului (${session.currency}). Introdu suma manual în ${session.currency}. Nu se face conversie automată.")
    }
    val raw = source.optString(if (source.isNull("budget")) "amount" else "budget").trim()
    val exact = raw.takeIf { Regex("""[0-9]{1,14}([.,][0-9]{1,2})?""").matches(it) }
        ?.let { BigDecimal(it.replace(',', '.')).movePointRight(2).longValueExact() }
    if (exact != projected || projected > 9007199254740991L)
        throw BudgetDifference("Suma din configurare nu poate fi confirmată în sumarul evenimentului. Verifică estimarea și introdu suma manual.")
    return projected
}

private fun SarbatoApi.verifyBudgetCreation(session: BudgetSession, estimateMinor: Long?) {
    val current = loadBudget(session.flow, session.workspace)
    if (current.plan != null) throw BudgetDifference("Există deja un buget. Reîncarcă pentru a-l vedea.")
    if (!current.can("budget.write")) throw ApiError("", 403)
    fun checkCurrency(value: String) {
        if (value != session.currency)
            throw BudgetDifference("Moneda evenimentului s-a schimbat. Reîncarcă bugetul și verifică suma în moneda actuală.")
    }
    checkCurrency(current.currency)
    if (estimateMinor != null) {
        if (!current.canEstimate()) throw ApiError("", 403)
        if (readBudgetEstimate(current) != estimateMinor)
            throw BudgetDifference("Estimarea s-a schimbat. Verifică ultima sumă înainte de a continua.")
    }
    // PUT /budget takes the currency from the workspace, never from the request body.
    val bootstrap = fetch("/workspaces/${session.workspace}/bootstrap") as JSONObject
    val latest = bootstrap.getJSONObject("workspace")
    require(latest.planId() == session.workspace)
    val grants = bootstrap.getJSONObject("membership").getJSONArray("capabilities")
    val required = if (estimateMinor == null) setOf("budget.read", "budget.write")
        else setOf("budget.read", "budget.write", "planning.read", "workspace.update")
    if (latest.getString("status") != "active" || !List(grants.length(), grants::getString).containsAll(required))
        throw ApiError("", 403)
    checkCurrency(latest.getString("currency"))
}

private fun BudgetSession.offerEstimate() {
    val session = this
    flow.request(inlineProgress = true, call = { readBudgetEstimate(session) }, failure = { error ->
        if (error is BudgetDifference) flow.text(error.detail)
        else flow.text("Estimarea din configurare nu este disponibilă acum. Poți introduce suma manual.")
    }) { amount ->
        if (amount != null) {
            flow.text("Estimarea din configurare", true)
            flow.text(money(amount))
            flow.button("Preia estimarea", false) {
                flow.request(call = { verifyBudgetCreation(session, amount) }, failure = { error ->
                    when {
                        error is BudgetDifference -> flow.confirm("Verifică bugetul", error.detail, "Reîncarcă") { flow.budget() }
                        error is ApiError && error.status == 403 -> flow.restricted()
                        else -> flow.message("Estimarea nu a putut fi verificată. Încearcă din nou.")
                    }
                }) { editTotal(amount) }
            }
        }
    }
}

private fun BudgetSession.editTotal(estimateMinor: Long? = null) {
    flow.page("Bugetul evenimentului", { overview() }, flow.event.title)
    val name = flow.input("Denumire", plan?.getString("name") ?: "Bugetul evenimentului", limit = 180)
    val total = sumInput("Buget total", totals?.getLong("targetTotalMinor") ?: estimateMinor)
    if (estimateMinor != null) flow.text("Am preluat estimarea din configurare. Poți modifica suma înainte de salvare.")
    val reserve = flow.input("Rezervă (%)", (plan?.getInt("contingencyPercent") ?: 0).toString(),
        InputType.TYPE_CLASS_NUMBER, 3)
    flow.button("Salvează") {
        val label = name.requiredText() ?: return@button
        val target = total.minor() ?: return@button
        val percent = reserve.clean().toIntOrNull()
        if (percent == null || percent !in 0..100) {
            reserve.error = "Alege o valoare între 0 și 100."
            return@button
        }
        flow.confirm("Salvezi bugetul?", "$label · ${money(target)}", "Salvează") {
            save("/budget", body("name" to label, "targetTotalMinor" to target,
                "contingencyPercent" to percent, "status" to (plan?.getString("status") ?: "ACTIVE")),
                plan?.planVersion(), "PUT", estimateMinor = estimateMinor)
        }
    }
}

private fun BudgetSession.categoryItems(entry: JSONObject) =
    items.filter { it.planId("categoryId") == entry.planId() && it.getString("status") != "CANCELLED" }

internal fun BudgetSession.category(entry: JSONObject) {
    flow.sectionPage(entry.getString("name"), { overview() })
    val lines = categoryItems(entry)
    val sum = lines.sumOf { it.itemTotal() }
    val allocation = entry.getLong("allocatedMinor")
    val allocated = "Din ${money(allocation)} alocați"
    val ui = flow.ui
    val spentLabel = ui.text(money(sum), 48, 780, true).apply { gravity = Gravity.START }
    val limitLabel = ui.text(allocated, 22, 450).apply { gravity = Gravity.START }
    val inline = spentLabel.paint.measureText(spentLabel.text.toString()) +
        limitLabel.paint.measureText(allocated) + ui.gap(16) <= ui.px(444)
    flow.add(LinearLayout(flow.activity).apply {
        orientation = if (inline) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
        addView(spentLabel, -2, -2)
        addView(limitLabel, LinearLayout.LayoutParams(-2, -2).apply {
            if (inline) marginStart = ui.gap(12) else topMargin = ui.gap(4)
        })
    })
    budgetBar(allocation, sum)
    if (sum > allocation) {
        val difference = sum - allocation
        flow.text("Depășire de ${money(difference)}", true).apply {
            setTextColor(if (flow.ui.dark) 0xffffb3a5.toInt() else 0xffa2311e.toInt())
        }
        val available = requireNotNull(totals).getLong("targetTotalMinor") - totals.getLong("allocatedMinor")
        flow.text("Suma nealocată · ${money(available.coerceAtLeast(0))}")
        if (difference > available) flow.text("Fondurile nealocate nu acoperă întreaga depășire.")
        if (difference <= available && can("budget.write")) flow.budgetAction("Ajustează din suma nealocată") {
            flow.confirmAtBottom("Ajustezi bugetul?", "Aloci încă ${money(difference)} categoriei ${entry.getString("name")}.",
                "Mută ${money(difference)}") {
                save("/budget/categories/${entry.planId()}", body("allocatedMinor" to sum),
                    entry.planVersion(), "PATCH", before = { fresh ->
                        val current = fresh.totals
                        current != null && current.getLong("targetTotalMinor") - current.getLong("allocatedMinor") >= difference &&
                            fresh.categoryItems(entry).sumOf { it.itemTotal() } == sum
                    })
            }
        }
    }
    if (can("budget.write")) flow.budgetAction("Modifică alocarea", false) { editCategory(entry) }
    for (line in lines) flow.budgetCard(line.getString("name"), money(line.itemTotal())) { item(line) }
    if (can("budget.write")) flow.budgetAction("Adaugă o poziție") { editItem(entry) }
    removeRecord("Șterge categoria", entry.getString("name"), "/budget/categories", entry, "budget.write") { current ->
        current.items.none { it.planString("categoryId") == entry.planId() } &&
            current.categories.none { it.planString("parentCategoryId") == entry.planId() }
    }
}

private fun BudgetSession.editCategory(existing: JSONObject?) {
    flow.page(if (existing == null) "Categorie nouă" else "Ajustează categoria", { overview() })
    val label = flow.input("Denumire", existing?.getString("name").orEmpty(), limit = 180)
    val allocation = sumInput("Sumă alocată", existing?.getLong("allocatedMinor"))
    flow.button("Salvează") {
        val name = label.requiredText() ?: return@button
        val value = allocation.minor() ?: return@button
        val payload = body("name" to name, "allocatedMinor" to value)
        val total = requireNotNull(totals)
        val rest = total.getLong("targetTotalMinor") - total.getLong("allocatedMinor") +
            (existing?.getLong("allocatedMinor") ?: 0L) - value
        val impact = if (rest < 0) "Depășire după alocare · ${money(-rest)}" else "Rămân nealocați · ${money(rest)}"
        flow.confirm("Confirmă alocarea", "$name · ${money(value)}\n$impact", "Salvează") {
            if (existing == null) save("/budget/categories", payload.put("position", categories.size))
            else save("/budget/categories/${existing.planId()}", payload, existing.planVersion(), "PATCH")
        }
    }
}

private fun BudgetSession.editItem(category: JSONObject, existing: JSONObject? = null) {
    flow.page(if (existing == null) "Poziție nouă" else "Modifică poziția", { category(category) }, category.getString("name"))
    val name = flow.input("Denumire", existing?.getString("name").orEmpty(), limit = 180)
    val estimate = sumInput("Cost estimat", existing?.getLong("estimatedMinor"))
    val quote = sumInput("Ofertă, opțional", existing?.moneyValue("quotedMinor"))
    val commitment = sumInput("Sumă angajată, opțional", existing?.moneyValue("committedMinor"))
    val details = flow.officeNote("Descriere, opțional", existing?.planString("description").orEmpty(), 10000)
    var due = existing?.planAt("dueAt")
    fun dueLabel() = "Scadență estimată · " + controls.date(due)
    lateinit var date: android.widget.Button
    date = flow.button(dueLabel(), false) {
        controls.pickInstant(due) { due = it; date.text = dueLabel() }
    }
    flow.button("Elimină scadența estimată", false) { due = null; date.text = dueLabel() }
    val group = if (existing != null && categories.size > 1)
        flow.peopleChoice("Categorie", categories.map { it.operationName }, categories.indexOfFirst { it.planId() == category.planId() })
        else null
    flow.button("Salvează") {
        val target = group?.let { categories[it.selectedItemPosition] } ?: category
        val data = body("categoryId" to target.planId(), "name" to (name.requiredText() ?: return@button),
            "description" to details.officeNullable(), "dueAt" to (due?.toString() ?: JSONObject.NULL),
            "estimatedMinor" to (estimate.minor() ?: return@button))
        for ((key, field) in listOf("quotedMinor" to quote, "committedMinor" to commitment))
            data.put(key, if (field.clean().isBlank()) JSONObject.NULL else field.minor() ?: return@button)
        val cost = data.itemTotal()
        val reserved = existing?.let { line -> scheduleFor(line).sumOf { it.amount() } + directPaid(line) } ?: 0L
        if (cost < reserved || cost < (existing?.getLong("paidMinor") ?: 0L))
            return@button flow.message("Costul nu poate coborî sub tranșele și plățile existente. Verifică mai întâi registrul.")
        val projected = categoryItems(target).filter { it.planId() != existing?.planId() }.sumOf { it.itemTotal() } + cost
        val extra = projected - target.getLong("allocatedMinor")
        fun submit() {
            if (existing == null) save("/budget/items", data) { id -> item(items.first { it.planId() == id }) }
            else save("/budget/items/${existing.planId()}", data, existing.planVersion(), "PATCH", before = { fresh ->
                fresh.can("budget.write") && fresh.categories.any { it.planId() == target.planId() && it.planVersion() == target.planVersion() } &&
                    fresh.scheduleFor(existing).sumOf { it.amount() } + fresh.directPaid(existing) == reserved
            })
        }
        if (extra > 0 || target.planId() != category.planId()) {
            val warning = if (extra > 0) "Depășire · ${money(extra)}" else "Alocarea categoriei rămâne neschimbată."
            flow.confirm("Confirmă poziția", "${target.operationName} · ${money(cost)}\n$warning", "Salvează") { submit() }
        } else submit()
    }
}

internal fun BudgetSession.item(line: JSONObject, back: (() -> Unit)? = null) {
    val group = categories.firstOrNull { it.planId() == line.planId("categoryId") }
    flow.page(line.getString("name"), back ?: { if (group == null) overview() else category(group) }, group?.getString("name"))
    amountTitle(line.itemTotal())
    for ((label, key) in listOf("Estimat" to "estimatedMinor", "Ofertat" to "quotedMinor",
        "Angajat" to "committedMinor", "Achitat" to "paidMinor")) {
        line.moneyValue(key)?.let { flow.text("$label · ${money(it)}") }
    }
    val linked = booking(line)
    line.planString("description")?.let { flow.text(it) }
    line.planAt("dueAt")?.let { flow.text("Scadență estimată · " + controls.date(it)) }
    linked?.let { row -> flow.budgetCard("Rezervare", row.getString("title")) {
        flow.budgetBooking(row.planId()) { flow.openBudget { items.find { it.planId() == line.planId() }?.let { item(it) } ?: overview() } }
    } }
    if (group != null && line.getString("sourceType") == "MANUAL" && can("budget.write"))
        flow.budgetAction("Modifică poziția", false) { editItem(group, line) }
    if (can("expense.read")) {
        flow.text("Cheltuieli", true)
        for (expense in expenses.filter { it.planId("budgetItemId") == line.planId() }) {
            flow.budgetCard(expense.getString("description"), "${money(expense.amount())} · ${expense.getString("expenseDate").take(10)}") {
                expenseForm(line, expense)
            }
        }
        if (can("expense.write")) flow.budgetAction("Adaugă o cheltuială", false) { expenseForm(line) }
    }
    if (can("payment.read")) {
        flow.budgetAction("Tranșe", false) { installments(line, itemBack = back) }
        entries(line).forEach { paymentCard(it) }
        if (can("payment.write") && scheduleFor(line).isEmpty()) flow.budgetAction("Înregistrează o plată") { paymentForm(line, null) }
    }
    if (line.optString("sourceType") == "MANUAL") {
        removeRecord("Șterge poziția", line.operationName, "/budget/items", line, "budget.write") { fresh ->
            fresh.can("expense.read") && fresh.can("payment.read") && fresh.entries(line).isEmpty() &&
                fresh.schedules.none { it.planString("budgetItemId") == line.planId() } &&
                fresh.expenses.none { it.planString("budgetItemId") == line.planId() }
        }
    }
}
