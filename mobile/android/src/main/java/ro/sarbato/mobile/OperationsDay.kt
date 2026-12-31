package ro.sarbato.mobile

import android.text.InputType
import android.view.Gravity
import android.widget.LinearLayout
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import org.json.JSONObject

internal const val DAY_PLANS = "/event-day/plans"
internal const val CENTER = "/event-day/command-center"

internal fun JSONObject.editableDay() = state() in setOf("DRAFT","READY","PUBLISHED","LIVE","PAUSED")

private fun JSONObject.dayVersion(): JSONObject? {
    val revision = if (state() in setOf("DRAFT","READY")) planString("currentDraftVersionId")
        else planString("liveVersionId") ?: planString("publishedVersionId") ?: planString("currentDraftVersionId")
    return planItems("versions").firstOrNull { it.planId() == revision && it.planString("planId") == planId() &&
        it.planString("workspaceId") == planId("workspaceId") }
}

internal fun JSONObject.dayZone(fallback: ZoneId) =
    dayVersion()?.planString("timezone")?.let { runCatching { ZoneId.of(it) }.getOrNull() } ?: fallback

internal fun Instant.dayTime(zone: ZoneId) =
    atZone(zone).format(DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm",planRo))

internal fun SarbatoApi.readDayPlan(base: String, workspace: String, plan: String): JSONObject {
    val row = fetch("$base$DAY_PLANS/$plan") as JSONObject
    require(row.planId("workspaceId") == workspace && row.planId() == plan)
    val event = row.planId("weddingEventId")
    require(row.planItems("runOfShow").all {
        it.planId("workspaceId") == workspace && it.planId("planId") == plan && it.planId("weddingEventId") == event
    })
    return row
}

// Several child routes check their own version only. Never rely on the state
// captured when a list or dialog was first displayed.
internal fun PlanSession.saveDayChange(plan: String, route: String, payload: JSONObject,
    version: Int? = null, keyed: Boolean = true, observedIncident: Int? = null, done: (JSONObject) -> Unit) {
    val intent = if (keyed) EventEntryIntent(flow.activity,flow.access.identity.userId,flow.path(route),payload) else null
    load({ base ->
        val latest = readDayPlan(base,workspaceId,plan)
        if (!latest.editableDay()) return@load null
        val link = payload.planString("relatedRunOfShowItemId")
        val rows = latest.planItems("runOfShow")
        if (link != null && rows.none { it.planId() == link }) throw ApiError("VERSION_CONFLICT",412)
        if (route.startsWith("/event-day/run-of-show/items/")) {
            val id = route.removePrefix("/event-day/run-of-show/items/").substringBefore('/')
            if (rows.none { it.planId() == id && it.planVersion() == version }) throw ApiError("VERSION_CONFLICT",412)
        }
        if (route == "$DAY_PLANS/$plan/incidents") {
            payload.planString("assignedToMembershipId")?.let { id ->
                if (!can("team.read") || (fetch("$base/members") as JSONObject).planItems("members")
                        .none { it.planId() == id && it.state() == "ACTIVE" }) throw ApiError("VERSION_CONFLICT",412)
            }
            payload.planString("relatedVendorBookingId")?.let { id ->
                if (!can("booking.read") || (fetch("$base/bookings") as JSONObject).planItems()
                        .none { it.planString("workspaceId") == workspaceId && it.planId() == id })
                    throw ApiError("VERSION_CONFLICT",412)
            }
        }
        val incidentId = route.takeIf { it.startsWith("/event-day/incidents/") }
            ?.removePrefix("/event-day/incidents/")?.substringBefore('/')
        if (incidentId != null) {
            val active = latest.planItems("incidents").singleOrNull { it.planId() == incidentId &&
                it.planString("planId") == plan && it.planString("workspaceId") == workspaceId }
            if (active == null || active.planString("weddingEventId") != latest.planString("weddingEventId") ||
                observedIncident != null && active.planVersion() != observedIncident ||
                (!route.endsWith("/transitions") && active.state() in setOf("CLOSED","CANCELLED")))
                throw ApiError("VERSION_CONFLICT",412)
        }
        val result = fetch(base + route,"POST",payload,version,intent?.key()) as JSONObject
        intent?.complete()
        result
    }) { saved ->
        if (saved == null) schedule(plan) else done(saved)
    }
}

internal fun PlanSession.chooseEvent(events: List<JSONObject>, selected: (JSONObject) -> Unit) {
    if (events.isEmpty()) flow.message("Adaugă mai întâi un moment al evenimentului.")
    else choose("Alege momentul", events.map { it.getString("title") + " · " + date(it.planAt("startAt")) }) {
        selected(events[it])
    }
}

internal fun PlanSession.coordination() {
    load({ base ->
        val center = fetch(base + CENTER) as JSONObject
        val current = center.optJSONObject("plan")
        val plans = (fetch(base + DAY_PLANS) as JSONObject).planItems().filter { it.planId("workspaceId") == workspaceId }
        val active = current?.let { readDayPlan(base,workspaceId,it.planId()) }
        Triple(center,plans,active)
    }) { (center, plans, currentPlan) ->
        with(flow) {
            val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
            sectionPage("Coordonarea zilei", { operationsMenu() }, titleSize = if (roomy) 62 else 32)
            val now = center.getJSONObject("now")
            val active = center.optJSONObject("plan")?.takeIf {
                currentPlan != null && currentPlan.editableDay() && it.planId("eventId") == currentPlan.planId("weddingEventId") &&
                    it.planVersion() == currentPlan.planVersion()
            }
            val localZone = active?.planString("timezone")?.let { runCatching { ZoneId.of(it) }.getOrNull() } ?: zone
            val clock = now.planAt("serverTime")
            val dayFormat = DateTimeFormatter.ofPattern("d MMMM yyyy    |    HH:mm", planRo)
            val timeFormat = DateTimeFormatter.ofPattern("HH:mm")
            if (clock != null) add(ui.text(dayFormat.format(clock.atZone(localZone)), if (roomy) 28 else 24, 530).apply {
                setCompoundDrawablesRelative(ui.setupIcon("calendar", if (roomy) 36 else 28), null, null, null)
                compoundDrawablePadding = ui.gap(12)
                gravity = Gravity.CENTER
                setTextColor(ui.directoryMuted)
                minHeight = ui.gap(42)
                if (roomy) {
                    val side = ((ui.px(444) - paint.measureText(text.toString()).toInt() - compoundPaddingStart) / 2)
                        .coerceAtLeast(0)
                    setPaddingRelative(side, 0, side, 0)
                }
            })
            val links = mutableListOf<Pair<LinearLayout, Int>>()

            if (plans.size > 1) button("Alege programul",false) {
                val events = center.planItems("availableEvents").associateBy { it.planId() }
                val labels = plans.map { plan ->
                    val event = events[plan.planId("weddingEventId")]
                    listOfNotNull(plan.getString("name"),plan.stateLabel(),event?.planString("title"),
                        event?.planAt("startAt")?.let { date(it) }).joinToString(" · ")
                }
                choose("Alege programul",labels) { schedule(plans[it].planId()) }
            }
            if (active == null) text(if (currentPlan != null) "Starea programului s-a schimbat. Reîncarcă centrul zilei."
                else "Nu există un program activ pentru acest eveniment.")
            else {
                val id = active.planId()
                val ops = center.getJSONObject("operations")
                val labels = if (can("check_in.read")) listOf("Acum","Program","Prezență") else listOf("Acum","Program")
                segmentSelector(labels, prominent = true) { if (it == 1) schedule(id) else sessions() }
                add(ui.text(active.getString("title"), 23, 660).apply {
                    isFocusable = true
                    minHeight = ui.minTouch
                    setOnClickListener { schedule(active.planId()) }
                }, 3)
                val all = requireNotNull(currentPlan).planItems("runOfShow").sortedBy { it.planAt("plannedStartAt") }
                val current = all.filter { it.state() == "IN_PROGRESS" }
                val (late,upcoming) = all.filter { it.state() in setOf("NOT_STARTED","READY") }
                    .partition { clock != null && it.planAt("plannedStartAt")?.isBefore(clock) == true }
                val next = upcoming.take(5)
                val open = active.editableDay()
                val focus = current.firstOrNull() ?: next.firstOrNull()
                fun stamp(item: JSONObject) = listOfNotNull(
                    item.planAt("plannedStartAt")?.atZone(localZone)?.format(timeFormat),
                    item.planString("locationName"),
                    if (item.optBoolean("isCritical")) "Critic" else null
                ).joinToString(" · ")
                fun inspect(item: JSONObject) {
                    load({ base -> readDayPlan(base,workspaceId,id) }) { data ->
                        val entry = data.planItems("runOfShow").firstOrNull { it.planId() == item.planId() }
                        if (entry == null) schedule(id) else runItem(id, entry, data.editableDay(), data.dayZone(zone))
                    }
                }
                if (focus != null) {
                    val start = focus.planAt("plannedStartAt")
                    val headline = when {
                        active.state() in setOf("DRAFT","READY") -> "În pregătire"
                        active.state() == "PAUSED" -> "Program în pauză"
                        current.isNotEmpty() -> "În desfășurare"
                        clock == null || start == null -> "Urmează"
                        start.atZone(localZone).toLocalDate() != clock.atZone(localZone).toLocalDate() ->
                            start.atZone(localZone).format(DateTimeFormatter.ofPattern("dd.MM.yyyy"))
                        else -> when (val minutes = Duration.between(clock, start).toMinutes()) {
                            0L -> "În mai puțin de un minut"
                            1L -> "Într-un minut"
                            in 2L..59L -> "În $minutes minute"
                            else -> "Mai târziu astăzi"
                        }
                    }
                    val banner = LinearLayout(activity).apply {
                        orientation = LinearLayout.VERTICAL
                        background = ui.box(PLUM, radius = 18)
                        setPadding(ui.px(24),ui.gap(18),ui.px(24),ui.gap(20))
                        minimumHeight = if (roomy) ui.px(155) else ui.minTouch
                        gravity = Gravity.CENTER_VERTICAL
                        setOnClickListener { inspect(focus) }
                        isFocusable = true
                    }
                    fun line(value: String, size: Int, pin: Boolean = false) {
                        banner.addView(ui.text(value, size, if (size > 30) 780 else 560, size > 30).apply {
                            setTextColor(PAPER)
                            gravity = Gravity.START or Gravity.CENTER_VERTICAL
                            minHeight = ui.gap(37)
                            if (size > 30) setPadding(0, ui.gap(7), 0, ui.gap(8))
                            if (pin) {
                                setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.event_entry_pin, 34).apply {
                                    setTint(PAPER)
                                }, null, null, null)
                                compoundDrawablePadding = ui.gap(10)
                            }
                        }, -1, -2)
                    }
                    line("$headline · ${active.stateLabel()}", if (roomy) 29 else 22)
                    line(focus.getString("title"), if (roomy) 68 else 42)
                    line(stamp(focus), if (roomy) 28 else 23, pin = focus.planString("locationName") != null)
                    ui.add(banner, ui.px(if (roomy) 462 else 444), top = ui.gap(7))
                }
                fun summary(label: String, rows: List<JSONObject>) {
                    if (rows.isEmpty()) return
                    text(label, true).apply {
                        isAccessibilityHeading = true
                        minimumHeight = ui.gap(35)
                        letterSpacing = .085f
                        setTextColor(ui.directoryMuted)
                    }
                    rows.take(5).forEach { item ->
                        add(ui.text("${stamp(item)}    ${item.getString("title")}", 23, 560).apply {
                            gravity = Gravity.CENTER_VERTICAL or Gravity.START
                            minHeight = ui.minTouch
                            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.reset_clock, 37).apply {
                                setTint(ui.ink)
                            }, null, null, null)
                            compoundDrawablePadding = ui.gap(22)
                            isFocusable = true
                            setOnClickListener { inspect(item) }
                        }, 3)
                        directoryDivider()
                    }
                    if (rows.size > 5) button("Vezi toate · $label",false) { schedule(id) }
                }
                summary("Acum", current.drop(1))
                summary("În continuare", if (current.isEmpty()) next.drop(1) else next)
                if (upcoming.size > next.size) button("Program complet · ${upcoming.size} momente viitoare",false) { schedule(id) }
                summary("Întârzieri", all.filter { it.state() == "DELAYED" })
                summary("Momente blocate", all.filter { it.state() == "BLOCKED" })
                summary("Ora de început a trecut",late)
                if (can("check_in.read")) {
                    val counts = center.getJSONObject("attendance")
                    val session = center.optJSONObject("checkInSession")
                    card("Prezență", if (session == null) "Alege o sesiune" else
                        "${counts.optInt("checkedInGuests")} din ${counts.optInt("expectedGuests")}") {
                        if (session == null) sessions() else attendance(session.planId())
                    }.also { links.add(it to R.drawable.people_directory_guests) }
                }
                if (can("incident.read")) card("Incidente", "Deschise · ${ops.getInt("openIncidents")}   Critice · ${ops.getInt("criticalIncidents")}") {
                    incidents(id, open)
                }.also { links.add(it to R.drawable.login_warning) }
                card("Verificări", "Deschise · ${ops.getInt("openChecklistItems")}   Blocate · ${ops.getInt("blockedChecklistItems")}") {
                    dayChecks(id, open)
                }.also { links.add(it to R.drawable.plan_task_state) }
                val entry = center.optJSONObject("checkInSession")
                if (entry != null && entry.state() == "OPEN" && can("check_in.read") && can("check_in.write")) {
                    button("Înregistrează sosiri") { attendance(entry.planId()) }
                }
                if (active.state() in setOf("LIVE","PAUSED")) button("Verifică închiderea", false) { finishPlan(active) }
            }
            if (can("guest_moment.read")) {
                val count = if (active == null) null else center.getJSONObject("media").getInt("pendingReview")
                card("Momente",count?.let { "În procesare sau de verificat · $it" } ?: "Fotografiile evenimentului") {
                    moments(if (count != null && count > 0) 1 else 0)
                }.also { links.add(it to R.drawable.studio_photo) }
            }
            if (roomy) for ((row, symbol) in links) {
                val label = row.getChildAt(0) as android.widget.TextView
                val detail = row.getChildAt(1) as android.widget.TextView
                row.orientation = LinearLayout.HORIZONTAL
                row.minimumHeight = ui.px(76)
                row.background = ui.box(ui.paper, ui.directoryRule, 21)
                row.layoutParams = LinearLayout.LayoutParams(ui.px(462), -2).apply { topMargin = ui.gap(18) }
                label.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(31))
                label.setCompoundDrawablesRelative(ui.inlineIcon(symbol, 53).apply { setTint(ui.ink) }, null, null, null)
                label.compoundDrawablePadding = ui.gap(19)
                label.gravity = Gravity.START or Gravity.CENTER_VERTICAL
                label.layoutParams = LinearLayout.LayoutParams(-2, -2)
                detail.setTextColor(ui.directoryMuted)
                detail.gravity = Gravity.END or Gravity.CENTER_VERTICAL
                detail.setPaddingRelative(ui.gap(12), 0, 0, 0)
                detail.setCompoundDrawablesRelative(null, null,
                    ui.inlineIcon(R.drawable.people_directory_next, 36).apply { setTint(ui.ink) }, null)
                detail.compoundDrawablePadding = ui.gap(9)
                detail.layoutParams = LinearLayout.LayoutParams(0, -2, 1f)
            }
            if (active == null && can("check_in.read")) button("Prezență", false) { sessions() }
            if (can("wedding_day.write") && center.planItems("availableEvents").size >= 50)
                text("Pentru un plan nou, centrul zilei afișează primele 50 de momente ale evenimentului.")
            if (can("wedding_day.write")) button("Plan nou") {
                chooseEvent(center.planItems("availableEvents")) { selected ->
                    page("Plan nou", { coordination() }, selected.getString("title"))
                    val name = input("Nume", selected.getString("title"), limit = 180)
                    var day = selected.planAt("startAt")?.atZone(zone)?.toLocalDate() ?: eventDate ?: today
                    val control = button(day.planDate(), false) {}
                    control.setOnClickListener { pickDate(day) { day = it; control.text = it.planDate() } }
                    button("Creează planul") {
                        val value = name.requiredText() ?: return@button
                        saveOperation(DAY_PLANS, body("name" to value, "weddingEventId" to selected.planId(),
                            "timezone" to zone.id, "operationalDate" to day.toString())) { schedule(it.planId()) }
                    }
                }
            }
            plans.filterNot { it.planId() == active?.planId() }.forEach { row -> card(row.getString("name"), row.stateLabel()) { schedule(row.planId()) } }
            if (can("contingency.read")) card("Planuri de rezervă",
                "Verifică impactul unei simulări înainte de a activa un plan.") { reserves() }
            button("Reîncarcă", false) { coordination() }
        }
    }
}

