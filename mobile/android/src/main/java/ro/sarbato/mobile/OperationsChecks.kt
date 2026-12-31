package ro.sarbato.mobile

import org.json.JSONObject

internal fun PlanSession.memberPicker(label: String = "Responsabil", initial: String? = null,
                                      display: String = "Neatribuit"): () -> String? {
    if (!can("team.read")) return { null }
    var selected: String? = initial
    val owner = flow.button("$label · $display", false) {}
    owner.setOnClickListener {
        readOperation("/members") { response ->
            val rows = response.planItems("members").filter { it.optString("status") == "active" }
            choose(label, listOf(display) + rows.map { it.getString("name") }) { index ->
                val row = rows.getOrNull(index - 1)
                selected = row?.planId() ?: initial
                owner.text = "$label · ${row?.getString("name") ?: display}"
            }
        }
    }
    return { selected }
}

internal fun PlanSession.dayChecks(plan: String, editable: Boolean) {
    val endpoint = "$DAY_PLANS/$plan/checklists"
    val refresh = { dayChecks(plan, editable) }
    load({ base ->
        val current = readDayPlan(base,workspaceId,plan)
        current to (fetch(base + endpoint) as JSONObject)
    }) { (current,response) ->
        with(flow) {
            sectionPage("Liste de verificare", { schedule(plan) })
            val writable = editable && current.editableDay()
            if (!writable) text("Program închis. Listele pot fi consultate.")
            val lists = response.planItems()
            val items = lists.flatMap { it.planItems() }
            val done = items.count { it.state() in setOf("COMPLETED","SKIPPED") }
            if (items.isEmpty()) text("Nu ai încă puncte de verificat.") else {
                text("Încheiate sau omise · $done din ${items.size}", true)
                setupProgress(done * 100 / items.size)
            }
            for (list in lists) {
                text(list.getString("title"), true)
                val entries = list.planItems()
                for (entry in entries) {
                    val summary = listOfNotNull(entry.stateLabel(), entry.planAt("dueAt")?.let { date(it) },
                        severity[entry.optString("priority")]).joinToString(" · ")
                    card(entry.getString("title"), summary) {
                        sectionPage(entry.getString("title"), refresh)
                        text(summary)
                        entry.planString("description")?.let { text(it) }
                        entry.planAt("completedAt")?.let { text("Finalizat · ${date(it)}") }
                        if (!writable || !can("wedding_day.transition")) return@card
                        val reason = if (entry.state() in setOf("OPEN","IN_PROGRESS","BLOCKED"))
                            input("Motiv pentru blocare sau omitere", limit = 1000) else null
                        fun change(action: String, label: String, vararg states: String) {
                            if (entry.state() !in states) return
                            button(label, action == "COMPLETE") {
                                val payload = body("transition" to action)
                                if (action in setOf("BLOCK","SKIP"))
                                    payload.put("reason", reason?.requiredText() ?: return@button)
                                confirm(label, entry.getString("title"), "Confirmă") {
                                    saveDayChange(plan,"/event-day/checklist-items/${entry.planId()}/transitions",
                                        payload, entry.planVersion(), false) { refresh() }
                                }
                            }
                        }
                        change("COMPLETE", "Finalizează", "OPEN", "IN_PROGRESS", "BLOCKED")
                        change("START", "Începe", "OPEN")
                        change("BLOCK", "Blochează", "OPEN", "IN_PROGRESS")
                        change("UNBLOCK", "Deblochează", "BLOCKED")
                        change("SKIP", "Omite", "OPEN", "IN_PROGRESS", "BLOCKED")
                        change("REOPEN", "Redeschide", "COMPLETED", "SKIPPED")
                    }
                }
                if (writable && can("wedding_day.write")) button("Adaugă o verificare", false) {
                    sectionPage("Verificare nouă", refresh)
                    text(list.getString("title"))
                    val title = input("Titlu", limit = 240)
                    val notes = input("Descriere, opțional", limit = 2000)
                    val member = memberPicker()
                    val level = options("Prioritate", severity)
                    var due: java.time.Instant? = null
                    val dateButton = button("Termen, opțional", false) {}
                    dateButton.setOnClickListener {
                        pickInstant(due, eventDate ?: today) { due = it; dateButton.text = date(it) }
                    }
                    button("Salvează") {
                        val data = body("title" to (title.requiredText() ?: return@button),
                            "priority" to level(), "position" to ((entries.maxOfOrNull { it.optInt("position") } ?: -1) + 1))
                        notes.clean().takeIf(String::isNotBlank)?.let { data.put("description", it) }
                        member()?.let { data.put("assignedMembershipId", it) }
                        due?.let { data.put("dueAt", it.toString()) }
                        saveDayChange(plan,"/event-day/checklists/${list.planId()}/items", data) { refresh() }
                    }
                }
            }
            if (writable && can("wedding_day.write")) button("Listă nouă") {
                sectionPage("Listă nouă", refresh)
                val title = input("Denumire", limit = 200)
                val closing = check("Listă pentru închiderea evenimentului")
                button("Creează lista") {
                    val value = title.requiredText() ?: return@button
                    saveDayChange(plan,endpoint, body("title" to value,
                        "type" to if (closing.isChecked) "CLOSING" else "CUSTOM",
                        "position" to ((lists.maxOfOrNull { it.optInt("position") } ?: -1) + 1))) { refresh() }
                }
            }
            button("Reîncarcă", false, refresh)
        }
    }
}

