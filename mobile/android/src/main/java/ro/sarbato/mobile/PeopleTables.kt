package ro.sarbato.mobile

import android.text.InputType
import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONObject

internal fun WorkspaceFlow.peopleTables(returnTo: () -> Unit = { logistics() }) {
    request(call = { (fetch(path("/seating-plans")) as JSONObject).peopleItems() }) { plans ->
        sectionPage("Planul meselor", back = returnTo)
        text(event.title)
        if (plans.isEmpty()) text("Nu ai creat încă un plan de mese.")
        plans.forEach { plan ->
            card(plan.operationName, "Mese · " + plan.getInt("tableCount") + "   Persoane · " + plan.getInt("assignmentCount")) {
                tables(plan.operationId)
            }
        }
        if (peopleCan("seating.write")) button("Plan nou") { planMoments({ peopleTables(returnTo) }) { newSeating(it) } }
    }
}

private fun WorkspaceFlow.newSeating(momentId: String) {
    request(call = {
        (fetch(path("/venue-spaces")) as JSONObject).peopleItems().filter { it.optString("weddingEventId") == momentId }
    }) { venues ->
        page("Plan nou", back = { peopleTables() })
        val name = input("Nume plan", limit = 180)
        val room = peopleChoice("Spațiu", listOf("Spațiu nou") + venues.map { it.operationName })
        val venueName = input("Numele spațiului nou", limit = 180)
        button("Creează planul") save@{
            if (!validFields(name)) return@save
            val selected = venues.getOrNull(room.selectedItemPosition - 1)
            if (selected == null && !validFields(venueName)) return@save
            val venue = body("name" to venueName.entryValue, "weddingEventId" to momentId, "widthUnits" to 100,
                "heightUnits" to 70, "unit" to "arbitrary_grid")
            val title = name.entryValue
            val key = EventEntryIntent(activity, access.identity.userId, path("/seating-plans"), body(
                "name" to title, "venue" to (selected?.operationId ?: venue)))
            request(call = {
                val unique = key.key()
                val venueId = selected?.getString("id") ?: (fetch(path("/venue-spaces"), "POST", venue,
                    key = "$unique-space") as JSONObject).getString("id")
                val payload = body("weddingEventId" to momentId, "venueSpaceId" to venueId, "name" to title)
                (fetch(path("/seating-plans"), "POST", payload, key = unique) as JSONObject).operationId
            }) {
                key.complete()
                tables(it)
            }
        }
    }
}

internal fun WorkspaceFlow.tables(id: String) {
    val endpoint = "/seating-plans/$id"
    request(call = {
        (fetch(path(endpoint)) as JSONObject).also {
            check(it.operationId == id && it.planString("workspaceId") == event.id)
        }
    }) { plan ->
        sectionPage(plan.operationName, back = { peopleTables() })
        text(event.title)
        val tables = plan.peopleItems("tables")
        val assignments = plan.peopleItems("assignments")
        val guests = plan.peopleItems("guests")
        val eligible = guests.filter { it.optBoolean("eligible") }
        val total = ui.text("Confirmări · " + eligible.size + "   Locuri · " + tables.sumOf { it.getInt("capacity") }, 22, 680)
        val seated = ui.text("Persoane așezate · " + assignments.size, 21, 500, explicitColor = ui.directoryMuted)
        val inline = total.paint.measureText(total.text.toString()) + seated.paint.measureText(seated.text.toString()) +
            ui.gap(18) <= ui.px(444)
        add(LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            if (!inline) orientation = LinearLayout.VERTICAL
            total.gravity = Gravity.START
            seated.gravity = Gravity.START
            addView(total, if (inline) LinearLayout.LayoutParams(0, -2, 1f) else LinearLayout.LayoutParams(-1, -2))
            addView(seated, LinearLayout.LayoutParams(-2, -2).apply { if (!inline) topMargin = ui.gap(6) })
        }, 12)
        val open = plan.peopleItems("issues").count { it.optString("status") in setOf("open","acknowledged") }
        if (open > 0) card("Probleme de verificat · $open") { seatingProblems(plan) }
        seatingMap(plan)
        if (peopleCan("seating.write")) button("Masă nouă") { tableEditor(plan) }
        for ((index,table) in tables.withIndex()) {
            val occupants = assignments.filter { it.optString("seatingTableId") == table.operationId }
                .map { it.getString("guestId") }.toSet()
            val names = guests.filter { it.getString("id") in occupants }.joinToString(", ") { it.personName() }
            val label = listOfNotNull(table.opt("zone") as? String, names.ifEmpty { null }).joinToString("\n")
            card("${index+1}. " + table.operationName + " · " + occupants.size + "/" + table.getInt("capacity"), label) { tableSeats(plan,table) }
            if (peopleCan("seating.write") && !table.optBoolean("locked")) {
                pairedActions("Editează " + table.operationName, { tableEditor(plan, table) },
                    "Poziție · " + table.operationName, { geometry(plan, table) })
            }
        }
        if (peopleCan("seating.assign") && plan.acceptsGroupSeating()) {
            text("Așezare pe grupuri", true)
            val participants = if ("guest.read" in event.capabilities) null else guests.filter { it.optBoolean("eligible") || it.optBoolean("assigned") }
            fun offer(list: List<JSONObject>) {
                page("Alege grupul", back = { tables(id) })
                if (list.isEmpty()) text("Nu sunt participanți disponibili.")
                list.groupBy { it.getString("householdId") }.values.forEach { group ->
                    val name = group.first().opt("householdName") as? String ?: group.first().personName()
                    card(name, group.joinToString(", ") { it.personName() }) { assignGroup(plan, group, name) { tableEditor(plan) } }
                }
            }
            button("Așază un grup") {
                if (participants != null) offer(participants)
                else request(call = { activeParticipants(path("/guests")) }) { offer(it) }
            }
        }
        button("Reguli de așezare",false) { seatingRules(plan) }
        if (open == 0) button("Verifică așezarea",false) { seatingProblems(plan) }
        if (peopleCan("seating.read") && peopleCan("seating.generate_suggestion"))
            button("Sugestii de așezare",false) { seatingSuggestions(plan) }
        if (peopleCan("seating.export")) button("Exportă planul",false) { seatingExports(plan) }
        publishLogistics(plan, endpoint, "seating") { tables(id) }
    }
}