internal fun PlanSession.schedule(id: String, returnTo: () -> Unit = { coordination() }) {
    load({ base -> readDayPlan(base,workspaceId,id) }) { row ->
        with(flow) {
            val items = row.planItems("runOfShow")
            sectionPage(row.getString("name"), returnTo)
            text(row.stateLabel(),true)
            val open = row.editableDay()
            if (!open) text("Program închis. Momentele și incidentele pot fi consultate.")
            if (row.state() in setOf("DRAFT","READY")) text("Programul nu este activ. Modificările se salvează în plan.")
            val operational = row.dayVersion()
            val day = operational?.planString("operationalDate")?.take(10)?.let { java.time.LocalDate.parse(it) }
            val localZone = row.dayZone(zone)
            day?.let { text(it.planDate() + " · $localZone") }
            button("Liste de verificare", false) { dayChecks(id, open) }
            if (can("incident.read")) button("Incidente", false) { incidents(id, open) }
            if (open && can("wedding_day.write")) button("Moment nou") {
                dayItemForm(row)
            }
            if (items.isEmpty()) text("Programul nu are încă momente.")
            if (open && can("wedding_day.write") && items.any { it.shiftEligible() })
                button("Decalează programul", false) { shiftDay(id, items, localZone) }
            items.forEach { item ->
                val delay = item.optInt("delayEstimateMinutes")
                val start = item.planAt("plannedStartAt")?.atZone(localZone)?.format(DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm",planRo))
                card(item.getString("title"), start + " · " +
                    item.stateLabel() + if (delay > 0) " · +$delay min" else "") {
                    runItem(id,item,open,localZone)
                }
            }
            fun transition(route: String, label: String, capability: String = "go_live") {
                if (can("wedding_day.$capability")) button(label, false) {
                    confirmDayTransition(row,route,label)
                }
            }
            when (row.state()) {
                "DRAFT", "READY" -> transition("publish", "Publică programul", "publish")
                "PUBLISHED" -> transition("go-live", "Pornește programul")
                "LIVE" -> transition("pause", "Pune pe pauză")
                "PAUSED" -> transition("go-live", "Reia programul")
            }
            if (row.state() in setOf("LIVE", "PAUSED")) button("Verifică închiderea", false) { finishPlan(row) }
            button("Reîncarcă", false) { schedule(id) }
        }
    }
}

private fun PlanSession.pickDayTime(current: Instant?, day: LocalDate, localZone: ZoneId, done: (Instant) -> Unit) {
    if (localZone == zone) return pickInstant(current,day,done)
    val local = current?.atZone(localZone)
    pickDate(local?.toLocalDate() ?: day) { chosen ->
        android.app.TimePickerDialog(flow.activity,{ _,hour,minute ->
            val selected = chosen.atTime(hour,minute)
            val offsets = localZone.rules.getValidOffsets(selected)
            when (offsets.size) {
                0 -> flow.message("Ora aleasă nu există în $localZone. Alege altă oră.")
                1 -> done(selected.toInstant(offsets.single()))
                else -> flow.selectOption("Ora apare de două ori",offsets.map { "UTC$it" }) {
                    done(selected.toInstant(offsets[it]))
                }
            }
        },local?.hour ?: 10,local?.minute ?: 0,true).show()
    }
}

private fun PlanSession.dayItemForm(plan: JSONObject, item: JSONObject? = null) {
    if (!requireAccess("wedding_day.write") || !plan.editableDay()) return
    val id = plan.planId()
    val localZone = plan.dayZone(zone)
    val day = plan.dayVersion()?.planString("operationalDate")?.take(10)?.let(LocalDate::parse)
        ?: eventDate ?: LocalDate.now(localZone)
    with(flow) {
        fun backToItem() {
            if (item == null) schedule(id) else runItem(id,item,true,localZone)
        }
        page(if (item == null) "Moment nou" else "Editează momentul", ::backToItem)
        val name = input("Titlu", item?.planString("title").orEmpty(), limit = 240)
        val location = input("Loc, opțional",item?.planString("locationName").orEmpty(),limit = 240)
        val details = input("Descriere, opțional",item?.planString("description").orEmpty(),
            InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE,4000)
        val critical = check("Moment critic",item?.optBoolean("isCritical") == true)
        var start = item?.planAt("plannedStartAt")
        var end = item?.planAt("plannedEndAt")
        val time = button(start?.dayTime(localZone) ?: "Data și ora", false) {}
        time.setOnClickListener {
            pickDayTime(start,day,localZone) { start = it; time.text = "Început · " + it.dayTime(localZone) }
        }
        fun endLabel() = end?.let { "Sfârșit · " + it.dayTime(localZone) } ?: "Sfârșit, opțional"
        val until = button(endLabel(),false) {}
        val clear = button("Elimină ora de sfârșit",false) {}
        clear.visibility = if (end == null) android.view.View.GONE else android.view.View.VISIBLE
        until.setOnClickListener {
            val first = start ?: return@setOnClickListener message("Alege ora de început.")
            pickDayTime(end ?: first.plusSeconds(1800), first.atZone(localZone).toLocalDate(),localZone) {
                if (it <= first) message("Sfârșitul trebuie să fie după început.")
                else { end = it; until.text = endLabel(); clear.visibility = android.view.View.VISIBLE }
            }
        }
        clear.setOnClickListener { end = null; until.text = endLabel(); clear.visibility = android.view.View.GONE }
        text("Fus orar · $localZone")
        button(if (item == null) "Adaugă în program" else "Salvează momentul") {
            val value = name.requiredText() ?: return@button
            val instant = start ?: return@button message("Alege ora de început.")
            val finish = end
            if (finish != null && finish <= instant) return@button message("Sfârșitul trebuie să fie după început.")
            val data = body("title" to value, "plannedStartAt" to instant.toString(),
                "plannedEndAt" to (finish?.toString() ?: JSONObject.NULL), "isCritical" to critical.isChecked,
                "locationName" to (location.clean().takeIf(String::isNotEmpty) ?: JSONObject.NULL),
                "description" to (details.clean().takeIf(String::isNotEmpty) ?: JSONObject.NULL))
            if (item == null) {
                val position = (plan.planItems("runOfShow").maxOfOrNull { it.getInt("position") } ?: -1) + 1
                saveDayChange(id,"$DAY_PLANS/$id/run-of-show/items",data.put("position",position)) { schedule(id) }
                return@button
            }
            val summary = buildString {
                append("$value\n${instant.dayTime(localZone)}")
                finish?.let { append(" – ${it.dayTime(localZone)}") }
                append(" · $localZone\nDoar acest moment. Restul programului rămâne neschimbat.")
                if (item.optBoolean("isGuestVisible")) append("\nMomentul este vizibil participanților.")
            }
            confirm("Actualizezi momentul?",summary,"Actualizează") {
                load({ base ->
                    val latest = readDayPlan(base,workspaceId,id)
                    val entry = latest.planItems("runOfShow").singleOrNull { it.planId() == item.planId() }
                    if (!latest.editableDay() || latest.planVersion() != plan.planVersion() || entry == null ||
                        !entry.shiftEligible() || entry.planVersion() != item.planVersion()) throw ApiError("VERSION_CONFLICT",412)
                    val saved = fetch("$base/event-day/run-of-show/items/${entry.planId()}","PATCH",data,entry.planVersion()) as JSONObject
                    check(saved.planId() == entry.planId() && saved.planId("workspaceId") == workspaceId &&
                        saved.planId("planId") == id && saved.planVersion() == entry.planVersion() + 1)
                }) { schedule(id) }
            }
        }
    }
}

private fun PlanSession.confirmDayTransition(row: JSONObject, route: String, label: String) {
    val plan = row.planId()
    val items = row.planItems("runOfShow")
    val visible = items.count { it.optBoolean("isGuestVisible") }
    val blocked = items.count { it.state() == "BLOCKED" }
    val delayed = items.count { it.state() == "DELAYED" }
    val notice = when (route) {
        "publish" -> "Versiunea curentă va fi publicată. Pornirea programului este un pas separat."
        "go-live" -> "Programul intră în desfășurare. Această acțiune schimbă starea reală a programului."
        "pause" -> "Programul intră în pauză. Orele momentelor rămân neschimbate."
        else -> return
    }
    val summary = buildString {
        append(row.getString("name")).append(" · ").append(row.stateLabel())
        append("\nMomente · ${items.size}   Vizibile participanților · $visible")
        append("\nBlocate · $blocked   Întârzieri · $delayed")
        if (can("incident.read")) {
            val unresolved = row.planItems("incidents").count { it.state() !in setOf("CLOSED","RESOLVED","CANCELLED") }
            append("\nIncidente nerezolvate · $unresolved")
        }
        append("\n\n$notice")
    }
    fun snapshot(data: JSONObject): Map<String,Int> = buildMap {
        data.planItems("runOfShow").forEach { put("moment-" + it.planId(),it.planVersion()) }
        if (can("incident.read")) data.planItems("incidents").forEach { put("incident-" + it.planId(),it.planVersion()) }
    }
    flow.confirm(label,summary,"Confirmă") {
        load({ base -> readDayPlan(base,workspaceId,plan) }) { fresh ->
            if (fresh.planVersion() != row.planVersion() || fresh.state() != row.state() || snapshot(fresh) != snapshot(row)) {
                flow.message("Programul sau incidentele s-au schimbat. Reîncarcă programul înainte de confirmare.")
            } else saveOperation("$DAY_PLANS/$plan/$route", JSONObject(),row.planVersion()) { schedule(plan) }
        }
    }
}

private fun PlanSession.runItem(plan: String, item: JSONObject, editable: Boolean, localZone: ZoneId) {
    with(flow) {
        sectionPage(item.getString("title"), { schedule(plan) })
        text(item.stateLabel(),true)
        val whenPlanned = listOfNotNull(item.planAt("plannedStartAt"),item.planAt("plannedEndAt"))
            .joinToString(" – ") { it.dayTime(localZone) }
        text("$whenPlanned · $localZone")
        listOf("locationName","locationAddress","description","statusReason").forEach { key -> item.planString(key)?.let { text(it) } }
        if (item.optBoolean("isGuestVisible")) text("Vizibil participanților")
        if (item.optBoolean("isCritical")) text("Moment critic", true)
        item.planAt("actualStartAt")?.let { text("Început efectiv · ${it.dayTime(localZone)}") }
        item.planAt("actualEndAt")?.let { text("Încheiat · ${it.dayTime(localZone)}") }
        if (item.optInt("delayEstimateMinutes") > 0) text("Întârziere estimată · ${item.getInt("delayEstimateMinutes")} min")
        if (!editable) {
            text("Program închis. Momentul poate fi consultat.")
            return@with
        }
        if (can("wedding_day.write") && item.shiftEligible()) button("Decalează orele planificate",false) {
            load({ base -> readDayPlan(base,workspaceId,plan) }) { latest ->
                if (!latest.editableDay()) schedule(plan)
                else shiftDay(plan,latest.planItems("runOfShow"),latest.dayZone(zone),item.planId())
            }
        }
        if (can("wedding_day.write") && item.shiftEligible()) button("Editează momentul",false) {
            load({ base -> readDayPlan(base,workspaceId,plan) }) { latest ->
                val fresh = latest.planItems("runOfShow").singleOrNull { it.planId() == item.planId() }
                if (fresh == null || !fresh.shiftEligible() || !latest.editableDay()) schedule(plan)
                else dayItemForm(latest,fresh)
            }
        }
        if (!can("wedding_day.transition")) return@with
        text("Schimbarea stării sau estimarea unei întârzieri afectează doar acest moment. Orele planificate rămân neschimbate.")
        val reason = input("Motiv", limit = 1000)
        val delay = if (item.state() in setOf("READY", "IN_PROGRESS"))
            input("Decalaj în minute", type = InputType.TYPE_CLASS_NUMBER, limit = 4) else null
        fun change(code: String, label: String, vararg states: String) {
            if (item.state() !in states) return
            button(label, false) {
                val payload = body("transition" to code)
                if (code in setOf("BLOCK", "SKIP", "CANCEL") || reason.clean().isNotEmpty())
                    payload.put("reason", reason.requiredText() ?: return@button)
                if (code == "MARK_DELAYED") {
                    val minutes = delay?.clean()?.toIntOrNull()
                    if (minutes != null && minutes in 0..1440) payload.put("delayEstimateMinutes",minutes)
                    else if (!delay?.clean().isNullOrEmpty() || reason.clean().isBlank()) {
                        delay?.error = "Introdu între 0 și 1440 de minute."
                        return@button
                    }
                }
                val summary = buildString {
                    append(item.getString("title"))
                    if (code == "MARK_DELAYED") {
                        payload.optInt("delayEstimateMinutes").takeIf { it > 0 }?.let { minutes ->
                            append("\nÎntârziere estimată · $minutes min")
                            if (item.isNull("actualStartAt")) item.planAt("plannedStartAt")?.let {
                                append("\nÎnceput estimat · ${it.plusSeconds(minutes * 60L).dayTime(localZone)} · $localZone")
                            }
                        }
                        append("\nDoar acest moment. Pentru a muta orele din program, folosește opțiunea de decalare a orelor planificate.")
                    }
                    if (item.optBoolean("isGuestVisible")) append("\nStarea este vizibilă participanților.")
                    payload.planString("reason")?.let { append("\nMotiv · $it") }
                }
                confirm(label, summary, "Aplică") {
                    saveDayChange(plan,"/event-day/run-of-show/items/${item.planId()}/transitions", payload,
                        item.planVersion(), false) { schedule(plan) }
                }
            }
        }
        change("MARK_READY", "Pregătit", "NOT_STARTED")
        change("START", "Începe", "NOT_STARTED", "READY", "DELAYED")
        change("MARK_DELAYED", "Aplică decalajul", "READY", "IN_PROGRESS")
        change("BLOCK", "Blochează", "NOT_STARTED", "READY", "IN_PROGRESS", "DELAYED")
        change("UNBLOCK", "Deblochează", "BLOCKED")
        change("COMPLETE", "Finalizează", "IN_PROGRESS", "DELAYED", "BLOCKED")
        change("SKIP", "Omite", "NOT_STARTED", "READY", "DELAYED", "BLOCKED")
        change("CANCEL", "Anulează momentul", "NOT_STARTED", "READY", "IN_PROGRESS", "DELAYED", "BLOCKED")
        change("REOPEN", "Redeschide", "COMPLETED", "SKIPPED", "CANCELLED")
    }
}

internal val severity = mapOf("LOW" to "Mică", "MEDIUM" to "Medie", "HIGH" to "Mare", "CRITICAL" to "Critică")
private val incidentKinds = mapOf("OTHER" to "Altele", "SCHEDULE" to "Program", "VENDOR" to "Furnizor",
    "VENUE" to "Locație", "GUEST" to "Participant", "MEDICAL" to "Medical", "SECURITY" to "Siguranță",
    "TRANSPORT" to "Transport", "ACCOMMODATION" to "Cazare", "TECHNICAL" to "Tehnic",
    "WEATHER" to "Vreme", "FOOD" to "Meniu", "PAYMENT" to "Plată")

internal fun PlanSession.incidents(plan: String, open: Boolean) {
    val endpoint = "$DAY_PLANS/$plan/incidents"
    if (!requireAccess("incident.read")) return
    load({ base ->
        val current = readDayPlan(base,workspaceId,plan)
        val rows = (fetch(base + endpoint) as JSONObject).planItems().filter {
            it.planString("workspaceId") == workspaceId && it.planString("planId") == plan &&
                it.planString("weddingEventId") == current.planString("weddingEventId")
        }
        current to rows
    }) { (current,rows) ->
        with(flow) {
            sectionPage("Incidente", { schedule(plan) })
            text(current.getString("name"),true)
            val writable = open && current.editableDay()
            val localZone = current.dayZone(zone)
            if (!writable) text("Program închis. Istoricul incidentelor este disponibil pentru consultare.")
            if (writable && can("incident.write")) button("Incident nou") {
                val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
                sectionPage("Incident nou", { incidents(plan, open) }, titleSize = if (roomy) 62 else 32)
                val caption = text("Titlu", true).apply {
                    if (roomy) ui.style(this, 43, 760, true, INK)
                    gravity = Gravity.START
                }
                val name = formInput(caption, "", InputType.TYPE_CLASS_TEXT, 240).apply {
                    hint = "Ce s-a întâmplat?"
                    add(this, 14)
                }
                var moment: String? = null
                val firstChoice = ui.content.childCount
                val related = button("Moment și loc, opțional", false) {}
                related.setOnClickListener {
                    load({ base -> readDayPlan(base,workspaceId,plan) }) pick@{ data ->
                        if (!data.editableDay()) return@pick schedule(plan)
                        val choices = data.planItems("runOfShow")
                        val titles = choices.map {
                            listOfNotNull(it.getString("title"), it.planString("locationName")).joinToString(" · ")
                        }
                        val counts = titles.groupingBy { it }.eachCount()
                        val labels = listOf("Fără moment asociat") + titles.mapIndexed { index,title ->
                            if (counts[title] == 1) title
                            else "${index+1}. $title · " + choices[index].planAt("plannedStartAt")?.dayTime(localZone)
                        }
                        choose("Moment și loc", labels) { index ->
                            moment = choices.getOrNull(index - 1)?.planId()
                            related.text = labels[index]
                        }
                    }
                }
                val owner = memberPicker()
                val type = options("Tip", incidentKinds)
                val selectors = (firstChoice until ui.content.childCount).mapNotNull {
                    ui.content.getChildAt(it) as? android.widget.Button
                }.toMutableList()
                val level = flow.incidentPriority()
                val description = text("Descriere privată", true).apply {
                    if (roomy) ui.style(this, 43, 760, true, INK)
                    gravity = Gravity.START
                }
                val details = formInput(description, "", InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE,
                    8000).apply {
                    minLines = 3
                    gravity = Gravity.TOP or Gravity.START
                    if (roomy) minimumHeight = ui.px(120)
                    add(this, 14)
                }
                var booking: String? = null
                if (can("booking.read")) {
                    lateinit var select: android.widget.Button
                    select = button("Rezervare, opțional", false) {
                        readOperation("/bookings") bookings@{ response ->
                            val rows = response.planItems().filter { it.planString("workspaceId") == workspaceId }
                            if (rows.isEmpty()) return@bookings message("Nu există rezervări disponibile.")
                            val labels = listOf("Fără rezervare asociată") + rows.map { it.getString("title") }
                            selectOption("Rezervare", labels) { index ->
                                booking = rows.getOrNull(index - 1)?.planId()
                                select.text = labels[index]
                            }
                        }
                    }
                    selectors.add(select)
                }
                for (choice in selectors) {
                    choice.gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    choice.background = android.graphics.drawable.RippleDrawable(
                        android.content.res.ColorStateList.valueOf(0x337f627b), ui.formOutline(), null)
                    choice.setTextColor(ui.ink)
                    choice.fontVariationSettings = "'wght' 520"
                    choice.setCompoundDrawablesRelative(null, null,
                        ui.inlineIcon(R.drawable.chevron, 32).apply { setTint(ui.ink) }, null)
                    choice.compoundDrawablePadding = ui.gap(12)
                    choice.setPaddingRelative(ui.gap(18), ui.gap(10), ui.gap(16), ui.gap(10))
                    choice.layoutParams = LinearLayout.LayoutParams(ui.px(444), -2).apply {
                        topMargin = ui.gap(if (roomy) 34 else 16)
                    }
                }
                if (roomy) peopleStretch()
                val submit = button("Înregistrează") {
                    val title = name.requiredText() ?: return@button
                    val value = details.requiredText() ?: return@button
                    val payload = body("title" to title, "descriptionPrivate" to value, "type" to type(), "severity" to level())
                    owner()?.let { payload.put("assignedToMembershipId", it) }
                    moment?.let { payload.put("relatedRunOfShowItemId", it) }
                    booking?.let { payload.put("relatedVendorBookingId", it) }
                    val notice = if (level() == "CRITICAL") "Serviciul va alerta echipa responsabilă pentru un incident critic."
                        else "Titlul va apărea în activitatea echipei."
                    val summary = listOfNotNull("$title · ${severity[level()]}", incidentKinds[type()],
                        if (moment != null) related.text.toString() else null,
                        if (owner() == null) "Responsabil neatribuit" else "Responsabil selectat",
                        "Verifică severitatea și responsabilul. Aceste date nu pot fi modificate după înregistrare.",notice)
                    confirm("Înregistrezi incidentul?", summary.joinToString("\n"), "Înregistrează") {
                        saveDayChange(plan,endpoint, payload) { incidents(plan,open) }
                    }
                }
                if (roomy) {
                    submit.minHeight = maxOf(ui.minTouch, ui.px(80))
                    submit.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(36))
                }
            }
            if (rows.isEmpty()) text("Nu există incidente înregistrate.")
            val cards = mutableListOf<Pair<JSONObject,LinearLayout>>()
            if (rows.size > 4) {
                val filter = button("Filtrează incidentele", false) {}
                filter.setOnClickListener {
                    val labels = listOf("Toate","Nerezolvate","Critice nerezolvate","Rezolvate sau închise","Anulate")
                    selectOption("Incidente",labels) { choice ->
                        var count = 0
                        for ((entry,view) in cards) {
                            val unresolved = entry.state() !in setOf("CANCELLED","RESOLVED","CLOSED")
                            val shown = when (choice) {
                                1 -> unresolved
                                2 -> unresolved && entry.planString("severity") == "CRITICAL"
                                3 -> entry.state() in setOf("RESOLVED","CLOSED")
                                4 -> entry.state() == "CANCELLED"
                                else -> true
                            }
                            view.visibility = if (shown) android.view.View.VISIBLE else android.view.View.GONE
                            if (shown) count++
                        }
                        filter.text = "${labels[choice]} · $count din ${cards.size}"
                    }
                }
            }
            rows.forEach { row ->
                val view = card(row.getString("title"), "${severity[row.getString("severity")]} · ${row.stateLabel()}") {
                    val resource = "/event-day/incidents/${row.planId()}"
                    load({ base ->
                        val entry = fetch(base + resource) as JSONObject
                        require(entry.planId() == row.planId() && entry.planId("workspaceId") == workspaceId &&
                            entry.planId("planId") == plan && entry.planId("weddingEventId") == current.planId("weddingEventId"))
                        val latest = readDayPlan(base,workspaceId,plan)
                        val owner = entry.planString("assignedToMembershipId")
                        val member = if (owner == null || !can("team.read")) null else
                            (fetch("$base/members") as JSONObject).planItems("members").firstOrNull { it.planId() == owner }
                        val moment = entry.planString("relatedRunOfShowItemId")
                        val linked = latest.planItems("runOfShow").firstOrNull { it.planId() == moment }
                        Triple(entry,member,linked) to (writable && latest.editableDay())
                    }) display@{ (detail,editable) ->
                        val (row,member,linked) = detail
                        sectionPage(row.getString("title"), { incidents(plan, open) })
                        text(listOfNotNull(row.stateLabel(), severity[row.optString("severity")], incidentKinds[row.planString("type")],
                            row.planAt("startedAt")?.dayTime(localZone),localZone.id).joinToString(" · ")).apply {
                            setTextColor(ui.directoryMuted)
                            if (row.planAt("startedAt") != null) {
                                compoundDrawablePadding = ui.gap(14)
                                setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.reset_clock, 32).apply {
                                    setTint(ui.directoryMuted)
                                }, null, null, null)
                            }
                            setPadding(0, 0, 0, ui.gap(16))
                        }
                        directoryDivider()
                        if (row.planString("assignedToMembershipId") != null)
                            text("Responsabil · " + (member?.planString("name") ?: "Identitate indisponibilă"))
                        linked?.let { text(listOfNotNull(it.getString("title"), it.planString("locationName")).joinToString(" · ")) }
                        val sensitive = !row.optBoolean("restricted",true) && can("incident.read_sensitive")
                        if (sensitive) row.planString("descriptionPrivate")?.let { text(it) }
                        else text("Detaliile private sunt restricționate.")
                        row.planAt("acknowledgedAt")?.let { text("Preluat · ${it.dayTime(localZone)}") }
                        row.planAt("resolvedAt")?.let { text((if (row.state()=="CLOSED") "Închis" else "Rezolvat") + " · ${it.dayTime(localZone)}") }
                        fun incidentActions() {
                            if (!editable || !can("incident.resolve") || row.state() == "CANCELLED") return
                            val reason = input("Motiv sau rezolvare",type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE,
                                limit = 2000).apply {
                                minLines = 3
                                gravity = Gravity.TOP or Gravity.START
                            }
                            fun change(code: String, label: String, vararg states: String) {
                                if (row.state() in states) button(label, code in setOf("ACKNOWLEDGE","RESOLVE","CLOSE")) {
                                    val required = code in setOf("RESOLVE","CLOSE","CANCEL","REOPEN")
                                    val value = if (required || reason.clean().isNotEmpty()) {
                                        reason.requiredText() ?: return@button
                                    } else ""
                                    val payload = body("transition" to code)
                                    if (value.isNotEmpty()) payload.put("reason",value)
                                    confirm(label, row.getString("title") + "\n" + value, "Confirmă") {
                                        saveDayChange(plan,"/event-day/incidents/${row.planId()}/transitions",
                                            payload, row.planVersion(), false) {
                                            incidents(plan, open)
                                        }
                                    }
                                }
                            }
                            change("ACKNOWLEDGE", "Preia", "OPEN")
                            change("RESOLVE", "Rezolvă", "ACKNOWLEDGED", "INVESTIGATING", "MITIGATING")
                            change("INVESTIGATE", "Investighează", "OPEN", "ACKNOWLEDGED")
                            change("MITIGATE", "Limitează impactul", "ACKNOWLEDGED", "INVESTIGATING")
                            change("CLOSE", "Închide", "RESOLVED")
                            change("CANCEL", "Anulează", "OPEN", "ACKNOWLEDGED", "INVESTIGATING")
                            change("REOPEN", "Redeschide", "RESOLVED", "CLOSED")
                        }
                        if (row.state() != "CLOSED") incidentActions()
                        row.planItems("updates").filter { !sensitive || it.planString("workspaceId") == workspaceId &&
                            it.planString("incidentId") == row.planId() }.forEach { update ->
                            val label = when (update.planString("updateType")) {
                                "RESOLUTION" -> "Rezolvare"
                                "NOTE" -> "Notă"
                                "ASSIGNMENT" -> "Atribuire"
                                "ESCALATION" -> "Escaladare"
                                "DECISION" -> "Decizie"
                                "STATUS_CHANGE" -> "Schimbare de stare"
                                else -> "Actualizare"
                            }
                            card("$label · " + update.planAt("occurredAt")?.dayTime(localZone),
                                if (sensitive) update.planString("body") ?: "Actualizare privată" else "Actualizare privată")
                        }
                        if (sensitive) row.planItems("decisions").filter {
                            it.planString("workspaceId") == workspaceId && it.planString("planId") == plan &&
                                it.planString("incidentId") == row.planId()
                        }.forEach { decision ->
                            card("Decizie · " + decision.getString("title"),listOfNotNull(
                                decision.planAt("decidedAt")?.dayTime(localZone),decision.planString("decision"),
                                decision.planString("reason"),decision.planString("impactSummary")).joinToString("\n"))
                        }
                        if (!editable) {
                            text("Program închis. Incidentul poate fi consultat.")
                            return@display
                        }
                        if (can("incident.write") && row.state() !in setOf("CLOSED","CANCELLED")) {
                            val note = input("Notă privată", limit = 4000)
                            button("Adaugă nota", false) {
                                val value = note.requiredText(1) ?: return@button
                                saveDayChange(plan,"$resource/updates", body("updateType" to "NOTE", "body" to value),
                                    keyed = false, observedIncident = row.planVersion()) {
                                    incidents(plan, open)
                                }
                            }
                            if (sensitive) button("Înregistrează o decizie",false) {
                                sectionPage("Decizie", { incidents(plan,open) })
                                text(row.getString("title"),true)
                                val title = input("Titlu",limit = 240)
                                val decision = input("Decizia luată",limit = 4000)
                                val reason = input("Motiv, opțional",limit = 2000)
                                val impact = input("Impact, opțional",limit = 2000)
                                text("Decizia se salvează în istoricul incidentului. Evită datele personale.")
                                button("Salvează decizia") save@{
                                    val value = title.requiredText() ?: return@save
                                    val bodyText = decision.requiredText() ?: return@save
                                    val payload = body("title" to value,"decision" to bodyText)
                                    reason.clean().takeIf(String::isNotBlank)?.let { payload.put("reason",it) }
                                    impact.clean().takeIf(String::isNotBlank)?.let { payload.put("impactSummary",it) }
                                    confirm("Înregistrezi decizia?", "$value\n$bodyText","Confirmă") {
                                        saveDayChange(plan,"$resource/decisions",payload,observedIncident = row.planVersion()) { incidents(plan,open) }
                                    }
                                }
                            }
                        }
                        if (row.state() == "CLOSED") incidentActions()
                    }
                }
                cards.add(row to view)
            }
            button("Reîncarcă",false) { incidents(plan,open) }
        }
    }
}

