package ro.sarbato.mobile

import android.view.View
import android.widget.LinearLayout
import android.widget.Button
import android.widget.Switch
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.temporal.ChronoUnit

private val expenseStates = linkedMapOf("PLANNED" to "Planificată", "INCURRED" to "Angajată",
    "PAID" to "Achitată", "CANCELLED" to "Anulată", "REFUNDED" to "Rambursată")
private val methods = linkedMapOf("BANK_TRANSFER" to "Transfer bancar", "CARD_EXTERNAL" to "Card extern",
    "CASH" to "Numerar", "CHECK" to "Cec", "OTHER" to "Altă metodă")
private val paymentStates = mapOf("RECORDED" to "Înregistrată", "CONFIRMED" to "Confirmată",
    "DISPUTED" to "Contestată", "REVERSED" to "Anulată", "REFUNDED" to "Rambursată")
internal val scheduleStates = mapOf("DUE" to "Scadentă", "PAID" to "Achitată", "UPCOMING" to "De plată",
    "OVERDUE" to "Întârziată", "CANCELLED" to "Anulată", "PARTIALLY_PAID" to "Achitată parțial")

private fun BudgetSession.chooser(label: String, map: Map<String, String>, initial: String): () -> String {
    var value = initial
    lateinit var control: Button
    control = flow.button("$label · ${map[value].orEmpty()}", false) {
        controls.choose(label, map.values.toList()) { index ->
            value = map.keys.elementAt(index)
            control.text = "$label · ${map[value]}"
        }
    }
    return { value }
}

// Plain values only. An unfinished amount (for example "12,") must round-trip as entered.
private class NewExpenseDraft(
    val workspaceId: String, val budgetId: String, val categoryId: String, val itemId: String,
    val currencyCode: String, val amountText: String, val description: String, val date: LocalDate,
    val status: String, val reference: String, val method: String, val notes: String,
    val attach: Boolean, val split: Boolean, val detailsOpen: Boolean
) : WorkspaceDraft {
    // Keep unsaved input only in memory. A retry must read the membership,
    // capabilities, budget and original item again before showing any field.
    override val retryAfterAccessFailure = true

    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || flow.event.id != workspaceId || flow.event.status != "active" ||
            !flow.event.capabilities.containsAll(listOf("budget.read", "expense.read", "expense.write"))) return false
        val draft = this
        flow.page("Cheltuială nouă", { flow.home() })
        flow.retainDuringRestore(draft)
        flow.text("Verifică bugetul pentru a relua completarea cheltuielii.")
        flow.saveForm = { draft }
        fun reload() {
            flow.openBudget {
                val line = items.singleOrNull { it.planId() == itemId }
                if (!can("expense.read") || !can("expense.write") || plan?.planId() != budgetId ||
                    currency != currencyCode || line == null || line.optString("status") == "CANCELLED" ||
                    line.planId("categoryId") != categoryId || categories.none { it.planId() == categoryId }) {
                    overview()
                    flow.message("Poziția de buget sau accesul la cheltuieli s-a schimbat. Verifică bugetul.")
                } else {
                    showExpense(line, null, draft)
                }
            }
        }
        flow.button("Reîncearcă") { reload() }
        reload()
        return true
    }
}

internal fun BudgetSession.expenseForm(line: JSONObject, expense: JSONObject? = null) =
    showExpense(line, expense, null)

