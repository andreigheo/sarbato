package ro.sarbato.mobile

import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.util.UUID

private data class EventClock(val version: Int, val date: LocalDate?, val zone: ZoneId, val tasks: Boolean)
private data class DateChange(val type: String, val id: String, val from: Instant?, val to: Instant)
private data class RelativeItem(
    val change: DateChange, val version: Int, val title: String, val status: String, val start: Instant?
) {
    val invalid get() = start?.isAfter(change.to) == true
    val closed get() = status == "completed" || status == "archived"
}
private data class DateReview(val clock: EventClock, val items: List<RelativeItem>, val late: Int, val blocked: Int)
private class ReviewChanged : IllegalStateException()
private class ReviewAccess : IllegalStateException()

private fun SarbatoApi.eventClock(workspace: String): EventClock {
    val boot = fetch("/workspaces/$workspace/bootstrap") as JSONObject
    val event = boot.getJSONObject("workspace")
    check(event.planId() == workspace)
    val rights = boot.getJSONObject("membership").getJSONArray("capabilities")
    val grants = List(rights.length(), rights::getString)
    if (event.getString("status") != "active" || !grants.containsAll(listOf("timeline.read", "timeline.recalculate")))
        throw ReviewAccess()
    return EventClock(event.planVersion(), event.planString("eventDate")?.let(LocalDate::parse),
        ZoneId.of(event.getString("timezone")), "task.read" in grants)
}

private fun JSONObject.dateChanges(applied: Boolean): List<DateChange> {
    check(getBoolean("preview") == !applied)
    val changes = planItems("proposedChanges").map { item ->
        check(item.getBoolean("applied") == applied)
        val type = item.getString("resourceType")
        // The current endpoint only moves task deadlines and milestone targets.
        check(type == "task" || type == "milestone")
        DateChange(type, item.planId("resourceId"), item.planAt("currentAt"), requireNotNull(item.planAt("proposedAt")))
    }
    check(changes.distinctBy { it.type to it.id }.size == changes.size)
    return changes.sortedWith(compareBy({ it.type }, { it.id }))
}

private fun SarbatoApi.relativeItems(base: String, clock: EventClock, changes: List<DateChange>,
                                     applied: Boolean): List<RelativeItem> {
    val tasks = if (changes.any { it.type == "task" }) {
        if (!clock.tasks) throw ReviewAccess()
        allPlanTasks(base).associateBy { it.planId() }
    } else emptyMap()
    val milestones = if (changes.any { it.type == "milestone" })
        (fetch("$base/timeline") as JSONObject).planMilestones().associateBy { it.planId() } else emptyMap()
    return changes.map { change ->
        val task = change.type == "task"
        val item = (if (task) tasks else milestones)[change.id] ?: throw ReviewChanged()
        val actual = item.planAt(if (task) "dueAt" else "targetAt")
        val expected = if (applied) change.to else change.from
        if (actual != expected || item.isNull(if (task) "relativeDueOffsetDays" else "relativeOffsetDays"))
            throw ReviewChanged()
        RelativeItem(change, item.planVersion(), item.getString("title"), item.getString("status"),
            if (task) item.planAt("startAt") else null)
    }
}

private fun SarbatoApi.reviewDates(workspace: String): DateReview {
    val base = "/workspaces/$workspace"
    val clock = eventClock(workspace)
    if (clock.date == null) return DateReview(clock, emptyList(), 0, 0)
    // A previous preview key would replay its old response, even after a date change.
    val result = fetch("$base/timeline-recalculations", "POST", body("applyRelativeDates" to false),
        key = UUID.randomUUID().toString()) as JSONObject
    val items = relativeItems(base, clock, result.dateChanges(false), false)
    if (eventClock(workspace) != clock) throw ReviewChanged()
    return DateReview(clock, items, result.getJSONArray("overdueTaskIds").length(),
        result.getJSONArray("blockedTaskIds").length())
}

private fun SarbatoApi.verifyDates(workspace: String, review: DateReview) {
    if (eventClock(workspace) != review.clock) throw ReviewChanged()
    val saved = relativeItems("/workspaces/$workspace", review.clock, review.items.map { it.change }, true)
    if (saved.zip(review.items).any { (after, before) -> after.version != before.version + 1 })
        throw ReviewChanged()
}

internal fun PlanSession.recalculate() {
    if (flow.event.id != workspaceId || !requireAccess("timeline.read") || !requireAccess("timeline.recalculate")) return
    flow.request(call = { reviewDates(workspaceId) }, failure = { error ->
        dateProblem(error, null)
    }) { preview ->
        if (flow.event.id == workspaceId) renderDates(preview, false)
    }
}