internal fun PlanSession.finishPlan(row: JSONObject) {
    val id = row.planId()
    val endpoint = "$DAY_PLANS/$id"
    load({ base ->
        val plan = fetch(base + endpoint) as JSONObject
        require(plan.planId() == id && plan.planId("workspaceId") == workspaceId)
        val center = fetch(base + CENTER) as JSONObject
        plan to center.takeIf { it.optJSONObject("plan")?.planId() == id }?.optJSONObject("closure")
    }) { (plan, closure) ->
        with(flow) {
            sectionPage("Închiderea programului", { schedule(id) })
            text(plan.getString("name"), true)
            if (plan.state() !in setOf("LIVE","PAUSED")) {
                text(plan.stateLabel())
                button("După eveniment") { closing() }
                return@with
            }
            if (closure == null) text("Acest program nu este cel afișat în centrul zilei. Serviciul verifică restanțele la finalizare.")
            fun pending(key: String, label: String, action: (() -> Unit)?) {
                val count = closure?.getInt(key)
                card(label, when (count) {
                    null -> "Verifică lista"
                    0 -> "Nicio restanță"
                    else -> "De rezolvat · $count"
                }, action)
            }
            pending("listsOpen", "Verificări", { dayChecks(id, true) })
            pending("incidentsOpen", "Incidente", if (can("incident.read")) ({ incidents(id, true) }) else null)
            pending("sessionsOpen", "Sesiuni de acces", if (can("check_in.read")) ({ sessions() }) else null)
            pending("tasksOpen", "Sarcini după eveniment", if (can("task.read")) ({ finalTasks { finishPlan(plan) } }) else null)
            button("Verifică din nou", false) { finishPlan(plan) }
            if (closure != null && listOf("listsOpen","incidentsOpen","sessionsOpen","tasksOpen").any { closure.getInt(it) > 0 }) {
                text("Încheie verificările și sarcinile, rezolvă incidentele și închide sesiunile de acces înainte de finalizare.")
            } else if (can("wedding_day.go_live")) button("Finalizează programul") {
                confirm("Finalizezi programul?", "Evenimentul și datele rămân disponibile. Nu se trimit anunțuri.", "Finalizează") {
                    saveOperation("$endpoint/complete", JSONObject(), plan.planVersion()) {
                        readOperation(endpoint) { saved ->
                            if (saved.planId() == id && saved.state() == "COMPLETED") closing() else schedule(id)
                        }
                    }
                }
            }
        }
    }
}