private fun BudgetSession.showExpense(line: JSONObject, expense: JSONObject?, draft: NewExpenseDraft?) {
    flow.sectionPage(if (expense == null) "Cheltuială nouă" else "Cheltuială", { item(line) })
    val amount = if (can("expense.write")) sumInput("Sumă", expense?.amount()) else null
    if (amount != null) {
        if (draft != null) {
            amount.setText(draft.amountText)
            amount.setSelection(amount.length())
        }
        flow.ui.style(amount, 42, 760, true, flow.ui.brandColor)
        amount.gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
        val inset = flow.ui.gap(13)
        amount.setPaddingRelative(inset, inset, inset, inset)
        amount.hint = "0,00"
    }
    val roomy = expense == null && flow.ui.height >= flow.ui.px(900) &&
        flow.activity.resources.configuration.fontScale <= 1.15f
    val provider = booking(line)
    val category = categories.firstOrNull { it.planId() == line.planId("categoryId") }
    val showPosition = roomy && category != null && provider == null
    val contextRows = mutableListOf<Pair<View, Int>>()
    val contextSpace = if (roomy) android.widget.Space(flow.activity) else null
    fun contextRow(icon: Int, label: String, value: String, height: Int) {
        val row = attribute(icon, label, value, rowHeight = height)
        if (roomy) contextRows.add(row to row.minimumHeight)
    }
    if (!showPosition) flow.text(line.getString("name"), true)
    if (expense == null && (category != null || provider != null)) {
        if (contextSpace != null) flow.ui.add(contextSpace, 1, flow.ui.gap(if (showPosition) 66 else 20))
        flow.directoryDivider()
        category?.let { contextRow(R.drawable.studio_layers, "Categorie", it.getString("name"), 130) }
        provider?.let { contextRow(R.drawable.plan_task_assignee, "Furnizor", it.vendorTitle(), 119) }
        if (showPosition) contextRow(R.drawable.plan_task_state, "Poziție", line.getString("name"), 119)
    } else if (expense != null) {
        category?.let {
            flow.text("Categorie · ${it.getString("name")}").apply {
                setCompoundDrawablesRelative(flow.ui.setupIcon("category", 32), null, null, null)
                compoundDrawablePadding = flow.ui.gap(12)
            }
        }
        provider?.let { flow.card("Furnizor", it.vendorTitle()) }
    }
    if (expense != null) {
        flow.card(expense.getString("description"), "${money(expense.amount())} · ${expenseStates[expense.getString("status")]}")
        flow.text("Data cheltuielii · " + expense.getString("expenseDate").take(10))
        if (!can("expense.write")) {
            expense.planString("reference")?.let { flow.card("Referință", it) }
            expense.planString("paymentMethodLabel")?.let { flow.card("Metodă de plată", it) }
            expense.planString("notesPrivate")?.let { flow.card("Notițe private", it) }
        }
        flow.documentAttachment("EXPENSE", expense.planId())
    }
    if (amount == null) return
    if (expense == null && category == null && provider == null) flow.directoryDivider()
    fun nextStep(label: String, icon: String, checked: Boolean) = Switch(flow.activity).apply {
        flow.ui.style(this, 22, 530, false, flow.ui.ink)
        flow.ui.styleSwitch(this)
        text = label
        isSingleLine = false
        isChecked = checked
        gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
        setCompoundDrawablesRelative(flow.ui.setupIcon(icon, 32), null, null, null)
        compoundDrawablePadding = if (roomy) flow.ui.px(36) else flow.ui.gap(12)
        if (expense == null) minHeight = flow.ui.controlHeight(if (roomy) 131 else 108)
        flow.add(this, if (expense == null) 0 else 6)
        if (expense == null) flow.directoryDivider()
    }
    fun splitOption() = if (can("payment.write") && can("payment.read"))
        nextStep("Continuă la tranșe", "coins", draft?.split == true) else null
    val splitOnCreate = if (expense == null) splitOption() else null
    val attachment = if (expense == null && flow.canUploadDocument() &&
        flags.containsAll(listOf("document.read", "document.write", "document.upload")))
        nextStep("Atașează un document după salvare", "attachment", draft?.attach == true) else null
    if (attachment != null && splitOnCreate != null) {
        attachment.setOnCheckedChangeListener { _, checked -> if (checked) splitOnCreate.isChecked = false }
        splitOnCreate.setOnCheckedChangeListener { _, checked -> if (checked) attachment.isChecked = false }
    }
    val description = flow.input("Descriere", draft?.description ?: expense?.getString("description").orEmpty(), limit = 1000)
    var day = draft?.date ?: expense?.let { LocalDate.parse(it.getString("expenseDate").take(10)) } ?: controls.today
    lateinit var date: Button
    date = flow.button(day.planDate(), false) {
        controls.pickDate(day) { day = it; date.text = it.planDate() }
    }
    val status = chooser("Stare", expenseStates, draft?.status ?: expense?.getString("status") ?: "PLANNED")
    val installments = if (expense == null) splitOnCreate else splitOption()
    var detailsOpen = draft?.detailsOpen == true
    lateinit var toggleDetails: () -> Unit
    val details = if (expense == null) flow.button("Detalii opționale", false) { toggleDetails() } else null
    val firstDetail = flow.ui.content.childCount
    val reference = flow.input("Referință, opțional", draft?.reference ?: expense?.planString("reference").orEmpty(), limit = 180)
    val method = flow.input("Metodă de plată, opțional", draft?.method ?: expense?.planString("paymentMethodLabel").orEmpty(), limit = 120)
    val notes = flow.input("Notițe private, opțional", draft?.notes ?: expense?.planString("notesPrivate").orEmpty(), limit = 5000)
    if (details != null) {
        val group = (firstDetail until flow.ui.content.childCount).map { flow.ui.content.getChildAt(it) }
        fun expand(open: Boolean) {
            detailsOpen = open
            // Make room for optional inputs without shrinking any touch target.
            contextSpace?.visibility = if (open) View.GONE else View.INVISIBLE
            contextRows.forEach { (row, height) -> row.minimumHeight = if (open) flow.ui.minTouch else height }
            group.forEach { it.visibility = if (open) View.VISIBLE else View.GONE }
            val filled = listOf(reference, method, notes).count { it.text.isNotBlank() }
            details.text = when {
                open -> "Ascunde detaliile"
                filled > 0 -> "Detalii opționale · $filled din 3"
                else -> "Detalii opționale"
            }
            val chevron = flow.ui.inlineIcon(R.drawable.chevron, 22).apply { setTint(details.currentTextColor) }
            details.setCompoundDrawablesRelative(null, null, if (open) null else chevron, null)
        }
        toggleDetails = { expand(!detailsOpen) }
        expand(detailsOpen)
    }
    if (expense == null && plan != null && can("expense.read") && line.optString("status") != "CANCELLED") {
        flow.protectPrivateForm(blockCapture = false)
        flow.saveForm = {
            NewExpenseDraft(workspace, plan.planId(), line.planId("categoryId"), line.planId(), currency,
                amount.text.toString(), description.text.toString(), day, status(), reference.text.toString(),
                method.text.toString(), notes.text.toString(), attachment?.isChecked == true,
                installments?.isChecked == true, detailsOpen)
        }
    }
    if (expense == null) flow.peopleStretch()
    flow.text("Cheltuiala se salvează în registru. Suma angajată din buget și plățile se actualizează separat.")
    flow.button("Salvează") {
        val data = body("amountMinor" to (amount.minor(true) ?: return@button),
            "description" to (description.requiredText() ?: return@button), "expenseDate" to day.toString(),
            "budgetItemId" to line.planId(), "status" to status(), "reference" to reference.clean())
        data.put("paymentMethodLabel", method.clean()).put("notesPrivate", notes.clean())
        val split = installments?.isChecked == true
        val attach = attachment?.isChecked == true
        if (split && attach) {
            flow.message("Alege un singur pas după salvare. Poți reveni la documente și tranșe din poziția de buget.")
            return@button
        }
        save(if (expense == null) "/expenses" else "/expenses/${expense.planId()}", data,
            expense?.planVersion(), if (expense == null) "POST" else "PATCH") { expenseId ->
            val current = items.singleOrNull { it.planId() == line.planId() }
            if (current == null) overview() else if (split) installments(current) else item(current)
            if (attach) flow.chooseUpload("EXPENSE", expenseId)
        }
    }
    if (expense != null) removeRecord("Șterge cheltuiala", expense.getString("description"), "/expenses",
        expense, "expense.write") { current -> current.expenses.any { it.planId() == expense.planId() } }
}

