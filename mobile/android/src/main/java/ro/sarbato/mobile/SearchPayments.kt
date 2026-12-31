package ro.sarbato.mobile

import org.json.JSONObject
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.UUID

private fun JSONObject.searchMinor(key: String): Long {
    // getLong also accepts fractional numbers and numeric strings by coercion.
    val minor = when (val value = get(key)) {
        is Long -> value
        is Int -> value.toLong()
        else -> error("Invalid payment amount")
    }
    check(minor in 0L..9_007_199_254_740_991L)
    return minor
}

internal data class SearchPayment(val status: String, val outstanding: String?)

/** Match both the status and the amount to the same current ledger entry. */
internal fun SarbatoApi.searchPayments(selection: WorkspaceSummary, rows: List<JSONObject>): Map<String, SearchPayment> {
    if (rows.isEmpty()) return emptyMap()
    val workspaceId = selection.id
    require(UUID.fromString(workspaceId).toString() == workspaceId)
    val base = "/workspaces/$workspaceId"
    val boot = fetch("$base/bootstrap") as JSONObject
    val grants = boot.searchGrants(selection)
    if ("planning.read" !in grants) throw ApiError("", 403)
    if ("budget.read" !in grants || "payment.read" !in grants) return emptyMap()

    val matches = rows.associateBy {
        require(it.planString("type") == "payment_schedule")
        it.planId()
    }
    check(matches.size == rows.size)
    val schedules: List<JSONObject>
    val paidCurrency: String?
    try {
        schedules = (fetch("$base/payment-schedules") as JSONObject).planItems()
        // The plan sets the currency used for posted payments. A supplier's
        // schedule may instead use a newer workspace preference.
        paidCurrency = if (schedules.any { it.planId() in matches && it.searchMinor("paidMinor") > 0 }) {
            val plan = (fetch("$base/budget") as JSONObject).getJSONObject("plan")
            check(plan.planId("workspaceId") == workspaceId)
            plan.getString("currency")
        } else null
    } catch (error: ApiError) {
        // Payment access can be revoked between the membership check and the list read.
        if (error.status == 403) (fetch("$base/bootstrap") as JSONObject).searchGrants(selection)
        throw error
    }
    val format = NumberFormat.getNumberInstance(planRo).apply {
        minimumFractionDigits = 2
        maximumFractionDigits = 2
    }
    val balances = mutableMapOf<String, SearchPayment>()
    val currencyCode = Regex("[A-Z]{3}")
    val seen = mutableSetOf<String>()
    for (schedule in schedules) {
        check(schedule.planId("workspaceId") == workspaceId)
        val id = schedule.planId()
        val match = matches[id] ?: continue
        check(seen.add(id))
        schedule.planId("budgetItemId")
        schedule.planVersion()
        if (schedule.getString("name") != match.getString("title")) continue
        val status = schedule.getString("status")
        val label = checkNotNull(scheduleStates[status])
        // The schedule retains its budget currency even if workspace preferences change.
        val currency = schedule.getString("currency")
        check(currencyCode.matches(currency))
        val amount = schedule.searchMinor("amountMinor")
        val paid = schedule.searchMinor("paidMinor")
        if (paid > 0 && currency != paidCurrency) {
            balances[id] = SearchPayment("Monede diferite. Sold indisponibil.", null)
            continue
        }
        val outstanding = if (status == "PAID" || status == "CANCELLED" || paid >= amount) null
            else "${format.format(BigDecimal.valueOf(amount - paid, 2))} $currency"
        balances[id] = SearchPayment(label, outstanding)
    }
    return balances
}
