package ro.sarbato.mobile

import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

private val states = mapOf("draft" to "Schiță", "ready_for_review" to "De verificat",
    "approved" to "Aprobată", "rejected" to "Respinsă", "executed" to "Aplicată",
    "failed" to "Aplicare eșuată", "superseded" to "Înlocuită")
private val risks = linkedMapOf("low" to "redus", "medium" to "mediu", "high" to "ridicat", "critical" to "critic")

private fun JSONObject.proposalSummary() = listOfNotNull(
    if (isNull("stepPosition")) null else "Pasul ${getInt("stepPosition") + 1}",
    states[optString("status").lowercase()], risks[optString("riskLevel").lowercase()]?.let { "risc $it" },
    planString("summary")).joinToString(" · ")

internal fun WorkspaceFlow.proposalCard(item: JSONObject, back: () -> Unit) {
    card(item.getString("title"), item.proposalSummary()) { openProposal(item.planId(), back) }
}

internal fun WorkspaceFlow.assistantProposals(reviewOnly: Boolean = false) {
    if ("copilot.read" !in event.capabilities) return restricted()
    request(call = { (fetch(path("/copilot/proposals")) as JSONObject).planItems() }) { rows ->
        sectionPage("Propunerile evenimentului", { conversations() })
        text(event.title)
        button(if (reviewOnly) "Toate propunerile recente" else "De verificat sau aplicat", false) {
            assistantProposals(!reviewOnly)
        }
        if (rows.size == 50) text("Acest filtru acoperă ultimele 50 de propuneri.")
        val list = rows.filter { !reviewOnly || it.optString("status") in setOf("ready_for_review", "approved") }
        if (list.isEmpty()) text("Nu există propuneri în această listă.")
        list.forEach { proposalCard(it) { assistantProposals(reviewOnly) } }
        button("Actualizează", false) { assistantProposals(reviewOnly) }
    }
}

internal fun SarbatoApi.readProposal(route: String, workspace: String, id: String): JSONObject {
    val proposal = fetch(route) as JSONObject
    require(proposal.planId() == id)
    for (field in listOf("actions", "approvals", "executions")) proposal.planItems(field).forEach {
        check(it.planId("workspaceId") == workspace && it.planId("proposalId") == id)
    }
    return proposal
}

private data class ProposalContext(val thread: String?, val prompt: String?, val zone: java.time.ZoneId,
                                   val members: List<JSONObject>)

private fun SarbatoApi.taskContext(flow: WorkspaceFlow, item: JSONObject): ProposalContext? {
    val action = item.planItems("actions").singleOrNull() ?: return null
    if (action.planString("actionType") != "CREATE_TASK" || "task.read" !in flow.event.capabilities) return null
    val workspace = flow.event.id
    val bootstrap = fetch(flow.path("/bootstrap")) as JSONObject
    val current = bootstrap.getJSONObject("workspace")
    require(current.planId() == workspace)
    val grants = bootstrap.getJSONObject("membership").officeStrings("capabilities")
    if ("copilot.read" !in grants || "task.read" !in grants) throw ApiError("",403)
    val team = if ("team.read" in grants && "team.read" in flow.event.capabilities)
        (fetch(flow.path("/members")) as JSONObject).planItems("members").filter { it.planString("status") == "active" }
        else emptyList()
    val zone = java.time.ZoneId.of(current.getString("timezone"))
    val basic = ProposalContext(null,null,zone,team)
    if (item.isNull("runId")) return basic
    // Runs and conversations are private to their creator. Other reviewers only see the proposal.
    return try {
        val runId = item.planId("runId")
        val run = fetch(flow.path("/copilot/runs/$runId")) as JSONObject
        if (run.planId() != runId || run.isNull("conversationId") ||
            run.planItems("proposals").none { it.planId() == item.planId() }) return basic
        val thread = run.planId("conversationId")
        val chat = fetch(flow.path("/copilot/conversations/$thread")) as JSONObject
        val messages = chat.planItems("messages")
        if (chat.planId() != thread || messages.any { it.planId("conversationId") != thread } ||
            chat.planItems("proposals").none { it.planId() == item.planId() && it.planId("runId") == runId }) return basic
        // The API does not expose a run's input message ID. Never attribute a nearby prompt by position.
        val prompt = if (messages.size < 200) messages.singleOrNull { it.planString("role") == "user" }
            ?.planString("content") else null
        basic.copy(thread=thread,prompt=prompt)
    } catch (error: ApiError) {
        if (error.status in listOf(403,404)) basic else throw error
    }
}