internal fun BudgetSession.paymentList(history: Boolean = false) {
    val create = if (can("payment.write")) "Adaugă plată" to { choosePaymentItem() } else null
    flow.sectionPage("Plăți", { overview() }, create = create, createBackground = flow.ui.brandColor)
    if (flow.ui.height >= flow.ui.px(900)) flow.ui.add(android.widget.Space(flow.activity), 1, flow.ui.gap(31))
    flow.segmentSelector(listOf("De plată", "Înregistrate"), if (history) 1 else 0) { paymentList(it == 1) }
    if (history) {
        amountTitle(requireNotNull(totals).getLong("paidMinor"))
        flow.text("Total confirmat după ajustări")
        if (payments.isEmpty()) flow.text("Nu ai înregistrat plăți.")
        payments.forEach { paymentCard(it) }
    } else {
        val open = schedules.filter { it.getString("status") !in listOf("PAID", "CANCELLED") && it.remaining() > 0 }
        val short = open.size in 1..3 && flow.ui.height >= flow.ui.px(900) &&
            flow.activity.resources.configuration.fontScale <= 1.15f
        if (short) flow.ui.add(android.widget.Space(flow.activity), 1, flow.ui.gap(47))
        amountTitle(open.sumOf { it.remaining() }, prominent = short)
        flow.text("Scadențe rămase · ${open.size}")
        if (short) flow.ui.add(android.widget.Space(flow.activity), 1, flow.ui.gap(104))
        if (open.isNotEmpty()) flow.directoryDivider()
        if (open.isEmpty()) flow.text("Nu ai scadențe restante sau viitoare.")
        open.sortedBy { it.planAt("dueAt") }.forEach { scheduleCard(it, shortList = short) { paymentList() } }
        if (payments.any { it.getString("status") == "RECORDED" })
            flow.budgetCard("Plăți de confirmat", "Verifică registrul înainte de o nouă înregistrare.") { paymentList(true) }
    }
    if (create != null) {
        flow.ui.content.addView(View(flow.activity), LinearLayout.LayoutParams(1, 0, 1f))
        flow.showAddIcon(flow.budgetAction(create.first, click = create.second))
    }
    if (can("budget.export")) flow.budgetAction("Exportă scadențele", false) { flow.budgetExport("payment_schedule") }
}

