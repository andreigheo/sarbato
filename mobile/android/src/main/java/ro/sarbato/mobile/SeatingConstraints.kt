package ro.sarbato.mobile

import org.json.JSONObject

private val ruleTypes = linkedMapOf(
    "keep_together" to "La aceeași masă", "keep_apart" to "La mese diferite",
    "prefer_together" to "Preferabil împreună", "prefer_apart" to "Preferabil separat",
    "must_be_at_table" to "La o anumită masă", "must_not_be_at_table" to "Evită o anumită masă",
    "accessible_seat_required" to "Loc accesibil", "near_exit" to "Aproape de ieșire",
    "near_stage" to "Aproape de scenă", "custom" to "Regulă personalizată"
)
private val rulePriorities = linkedMapOf("low" to "Mică", "medium" to "Medie", "high" to "Mare", "critical" to "Critică")
private val pairTypes = setOf("keep_together", "keep_apart", "prefer_together", "prefer_apart")
private val tableTypes = setOf("must_be_at_table", "must_not_be_at_table")
private val manualTypes = setOf("near_exit", "near_stage", "custom")
private val oppositeTypes = setOf(setOf("keep_together", "keep_apart"),
    setOf("prefer_together", "prefer_apart"), tableTypes)

internal fun WorkspaceFlow.seatingRules(plan: JSONObject) {
    if (!hasEvent || "seating.read" !in event.capabilities || plan.planString("workspaceId") != event.id)
        return restricted()
    SeatingRules(this, plan).list()
}

private class SeatingRules(val flow: WorkspaceFlow, val plan: JSONObject) {
    private val id = plan.planId()
    private val workspace = flow.event.id
    private val route = flow.path("/seating-plans/$id")
    private val rules = plan.planItems("constraints")
    private val guests = plan.planItems("guests").associateBy { it.planId() }
    private val tablesById = plan.planItems("tables").associateBy { it.planId() }
    private val assignments = plan.planItems("assignments").associateBy { it.planId("guestId") }
    private val issues = plan.planItems("issues").filter { it.optString("status") == "open" }
    private val writable = flow.peopleCan("seating.write") && plan.planString("status") in
        setOf("draft", "ready", "published") && !plan.optBoolean("locked")

    private fun groupName(group: String): String {
        val members = guests.values.filter { it.planString("householdId") == group }
        return members.firstOrNull()?.planString("householdName")
            ?: members.joinToString(", ") { it.personName() }.ifBlank { "Grup indisponibil" }
    }

    private fun locked(guest: String): Boolean {
        val assigned = assignments[guest] ?: return false
        return assigned.optBoolean("locked") || tablesById[assigned.planString("seatingTableId")]?.optBoolean("locked") == true
    }

    private fun blocked(rule: JSONObject): Boolean {
        val group = rule.planString("householdId")
        return rule.optBoolean("locked") || tablesById[rule.planString("tableId")]?.optBoolean("locked") == true ||
            listOfNotNull(rule.planString("guestId"), rule.planString("relatedGuestId")).any(::locked) ||
            (group != null && guests.values.any { it.planString("householdId") == group && locked(it.planId()) })
    }

    private fun detail(rule: JSONObject): String {
        val parts = mutableListOf<String>()
        val names = listOfNotNull(rule.planString("guestId"), rule.planString("relatedGuestId"))
            .map { guests[it]?.personName()?.ifBlank { null } ?: "Participant indisponibil" }
        if (names.isNotEmpty()) parts.add(names.joinToString(" și "))
        rule.planString("householdId")?.let { parts.add("Grup · " + groupName(it)) }
        rule.planString("tableId")?.let { parts.add("Masă · " + (tablesById[it]?.operationName ?: "Indisponibilă")) }
        val mode = if (rule.optBoolean("required")) "Obligatorie" else "Preferință"
        parts.add("$mode · Prioritate " + (rulePriorities[rule.planString("priority")] ?: "nespecificată").lowercase(planRo))
        rule.planString("reason")?.let(parts::add)
        if (rule.planString("type") in manualTypes) parts.add("Verifică manual poziția în sală.")
        val ruleId = rule.planString("id")
        if (ruleId != null) {
            issues.filter { it.planString("dedupeKey") in setOf("accessibility:$ruleId", "constraint:$ruleId") }
                .forEach { parts.add(it.planString("detailsRedacted") ?: "Verifică repartizarea.") }
        }
        return parts.joinToString("\n")
    }