internal fun WorkspaceFlow.openProposal(id: String, back: () -> Unit) {
    if ("copilot.read" !in event.capabilities) return restricted()
    val endpoint = path("/copilot/proposals/${UUID.fromString(id)}")
    request(call = {
        val proposal = readProposal(endpoint, event.id, id)
        val registry = if (proposal.optString("status") in setOf("ready_for_review", "approved") && event.status == "active")
            (fetch(path("/copilot/tool-registry")) as JSONObject).planItems("implementedProposalActions")
                .associateBy { it.getString("actionType") } else emptyMap()
        Triple(proposal, registry, taskContext(this@openProposal, proposal))
    }, failure = { assistantError(it) { openProposal(id, back) } }) { (item, registry, context) ->
        val risk = item.getString("riskLevel").lowercase()
        val status = item.getString("status").lowercase()
        val title = item.getString("title")
        val version = item.planVersion()
        val actions = item.planItems("actions")
        val refresh = { openProposal(id, back) }
        sectionPage(title, back, titleSize = if (context != null && roomyPortrait) 69 else 32)
        val state = "${states[status] ?: "Stare necunoscută"} · Versiunea $version"
        val rank = risks.keys.indexOf(risk)
        val riskLabel = risks[risk] ?: "necunoscut"
        if (context == null) {
            text(event.title)
            text(state, true)
            item.planString("summary")?.let { text(it) }
            text("Risc $riskLabel", true)
        }
        val supported = rank >= 0 && actions.isNotEmpty() && actions.all {
            val type = it.getString("actionType")
            val definition = registry[type] ?: return@all false
            val minimum = risks.keys.indexOf(definition.optString("minimumRisk").lowercase())
            val actual = risks.keys.indexOf(it.optString("riskLevel").lowercase())
            type.proposalTitle() != null && definition.optString("adapterStatus") == "ACTIVE" &&
                minimum >= 0 && actual in minimum..rank && definition.optString("requiredCapability") in event.capabilities
        }
        val effect = if (context == null) "" else {
            val payload = actions.single().getJSONObject("payload")
            val due = payload.planAt("dueAt")?.atZone(context.zone)?.format(
                java.time.format.DateTimeFormatter.ofPattern("d MMMM yyyy · HH:mm z",planRo)) ?: "Fără termen"
            val assignee = payload.planString("assigneeMembershipId")?.let { member ->
                context.members.firstOrNull { it.planId() == member }?.planString("name") ?: "Responsabil desemnat"
            } ?: "Neatribuită"
            "\nSarcină · " + payload.getString("title") + "\n$due · $assignee"
        }
        val reviewable = status == "ready_for_review" && event.status == "active"
        val allowedEdit = reviewable && peopleCan("copilot.create_proposal")
        for ((i, action) in actions.withIndex()) {
            val type = action.getString("actionType")
            val heading = type.proposalTitle() ?: "Acțiune necunoscută"
            val payload = action.getJSONObject("payload")
            val actionRisk = risks[action.optString("riskLevel").lowercase()] ?: "necunoscut"
            if (context != null) {
                taskProposalPanel(item, action, state, "Risc $riskLabel", context.prompt,
                    context.zone, context.members, allowedEdit && supported, refresh)
            } else card("${i+1}. $heading", "Risc $actionRisk\n" + payload.describeProposal())
            if (type == "UPDATE_TASK" && "task.read" in event.capabilities)
                button("Vezi sarcina curentă", false) { planning { detail(payload.planId("targetId"), refresh) } }
        }
        if (event.status != "active") text("Evenimentul este disponibil doar pentru consultare.")
        else if (status in setOf("approved", "ready_for_review") && !supported)
            text("Aplicarea este blocată. Verifică drepturile evenimentului, acțiunile disponibile și nivelurile de risc.")
        fun editSummary() {
            button("Modifică titlul și rezumatul", false) {
                sectionPage("Editează propunerea", refresh)
                val label = input("Titlu", title, limit = 180)
                val summary = officeNote("Rezumat", item.planString("summary").orEmpty(), 2000)
                button("Salvează propunerea") save@{
                    val data = body("title" to (label.requiredText(1) ?: return@save),
                        "summary" to (summary.requiredText(1) ?: return@save))
                    confirm("Actualizezi propunerea?", "Acțiunile rămân neschimbate.", "Salvează") {
                        changeProposal(item, "edit", data, refresh)
                    }
                }
            }
        }
        fun editTaskButton(action: JSONObject) {
            button("Modifică sarcina propusă", false) {
                planning { editTaskProposal(item, action, refresh) }
            }
        }
        if (allowedEdit) {
            if (context == null) editSummary()
            if (actions.size > 1) text("Aceste acțiuni se aplică împreună. Pentru schimbări individuale, cere propuneri separate.")
            if (supported && actions.size == 1) {
                val action = actions.single()
                when (action.getString("actionType")) {
                    "CREATE_TASK", "UPDATE_TASK" -> if (context == null) editTaskButton(action)
                    "CREATE_RISK", "UPDATE_RISK" -> button("Modifică riscul propus", false) {
                        planning { editRiskProposal(item, action, refresh) }
                    }
                    "CREATE_CALENDAR_EVENT", "UPDATE_CALENDAR_EVENT" -> button("Modifică activitatea propusă", false) {
                        planning { editAppointmentProposal(item, action, refresh) }
                    }
                }
            }
        }
        if (reviewable) {
            text("Aprobarea nu execută acțiunile. Vei confirma separat aplicarea.")
            if (peopleCan("copilot.review_proposals")) {
                var reason = if (context == null) officeNote("Motiv, opțional", limit = 2000) else null
                fun decide(approve: Boolean) {
                    val data = JSONObject()
                    val explanation = reason?.clean().orEmpty()
                    if (explanation.isNotBlank()) data.put("reason", explanation)
                    confirm(if (approve) "Aprobi propunerea?" else "Respingi propunerea?",
                        "$title · versiunea $version\n${event.title} · risc $riskLabel$effect" +
                            (if (approve) "\nAplicarea se confirmă separat." else ""),
                        if (approve) "Aprobă" else "Respinge") {
                        changeProposal(item, if (approve) "approve" else "reject", data, refresh)
                    }
                }
                val level = if (risk == "critical") "high" else risk
                if (supported && peopleCan("copilot.approve_${level}_risk")) {
                    val approve = button("Aprobă propunerea") { decide(true) }
                    if (context != null && roomyPortrait) approve.apply {
                        minimumHeight = ui.px(76)
                        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(43))
                        layoutParams = (layoutParams as android.widget.LinearLayout.LayoutParams).apply {
                            width = ui.px(462)
                            topMargin = ui.px(10)
                        }
                    }
                } else text("Nu poți aproba această versiune.")
                button("Respinge", false) { decide(false) }
                if (context != null) reason = officeNote("Motiv, opțional", limit = 2000)
            } else text("Ai acces doar pentru consultarea deciziei.")
        }
        if (context != null && supported && allowedEdit) editTaskButton(actions.single())
        for (review in item.planItems("approvals")) {
            val decision = if (review.optString("decision") == "APPROVE") "Aprobată" else "Respinsă"
            card("$decision · versiunea ${review.getInt("proposalVersion")}", listOfNotNull(
                review.planAt("createdAt")?.officeDate(), review.planString("reason")).joinToString("\n"))
        }
        when (status) {
            "approved" -> {
                text("Propunere aprobată")
                if (supported && peopleCan("copilot.execute_proposals")) {
                    val high = rank >= 2
                    val accepted = if (high) check("Am verificat toate efectele cu risc $riskLabel.") else null
                    val previous = EventEntryIntent(activity, access.identity.userId,
                        "$endpoint/execute/$version", body("confirmHighRisk" to high)).pending()
                    val checkedEffects = if (previous) {
                        text("Aplicarea anterioară nu a putut fi confirmată. Unele modificări pot fi deja salvate. Verifică resursele evenimentului înainte de a continua.", true)
                        check("Am verificat că modificările nu au fost aplicate.")
                    } else null
                    button("Aplică propunerea") {
                        if (checkedEffects != null && !checkedEffects.isChecked)
                            return@button message("Verifică mai întâi dacă modificările există deja.")
                        if (accepted != null && !accepted.isChecked)
                            return@button message("Confirmă că ai verificat efectele înainte de aplicare.")
                        confirm("Aplici modificările în ${event.title}?",
                            "$title · versiunea $version\n" + (if (actions.size == 1) "O acțiune" else "${actions.size} acțiuni") +
                                " · risc $riskLabel$effect", "Aplică") {
                            changeProposal(item, "execute", body("confirmHighRisk" to high), refresh)
                        }
                    }
                } else text("Aplicarea necesită drepturi de execuție și acces la toate acțiunile.")
            }
            "rejected" -> text("Propunerea a fost respinsă.")
            "failed" -> text("Aplicarea a eșuat. Unele modificări pot fi deja salvate. Verifică resursele evenimentului înainte să ceri o propunere nouă.")
            "superseded" -> text("Această propunere a fost înlocuită. Verifică ultima versiune.")
            "executed" -> {
                text("Modificări aplicate.")
                item.planItems("executions").filter { it.optString("status") == "COMPLETED" }.forEach { execution ->
                    execution.planAt("completedAt")?.let { text(it.officeDate()) }
                    execution.getJSONObject("result").planItems("resources").forEach { assistantResource(it, refresh) }
                }
            }
        }
        if (context != null) {
            if (allowedEdit) editSummary()
            item.planString("summary")?.let { text(it) }
            context.thread?.let { thread -> button("Înapoi la conversație", false) { conversation(thread) } }
        }
        button("Actualizează", false, refresh)
    }
}