private fun BudgetSession.choosePaymentItem() {
    val eligible = items.filter { it.getString("status") !in listOf("CANCELLED", "PAID") }
    if (eligible.isEmpty()) flow.message("Adaugă o poziție de buget cu sumă rămasă de plată.")
    else controls.choose("Alege poziția", eligible.map { it.getString("name") }) { index ->
        val selected = eligible[index]
        if (scheduleFor(selected).isNotEmpty()) installments(selected) else paymentForm(selected, null)
    }
}

// Include unscheduled direct payments once, even if a later refund adjusted the balance.
internal fun BudgetSession.directPaid(line: JSONObject) = entries(line).filter {
    it.isNull("paymentScheduleEntryId") && it.getString("status") in listOf("RECORDED", "DISPUTED", "CONFIRMED")
}.sumOf { if (it.getString("entryType") == "PAYMENT") it.amount() else -it.amount() }.coerceAtLeast(0L)

internal fun BudgetSession.installments(line: JSONObject, itemBack: (() -> Unit)? = null) {
    val returnToItem = { item(line, itemBack) }
    flow.sectionPage("Tranșe", returnToItem)
    val current = scheduleFor(line)
    val ui = flow.ui
    // Let short lists use the available height without pushing a long schedule off screen.
    val shortList = current.size in 1..3 && ui.height >= ui.px(900) &&
        flow.activity.resources.configuration.fontScale <= 1.15f
    fun space(weight: Float) = ui.content.addView(android.widget.Space(flow.activity),
        LinearLayout.LayoutParams(1, 0, weight))
    if (shortList) space(.07f)
    amountTitle(line.itemTotal(), prominent = shortList)
    if (shortList) ui.add(android.widget.Space(flow.activity), 1, ui.gap(38))
    flow.text("Total · " + line.getString("name"))
    if (shortList) space(.07f)
    flow.directoryDivider()
    current.forEach { schedule ->
        scheduleCard(schedule, installment = true, shortList = shortList) { installments(line, itemBack) }
    }
    val direct = directPaid(line)
    if (direct > 0) flow.text("Plăți fără tranșă, inclusiv în verificare · ${money(direct)}")
    val rest = line.itemTotal() - current.sumOf { it.amount() } - direct
    if (can("payment.write") && rest > 0 && line.getString("status") !in listOf("PAID", "CANCELLED")) {
        flow.budgetAction("Adaugă tranșă", primary = false) { scheduleForm(line) }.apply {
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            if (shortList) {
                background = android.graphics.drawable.RippleDrawable(
                    android.content.res.ColorStateList.valueOf(ui.directoryTint), null, ui.box(android.graphics.Color.WHITE))
                setPaddingRelative(ui.px(12), paddingTop, paddingEnd, paddingBottom)
                minHeight = ui.controlHeight(130)
                (layoutParams as LinearLayout.LayoutParams).topMargin = 0
            }
            compoundDrawablePadding = if (shortList) ui.px(37) else ui.gap(20)
            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.people_directory_plus, 30).apply {
                setTint(currentTextColor)
            }, null, null, null)
        }
        if (shortList) flow.directoryDivider()
    }
    if (shortList) {
        if (rest == 0L) ui.add(android.widget.Space(flow.activity), 1, ui.gap(21))
        else space(.04f)
    }
    flow.text(when {
        rest == 0L -> "Suma corespunde"
        rest < 0 -> "Depășire · ${money(-rest)}"
        else -> "De repartizat · ${money(rest)}"
    }, true).apply {
        if (rest == 0L) {
            setTextColor(if (ui.dark) 0xff9edb9a.toInt() else 0xff316937.toInt())
            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.rsvp_checked, 36), null, null, null)
            if (shortList) setPaddingRelative(ui.px(5), paddingTop, paddingEnd, paddingBottom)
            compoundDrawablePadding = ui.gap(if (shortList) 42 else 12)
        }
    }
    if (rest == 0L && current.isNotEmpty()) {
        // Each installment is committed individually. Returning must never submit it again.
        space(if (shortList) .83f else 1f)
        flow.budgetAction("Înapoi la poziția de buget", click = returnToItem)
    } else if (shortList) space(.79f)
}

