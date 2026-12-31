package ro.sarbato.mobile

import org.json.JSONArray
import org.json.JSONObject

internal fun WorkspaceFlow.seatingSuggestions(plan: JSONObject) {
    if (!peopleCan("seating.read") || !peopleCan("seating.generate_suggestion") ||
        plan.planString("workspaceId") != event.id) return restricted()
    val id = plan.planId()
    page("Sugestii de așezare", { tables(id) }, plan.operationName)
    val existing = plan.planItems("assignments").map { it.planId("guestId") }.toSet()
    val pending = plan.planItems("guests").count { it.optBoolean("eligible") && it.planId() !in existing }
    val available = plan.planItems("tables").filterNot { it.getBoolean("locked") }
        .sumOf { (it.availableCapacity() - it.getInt("assigned")).coerceAtLeast(0) }
    card("Persoane confirmate fără masă · $pending", "Locuri libere la mese deblocate · $available")
    when {
        plan.optString("status") == "archived" -> text("Planul este arhivat.")
        pending == 0 -> text("Toți participanții eligibili au deja o masă sau nu există încă răspunsuri afirmative.")
        available == 0 -> text("Adaugă locuri libere înainte de a cere o sugestie.")
        else -> {
            text("Căutăm locuri pentru fiecare grup, ținând cont de capacitate și de regulile planului. Vezi propunerea înainte de a decide.")
            if (!peopleCan("seating.assign")) text("Ai acces doar la previzualizarea propunerii.")
            button("Generează propunerea") {
                operationWrite("/seating-plans/$id/suggestions", body("preserveManualAssignments" to true),
                    version = plan.planVersion()) { result ->
                    val job = result.optJSONObject("job")
                    if (job == null || job.planString("workspaceId") != event.id || job.planString("id") == null ||
                        result.planString("runId") == null) {
                        message("Nu am putut identifica propunerea pentru acest eveniment.")
                    } else suggestionJob(plan, result.planId("runId"), job.planId(), 15)
                }
            }
        }
    }
    button("Înapoi la plan", false) { tables(id) }
}

private fun WorkspaceFlow.suggestionJob(plan: JSONObject, run: String, jobId: String, remaining: Int) {
    val id = plan.planId()
    val workspace = event.id
    request(call = {
        val job = fetch("/jobs/$jobId") as JSONObject
        check(job.planId() == jobId && job.planId("workspaceId") == workspace)
        if (job.getString("status") == "completed") {
            val suggestion = job.getJSONObject("result").getJSONObject("slice3").planId("suggestionId")
            val endpoint = path("/seating-plans/$id")
            val data = fetch("$endpoint/suggestions/$suggestion") as JSONObject
            check(data.planId() == suggestion && data.planId("runId") == run &&
                data.planId("workspaceId") == workspace && data.planId("seatingPlanId") == id)
            val latest = fetch(endpoint) as JSONObject
            job to if (plan.sameSeatingInputs(latest)) SeatingReview(latest, data) else null
        } else job to null
    }, failure = { error ->
        if (error is ApiError && error.status == 403) restricted() else {
            page("Sugestii de așezare", { tables(id) }, plan.operationName)
            text("Nu am putut verifica propunerea. Poți relua verificarea fără să ceri alta.")
            button("Verifică din nou") { suggestionJob(plan, run, jobId, 0) }
            button("Înapoi la plan", false) { tables(id) }
        }
    }) { (job, review) ->
        if (review != null) {
            showSeatingReview(review)
        } else {
            page("Sugestii de așezare", { tables(id) }, plan.operationName)
            when (job.getString("status")) {
                "queued", "running", "retrying" -> {
                    text("Calculăm propunerea. Planul rămâne neschimbat.")
                    setupProgress(job.optInt("progress").coerceIn(0, 100))
                    val refresh = button("Verifică starea") { suggestionJob(plan, run, jobId, 0) }
                    if (remaining > 0) refresh.postDelayed({
                        if (refresh.isShown && refresh.hasWindowFocus()) suggestionJob(plan, run, jobId, remaining - 1)
                    }, 2500)
                }
                "completed" -> text("Planul sau lista participanților s-a schimbat. Cere o propunere nouă din planul actualizat.")
                else -> text("Calculul s-a oprit. Revino la plan pentru o nouă încercare.")
            }
            button("Înapoi la plan", false) { tables(id) }
        }
    }
}