    fun list(): Unit = with(flow) {
        sectionPage("Reguli de așezare", { tables(id) })
        text(plan.operationName, true)
        if (plan.optBoolean("hasUnpublishedChanges")) text("Planul are modificări nepublicate.")
        if (writable) button("Adaugă o regulă") { chooseType() }
        else text("Poți doar consulta regulile acestui plan.")
        if (rules.isEmpty()) text("Nu există încă reguli de așezare.")
        rules.forEach { rule ->
            val title = ruleTypes[rule.planString("type")] ?: "Regulă de așezare"
            card(title, detail(rule))
            if (writable && blocked(rule)) text("Deblochează mai întâi masa sau repartizarea.")
            else if (writable) button("Șterge regula", false) {
                confirm("Ștergi regula?", "$title\n" + detail(rule) + "\nRepartizările rămân neschimbate.", "Șterge") {
                    change(rule, remove = true)
                }
            }
        }
        button("Actualizează regulile", false) { reload() }
    }

    private fun chooseType(): Unit = with(flow) {
        sectionPage("Regulă nouă", { list() })
        text("Regula nu mută participanții și nu publică planul.")
        if (guests.values.none { it.optBoolean("eligible") && !locked(it.planId()) }) {
            text("Ai nevoie de un participant confirmat, fără repartizare blocată.")
            return@with
        }
        ruleTypes.forEach { (type, label) -> button(label, false) { form(type) } }
    }

    private fun form(type: String): Unit = with(flow) {
        val title = ruleTypes.getValue(type)
        sectionPage(title, { chooseType() })
        val available = guests.values.filter { it.optBoolean("eligible") && !locked(it.planId()) }
        val tables = tablesById.values.filterNot { it.optBoolean("locked") }
        if (type in pairTypes && available.size < 2) {
            text("Ai nevoie de doi participanți confirmați, fără repartizări blocate.")
            return@with
        }
        if (type in tableTypes && tables.isEmpty()) {
            text("Adaugă sau deblochează o masă în plan.")
            return@with
        }
        val labels = available.map { person ->
            listOfNotNull(person.personName(), person.planString("householdName")).joinToString(" · ")
        }
        val groups = if (type in tableTypes) available.mapNotNull { it.planString("householdId") }.distinct()
            .filter { group -> guests.values.none { it.planString("householdId") == group && locked(it.planId()) } }
            else emptyList()
        val first = peopleChoice(if (groups.isEmpty()) "Participant" else "Participant sau grup",
            labels + groups.map { "Grup · " + groupName(it) })
        val second = if (type in pairTypes) peopleChoice("Al doilea participant", labels, 1) else null
        val table = if (type in tableTypes) peopleChoice("Masă", tables.map { it.operationName }) else null
        val priority = peopleChoice("Prioritate", rulePriorities.values.toList(), 1)
        val required = check("Regulă obligatorie", !type.startsWith("prefer_") && type !in manualTypes)
        val reason = input(if (type == "custom") "Descrierea regulii" else "Motiv, opțional", limit = 1000)
        if (type in manualTypes) text("Verifică manual poziția în sală.")
        if (groups.isNotEmpty()) text("Regulile obligatorii pentru grup sunt folosite la propunerea așezării. Verifică manual repartizarea grupului.")
        button("Verifică regula") {
            val person = available.getOrNull(first.selectedItemPosition)
            val group = groups.getOrNull(first.selectedItemPosition - available.size)
            val other = second?.let { available[it.selectedItemPosition] }
            if (other != null && other == person) return@button message("Alege două persoane diferite.")
            if (type == "custom" && !validFields(reason)) return@button
            val rule = body("type" to type, "required" to required.isChecked,
                "priority" to rulePriorities.keys.elementAt(priority.selectedItemPosition))
            person?.let { rule.put("guestId", it.planId()) }
            group?.let { rule.put("householdId", it) }
            other?.let { rule.put("relatedGuestId", it.planId()) }
            table?.let { rule.put("tableId", tables[it.selectedItemPosition].planId()) }
            if (reason.entryValue.isNotBlank()) rule.put("reason", reason.entryValue)
            if (rules.any { matches(it, rule) })
                return@button message("Regula există deja. Verifică lista înainte de a continua.")
            if (rules.any { sameTargets(it, rule) && setOf(it.getString("type"), type) in oppositeTypes })
                return@button message("Regula contrazice o regulă existentă pentru aceeași selecție.")
            confirm("Adaugi regula?", "$title\n" + detail(rule) + "\nRepartizările rămân neschimbate.", "Adaugă") {
                change(rule, remove = false)
            }
        }
    }