private fun BudgetSession.scheduleStatus(schedule: JSONObject): String {
    val status = schedule.getString("status")
    val due = schedule.planAt("dueAt")
    if (status in setOf("CANCELLED", "PAID") || schedule.remaining() == 0L)
        return scheduleStates[status] ?: "Verifică starea"
    if (status == "OVERDUE" || due?.isBefore(Instant.now()) == true) return "Întârziată"
    if (due?.atZone(zone)?.toLocalDate() == controls.today) return "Astăzi"
    return scheduleStates[status] ?: "Verifică starea"
}

internal fun BudgetSession.scheduleCard(schedule: JSONObject, installment: Boolean = false,
                                        shortList: Boolean = false, back: (() -> Unit)? = null) {
    val day = schedule.planAt("dueAt")?.atZone(zone)?.toLocalDate()
    val state = scheduleStatus(schedule)
    paymentRow(day, schedule.getString("name"), "$state · ${controls.date(schedule.planAt("dueAt"), "yyyy · HH:mm")}",
        if (installment || schedule.remaining() == 0L) schedule.amount() else schedule.remaining(), installment, shortList) {
        val line = items.singleOrNull { it.planId() == schedule.planId("budgetItemId") }
        if (line == null) flow.message("Poziția nu mai este disponibilă.") else scheduleDetail(line, schedule, back)
    }
}

internal fun BudgetSession.scheduleDetail(line: JSONObject, schedule: JSONObject, back: (() -> Unit)? = null) {
    val recorded = entries(line).filter { it.planString("paymentScheduleEntryId") == schedule.planId() }
    val writable = can("payment.write") && schedule.remaining() > 0 &&
        line.getString("status") != "CANCELLED" && schedule.getString("status") !in listOf("CANCELLED", "PAID")
    val edit = if (writable && recorded.isEmpty() && schedule.isNull("sourceContractVersionId") && schedule.getLong("paidMinor") == 0L)
        ({ scheduleForm(line, schedule) }) else null
    flow.sectionPage(schedule.getString("name"), back ?: { installments(line) }, edit)
    val ui = flow.ui
    val roomy = ui.height >= ui.px(900) && flow.activity.resources.configuration.fontScale <= 1.15f
    if (roomy) ui.add(android.widget.Space(flow.activity), 1, ui.gap(47))
    amountTitle(schedule.remaining(), prominent = roomy)
    val waiting = schedule.remaining() > 0 && schedule.getString("status") !in setOf("CANCELLED", "PAID")
    val statusRow = LinearLayout(flow.activity).apply {
        addView(flow.budgetStatusLabel(scheduleStatus(schedule), waiting), -2, -2)
    }
    flow.add(statusRow, 14)
    if (schedule.remaining() != schedule.amount()) {
        flow.text("Total · ${money(schedule.amount())}")
        flow.text("Achitat · ${money(schedule.getLong("paidMinor"))}")
    }
    if (roomy) ui.add(android.widget.Space(flow.activity), 1, ui.gap(30))
    flow.directoryDivider()
    attribute(R.drawable.plan_task_day, "Scadență", controls.date(schedule.planAt("dueAt")), rowHeight = 121)
    booking(line)?.let { attribute(R.drawable.plan_task_assignee, "Furnizor", it.vendorTitle()) }
    categories.firstOrNull { it.planId() == line.planId("categoryId") }?.let {
        attribute(R.drawable.studio_layers, "Categorie", it.getString("name"))
    }
    if (line.getString("name") != schedule.getString("name"))
        attribute(R.drawable.plan_task_state, "Poziție", line.getString("name"))
    if (can("contract.read")) schedule.planString("contractId")?.let { id ->
        flow.budgetAction("Deschide contractul", false) { flow.budgetContract(id) }
    }
    schedule.planString("notes")?.let { flow.text("Notițe", true); flow.text(it) }
    recorded.forEach { paymentCard(it) }
    if (!writable) return
    if (pending(line, schedule) >= schedule.remaining()) {
        flow.text("Plata așteaptă confirmarea. Verifică registrul înainte de o nouă înregistrare.")
        return
    }
    flow.peopleStretch(.49f)
    flow.directoryDivider()
    flow.text("Înregistrezi o plată făcută separat.\nSarbato nu transferă bani.").apply {
        setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info, if (roomy) 41 else 32).apply {
            setTint(ui.directoryMuted)
        }, null, null, null)
        compoundDrawablePadding = if (roomy) ui.px(20) else ui.gap(12)
    }
    flow.peopleStretch(.51f)
    flow.budgetAction("Înregistrează plata") { paymentForm(line, schedule) }
    if (BuildConfig.BUILD_TYPE == "localQa" && can("online_payment.read") && can("online_payment.create_checkout"))
        flow.budgetAction("Simulare de plată", false) { paymentTest(schedule) }
    if (edit != null) removeRecord("Șterge tranșa", schedule.operationName, "/payment-schedules", schedule,
        "payment.write") { current -> current.can("payment.read") &&
            current.payments.none { it.planString("paymentScheduleEntryId") == schedule.planId() } }
}