private fun WorkspaceFlow.tableEditor(plan: JSONObject, table: JSONObject? = null) {
    val id = plan.operationId
    sectionPage(if (table == null) "Masă nouă" else "Editează masa", { tables(id) })
    val label = input("Nume masă", table?.operationName.orEmpty(), limit = 80)
    val shape = tableShape(table?.optString("shape"))
    val capacity = input("Capacitate", table?.optString("capacity") ?: "8", InputType.TYPE_CLASS_NUMBER, 4)
    ui.content.removeView(capacity)
    val adjust = android.widget.LinearLayout(activity).apply { gravity = android.view.Gravity.CENTER_VERTICAL }
    fun step(label: String, description: String, change: Int) = ui.action(label,false) {
        val next = ((capacity.entryValue.toIntOrNull() ?: 0) + change).coerceIn(1,9999)
        capacity.setText(next.toString())
        capacity.setSelection(capacity.length())
    }.apply {
        ui.glyph(this, 25)
        contentDescription = description
        minWidth = 0
        minimumWidth = 0
        background = android.graphics.drawable.InsetDrawable(ui.box(ui.directoryTint, radius = 10),
            (ui.minTouch - ui.gap(50)) / 2)
        setPadding(0, 0, 0, 0)
    }
    capacity.gravity = android.view.Gravity.CENTER
    capacity.accessibilityLiveRegion = android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE
    adjust.addView(step("−","Elimină un loc",-1),ui.minTouch,ui.minTouch)
    adjust.addView(capacity,android.widget.LinearLayout.LayoutParams(0,-2,1f).apply {
        marginStart = ui.px(10)
        marginEnd = ui.px(10)
    })
    adjust.addView(step("+","Adaugă un loc",1),ui.minTouch,ui.minTouch)
    add(adjust,8)
    val zone = input("Zonă", table?.opt("zone") as? String ?: "", limit = 100)
    button(if (table == null) "Adaugă masa" else "Salvează") save@{
        if (!validFields(label, capacity)) return@save
        val seats = capacity.entryValue.toIntOrNull() ?: 0
        if (seats < maxOf(1, table?.optInt("assigned") ?: 0)) {
            activity.editError(capacity, "Păstrează suficiente locuri pentru toți participanții așezați.")
            return@save
        }
        val payload = body("name" to label.entryValue, "label" to label.entryValue,
            "shape" to shape(), "capacity" to seats, "zone" to zone.entryValue)
        val endpoint = "/seating-plans/$id/tables"
        if (table == null) {
            val n = plan.getJSONArray("tables").length()
            payload.put("x", 55 + n % 6 * 175).put("y", 50 + n / 6 * 148).put("position", n)
                .put("width", if (shape() == "rectangle") 104 else 84).put("height", if (shape() == "rectangle") 64 else 84)
            operationWrite(endpoint, payload) { tables(id) }
        } else {
            val current = table.peopleItems("seats").sortedByDescending { it.optInt("position") }
            val assigned = plan.peopleItems("assignments").mapNotNull { it.planString("seatingSeatId") }.toSet()
            val removed = current.filterNot { it.operationId in assigned }.take((current.size-seats).coerceAtLeast(0))
            val unusable = (current - removed.toSet()).count { it.optString("status") != "available" }
            if (seats - unusable < table.getInt("assigned")) {
                activity.editError(capacity,"Nu rămân suficiente locuri după excluderea celor blocate sau rezervate.")
                return@save
            }
            fun update() = operationWrite(endpoint + "/" + table.operationId, payload, "PATCH", table.recordVersion) { tables(id) }
            val special = removed.filter { it.optBoolean("accessible") || it.optString("status") != "available" ||
                it.recordVersion > 1 }
            if (special.isNotEmpty()) confirm("Reduci numărul de locuri?",
                "Se pierd setările locurilor " + special.joinToString(", ") { it.getString("label") } + ".", "Redu capacitatea", ::update)
            else update()
        }
    }
    if (table != null && table.optInt("assigned") == 0) button("Șterge masa",false) {
        if (plan.peopleItems("constraints").any { it.planString("tableId") == table.operationId }) {
            message("Elimină mai întâi regulile de așezare care folosesc această masă.")
            return@button
        }
        confirm("Ștergi masa?",table.operationName + " și locurile ei vor fi eliminate din plan.", "Șterge") {
            request(call = {
                fetch(path("/seating-plans/$id/tables/${table.operationId}"),"DELETE",version=table.recordVersion)
            }) { tables(id) }
        }
    }
}
