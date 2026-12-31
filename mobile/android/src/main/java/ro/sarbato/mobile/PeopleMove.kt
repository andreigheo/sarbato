package ro.sarbato.mobile

import android.net.Uri
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException

// Preserve what was on screen at selection time, even across filters, pages and draft recovery.
internal data class SelectedGuest(val id: String, val workspace: String, val household: String, val version: Int)

internal fun JSONObject.selectedGuest() =
    SelectedGuest(planId(), planId("workspaceId"), planId("householdId"), planVersion())

internal class SelectionChanged : Exception()

internal fun WorkspaceFlow.selectionChanged() {
    confirm("Selecția s-a schimbat",
        "O persoană sau grupul de destinație s-a schimbat. Verifică lista actualizată și selectează din nou.",
        "Revino la listă") { people() }
}

private fun unchanged(condition: Boolean) {
    if (!condition) throw SelectionChanged()
}

// Nest accepts no guestIds filter on GET /guests. Read only until all selected IDs are found,
// in immutable creation order, keeping no contact details and never querying each guest separately.
private fun SarbatoApi.readSelected(workspace: String, selected: List<SelectedGuest>): List<SelectedGuest> {
    val wanted = selected.map { it.id }.toSet()
    unchanged(selected.size in 1..500 && wanted.size == selected.size && selected.all { it.workspace == workspace })
    val found = mutableMapOf<String, SelectedGuest>()
    val cursors = mutableSetOf<String>()
    var endpoint = "/workspaces/$workspace/guests?limit=100&sort=created_at"
    val first = endpoint
    while (true) {
        val page = fetch(endpoint) as JSONObject
        for (row in page.peopleItems()) {
            if (row.planId() !in wanted) continue
            val guest = row.selectedGuest()
            unchanged(guest.workspace == workspace && row.getString("status") == "active" && guest.id !in found)
            found[guest.id] = guest
        }
        if (found.size == wanted.size) return selected.map { found.getValue(it.id) }
        val cursor = page.planString("nextCursor") ?: throw SelectionChanged()
        unchanged(cursors.add(cursor))
        endpoint = first + "&cursor=" + Uri.encode(cursor)
    }
}

private fun SarbatoApi.destination(workspace: String, id: String, name: String, version: Int? = null): JSONObject {
    val row = fetch("/workspaces/$workspace/households/" + Uri.encode(id)) as JSONObject
    unchanged(row.planId("workspaceId") == workspace && row.planId() == id && row.isNull("deletedAt") &&
        row.getString("name") == name && (version == null || row.planVersion() == version))
    return row
}

private fun List<SelectedGuest>.atDestination(id: String) = map {
    if (it.household == id) it else it.copy(household = id, version = it.version + 1)
}

private fun JSONObject.includesSelection(expected: List<SelectedGuest>): Boolean {
    val members = peopleItems("guests").filter { it.getString("status") == "active" }
        .map { it.selectedGuest() }.toSet()
    return members.containsAll(expected)
}

// A completed move may have lost its response. A matching pending intent and an exact
// post-state permit navigation without creating a second household or repeating the move.
internal fun SarbatoApi.checkBeforeGroupCreation(workspace: String, selected: List<SelectedGuest>,
                                                 name: String, pending: Boolean): String? {
    val current = readSelected(workspace, selected)
    if (current == selected) return null
    val id = current.first().household
    unchanged(pending && current == selected.atDestination(id) && selected.none { it.household == id })
    unchanged(destination(workspace, id, name).includesSelection(current))
    return id
}

internal fun List<SelectedGuest>.moveCommand(target: String) = body("command" to "MOVE_TO_HOUSEHOLD",
    "guestIds" to JSONArray(filterNot { it.household == target }.map { it.id }), "householdId" to target)

// The bulk endpoint has no If-Match. Check both snapshots immediately before writing,
// then verify the actual membership and version increments independently of the POST result.
internal fun SarbatoApi.transferParticipants(workspace: String, selected: List<SelectedGuest>,
                                            target: JSONObject, pending: Boolean, key: () -> String) {
    val id = target.planId()
    val name = target.getString("name")
    unchanged(target.planId("workspaceId") == workspace && target.isNull("deletedAt"))
    val version = target.planVersion()
    val current = readSelected(workspace, selected)
    val expected = selected.atDestination(id)
    unchanged(current == selected || (pending && current == expected))
    val group = destination(workspace, id, name, version)
    if (current == expected) {
        unchanged(group.includesSelection(expected))
        return
    }
    val members = group.peopleItems("guests").associateBy { it.planId() }
    for (guest in selected) {
        val row = members[guest.id]
        if (guest.household == id) unchanged(row != null && row.getString("status") == "active" && row.selectedGuest() == guest)
        else unchanged(row == null)
    }
    val payload = selected.moveCommand(id)
    val result = try {
        fetch("/workspaces/$workspace/guest-bulk-commands", "POST", payload, key = key()) as JSONObject
    } catch (error: IOException) {
        // A timeout may be reported after commit. Reconcile with a GET, never a speculative second POST.
        if (error is ApiError && error.status < 500) throw error
        if (destination(workspace, id, name, version).includesSelection(expected)) return
        throw error
    }
    check(result.getString("command") == "MOVE_TO_HOUSEHOLD" &&
        result.getInt("affected") == payload.getJSONArray("guestIds").length())
    check(destination(workspace, id, name, version).includesSelection(expected))
}