private fun BudgetSession.scheduleForm(line: JSONObject, existing: JSONObject? = null) {
    flow.page(if (existing == null) "Tranșă nouă" else "Modifică tranșa", { installments(line) }, line.getString("name"))
    val others = scheduleFor(line).filter { it.planId() != existing?.planId() }
    val limit = line.itemTotal() - others.sumOf { it.amount() } - directPaid(line)
    val name = flow.input("Denumire", existing?.getString("name").orEmpty(), limit = 180)
    val amount = sumInput("Sumă", existing?.amount() ?: limit.coerceAtLeast(0))
    val original = existing?.planAt("dueAt")
    val now = Instant.now()
    val noon = now.atZone(zone).toLocalDate().atTime(12, 0).atZone(zone)
    val nextNoon = if (noon.toInstant().isAfter(now)) noon else noon.plusDays(1)
    var due = original ?: line.planAt("dueAt")?.takeIf { it.isAfter(now) } ?: nextNoon.toInstant()
    lateinit var choose: Button
    choose = flow.button("Scadență · ${controls.date(due)}", false) {
        controls.pickInstant(due) { due = it; choose.text = "Scadență · ${controls.date(it)}" }
    }
    if (existing == null) flow.text("La creare, primești un memento în aplicație cu 24 de ore înainte de scadență sau imediat dacă termenul e mai aproape.")
    val note = flow.input("Notițe, opțional", existing?.planString("notes").orEmpty(), limit = 2000)
    flow.button("Salvează") {
        val value = amount.minor(true) ?: return@button
        if (value > limit) {
            amount.error = "Depășești suma rămasă de repartizat."
            return@button
        }
        val payload = body("budgetItemId" to line.planId(), "name" to (name.requiredText() ?: return@button),
            "amountMinor" to value, "currency" to currency, "dueAt" to due.toString(),
            "sequence" to (existing?.getInt("sequence") ?: ((others.maxOfOrNull { it.getInt("sequence") } ?: 0) + 1)),
            "notes" to note.clean())
        if (existing == null) booking(line)?.let { booking ->
            payload.put("bookingId", booking.planId()).put("vendorOrganizationId", booking.planId("vendorOrganizationId"))
            if (can("contract.read")) booking.optJSONObject("contract")?.let { payload.put("contractId", it.planId()) }
        }
        val expected = scheduleFor(line).associate { it.planId() to it.planVersion() }
        save(if (existing == null) "/payment-schedules" else "/payment-schedules/${existing.planId()}", payload,
            existing?.planVersion(), if (existing == null) "POST" else "PATCH", before = { fresh ->
                fresh.items.any { it.planId() == line.planId() && it.planVersion() == line.planVersion() } &&
                    fresh.directPaid(line) == directPaid(line) &&
                    fresh.scheduleFor(line).associate { it.planId() to it.planVersion() } == expected
            }) {
            val current = items.singleOrNull { it.planId() == line.planId() }
            if (current == null) overview() else installments(current)
        }
    }
}