private fun JSONObject.stringsForSeating(key: String) = getJSONArray(key).let { values ->
    List(values.length(), values::getString)
}

private data class Seated(val table: String, val seat: String?, val locked: Boolean)

private fun JSONObject.occupiedSeats() = planItems("assignments").associate {
    it.planId("guestId") to Seated(it.planId("seatingTableId"), it.planString("seatingSeatId"), it.getBoolean("locked"))
}

// An RSVP or table edit may change the inputs independently of the plan version.
private fun JSONObject.sameSeatingInputs(other: JSONObject): Boolean {
    fun JSONObject.versions(key: String) = planItems(key).associate { it.planId() to it.planVersion() }
    fun JSONObject.participants() = planItems("guests").associate {
        it.planId() to (it.planString("householdId") to it.getBoolean("eligible"))
    }
    return planId() == other.planId() && planId("workspaceId") == other.planId("workspaceId") &&
        planVersion() == other.planVersion() && getString("status") == other.getString("status") &&
        versions("tables") == other.versions("tables") && versions("constraints") == other.versions("constraints") &&
        occupiedSeats() == other.occupiedSeats() && participants() == other.participants()
}

private class SeatingReview(val plan: JSONObject, val data: JSONObject) {
    val id = plan.planId()
    val suggestion = data.planId()
    val version = data.planVersion()
    val guests = plan.planItems("guests").associateBy { it.planId() }
    val byTable = plan.planItems("tables").associateBy { it.planId() }
    val existing = plan.occupiedSeats()
    val rows = data.planItems("assignments").associateBy { it.planId("guestId") }
    val additions = rows.filterKeys { it !in existing }.mapValues { (_, row) ->
        Seated(row.planId("tableId"), row.planString("seatId"), false)
    }
    val expected = existing + additions
    val unassigned = data.stringsForSeating("unassignedGuestIds")
    val preferences = data.stringsForSeating("violatedOptionalPreferences")
    val warnings = data.stringsForSeating("warnings")
    // /apply rewrites even unchanged rows, resetting locks and explicit seat numbers.
    val additionsOnly = rows.keys.any { it in existing }
    val blockers = linkedSetOf<String>()

    fun name(id: String) = guests[id]?.personName()?.ifBlank { null } ?: "Participant indisponibil"

    init {
        check(data.getJSONArray("assignments").length() == rows.size)
        if (unassigned.toSet() + rows.keys != guests.filterValues { it.getBoolean("eligible") }.keys ||
            unassigned.any { it in rows }) blockers.add("Propunerea nu corespunde listei actuale de confirmări.")
        rows.values.forEach { it.stringsForSeating("rationale") }
        if (data.getString("status") != "ready_for_review") blockers.add("Propunerea nu mai este disponibilă pentru aplicare.")
        for (conflict in data.stringsForSeating("hardConflicts")) {
            val ref = conflict.substringAfter(':')
            blockers.add(when (conflict.substringBefore(':')) {
                "CONTRADICTORY" -> "Există reguli contradictorii în plan."
                "MULTIPLE_REQUIRED_TABLES" -> "Un grup are mai multe mese obligatorii."
                "OVER_CAPACITY" -> "Capacitate depășită · " + (byTable[ref]?.operationName ?: "Masă indisponibilă")
                "DUPLICATE_ASSIGNMENT" -> "Alocare dublă · " + name(ref)
                "LOCKED_ASSIGNMENT_TABLE_MISSING" -> "Lipsește masa unei alocări blocate · " + name(ref)
                else -> "Există un conflict în plan."
            })
        }
        if (additionsOnly && additions.size > 500) blockers.add("Sunt prea multe alocări noi pentru o singură salvare.")
        for ((guest, row) in rows) {
            check(row.planId("workspaceId") == plan.planId("workspaceId") && row.planId("suggestionId") == suggestion)
            val table = row.planId("tableId")
            if (guests[guest]?.optBoolean("eligible") != true || table !in byTable)
                blockers.add("Verifică participarea și mesele disponibile.")
            if (guest in existing && existing[guest]?.table != table)
                blockers.add("Propunerea ar muta o persoană deja așezată · " + name(guest))
            if (guest in additions && byTable[table]?.optBoolean("locked") == true)
                blockers.add("Masa este blocată · " + byTable.getValue(table).operationName)
        }
        for ((table, count) in expected.values.groupingBy { it.table }.eachCount()) {
            if (count > (byTable[table]?.availableCapacity() ?: 0)) blockers.add("Capacitatea unei mese ar fi depășită.")
        }
        for (rule in plan.planItems("constraints").filter { it.getBoolean("required") }) {
            val guest = rule.planString("guestId")
            val household = rule.planString("householdId")
            val other = rule.planString("relatedGuestId")
            val targets = guests.keys.filter { it == guest || household != null && guests[it]?.planString("householdId") == household }
            if (targets.isEmpty() && guest == null && household == null) {
                blockers.add("O regulă obligatorie necesită verificare manuală.")
                continue
            }
            if (targets.none { it in additions } && (other == null || other !in additions)) continue
            val assigned = targets.mapNotNull { expected[it]?.table }
            val related = other?.let { expected[it]?.table }
            val valid = when (rule.getString("type")) {
                "keep_together" -> assigned.isNotEmpty() && (assigned + listOfNotNull(related)).distinct().size == 1 &&
                    (other == null || related != null)
                "keep_apart" -> if (other != null) related == null || related !in assigned else assigned.distinct().size == assigned.size
                "must_be_at_table" -> assigned.all { it == rule.planString("tableId") }
                "must_not_be_at_table" -> assigned.none { it == rule.planString("tableId") }
                else -> false
            }
            if (!valid) blockers.add("Verifică manual regula obligatorie pentru " + targets.joinToString(", ", transform = ::name) + ".")
        }
    }
}

