package ro.sarbato.mobile

import android.view.View
import android.view.Gravity
import android.widget.RadioButton
import android.widget.RadioGroup
import org.json.JSONArray
import org.json.JSONObject

internal fun JSONObject.acceptsGroupSeating() =
    planString("status") in setOf("draft", "ready", "published") && !optBoolean("locked")

internal fun WorkspaceFlow.assignGroup(plan: JSONObject, group: List<JSONObject>, name: String, create: () -> Unit) {
    if (!peopleCan("seating.assign") || !peopleCan("seating.read") ||
        plan.planString("workspaceId") != event.id || !plan.acceptsGroupSeating()) return restricted()
    GroupSeating(this, plan, group, name, create).choose()
}

private data class Placement(val free: Int, val needed: Int, val seats: Map<String, String?>,
                             val problem: String? = null) {
    val possible get() = problem == null && needed <= free
    fun detail() = when {
        free < needed -> "Locuri insuficiente · $free din $needed"
        problem != null -> problem
        needed == 0 -> "Toată selecția este deja la această masă."
        else -> "Locuri disponibile · $free"
    }
}

private class GroupSeating(val flow: WorkspaceFlow, val plan: JSONObject, val group: List<JSONObject>,
                           val name: String, val create: () -> Unit) {
    private val id = plan.planId()
    private val household = group.first().planId("householdId")
    private val members = group.associateBy { it.planId() }
    private val selected = members.keys.toMutableSet()
    private val people = plan.planItems("guests").associateBy { it.planId() }
    private val assignments = plan.planItems("assignments").associateBy { it.planId("guestId") }
    private val fixed = assignments.values.mapNotNull { it.planString("seatingSeatId") }.toSet()
    private val tablesById = plan.planItems("tables").associateBy { it.planId() }
    private val available = tablesById.values.filterNot { it.optBoolean("locked") }
    private val required = plan.planItems("constraints").filter { it.optBoolean("required") }
    private val directory = "guest.read" in flow.event.capabilities
    private var together = true
    private var reason = ""

    private fun assigned(guest: String) = assignments[guest]?.planString("seatingTableId")
    private fun eligible(guest: String) = people[guest]?.optBoolean("eligible") == true

    // Count only new occupants. An assignment at the chosen table is left untouched,
    // including its lock, fixed chair, original source and previous exception reason.
    private fun review(table: JSONObject): Placement {
        val target = table.planId()
        val free = (table.availableCapacity() - table.getInt("assigned")).coerceAtLeast(0)
        val moving = selected.filter { assigned(it) != target }
        fun blocked(problem: String) = Placement(free, moving.size, emptyMap(), problem)
        if (selected.isEmpty()) return blocked("Selectează cel puțin o persoană.")
        if (moving.size > 500) return blocked("Planul acceptă cel mult 500 de modificări simultan.")
        if (table.optBoolean("locked") || moving.any {
            assignments[it]?.optBoolean("locked") == true || tablesById[assigned(it)]?.optBoolean("locked") == true
        }) return blocked("Grupul conține poziții blocate. Verifică așezarea înainte de a muta grupul.")
        if (moving.size > free) return blocked("Grupul nu încape la această masă.")
        fun destination(person: String) = if (person in selected) target else assigned(person)
        val accessible = mutableSetOf<String>()
        for (rule in required) {
            val person = rule.planString("guestId")
            val other = rule.planString("relatedGuestId")
            val groupRule = rule.planString("householdId") == household
            if (person !in selected && other !in selected && !groupRule) continue
            val tableId = rule.planString("tableId")
            when (rule.planString("type")) {
                "must_be_at_table" -> if (tableId != target) return blocked("Regula obligatorie cere o altă masă.")
                "must_not_be_at_table" -> if (tableId == target) return blocked("O regulă interzice această masă.")
                "keep_together", "keep_apart" -> if (person != null && other != null) {
                    val first = destination(person)
                    val second = destination(other)
                    if (first != null && second != null && ((first == second) != (rule.planString("type") == "keep_together")))
                        return blocked("Verifică regula obligatorie privind așezarea împreună sau separat.")
                }
                "accessible_seat_required" -> if (groupRule) accessible.addAll(selected)
                    else if (person != null) accessible.add(person)
            }
        }
        val seats = table.planItems("seats").filter { it.optBoolean("accessible") && it.planString("status") == "available" }
        val usable = seats.filter { it.planId() !in fixed }.sortedBy { it.getInt("position") }.iterator()
        val positions = linkedMapOf<String, String?>()
        for (guest in moving) {
            positions[guest] = if (guest !in accessible) null else if (usable.hasNext()) usable.next().planId()
                else return blocked("Nu sunt suficiente locuri accesibile libere.")
        }
        if (accessible.any { it !in moving && seats.none { seat -> seat.planId() == assignments[it]?.planString("seatingSeatId") } })
            return blocked("Verifică mai întâi locul accesibil al persoanei deja așezate.")
        return Placement(free, moving.size, positions)
    }

    private fun preview(recommend: Boolean): (Pair<JSONObject, Placement>?) -> Unit = with(flow) {
        val icon = TableIcon(ui,true)
        // Keep the capacity warning and alternative tables close to the preview.
        val compact = ui.height < ui.px(940) || activity.resources.configuration.fontScale > 1.15f
        val diagramHeight = when {
            !recommend -> if (compact) 142 else 182
            compact -> 194
            else -> 264
        }
        ui.add(icon,ui.px(444),ui.gap(diagramHeight),ui.gap(8))
        val status = ui.text("",20,580).apply {
            gravity = Gravity.CENTER
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
            setPadding(0,0,0,ui.gap(12))
        }
        add(status,0)
        directoryDivider()
        return@with { pair: Pair<JSONObject, Placement>? ->
            icon.visibility = if (pair == null) View.GONE else View.VISIBLE
            status.text = when {
                pair == null && selected.isEmpty() -> "Alege invitații pentru a vedea masa recomandată."
                pair == null -> "Nicio masă compatibilă cu selecția."
                else -> {
                    val (table, placement) = pair
                    icon.preview(table,fixed)
                    val capacity = table.getInt("capacity")
                    val assigned = table.getInt("assigned")
                    val excluded = capacity - table.availableCapacity()
                    val heading = when {
                        placement.needed == 0 -> "Masa actuală"
                        recommend -> "Recomandare"
                        else -> "Selecție"
                    }
                    buildString {
                        append("$heading · ${table.operationName}\n")
                        append("Ocupate $assigned/$capacity · Libere ${placement.free}")
                        if (excluded > 0) append(" · Indisponibile $excluded")
                    }
                }
            }
        }
    }

    fun choose(): Unit = with(flow) {
        sectionPage("Așază grupul", { tables(id) })
        val show = preview(true)
        if (!directory) text("Sunt afișate doar persoanele vizibile în acest plan.")
        add(ui.text("Selectează invitații",28,740,true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        },16)
        fun memberRow(label: String, checked: Boolean, detail: String) = activity.check(label).apply {
            ui.style(this,25,730,true,ui.ink)
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            buttonTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
            isChecked = checked
            setPadding(ui.gap(14),0,0,0)
            add(this,4)
            val inset = compoundPaddingLeft
            add(ui.text(detail,20,470).apply {
                gravity = Gravity.START
                setPadding(inset,0,0,ui.gap(8))
            },0)
            directoryDivider()
        }
        val all = memberRow(name,selected.size == members.size,
            if (members.size == 1) "O persoană" else "${members.size} persoane")
        val boxes = members.mapValues { (guest, member) ->
            val info = listOfNotNull(people[guest]?.optJSONObject("menu")?.planString("name"),
                tablesById[assigned(guest)]?.operationName ?: "Fără masă",
                if (!eligible(guest)) "Fără confirmare" else null,
                if (assignments[guest]?.optBoolean("locked") == true) "Poziție blocată" else null)
            memberRow(member.personName(),guest in selected,info.joinToString(" · "))
        }
        val count = text("", true).apply { accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
        val keep = check("Păstrează familia împreună", together)
        if (members.size == 1) keep.visibility = View.GONE
        val reasonField = if (members.keys.any { !eligible(it) })
            input("Motiv pentru persoanele fără confirmare", reason, limit = 1000) else null
        text("Alege masa", true)
        val cards = available.associateWith { table ->
            card(table.operationName, review(table).detail()) {
                reason = reasonField?.entryValue.orEmpty()
                val choice = review(table)
                when {
                    selected.isEmpty() -> message("Selectează cel puțin o persoană.")
                    !choice.possible -> alternatives(table, choice)
                    choice.needed == 0 -> message(choice.detail())
                    else -> confirmMove(table, choice)
                }
            }
        }
        if (available.isEmpty()) text("Nu există mese disponibile.")
        if (peopleCan("seating.write")) button("Masă nouă") { create() }
        var updating = false
        fun update() {
            updating = true
            all.isChecked = selected.size == members.size
            for ((guest, box) in boxes) box.isChecked = guest in selected
            count.text = when (selected.size) {
                0 -> "Selectează cel puțin o persoană."
                1 -> "Are nevoie de un loc."
                else -> "Au nevoie de ${selected.size} locuri."
            }
            val placements = cards.map { (table, card) ->
                val placement = review(table)
                (card.getChildAt(1) as android.widget.TextView).text = placement.detail()
                table to placement
            }
            show(placements.filter { it.second.possible }.minWithOrNull(
                compareBy<Pair<JSONObject, Placement>> { it.second.needed }
                    .thenBy { it.second.free - it.second.needed }
            ))
            updating = false
        }
        fun toggleAll(yes: Boolean) {
            selected.clear()
            if (yes) selected.addAll(members.keys)
            update()
        }
        keep.setOnCheckedChangeListener { _, enabled ->
            together = enabled
            if (enabled) toggleAll(true)
        }
        all.setOnCheckedChangeListener { _, yes -> if (!updating) toggleAll(yes) }
        boxes.forEach { (guest, box) ->
            box.setOnCheckedChangeListener { _, yes ->
                if (!updating) {
                    if (together) toggleAll(yes)
                    else {
                        if (yes) selected.add(guest) else selected.remove(guest)
                        update()
                    }
                }
            }
        }
        update()
    }

    private fun alternatives(table: JSONObject, choice: Placement): Unit = with(flow) {
        sectionPage("Schimbă masa", { choose() })
        val options = available.map { it to review(it) }.filter { it.second.possible && it.second.needed > 0 }
        val show = if (options.isNotEmpty()) preview(false) else null
        val issue = when {
            choice.free >= choice.needed -> choice.problem.orEmpty()
            choice.free == 1 -> "Un singur loc liber"
            choice.free == 0 -> "Niciun loc liber"
            else -> "Doar ${choice.free} locuri libere"
        }
        card(issue, "${table.operationName} · $name").background =
            ui.box(if (ui.dark) 0xff553015.toInt() else 0xffffe8c9.toInt(), radius = 16)
        if (options.isEmpty()) {
            text("Nu există o masă disponibilă pentru întreaga selecție.")
            if (peopleCan("seating.write")) button("Masă nouă") { create() }
            button("Înapoi la grup", false) { choose() }
            return@with
        }
        text("Selectează o masă disponibilă", true)
        val choices = RadioGroup(activity)
        options.forEach { (destination, placement) ->
            val label = if (placement.free == 1) "un loc liber" else "${placement.free} locuri libere"
            choices.addView(RadioButton(activity).apply {
                this.id = View.generateViewId()
                text = "${destination.operationName} · $label"
                minimumHeight = ui.minTouch
                ui.style(this, 23, 640, false, ui.ink)
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                setPaddingRelative(ui.gap(12),ui.gap(4),ui.gap(8),ui.gap(4))
                buttonTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
            }, -1, -2)
        }
        add(choices)
        var picked = options.first()
        val submit = button("Așază invitații") { confirmMove(picked.first, picked.second) }
        choices.setOnCheckedChangeListener { row, value ->
            val index = row.indexOfChild(row.findViewById<View>(value))
            if (index >= 0) {
                picked = options[index]
                show?.invoke(picked)
                submit.text = "Așază la " + picked.first.operationName.replaceFirstChar { it.lowercase(planRo) }
                for (i in options.indices) row.getChildAt(i).background =
                    if (i == index) ui.box(ui.directoryTint, radius = 15) else null
            }
        }
        choices.check(choices.getChildAt(0).id)
    }

    private fun confirmMove(table: JSONObject, placement: Placement): Unit = with(flow) {
        if (placement.seats.keys.any { !eligible(it) } && reason.length < 3) {
            choose()
            message("Precizează motivul pentru persoanele neconfirmate.")
            return@with
        }
        val names = selected.joinToString(", ") { members.getValue(it).personName() }
        val note = if (selected.size == members.size) "Grupul rămâne împreună."
            else "Muți doar persoanele selectate. Membrii grupului pot ajunge la mese diferite."
        val accessible = placement.seats.values.filterNotNull().map { seat ->
            table.planItems("seats").single { it.planId() == seat }.getString("label")
        }
        val seats = if (accessible.isEmpty()) "" else "\nLocuri accesibile · " + accessible.joinToString(", ")
        confirm("Așază grupul", "$name · ${table.operationName}\n$names\n$note$seats", "Confirmă") {
            commit(table, placement)
        }
    }

    private fun commit(table: JSONObject, placement: Placement): Unit = with(flow) {
        val route = path("/seating-plans/$id")
        val workspace = event.id
        val destination = table.planId()
        val payload = body("assignments" to JSONArray(placement.seats.map { (guest, seat) ->
            body("guestId" to guest, "tableId" to destination, "seatId" to (seat ?: JSONObject.NULL)).apply {
                if (!eligible(guest)) put("overrideReason", reason)
            }
        }))
        val intent = EventEntryIntent(activity, access.identity.userId, "PUT:$route/assignments:${plan.recordVersion}", payload)
        request(call = {
            fun read() = (fetch(route) as JSONObject).also {
                check(it.planId() == id && it.planString("workspaceId") == workspace)
            }
            val freshGroup = if (directory) activeParticipants(path("/guests")).filter {
                it.planString("householdId") == household
            } else null
            val fresh = read()
            val active = freshGroup ?: fresh.planItems("guests").filter { it.planString("householdId") == household }
            val current = GroupSeating(flow, fresh, active.ifEmpty { group }, name, create)
            val target = current.tablesById[destination]
            if (!fresh.acceptsGroupSeating() || fresh.recordVersion != plan.recordVersion ||
                active.map { it.planId() }.toSet() != members.keys || target == null ||
                target.recordVersion != table.recordVersion || selected.any { eligible(it) != current.eligible(it) })
                throw ApiError("VERSION_CONFLICT", 412)
            current.selected.retainAll(selected)
            if (current.review(target) != placement) throw ApiError("VERSION_CONFLICT", 412)
            val result = fetch("$route/assignments", "PUT", payload, plan.recordVersion, intent.key()) as JSONObject
            check(result.getInt("changed") == placement.seats.size)
            val updated = read()
            check(updated.recordVersion >= result.recordVersion && result.recordVersion > plan.recordVersion)
            val rows = updated.planItems("assignments").associateBy { it.planId("guestId") }
            check(selected.all { guest ->
                val expected = if (guest in placement.seats) placement.seats[guest] else assignments[guest]?.planString("seatingSeatId")
                rows[guest]?.planString("seatingTableId") == destination && rows[guest]?.planString("seatingSeatId") == expected
            })
        }, failure = { error ->
            when {
                error is ApiError && error.status == 403 -> restricted()
                error is ApiError && error.status in listOf(400,422) -> message(error.explanation)
                else -> confirm("Verifică așezarea", "Grupul sau planul s-a schimbat ori rezultatul nu poate fi confirmat. Verifică locurile înainte de a continua.",
                    "Reîncarcă") { tables(id) }
            }
        }) {
            intent.complete()
            tables(id)
        }
    }
}