private fun BudgetSession.pending(line: JSONObject, schedule: JSONObject?) = entries(line).filter {
    (schedule == null || it.planString("paymentScheduleEntryId") == schedule.planId()) &&
        it.getString("entryType") == "PAYMENT" && it.getString("status") in listOf("RECORDED", "DISPUTED")
}.sumOf { it.amount() }

internal fun BudgetSession.paymentForm(line: JSONObject, schedule: JSONObject?, existing: JSONObject? = null) {
    val editing = existing != null
    val original = existing?.amount() ?: 0L
    val remaining = line.itemTotal() - line.getLong("paidMinor") - pending(line, null) + original
    val installments = scheduleFor(line)
    val expected = installments.associate { it.planId() to it.planVersion() }
    val available = if (schedule == null) line.itemTotal() - installments.sumOf { it.amount() } - directPaid(line)
        else schedule.remaining() - pending(line, schedule)
    val limit = minOf(remaining, available + original)
    if (limit <= 0) {
        flow.message("Suma este acoperită de plăți confirmate sau în curs de verificare.")
        return
    }
    flow.page(if (editing) "Corectează plata" else "Înregistrează plata",
        { if (existing != null) paymentDetail(existing) else item(line) }, schedule?.getString("name") ?: line.getString("name"))
    flow.text("Înregistrează doar o plată deja efectuată în afara aplicației.")
    val amount = sumInput("Sumă", existing?.amount() ?: limit)
    var paid = existing?.planAt("paidAt") ?: Instant.now().truncatedTo(ChronoUnit.MINUTES)
    lateinit var date: Button
    date = flow.button("Data plății · ${controls.date(paid)}", false) {
        controls.pickInstant(paid) { paid = it; date.text = "Data plății · ${controls.date(it)}" }
    }
    val method = chooser("Metodă", methods, existing?.getString("method") ?: "BANK_TRANSFER")
    val ref = flow.input("Referință, opțional", existing?.planString("reference").orEmpty(), limit = 180)
    val notes = flow.input("Notițe private, opțional", existing?.planString("notesPrivate").orEmpty(), limit = 5000)
    flow.button("Verifică plata") {
        val value = amount.minor(true) ?: return@button
        if (value > limit) {
            amount.error = "Suma disponibilă este ${money(limit)}."
            return@button
        }
        if (paid.isAfter(Instant.now())) {
            flow.message("Data plății nu poate fi în viitor.")
            return@button
        }
        val data = body("budgetItemId" to line.planId(), "amountMinor" to value, "currency" to currency,
            "paidAt" to paid.toString(), "method" to method(), "reference" to ref.clean(), "notesPrivate" to notes.clean())
        schedule?.let { data.put("paymentScheduleEntryId", it.planId()) }
        val previous = entries(line).associate { it.planId() to it.planVersion() }
        val duplicate = entries(line).any { it.planId() != existing?.planId() && it.amount() == value && it.planAt("paidAt")?.atZone(zone)?.toLocalDate() ==
            paid.atZone(zone).toLocalDate() && it.getString("entryType") == "PAYMENT" }
        val title = if (duplicate) "Există o plată similară. Continui?" else if (editing) "Corectezi plata?" else "Înregistrezi plata?"
        val endpoint = if (existing == null) "/payments" else "/payments/${existing.planId()}"
        flow.confirm(title, "${line.getString("name")} · ${money(value)} · ${methods[method()]}\nNu se transferă bani.",
            if (editing) "Salvează" else "Înregistrează") {
            save(endpoint, data, existing?.planVersion(), if (editing) "PATCH" else "POST", before = { fresh ->
                fresh.can("payment.write") && fresh.can("payment.read") &&
                    fresh.items.any { it.planId() == line.planId() && it.planVersion() == line.planVersion() } &&
                    fresh.entries(line).associate { it.planId() to it.planVersion() } == previous &&
                    fresh.scheduleFor(line).associate { it.planId() to it.planVersion() } == expected
            }) { id -> paymentDetail(payments.first { it.planId() == id }) }
        }
    }
}

internal fun BudgetSession.paymentCard(entry: JSONObject) {
    val kind = when (entry.getString("entryType")) {
        "REFUND" -> "Rambursare"
        "REVERSAL" -> "Anulare"
        else -> items.firstOrNull { it.planId() == entry.planId("budgetItemId") }?.getString("name") ?: "Plată"
    }
    flow.budgetCard(kind, "${money(entry.amount())} · ${paymentStates[entry.getString("status")]} · ${controls.date(entry.planAt("paidAt"))}") {
        paymentDetail(entry)
    }
}

