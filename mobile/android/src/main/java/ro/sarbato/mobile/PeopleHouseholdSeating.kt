package ro.sarbato.mobile

import org.json.JSONException
import org.json.JSONObject
import java.io.IOException

// The seating detail includes raw guest contacts and menu selections for the
// whole plan. The household screen must not request it on seating.read alone.
private val householdTableGrants = setOf("guest.read", "guest.read_pii", "seating.read", "menu.read")

private fun SarbatoApi.canReadHouseholdTables(selection: WorkspaceSummary, base: String): Boolean {
    val context = fetch("$base/bootstrap") as JSONObject
    val workspace = context.getJSONObject("workspace")
    val member = context.getJSONObject("membership")
    val flags = member.getJSONArray("capabilities")
    val current = List(flags.length(), flags::getString).toSet()
    // Do not return an already loaded group after losing access to its displayed data.
    if (workspace.planId() != selection.id || workspace.state() != "ACTIVE" ||
        member.planString("roleTemplate") != selection.role || "guest.read" !in current ||
        "menu.read" !in current || ("rsvp.read" in selection.capabilities && "rsvp.read" !in current))
        throw ApiError("", 403)
    return current.containsAll(householdTableGrants)
}

internal fun SarbatoApi.householdTables(selection: WorkspaceSummary, household: String,
                                       active: List<JSONObject>): Map<String, String> {
    if (active.isEmpty() || selection.status != "active" ||
        !selection.capabilities.containsAll(householdTableGrants)) return emptyMap()
    val workspace = selection.id
    if (active.any { it.state() != "ACTIVE" || it.planString("workspaceId") != workspace ||
            it.planString("householdId") != household }) return emptyMap()
    val members = active.associateBy { it.planId() }
    if (members.size != active.size) return emptyMap()
    val base = "/workspaces/$workspace"
    if (!canReadHouseholdTables(selection, base)) return emptyMap()
    val names = try {
        val route = "$base/seating-plans"
        val list = fetch(route) as? JSONObject ?: return emptyMap()
        if (!list.isNull("nextCursor")) return emptyMap()
        val plans = list.planItems()
        if (plans.any { it.planString("workspaceId") != workspace }) return emptyMap()
        // M060 has no selected event moment. Never guess from list order, drafts
        // or the latest plan when several publications could apply.
        val row = plans.singleOrNull { it.state() == "PUBLISHED" } ?: return emptyMap()
        val snapshot = row.planId("publishedSnapshotId")
        if (!row.isNull("deletedAt") || row.planString("activeSnapshotId") != snapshot ||
            row.optInt("assignmentCount") <= 0) return emptyMap()
        val id = row.planId()
        val moment = row.planId("weddingEventId")
        val plan = fetch("$route/$id") as? JSONObject ?: return emptyMap()
        if (plan.planId() != id || plan.planString("workspaceId") != workspace ||
            plan.planString("weddingEventId") != moment || plan.state() != "PUBLISHED" ||
            !plan.isNull("deletedAt") || row.optInt("version") <= 0 || plan.optInt("version") != row.optInt("version") ||
            plan.opt("hasUnpublishedChanges") != false || plan.planString("activeSnapshotId") != snapshot ||
            plan.planString("publishedSnapshotId") != snapshot) return emptyMap()
        plan.householdTableNames(workspace, household, id, moment, members)
    } catch (error: IOException) {
        if (error is ApiError && error.status in setOf(401, 403, 423)) throw error
        return emptyMap()
    } catch (_: JSONException) {
        return emptyMap()
    } catch (_: IllegalArgumentException) {
        return emptyMap()
    }
    return if (names.isNotEmpty() && canReadHouseholdTables(selection, base)) names else emptyMap()
}

private fun JSONObject.householdTableNames(workspace: String, household: String, plan: String, moment: String,
                                          members: Map<String, JSONObject>): Map<String, String> {
    val guests = planItems("guests").filter { it.planId() in members }.groupBy { it.planId() }
    // Group before checking status: ACTIVE plus CONFLICT is not a unique assignment.
    val seats = planItems("assignments").filter { it.planId("guestId") in members }.groupBy { it.planId("guestId") }
    val tables = planItems("tables").groupBy { it.planId() }
    return buildMap {
        for ((id, member) in members) {
            val guest = guests[id]?.singleOrNull() ?: continue
            if (guest.planString("workspaceId") != workspace || guest.planString("householdId") != household ||
                guest.state() != "ACTIVE" || !guest.isNull("deletedAt") || guest.opt("eligible") != true ||
                guest.opt("assigned") != true || member.optInt("version") <= 0 ||
                guest.optInt("version") != member.optInt("version")) continue
            val seat = seats[id]?.singleOrNull() ?: continue
            if (seat.state() != "ACTIVE" || !seat.isNull("removedAt") || seat.planString("workspaceId") != workspace ||
                seat.planString("seatingPlanId") != plan || seat.planString("weddingEventId") != moment) continue
            val table = tables[seat.planId("seatingTableId")]?.singleOrNull() ?: continue
            if (table.planString("workspaceId") != workspace || table.planString("seatingPlanId") != plan ||
                !table.isNull("deletedAt")) continue
            if (!seat.isNull("seatingSeatId")) {
                val chair = seat.planId("seatingSeatId")
                val match = table.planItems("seats").singleOrNull { it.planId() == chair } ?: continue
                if (match.planString("workspaceId") != workspace || match.planString("tableId") != table.planId()) continue
            }
            put(id, table.planString("name") ?: continue)
        }
    }
}