internal fun sameProposalData(left: Any?, right: Any?): Boolean = when {
    left is JSONObject && right is JSONObject -> {
        val keys = left.keys().asSequence().toSet()
        keys == right.keys().asSequence().toSet() && keys.all { sameProposalData(left.get(it), right.get(it)) }
    }
    left is JSONArray && right is JSONArray -> left.length() == right.length() &&
        (0 until left.length()).all { sameProposalData(left.get(it), right.get(it)) }
    else -> left == right
}

internal fun WorkspaceFlow.changeProposal(item: JSONObject, operation: String, data: JSONObject, refresh: () -> Unit) {
    val id = item.planId()
    val version = item.planVersion()
    val endpoint = path("/copilot/proposals/$id")
    val edit = operation == "edit"
    val route = if (edit) endpoint else "$endpoint/$operation"
    val expected = when (operation) {
        "edit" -> "ready_for_review"
        "approve" -> "approved"
        "reject" -> "rejected"
        "execute" -> "executed"
        else -> return
    }
    if (edit) data.put("version", version)
    val intent = if (edit) null else EventEntryIntent(activity, access.identity.userId, "$route/$version", data)
    val reviewer = access.identity.userId
    var started = false
    request(call = {
        verifyProposalAccess(event.id, item, operation, data)
        val key = intent?.key()
        started = true
        val response = fetch(route, if (edit) "PATCH" else "POST", data, version, key) as JSONObject
        val latest = readProposal(endpoint, event.id, id)
        if (edit || operation == "execute")
            check(latest.planVersion() == version + 1 && latest.getString("status") == expected)
        if (operation == "execute") {
            val execution = latest.planItems("executions").single { it.planId() == response.planId("executionId") }
            check(execution.optString("status") == "COMPLETED" && execution.planId("requestedById") == reviewer &&
                execution.getString("idempotencyKey") == key && sameProposalData(response, execution.opt("result")))
        } else {
            check(response.planId() == id)
            if (edit) {
                check(response.planVersion() == latest.planVersion())
                for (key in listOf("title", "summary")) if (data.has(key)) check(data.getString(key) == latest.getString(key))
                val submitted = data.optJSONArray("actions")
                val actual = latest.planItems("actions")
                if (submitted == null) check(sameProposalData(item.opt("actions"), latest.opt("actions")))
                else {
                    val action = submitted.getJSONObject(0)
                    check(actual.size == 1 && action.keys().asSequence().all { sameProposalData(action.get(it), actual.single().opt(it)) })
                }
            } else verifyProposalDecision(item, latest, operation, data, reviewer)
        }
        intent?.complete()
    }, failure = { error ->
        if (started && operation == "execute") {
            sectionPage("Aplicare neconfirmată", refresh)
            text(event.title)
            text("Unele modificări pot fi deja salvate. Verifică propunerea și resursele evenimentului înainte de a încerca din nou.", true)
            button("Verifică propunerea", click = refresh)
            button("Înapoi la eveniment", false) { home() }
        } else assistantError(error, refresh)
    }) { refresh() }
}