internal fun BudgetSession.paymentDetail(entry: JSONObject) {
    val state = entry.getString("status")
    flow.page("Plată directă", { paymentList(true) }, paymentStates[state])
    amountTitle(entry.amount())
    flow.text(controls.date(entry.planAt("paidAt")))
    methods[entry.getString("method")]?.let { flow.text(it) }
    entry.planString("reference")?.let { flow.budgetCard("Referință", it) }
    entry.planString("notesPrivate")?.let { flow.budgetCard("Notițe private", it) }
    val line = items.singleOrNull { it.planId() == entry.planId("budgetItemId") }
    val schedule = line?.let { scheduleFor(it).singleOrNull { row -> row.planId() == entry.planString("paymentScheduleEntryId") } }
    if (line != null) {
        flow.budgetCard("Poziție de buget", line.operationName) { item(line) }
        if (schedule != null) flow.budgetCard("Tranșă", schedule.operationName) {
            scheduleDetail(line, schedule) { paymentDetail(entry) }
        }
        if (can("payment.write") && state == "RECORDED" && entry.getString("entryType") == "PAYMENT" &&
            line.optString("status") != "CANCELLED" && (entry.isNull("paymentScheduleEntryId") || schedule != null))
            flow.budgetAction("Corectează plata", false) { paymentForm(line, schedule, entry) }
    }
    entry.planString("originalPaymentId")?.let { parent ->
        payments.singleOrNull { it.planId() == parent }?.let { original ->
            flow.budgetCard("Plată inițială", money(original.amount())) { paymentDetail(original) }
        }
    }
    val adjustments = payments.filter { it.planString("originalPaymentId") == entry.planId() }
    if (adjustments.isNotEmpty()) {
        flow.text("Ajustări", true)
        adjustments.forEach { paymentCard(it) }
        flow.text("Sold după ajustări · " + money(entry.amount() - adjustments.filter {
            it.optString("status") == "CONFIRMED"
        }.sumOf { it.amount() }))
    }
    if (can("contract.read")) entry.planString("contractId")?.let { id ->
        flow.budgetAction("Deschide contractul", false) { flow.budgetContract(id) }
    }
    val evidence = entry.optJSONArray("evidenceIds")
    if (can("document.read") && evidence != null) for (index in 0 until evidence.length()) {
        val id = evidence.getString(index)
        flow.budgetCard("Dovadă de plată ${index + 1}", "Deschide documentul") { flow.documentDetail(id) }
    }
    flow.documentAttachment("PAYMENT", entry.planId())
    if (state == "RECORDED") flow.text("Plata apare în sold după confirmare.")
    if (!can("payment.confirm") || entry.getString("entryType") != "PAYMENT") return
    val balance = entry.amount() - adjustments.filter { it.getString("status") == "CONFIRMED" }.sumOf { it.amount() }
    val actions = when (state) {
        "RECORDED" -> linkedMapOf("CONFIRM" to "Confirmă plata", "DISPUTE" to "Contestă")
        "DISPUTED" -> linkedMapOf("RESOLVE" to "Rezolvă disputa")
        "CONFIRMED" -> if (balance > 0) linkedMapOf("REFUND" to "Înregistrează rambursarea",
            "REVERSE" to "Anulează înregistrarea").apply { if (adjustments.isEmpty()) put("DISPUTE", "Contestă") } else emptyMap()
        else -> emptyMap()
    }
    if (actions.isEmpty()) return
    val reason = flow.input("Motiv", limit = 2000)
    val refund = if ("REFUND" in actions) sumInput("Sumă rambursată", balance) else null
    actions.entries.forEachIndexed { index, (action, label) ->
        flow.button(label, index == 0 && action == "CONFIRM") {
            val data = body("transition" to action, "reason" to (reason.requiredText() ?: return@button))
            val sum = when (action) {
                "REFUND" -> requireNotNull(refund).minor(true) ?: return@button
                "REVERSE" -> balance
                else -> entry.amount()
            }
            if (action == "REFUND" && sum > balance) {
                refund?.error = "Suma maximă este ${money(balance)}."
                return@button
            }
            if (action in listOf("REFUND", "REVERSE")) data.put("amountMinor", sum)
            flow.confirm(label, "${money(sum)} · Operațiunea actualizează registrul fără transfer de bani.", "Confirmă") {
                save("/payments/${entry.planId()}/transitions", data, entry.planVersion()) { paymentList(true) }
            }
        }
    }
}
