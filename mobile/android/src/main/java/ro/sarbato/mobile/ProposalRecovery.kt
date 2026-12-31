package ro.sarbato.mobile

import org.json.JSONObject

/** Plain values only. PendingForm scopes this checkpoint to one user and event. */
internal data class ProposalChoice(val id: String?, val title: String, val included: Boolean)

internal data class ProposalTitleDraft(val index: Int?, val text: String)

internal data class ProposalRecovery(
    val proposalId: String,
    val draftId: String,
    val draftVersion: Int,
    val version: Int,
    val choices: List<ProposalChoice>,
    val baseline: Map<String, ProposalChoice>,
    val edited: Boolean,
    val titleDraft: ProposalTitleDraft? = null,
    val expanded: Boolean = false
) : WorkspaceDraft {
    override val retryAfterAccessFailure = true
    override fun afterExpiry() = this

    fun matches(current: JSONObject): Boolean {
        val known = choices.filter { it.id != null }.associateBy { it.id }
        val added = choices.filter { it.id == null && it.included }.map { it.title }.sorted()
        val rows = current.proposedTasks()
        val ids = rows.map { it.planId() }.toSet()
        if (ids.size != rows.size || !ids.containsAll(known.keys)) return false
        val extra = mutableListOf<String>()
        for (row in rows) {
            val value = known[row.planId()]
            if (value == null) {
                if (!row.getBoolean("included") || row.optJSONObject("metadata")?.optBoolean("manual") != true)
                    return false
                extra.add(row.getString("title"))
            } else if (row.getBoolean("included") != value.included || row.getString("title") != value.title)
                return false
        }
        return extra.sorted() == added
    }

    private fun compare(flow: WorkspaceFlow, current: JSONObject) {
        flow.page("Propunerea s-a schimbat", { flow.home() })
        flow.saveForm = { this }
        val server = current.proposedTasks().associate { row ->
            val id = row.planId()
            id to ProposalChoice(id, row.getString("title"), row.getBoolean("included"))
        }
        val local = choices.filter { it.included || it.id != null }
        val changes = local.filter { it.id == null || baseline[it.id] != it }
        val pending = changes.filter { it.id == null || server[it.id] != it }
        // Never insert the same manual row twice after an ambiguous PATCH.
        val additions = server.filterKeys { it !in baseline }.values.map { it.title }.toSet()
        val conflicts = pending.filter {
            if (it.id == null) it.title in additions else server[it.id] == null || server[it.id] != baseline[it.id]
        }
        val remote = server.values.filter { baseline[it.id] != it }
        val removed = baseline.filterKeys { it !in server }.values
        flow.text("Compară modificările. Planul nu a fost aplicat.")
        fun describe(row: ProposalChoice): String {
            val old = baseline[row.id]
            val name = if (old != null && old.title != row.title) "„${old.title}” → „${row.title}”" else row.title
            return when {
                !row.included -> "Exclusă · $name"
                old == null -> "Adăugată · $name"
                else -> "Selectată · $name"
            }
        }
        flow.text("Modificările tale", true)
        changes.forEach { flow.text(describe(it)) }
        flow.text("Modificări salvate", true)
        remote.forEach { flow.text(describe(it)) }
        removed.forEach { flow.text("Eliminată · ${it.title}") }
        if (remote.isEmpty() && removed.isEmpty()) flow.text("Titlurile și selecția au rămas neschimbate.")
        if (conflicts.isNotEmpty()) {
            flow.text("Verifică separat", true)
            conflicts.forEach { flow.text(it.title) }
            flow.text("Aceleași sarcini au fost modificate în ambele versiuni. Poți continua din versiunea salvată.")
        } else if (pending.isNotEmpty() && "planning.write" in flow.event.capabilities) {
            flow.button("Combină modificările") {
                // Reopen a local review. Nothing is written before a new explicit decision.
                flow.reviewSetupPlan(current, pending)
            }
        }
        flow.button("Deschide versiunea salvată", false) { flow.reviewSetupPlan(current) }
    }

    override fun restore(flow: WorkspaceFlow): Boolean {
        if ("planning.read" !in flow.event.capabilities || flow.event.eventType != "wedding") return false
        val workspace = flow.event.id
        val route = flow.path("/plan-proposals/$proposalId")
        flow.retainDuringRestore(this)
        flow.request(call = {
            val latest = setupProposal(workspace, draftId, draftVersion)
            if (latest?.planString("status") == "applied") latest
            else (fetch(route) as JSONObject).also {
                check(it.planId() == proposalId && it.planString("workspaceId") == workspace &&
                    it.planId("onboardingDraftId") == draftId && it.getInt("onboardingVersion") == draftVersion)
            }
        }, failure = { error ->
            if (error is ApiError && error.status in listOf(401,403,404)) flow.restricted()
            else {
                flow.page("Verifică propunerea", { flow.home() })
                flow.saveForm = { this }
                flow.text("Nu am putut verifica planul. Selecția ta este păstrată pe acest ecran.")
                flow.button("Verifică din nou") { restore(flow) }
            }
        }) { current ->
            when {
                current.planString("status") == "applied" -> flow.plan()
                current.planString("status") != "ready_for_review" -> flow.onboarding()
                current.planVersion() == version && "planning.write" in flow.event.capabilities ->
                    flow.reviewSetupPlan(current, choices, titleDraft, expanded)
                !edited || matches(current) -> flow.reviewSetupPlan(current)
                else -> compare(flow, current)
            }
        }
        return true
    }
}

// Completing onboarding can rename the event before the plan is applied.
// Re-read membership and event details, retaining only the destination, never the apply request.
private object AppliedPlanDestination : WorkspaceDraft {
    override val retryAfterAccessFailure = true

    override fun restore(flow: WorkspaceFlow): Boolean {
        if (flow.event.capabilities.none { it in setOf("timeline.read", "task.read", "calendar.read") })
            return false
        flow.plan()
        return true
    }
}

internal fun WorkspaceFlow.openAppliedPlan() {
    retainDuringRestore(AppliedPlanDestination)
    retryPendingForm()
}