private fun WorkspaceFlow.showSeatingReview(review: SeatingReview) = with(review) {
    page("Propunerea de așezare", { tables(id) }, plan.operationName)
    card("Scor · " + data.getInt("score") + "/100",
        "Alocări noi · ${additions.size}\nLocuri păstrate · ${existing.size}\nFără masă · ${unassigned.size}")
    if (blockers.isNotEmpty()) card("Aplicare blocată", blockers.joinToString("\n"))
    if (unassigned.isNotEmpty()) card("Rămân fără masă", unassigned.joinToString(", ", transform = ::name))
    if (warnings.isNotEmpty()) card("Atenționări", warnings.joinToString("\n") { warning ->
        if (warning.startsWith("GROUP_UNASSIGNED:household:")) {
            val group = guests.values.firstOrNull { it.planString("householdId") == warning.substringAfterLast(':') }
            "Grup fără locuri · " + (group?.planString("householdName") ?: "Verifică persoanele fără masă.")
        } else "Verifică regulile planului."
    })
    if (preferences.isNotEmpty()) card("Preferințe neîndeplinite", preferences.joinToString("\n") { rule ->
        val pair = rule.split(':')
        val label = if (pair.first() == "PREFER_TOGETHER") "Împreună" else "Separat"
        "$label · " + pair.drop(1).joinToString(" și ", transform = ::name)
    })
    val occupants = expected.keys.groupBy { expected.getValue(it).table }
    for ((tableId, table) in byTable) {
        val people = occupants[tableId].orEmpty()
        if (people.isEmpty()) continue
        card(table.operationName + " · ${people.size}/" + table.getInt("capacity"), people.joinToString("\n") { guest ->
            val reasons = when {
                existing[guest]?.locked == true -> "loc blocat, păstrat"
                guest in existing -> "loc păstrat"
                else -> rows.getValue(guest).stringsForSeating("rationale").map { reason ->
                    when (reason) {
                        "household_together" -> "cu grupul"
                        "plus_one_with_primary" -> "însoțitor"
                        "child_with_household" -> "copil cu familia"
                        "accessible_capacity" -> "locuri accesibile"
                        else -> "alocare propusă"
                    }
                }.distinct().joinToString(", ")
            }
            name(guest) + " · " + reasons
        })
    }
    when {
        !peopleCan("seating.assign") -> text("Poți consulta propunerea. Pentru aplicare ai nevoie de dreptul de a așeza participanți.")
        blockers.isNotEmpty() -> text("Rezolvă blocajele în plan înainte de a cere o altă propunere.")
        additions.isEmpty() -> text("Nu sunt locuri noi de atribuit.")
        else -> {
            text("Se adaugă doar alocările noi. Publicarea planului se face separat.")
            button("Aplică propunerea") {
                confirm("Adaugi persoanele la mese?",
                    "Alocări noi · ${additions.size}\nFără masă · ${unassigned.size}\nPreferințe neîndeplinite · ${preferences.size}\nLocurile deja atribuite rămân neschimbate.",
                    "Aplică") { applySeatingReview(review) }
            }
        }
    }
    button("Înapoi la plan", false) { tables(id) }
}

