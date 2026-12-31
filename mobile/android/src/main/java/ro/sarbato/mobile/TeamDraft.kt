package ro.sarbato.mobile

import org.json.JSONObject

// Apply the same rule when resuming an editor and when confirming it. The actor
// can lose a single delegated permission without the target's version changing.
internal fun JSONObject.checkedTeamMembers(userId: String, grant: String, overrides: Collection<String>): List<JSONObject> {
    val active = planItems("members").filter { it.optString("status") == "active" }
    val actor = active.singleOrNull { it.planId("userId") == userId }
    val grants = actor?.officeStrings("capabilities").orEmpty()
    if ("team.read" !in grants) throw ApiError("FORBIDDEN", 403)
    if (grant !in grants || !grants.containsAll(overrides))
        throw ApiError("TEAM_ACCESS_CHANGED", 403)
    return active
}

/** Checkpoints live only in PendingForm for the same signed-in account and event. */
internal data class TeamMemberRef(val id: String, val user: String, val version: Int) {
    constructor(member: JSONObject) : this(member.planId(), member.planId("userId"), member.planVersion())
}

internal data class TeamRightsState(
    val preserve: Boolean,
    val expanded: Set<String>,
    val edits: Map<String, Boolean>
)

internal data class TeamTransferState(
    val assignee: TeamMemberRef?,
    val selected: Map<String, Int>
)

internal class TeamDraft(
    private val member: TeamMemberRef?,
    val role: String,
    private val address: String = "",
    private val rights: TeamRightsState? = null,
    private val transfer: TeamTransferState? = null
) : WorkspaceDraft {
    // Only unsent invitations and transfer selections survive a transient read
    // failure. PendingForm scopes the in-memory draft to the same user and event.
    override val retryAfterAccessFailure: Boolean
        get() = if (transfer == null) member == null
                else member != null && address.isEmpty() && rights == null

    fun retryScreen(flow: WorkspaceFlow) {
        flow.page("Verificăm accesul", { flow.home() })
        flow.retainDuringRestore(this)
        flow.saveForm = { this }
        flow.button("Încearcă din nou", false) {
            if (transfer != null) flow.retryPendingForm() else restore(flow)
        }
    }

    override fun restore(flow: WorkspaceFlow): Boolean {
        val grant = when {
            transfer != null -> "team.remove"
            member == null -> "team.invite"
            rights != null -> "team.update_role"
            else -> "team.read"
        }
        val grants = flow.event.capabilities
        val edits = rights?.edits?.keys.orEmpty()
        if (role !in roleNames || "team.read" !in grants || grant !in grants || !grants.containsAll(edits)) {
            flow.restricted(teamAccessChanged = "team.read" in grants)
            return true
        }
        // Never paint a cached directory while access or a member's identity is uncertain.
        retryScreen(flow)
        val url = flow.path("/members")
        flow.request(call = {
            val members = (fetch(url) as JSONObject).checkedTeamMembers(
                flow.access.identity.userId, grant, edits)
            member?.let { reference ->
                members.singleOrNull {
                    it.planId("userId") != flow.access.identity.userId && it.getString("role") != "couple_owner" &&
                        TeamMemberRef(it) == reference
                } ?: throw ApiError("VERSION_CONFLICT", 409)
            }
        }, failure = { error ->
            when ((error as? ApiError)?.status) {
                403, 404 -> flow.restricted(teamAccessChanged = (error as? ApiError)?.code == "TEAM_ACCESS_CHANGED")
                409 -> flow.team()
                else -> flow.message("Nu am putut verifica accesul. Încearcă din nou.")
            }
        }) { current ->
            when {
                rights != null -> flow.reviewRights(current, current?.getString("email") ?: address, role, rights)
                else -> {
                    flow.editMember(current, address, role)
                    if (transfer != null && current != null) {
                        flow.resumeReadOnReturn(this) { flow.removalReview(current, transfer, this) }
                    }
                }
            }
        }
        return true
    }
}

/** Once a write has started, a recreated activity must never replay it or restore the pre-write selection. */
internal object TeamChangeReturn : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if ("team.read" !in flow.event.capabilities) {
            flow.restricted()
            return true
        }
        flow.page("Verifică rezultatul", { flow.home() })
        flow.saveForm = { this }
        flow.text("Ai întrerupt o modificare în echipă. Este posibil să fie încă în curs. Verifică membrii și sarcinile înainte de o nouă modificare.")
        flow.button("Verifică echipa") {
            flow.resumeReadOnReturn(this) { flow.team() }
        }
        return true
    }
}