internal fun WorkspaceFlow.assistantError(error: Throwable, reload: () -> Unit) {
    val status = (error as? ApiError)?.status
    when (status) {
        403 -> message("Nu ai permisiunea necesară pentru această acțiune. Verifică accesul la asistent.")
        400, 422 -> message("Datele nu au fost acceptate. Verifică valorile și câmpurile obligatorii.")
        429 -> message("Limita de cereri a fost atinsă. Încearcă mai târziu.")
        409, 412 -> confirm("Datele s-au schimbat", "Verifică ultima versiune înainte de a continua. Editările locale se pierd la reîncărcare.",
            "Reîncarcă", reload)
        else -> confirm("Rezultat neconfirmat", "Verifică datele de pe server înainte de o nouă încercare.",
            "Verifică", reload)
    }
}

private fun WorkspaceFlow.assistantResource(row: JSONObject, refresh: () -> Unit) {
    val id = row.planId()
    fun link(right: String, label: String, open: () -> Unit) {
        if (right in event.capabilities) button(label, false, open)
    }
    when (row.getString("type")) {
        "Task" -> link("task.read", "Deschide sarcina") { planning { detail(id, refresh) } }
        "Household" -> link("guest.read", "Deschide grupul") { household(id, refresh) }
        "SeatingPlan" -> link("seating.read", "Deschide planul de mese") { tables(id) }
        "InvitationSite" -> link("invitation.read", "Deschide invitația") { studio() }
        "TransportPlan" -> link("transport.read", "Deschide transportul") { transport(id) }
        "BudgetItem" -> link("budget.read", "Deschide poziția") {
            openBudget { items.singleOrNull { it.planId() == id }?.let { item(it) } ?: overview() }
        }
        "BudgetPlan", "BudgetCategory" -> link("budget.read", "Deschide bugetul") { budget() }
        "CalendarEvent" -> link("calendar.read", "Deschide activitatea") {
            planning { openSource(body("sourceId" to id, "sourceType" to "native_event"), today, refresh) }
        }
        "Risk" -> link("risk.read", "Deschide riscul") { planning { risk(id, refresh) } }
        "Guest" -> link("guest.read", "Deschide participantul") { participant(id, refresh) }
    }
}