private fun WorkspaceFlow.applySeatingReview(review: SeatingReview) = with(review) {
    val workspace = event.id
    if (!peopleCan("seating.assign") || !peopleCan("seating.read") || workspace != plan.planId("workspaceId"))
        return@with restricted()
    val endpoint = path("/seating-plans/$id")
    val proposal = "$endpoint/suggestions/$suggestion"
    val route = if (additionsOnly) "$endpoint/assignments" else "$proposal/apply"
    val method = if (additionsOnly) "PUT" else "POST"
    val match = if (additionsOnly) plan.planVersion() else version
    val payload = if (additionsOnly) body("assignments" to JSONArray(additions.map { (guest, target) ->
        body("guestId" to guest, "tableId" to target.table, "source" to "suggestion").apply {
            target.seat?.let { put("seatId", it) }
        }
    }), "removeAssignmentIds" to JSONArray()) else body("confirmConflicts" to false, "replaceUnlockedAssignments" to false)
    val intent = EventEntryIntent(activity, access.identity.userId, "$method:$route:$match", payload)
    request(call = {
        val account = WorkspaceSummary.parseList(fetch("/workspaces") as JSONArray).firstOrNull { it.id == workspace }
        if (account == null || account.status != "active" || "seating.read" !in account.capabilities ||
            "seating.assign" !in account.capabilities) throw ApiError("", 403)
        val current = fetch(proposal) as JSONObject
        val latest = fetch(endpoint) as JSONObject
        if (!plan.sameSeatingInputs(latest) || current.planVersion() != version ||
            current.planId() != suggestion || current.planId("workspaceId") != workspace ||
            current.planId("seatingPlanId") != id || current.getString("status") != "ready_for_review")
            return@request false
        val checked = SeatingReview(latest, current)
        if (checked.blockers.isNotEmpty() || checked.expected != expected || checked.additionsOnly != additionsOnly)
            return@request false
        val saved = fetch(route, method, payload, match, intent.key()) as JSONObject
        intent.complete()
        val updated = fetch(endpoint) as JSONObject
        check(updated.planId() == id && updated.planId("workspaceId") == workspace &&
            updated.planVersion() == saved.getInt(if (additionsOnly) "version" else "planVersion") &&
            updated.planVersion() > plan.planVersion() && updated.occupiedSeats() == expected)
        if (!additionsOnly) {
            val applied = fetch(proposal) as JSONObject
            check(applied.planId() == suggestion && applied.planId("workspaceId") == workspace &&
                applied.getString("status") == "applied" && applied.planVersion() == saved.getInt("suggestionVersion"))
        }
        true
    }, failure = { error ->
        if (error is ApiError && error.status == 403) restricted() else {
            page("Verifică alocările", { tables(id) }, plan.operationName)
            text(if (error is ApiError && error.status in listOf(409, 412)) "Planul sau propunerea s-a schimbat."
                else "Nu am putut confirma rezultatul. Verifică locurile din plan înainte de a încerca din nou.")
            button("Deschide planul") { tables(id) }
        }
    }) { confirmed ->
        page(if (confirmed) "Alocări verificate" else "Plan modificat", { tables(id) }, plan.operationName)
        if (confirmed) {
            card("Alocări noi · ${additions.size}", "Locuri păstrate · ${existing.size}\nFără masă · ${unassigned.size}")
            text("Planul a fost salvat. Publică-l separat când ești gata.")
        } else text("Datele s-au schimbat. Nu am aplicat propunerea. Revino la plan pentru o nouă verificare.")
        button("Deschide planul") { tables(id) }
    }
}