private fun PlanSession.dateProblem(error: Throwable, pending: DateReview?): Unit = with(flow) {
    if (event.id != workspaceId) return@with
    if (error is ApiError && error.status == 403) return@with restricted()
    page("Verifică termenele", { plan() }, event.title)
    when {
        error is ReviewAccess -> {
            text("Nu ai drepturile necesare pentru verificarea tuturor termenelor din acest eveniment.")
            if (pending != null) text("Unele termene pot fi deja actualizate.")
            button("Actualizează accesul") { select(workspaceId) }
            button("Înapoi la plan", false) { plan() }
            return@with
        }
        pending != null -> {
            text("Nu am putut confirma toate modificările. Unele termene pot fi deja actualizate.")
            button("Verifică rezultatul") { readDates(pending) }
        }
        error is ReviewChanged -> text("Datele s-au schimbat. Verifică noua propunere înainte de aplicare.")
        else -> text((error as? ApiError)?.explanation ?: "Nu am putut verifica termenele. Încearcă din nou.")
    }
    button("Reîncarcă propunerea", pending == null) { planning { recalculate() } }
    button("Înapoi la plan", false) { plan() }
}

private fun PlanSession.readDates(review: DateReview) {
    if (flow.event.id != workspaceId) return
    flow.request(call = { verifyDates(workspaceId, review) }, failure = { dateProblem(it, review) }) {
        if (flow.event.id == workspaceId) renderDates(review, true, verifiedOnly = true)
    }
}

private fun PlanSession.applyDates(review: DateReview) {
    if (flow.event.id != workspaceId || review.items.isEmpty() || review.items.any { it.invalid }) return
    val endpoint = flow.path("/timeline-recalculations")
    val data = body("applyRelativeDates" to true)
    // Persist only the fingerprint and the key for this exact confirmed set.
    val signature = review.items.joinToString("|") {
        "${it.change.type}/${it.change.id}/${it.version}/${it.change.from}/${it.change.to}"
    }
    val intent = EventEntryIntent(flow.activity, flow.access.identity.userId,
        "$endpoint/${review.clock.version}/$signature", data)
    var submitted = false
    flow.request(call = {
        val current = reviewDates(workspaceId)
        if (current.clock != review.clock || current.items != review.items) throw ReviewChanged()
        val key = intent.key()
        submitted = true
        val result = fetch(endpoint, "POST", data, key = key) as JSONObject
        if (result.dateChanges(true) != review.items.map { it.change }) throw ReviewChanged()
        verifyDates(workspaceId, review)
        intent.complete()
    }, failure = { dateProblem(it, review.takeIf { submitted }) }) {
        if (flow.event.id == workspaceId) renderDates(review, true)
    }
}

private fun PlanSession.renderDates(review: DateReview, applied: Boolean, verifiedOnly: Boolean = false): Unit = with(flow) {
    val heading = when {
        verifiedOnly -> "Termene verificate"
        applied -> "Termene actualizate"
        else -> "Termene propuse"
    }
    page(heading, { plan() }, event.title)
    if (verifiedOnly) text("Am verificat termenele din listă. Verifică separat celelalte modificări din plan.")
    val day = review.clock.date
    if (day == null) {
        text("Data evenimentului nu este stabilită. Termenele relative se pot calcula după stabilirea datei.")
        button("Înapoi la plan", false) { plan() }
        return@with
    }
    val timezone = review.clock.zone
    text("Data evenimentului · ${day.planDate()}\nFus orar · $timezone")
    if (applied) text("Situația înainte de recalculare", true)
    text("Sarcini întârziate · ${review.late}")
    text("Sarcini blocate · ${review.blocked}")
    if (review.items.isEmpty()) text("Niciun termen relativ de modificat.")
    else text("Recalcularea modifică scadențele sarcinilor și reperele. Intervalele etapelor, începutul sarcinilor și mementourile rămân neschimbate.")
    val format = java.time.format.DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm xxx", planRo)
    fun show(at: Instant?) = at?.atZone(timezone)?.format(format) ?: "Fără dată"
    review.items.forEach { row ->
        val change = row.change
        val task = change.type == "task"
        val title = when (row.status) {
            "completed" -> row.title + if (task) " · Finalizată" else " · Finalizat"
            "archived" -> "${row.title} · Arhivată"
            else -> row.title
        }
        val description = buildString {
            append("${show(change.from)} → ${show(change.to)}")
            if (change.from?.atZone(timezone)?.toLocalDate() == change.to.atZone(timezone).toLocalDate())
                append("\nSe schimbă doar ora.")
            if (row.invalid) append("\nTermenul precedă începutul sarcinii · ${show(row.start)}")
        }
        if (task && can("task.read")) card(title, description) {
            detail(change.id) {
                if (applied) readDates(review) else planning { recalculate() }
            }
        } else card(title, description)
    }
    if (!applied && review.items.isNotEmpty()) {
        val closed = review.items.count { it.closed }
        if (closed > 0) text("Sarcini sau repere finalizate ori arhivate incluse · $closed", true)
        if (review.items.any { it.invalid }) {
            text("Nu poți aplica aceste termene împreună. Verifică datele de început ale sarcinilor.", true)
        } else {
            text("Se aplică toate modificările. Termenele relative mutate manual pot fi suprascrise.")
            button("Aplică termenele") {
                confirm("Recalculezi toate termenele relative?",
                    "Modificări · ${review.items.size}\nFinalizate sau arhivate · $closed\nSe pot înlocui termenele alese manual. Verifică apoi mementourile.",
                    "Aplică") { applyDates(review) }
            }
        }
    }
    button("Înapoi la plan", false) { plan() }
}