private fun WorkspaceFlow.incidentPriority(): () -> String {
    var selected = "LOW"
    val label = text("Severitate · Mică", true).apply {
        if (roomyPortrait && resources.configuration.fontScale <= 1.15f) ui.style(this, 43, 760, true, INK)
        gravity = Gravity.START
    }
    val choices = LinearLayout(activity).apply {
        if (resources.configuration.fontScale > 1.15f) orientation = LinearLayout.VERTICAL
        background = ui.box(ui.paper, ui.directoryRule, 15)
        val inset = ui.gap(6)
        setPadding(inset,inset,inset,inset)
    }
    fun render() {
        label.text = "Severitate · ${severity.getValue(selected)}"
        severity.keys.forEachIndexed { index, key ->
            val control = choices.getChildAt(index) as android.widget.Button
            control.isSelected = selected == key
            control.background = if (control.isSelected) ui.box(PLUM, radius = 14) else null
            control.setTextColor(if (control.isSelected) PAPER else ui.ink)
        }
    }
    severity.forEach { (key, title) ->
        val option = ui.action(title, false) { selected = key; render() }.apply {
            minHeight = ui.minTouch
            minimumHeight = ui.minTouch
            minimumWidth = 0
            minWidth = 0
            ui.style(this, 26, 580, false, INK)
            isSingleLine = false
            setPadding(0, ui.gap(7), 0, ui.gap(7))
        }
        choices.addView(option, if (choices.orientation == LinearLayout.VERTICAL)
            LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
    }
    add(choices, 7)
    render()
    return { selected }
}
