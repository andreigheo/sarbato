package ro.sarbato.mobile

import org.json.JSONObject
import java.util.UUID

private fun proposalChanged(): Nothing = throw ApiError("VERSION_CONFLICT", 412)
private fun proposalDenied(): Nothing = throw ApiError("FORBIDDEN", 403)
private fun invalidProposal(): Nothing = throw ApiError("VALIDATION_FAILED", 422)

// Proposals serialize risk in lowercase, individual actions and registry entries in uppercase.
private fun JSONObject.decisionRisk(field: String = "riskLevel"): Int = when (planString(field)?.lowercase()) {
    "low" -> 0
    "medium" -> 1
    "high" -> 2
    "critical" -> 3
    else -> invalidProposal()
}

private fun JSONObject.checkDecisionContent(original: JSONObject) {
    if (planId() != original.planId() || decisionRisk() != original.decisionRisk() ||
        !sameProposalData(opt("actions"), original.opt("actions")) ||
        planString("title") != original.planString("title") ||
        planString("summary") != original.planString("summary")) proposalChanged()
}

internal fun SarbatoApi.verifyProposalAccess(
    workspace: String, item: JSONObject, operation: String, data: JSONObject
) {
    val base = "/workspaces/${UUID.fromString(workspace)}"
    val bootstrap = fetch("$base/bootstrap") as JSONObject
    val current = bootstrap.getJSONObject("workspace")
    if (current.planId() != workspace || current.planString("status") != "active") proposalDenied()
    val grants = bootstrap.getJSONObject("membership").officeStrings("capabilities").toSet()
    fun requireGrant(key: String) {
        if (key !in grants) proposalDenied()
    }
    requireGrant("copilot.read")
    requireGrant(when (operation) {
        "approve", "reject" -> "copilot.review_proposals"
        "edit" -> "copilot.create_proposal"
        "execute" -> "copilot.execute_proposals"
        else -> invalidProposal()
    })
    val id = item.planId()
    val proposal = readProposal("$base/copilot/proposals/$id", workspace, id)
    val expected = if (operation == "execute") "approved" else "ready_for_review"
    if (item.planString("status") != expected || proposal.planString("status") != expected ||
        proposal.planVersion() != item.planVersion() || proposal.planItems("executions").isNotEmpty()) proposalChanged()
    proposal.checkDecisionContent(item)
    val rank = proposal.decisionRisk()
    if (operation == "execute") {
        val approval = proposal.planItems("approvals").singleOrNull {
            it.optInt("proposalVersion") == proposal.planVersion() - 1
        } ?: proposalChanged()
        if (approval.planString("decision") != "APPROVE" ||
            !sameProposalData(item.opt("approvals"), proposal.opt("approvals"))) proposalChanged()
        if (rank >= 2 && !data.optBoolean("confirmHighRisk")) invalidProposal()
    } else if (proposal.planItems("approvals").any { it.optInt("proposalVersion") == proposal.planVersion() }) {
        proposalChanged()
    }
    // Reviewers must be able to decline even if an action is unavailable to them.
    if (operation == "reject") return
    if (operation == "approve") requireGrant(when (rank) {
        0 -> "copilot.approve_low_risk"
        1 -> "copilot.approve_medium_risk"
        else -> "copilot.approve_high_risk"
    })
    val original = proposal.planItems("actions")
    val actions = if (operation == "edit") {
        if (data.optInt("version") != proposal.planVersion()) proposalChanged()
        if (!data.has("actions")) return
        val update = data.planItems("actions").singleOrNull() ?: invalidProposal()
        val source = original.singleOrNull() ?: invalidProposal()
        if (update.planString("actionType") != source.planString("actionType") ||
            update.decisionRisk() != source.decisionRisk() || update.getInt("position") != source.getInt("position"))
            invalidProposal()
        val before = source.getJSONObject("payload")
        val after = update.getJSONObject("payload")
        for (field in listOf("targetId", "targetVersion")) {
            if (!sameProposalData(before.opt(field), after.opt(field))) invalidProposal()
        }
        listOf(update)
    } else original
    if (actions.isEmpty()) invalidProposal()
    val registry = (fetch("$base/copilot/tool-registry") as JSONObject).planItems("implementedProposalActions")
    for (action in actions) {
        val type = action.getString("actionType")
        val definition = registry.singleOrNull { it.planString("actionType") == type } ?: proposalDenied()
        requireGrant(definition.getString("requiredCapability"))
        if (type.proposalTitle() == null || definition.planString("adapterStatus") != "ACTIVE" ||
            action.decisionRisk() !in definition.decisionRisk("minimumRisk")..rank) invalidProposal()
    }
}

internal fun verifyProposalDecision(
    item: JSONObject, latest: JSONObject, operation: String, data: JSONObject, reviewerId: String
) {
    val approve = when (operation) {
        "approve" -> true
        "reject" -> false
        else -> invalidProposal()
    }
    latest.checkDecisionContent(item)
    val version = item.planVersion()
    val review = latest.planItems("approvals").singleOrNull {
        it.optInt("proposalVersion") == version
    } ?: proposalChanged()
    if (review.planId("proposalId") != item.planId() || review.planId("reviewerId") != reviewerId ||
        review.planString("decision") != operation.uppercase() ||
        review.planString("reason") != data.planString("reason")?.trim()) proposalChanged()
    val executions = latest.planItems("executions")
    // Another authorized operator may apply an approval before our verification GET.
    if (approve && latest.planString("status") == "executed") {
        val execution = executions.singleOrNull() ?: proposalChanged()
        if (latest.planVersion() != version + 2 || execution.planString("status") != "COMPLETED" ||
            execution.planId() != execution.getJSONObject("result").planId("executionId")) proposalChanged()
    } else {
        val expected = if (approve) "approved" else "rejected"
        if (latest.planVersion() != version + 1 || latest.planString("status") != expected ||
            executions.isNotEmpty()) proposalChanged()
    }
}