    private fun sameTargets(a: JSONObject, b: JSONObject): Boolean {
        fun participants(row: JSONObject) = listOfNotNull(row.planString("guestId"), row.planString("relatedGuestId")).sorted()
        return participants(a) == participants(b) &&
            listOf("householdId", "tableId").all { a.planString(it) == b.planString(it) }
    }

    private fun matches(a: JSONObject, b: JSONObject) = sameTargets(a, b) &&
        a.optBoolean("required") == b.optBoolean("required") &&
        listOf("type", "priority", "reason").all { a.planString(it) == b.planString(it) }

    private fun SarbatoApi.readPlan(): JSONObject {
        val fresh = fetch(route) as JSONObject
        check(fresh.planId() == id && fresh.planId("workspaceId") == workspace)
        check(fresh.planItems("constraints").all { it.planId("workspaceId") == workspace && it.planId("seatingPlanId") == id })
        return fresh
    }

    private fun reload() {
        flow.request(call = { readPlan() }) { flow.seatingRules(it) }
    }

    private fun change(rule: JSONObject, remove: Boolean) {
        if (!writable || blocked(rule)) return
        // POST does not accept a plan version or guarantee replay. Check before writing and never auto-retry.
        flow.request(call = {
            val current = readPlan()
            val latest = SeatingRules(flow, current)
            if (current.planVersion() != plan.planVersion() || current.planString("status") != plan.planString("status") ||
                !latest.writable || latest.blocked(rule)) throw ApiError("VERSION_CONFLICT", 412)
            if (!remove) {
                val people = listOfNotNull(rule.planString("guestId"), rule.planString("relatedGuestId"))
                if (people.any { latest.guests[it]?.optBoolean("eligible") != true } ||
                    rule.planString("tableId")?.let { it !in latest.tablesById } == true ||
                    rule.planString("householdId")?.let { group ->
                        latest.guests.values.none { it.planString("householdId") == group && it.optBoolean("eligible") }
                    } == true) throw ApiError("VERSION_CONFLICT", 412)
            }
            val endpoint = "$route/constraints"
            val ruleId = if (remove) {
                val target = rule.planId()
                val row = current.planItems("constraints").singleOrNull { it.planId() == target }
                if (row?.planVersion() != rule.planVersion()) throw ApiError("VERSION_CONFLICT", 412)
                val result = fetch("$endpoint/$target", "DELETE", version = rule.planVersion()) as JSONObject
                check(result.getBoolean("deleted") && result.planId() == target)
                target
            } else {
                if (current.planItems("constraints").any { matches(it, rule) }) throw ApiError("VERSION_CONFLICT", 412)
                (fetch(endpoint, "POST", rule) as JSONObject).planId()
            }
            val fresh = readPlan()
            check(fresh.planVersion() > current.planVersion())
            val stored = fresh.planItems("constraints").singleOrNull { it.planId() == ruleId }
            check(if (remove) stored == null else stored != null && matches(stored, rule))
            fresh
        }, failure = { error ->
            when {
                error is ApiError && error.status == 403 -> flow.restricted()
                error is ApiError && error.status == 404 -> flow.peopleTables()
                error is ApiError && error.status in listOf(400, 422, 429) -> flow.message(error.explanation)
                else -> {
                    flow.sectionPage("Verifică regulile", { flow.tables(id) })
                    flow.text("Planul s-a schimbat sau rezultatul nu poate fi confirmat. Recitește regulile înainte de o nouă modificare.")
                    flow.button("Actualizează regulile") { reload() }
                }
            }
        }) { fresh ->
            flow.seatingRules(fresh)
            flow.message(if (remove) "Regula a fost ștearsă." else "Regula a fost adăugată.")
        }
    }
}
