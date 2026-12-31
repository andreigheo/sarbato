package ro.sarbato.mobile

import android.net.Uri
import org.json.JSONObject
import java.io.IOException

// Never publish results obtained before a more restrictive membership read.
internal class SearchAccessChanged(val workspace: String, val grants: Set<String>) : IOException()

internal fun JSONObject.searchGrants(selection: WorkspaceSummary): Set<String> {
    check(getJSONObject("workspace").planId() == selection.id)
    val flags = getJSONObject("membership").getJSONArray("capabilities")
    val current = List(flags.length(), flags::getString).toSet()
    if (!current.containsAll(selection.capabilities)) throw SearchAccessChanged(selection.id, current)
    return current
}

internal class WorkspaceSearch(
    val rows: List<JSONObject>,
    val balances: Map<String, SearchPayment>,
    val vendors: Map<String, SearchVendor>,
    val limited: Boolean,
    val documentsUnavailable: Boolean,
)

/** Search does not return vault documents, balances or public profile images.
 * Resolve those once per submitted query and never store them in the draft. */
internal fun SarbatoApi.searchWorkspace(workspace: WorkspaceSummary, query: String): WorkspaceSearch {
    val grants = workspace.capabilities
    if ("planning.read" !in grants) throw ApiError("", 403)
    val term = Uri.encode(query)
    val id = workspace.id
    val matches = (fetch("/workspaces/$id/search?q=$term") as JSONObject).planItems()
    var documentsUnavailable = false
    val documents = if ("document.read" !in grants) emptyList() else try {
        val result = fetch("/documents?workspaceId=$id&search=$term") as JSONObject
        // The authorized list includes documents shared with this workspace.
        // Do not carry versions, grant records, filenames or links into search.
        result.planItems().filter { it.optString("status") != "DELETED" }.map { doc ->
            body("type" to "document", "id" to doc.planId(), "title" to doc.getString("title"),
                "subtitle" to (documentStates[doc.optString("status")] ?: "Verifică starea"))
        }
    } catch (error: IOException) {
        if (error is ApiError && error.status in setOf(401, 423)) throw error
        if (error is ApiError && error.status == 403) {
            // An authorization failure invalidates the earlier search, even if
            // there are no payments to trigger a second membership check.
            (fetch("/workspaces/$id/bootstrap") as JSONObject).searchGrants(workspace)
            throw error
        }
        documentsUnavailable = true
        emptyList()
    }
    val vendors = if ("marketplace.read" in grants)
        searchVendors(matches.filter { it.optString("type") == "vendor" }) else emptyMap()
    val balances = if ("budget.read" in grants && "payment.read" in grants)
        searchPayments(workspace, matches.filter { it.optString("type") == "payment_schedule" }) else emptyMap()
    // The schedules endpoint checks payment.read independently of budget.read.
    // Check both again before returning any financial result to the UI.
    if ("budget.read" in grants && (balances.isNotEmpty() || matches.any { it.optString("type") == "budget_item" }))
        (fetch("/workspaces/$id/bootstrap") as JSONObject).searchGrants(workspace)
    val visible = matches.filter {
        when (it.optString("type")) {
            "payment_schedule" -> it.planId() in balances
            "document" -> false // use only the workspace-scoped vault response
            else -> true
        }
    }
    return WorkspaceSearch(visible + documents, balances, vendors,
        matches.size >= 50 || documents.size >= 100, documentsUnavailable)
}
