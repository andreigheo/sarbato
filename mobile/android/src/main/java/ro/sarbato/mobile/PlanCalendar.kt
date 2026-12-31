package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import org.json.JSONObject
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.temporal.TemporalAdjusters

internal fun PlanSession.calendarEntryPermitted(item: JSONObject): Boolean = calendarSourceAllowed(item, ::can)

private fun PlanSession.weekHeader(day: LocalDate, roomy: Boolean, select: (LocalDate) -> Unit) = with(flow) {
    val header = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    fun arrow(previous: Boolean) {
        val label = if (previous) "Săptămâna anterioară" else "Săptămâna următoare"
        val button = icon(R.drawable.people_directory_next, label) {
            select(if (previous) day.minusWeeks(1) else day.plusWeeks(1))
        }
        val inset = (ui.minTouch - ui.iconPx(72)).coerceAtLeast(0) / 2
        button.background = android.graphics.drawable.InsetDrawable(ui.box(ui.directoryTint, radius = 14), inset)
        ui.fitIcon(button, 36)
        if (previous) button.rotation = 180f
        header.addView(button, ui.minTouch, ui.minTouch)
    }
    arrow(true)
    val month = formButton(day.planDate("MMMM yyyy"), false) { pickDate(day, select) }.apply {
        background = null
        ui.style(this, 30, 750, true, PLUM)
        contentDescription = "Alege o dată · ${day.planDate()}"
    }
    header.addView(month, LinearLayout.LayoutParams(0, -2, 1f))
    arrow(false)
    add(header, if (roomy) 62 else 14)
}

private fun PlanSession.weekStrip(monday: LocalDate, chosen: LocalDate, roomy: Boolean, open: (LocalDate) -> Unit) {
    val row = LinearLayout(flow.activity).apply {
        background = flow.ui.box(if (flow.ui.dark) 0xff29202b.toInt() else 0xfff0eeec.toInt())
    }
    val scroll = HorizontalScrollView(flow.activity).apply {
        isHorizontalScrollBarEnabled = false
        addView(row)
    }
    val width = maxOf(flow.ui.minTouch, flow.ui.px(63))
    for (offset in 0L..6L) {
        val day = monday.plusDays(offset)
        val label = "${day.planDate("EEEEE")}\n${day.dayOfMonth}"
        val control = flow.ui.action(label, day == chosen) { open(day) }
        control.isSelected = day == chosen
        control.contentDescription = day.planDate("EEEE, d MMMM yyyy")
        flow.ui.style(control,23,if (day == chosen) 720 else 520,false,if (day == chosen) PAPER else INK)
        control.background = if (day == chosen) flow.ui.box(flow.ui.brandColor,radius = 14) else null
        control.minWidth = width
        control.minimumWidth = width
        control.isSingleLine = false
        val inset = flow.ui.gap(if (roomy) 13 else 6)
        control.setPadding(0, inset, 0, inset)
        row.addView(control, LinearLayout.LayoutParams(width, -2))
        if (day == chosen) scroll.post { scroll.scrollTo(control.left - (scroll.width - control.width) / 2, 0) }
    }
    flow.add(scroll, if (roomy) 39 else 14)
}

private fun PlanSession.programTime(item: JSONObject, day: LocalDate? = null): String {
    if (item.getBoolean("allDay")) return "Toată ziua"
    val start = requireNotNull(item.planAt("startAt"))
    val end = item.planAt("endAt") ?: return date(start, "HH:mm")
    val format = if (end.atZone(zone).toLocalDate() == start.atZone(zone).toLocalDate())
        "HH:mm" else "d MMM, HH:mm"
    val continued = day != null && start.atZone(zone).toLocalDate() < day
    val first = if (continued) "În curs" else date(start, "HH:mm")
    return "$first – ${date(end, if (continued && end.atZone(zone).toLocalDate() == day) "HH:mm" else format)}"
}

private fun PlanSession.programName(item: JSONObject) =
    if (item.planString("id") == "wedding:event") flow.event.title else item.getString("title")

private fun PlanSession.slot(item: JSONObject) = "${programTime(item)} · ${programName(item)}"

private fun PlanSession.programRow(item: JSONObject, day: LocalDate, detail: String, first: Boolean, last: Boolean,
                                   roomy: Boolean,
                                   open: () -> Unit) = with(flow) {
    val row = LinearLayout(activity).apply {
        gravity = Gravity.TOP
        minimumHeight = ui.controlHeight(if (roomy) 155 else 95)
        isFocusable = true
        setOnClickListener { open() }
        background = android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(0x22481138), null, ui.box(android.graphics.Color.WHITE))
    }
    val rail = object : View(activity) {
        private val pen = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
            color = ui.brandColor
            strokeWidth = ui.iconPx(2).coerceAtLeast(1).toFloat()
            style = android.graphics.Paint.Style.STROKE
        }
        override fun onDraw(canvas: android.graphics.Canvas) {
            val x = width / 2f
            val y = ui.gap(if (roomy) 41 else 33).toFloat()
            val radius = ui.iconPx(8).toFloat()
            if (!first) canvas.drawLine(x,0f,x,y-radius,pen)
            if (!last) canvas.drawLine(x,y+radius,x,height.toFloat(),pen)
            canvas.drawCircle(x,y,radius,pen)
        }
    }
    val time = programTime(item, day)
    val stacked = activity.resources.configuration.fontScale > 1.25f
    if (!stacked) row.addView(ui.text(time.replace(" – ", "\n– "), 22, 660).apply {
        if (roomy) gravity = Gravity.START
        setPaddingRelative(if (roomy) ui.gap(20) else 0, ui.gap(19), 0, 0)
    }, ui.px(if (roomy) 106 else 108), -2)
    row.addView(rail, ui.gap(44), -1)
    val body = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPaddingRelative(ui.gap(if (roomy) 33 else 6), ui.gap(14), 0, ui.gap(14))
        if (stacked) addView(ui.text(time, 22, 640).apply { gravity = Gravity.START })
        addView(ui.text(programName(item), 31, 750, true).apply { gravity = Gravity.START })
        if (detail.isNotBlank()) addView(ui.text(detail, 22).apply {
            gravity = Gravity.START
            setPadding(0, ui.gap(5), 0, 0)
            if (item.planString("location") != null) {
                val pin = requireNotNull(activity.getDrawable(R.drawable.event_entry_pin)).mutate()
                pin.setTint(currentTextColor)
                pin.setBounds(0, 0, ui.iconPx(22), ui.iconPx(22))
                compoundDrawablePadding = ui.px(6)
                setCompoundDrawablesRelative(pin, null, null, null)
            }
        })
    }
    row.addView(body, LinearLayout.LayoutParams(0,-2,1f))
    add(row, 0)
}

internal fun PlanSession.agenda(
    day: LocalDate,
    program: Boolean,
    back: () -> Unit = { if (can("timeline.read")) phases() else flow.home() }
): Unit = with(flow) {
    if (!requireAccess("calendar.read")) return@with
    val monday = day.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY))
    val firstDay = if (program) day else monday
    val reload: () -> Unit = { agenda(day, program, back) }
    val select: (LocalDate) -> Unit = { agenda(it, program, back) }
    load({ base -> calendarWindow(this@agenda, base, firstDay, if (program) 1 else 7, program) }) { window ->
        val grouped = window.rows
        val entries = grouped[day].orEmpty()
        val roomy = ui.height >= ui.px(900) && activity.resources.configuration.fontScale <= 1.15f &&
            grouped.values.sumOf { it.size } in 1..(if (program) 6 else 4)
        val create = if (can("calendar.write")) {
            val label = if (program) "Adaugă în program" else "Adaugă în calendar"
            label to { appointment(null, day, reload, select, program) }
        } else null
        if (program) {
            sectionPage("Programul zilei", back, create = create, createBackground = ui.directoryTint)
            add(ui.text("${event.title} · $zone", 19, 470), 6)
            button(day.planDate("EEEE, d MMMM yyyy"), false) { pickDate(day, select) }.apply {
                background = null
                ui.style(this,30,750,true,PLUM)
                contentDescription = "Alege o dată · ${day.planDate()}"
                centerIcon(this, ui.setupIcon("calendar", 32, currentTextColor))
            }
            directoryDivider()
            if (roomy) ui.add(android.widget.Space(activity), 1, ui.gap(49))
        } else {
            sectionPage("Calendar", back, create = create, createBackground = ui.directoryTint)
            weekHeader(day, roomy, select)
            weekStrip(monday, day, roomy, select)
        }
        if (window.limited) text("Unele activități pot lipsi. Verifică lista înainte de a folosi programul.", true)
        val dates = listOf(day) + grouped.keys.filter { it != day }.sorted()
        for (date in dates) {
            if (!program) {
                val heading = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
                heading.addView(ui.text(date.planDate("EEEE, d MMMM"),34,750,true).apply {
                    gravity = Gravity.START
                    isAccessibilityHeading = true
                }, LinearLayout.LayoutParams(0, -2, 1f))
                if (date == day) heading.addView(formButton("Azi", false) { select(today) }.apply {
                    background = null
                    minimumWidth = ui.minTouch
                    minWidth = ui.minTouch
                    paintFlags = paintFlags or android.graphics.Paint.UNDERLINE_TEXT_FLAG
                })
                add(heading, 32)
                directoryDivider()
            }
            val items = grouped[date].orEmpty()
            if (items.isEmpty()) text("Nu ai activități programate pentru această zi.")
            for ((index, item) in items.withIndex()) {
                val detail = listOfNotNull(item.planString("location"), item.planString("description"))
                    .joinToString("\n")
                if (program) programRow(item, date, detail, index == 0, index == items.lastIndex, roomy) {
                    openSource(item, date, reload, program, select)
                }
                else {
                    val row = LinearLayout(activity).apply {
                        gravity = Gravity.CENTER_VERTICAL
                        minimumHeight = ui.controlHeight(if (roomy) 158 else 95)
                        isFocusable = true
                        setOnClickListener { openSource(item, date, reload, program, select) }
                    }
                    val time = when {
                        item.getBoolean("allDay") -> "Toată ziua"
                        requireNotNull(item.planAt("startAt")).atZone(zone).toLocalDate() < date -> "În curs"
                        else -> date(item.planAt("startAt"), "HH:mm")
                    }
                    row.addView(ui.text(time,22,650), ui.px(100),-2)
                    val color = when (item.getString("sourceType")) {
                        "task_start", "task_due" -> 0xffea7259.toInt()
                        "milestone" -> ui.brandColor
                        else -> 0xff719f79.toInt()
                    }
                    row.addView(View(activity).apply { background = ui.box(color,radius = 3) }, ui.gap(5), ui.gap(68))
                    val stack = LinearLayout(activity).apply {
                        orientation = LinearLayout.VERTICAL
                        setPadding(ui.gap(18), ui.gap(10), 0, ui.gap(10))
                        addView(ui.text(programName(item),25,680).apply { gravity = Gravity.START }, -1,-2)
                        if (detail.isNotEmpty()) addView(ui.text(detail,20,480).apply { gravity = Gravity.START },-1,-2)
                    }
                    row.addView(stack,LinearLayout.LayoutParams(0,-2,1f))
                    row.addView(ui.text("›",35,550).apply {
                        ui.glyph(this, 34)
                        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
                    })
                    add(row,0)
                    directoryDivider()
                }
            }
        }
        peopleStretch()
        if (!program) planButton("Programul zilei", false) { agenda(day, true, reload) }
        if (create != null && (!program || entries.isEmpty())) {
            showAddIcon(planButton(create.first, click = create.second))
        }
        if (program && entries.isNotEmpty() && !window.limited) planButton("Distribuie programul") {
            reviewProgram(day, entries, back)
        }.apply {
            val size = ui.iconPx(32)
            val gap = ui.gap(16)
            val icon = requireNotNull(activity.getDrawable(R.drawable.program_share)).mutate()
            icon.setTint(currentTextColor)
            icon.setBounds(0, 0, size, size)
            compoundDrawablePadding = gap
            addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
                val inset = (width - paint.measureText(text.toString()).toInt() - size - gap) / 2
                val fits = inset >= ui.px(14)
                if (fits != (compoundDrawablesRelative[0] != null))
                    setCompoundDrawablesRelative(if (fits) icon else null, null, null, null)
                val start = if (fits) inset else ui.px(14)
                if (paddingStart != start) setPaddingRelative(start, paddingTop, ui.px(14), paddingBottom)
                gravity = if (fits) Gravity.START or Gravity.CENTER_VERTICAL else Gravity.CENTER
            }
        }
    }
}

internal fun PlanSession.openSource(item: JSONObject, day: LocalDate, back: () -> Unit,
                                    program: Boolean = false, select: (LocalDate) -> Unit = { back() }): Unit = with(flow) {
    if (!calendarEntryPermitted(item)) return@with message("Nu ai acces la această activitate.")
    val id = item.planId("sourceId")
    when (item.getString("sourceType")) {
        "task_start", "task_due" -> detail(id, back)
        "booking" -> budgetBooking(id, back)
        "contract" -> budgetContract(id, back)
        "milestone" -> load({ base ->
            (fetch("$base/timeline") as JSONObject).planMilestones().find { it.planId() == id }
        }) { current ->
            if (current == null) message("Reperul nu mai este disponibil.")
            else if (can("timeline.write")) milestoneEditor(current, current.planString("phaseId"), back)
            else {
                page("Reper", back, event.title)
                milestoneCard(current, back)
            }
        }
        "native_event" -> load({ base ->
            (fetch("$base/calendar-events/$id") as JSONObject).also { check(it.planId("sourceId") == id) }
        }) { current ->
            page("Activitate", back, event.title)
            text(current.getString("title"), true)
            if (current.getBoolean("allDay")) {
                val local = current.activityZone(zone)
                val first = requireNotNull(current.planAt("startAt")).atZone(local).toLocalDate()
                text("Toată ziua · ${first.planDate()} · $local")
                current.planAt("endAt")?.atZone(local)?.toLocalDate()?.takeIf { it > first }?.let {
                    text("Ultima zi inclusă · ${it.planDate()}")
                }
            } else {
                text("${date(current.planAt("startAt"))} · $zone")
                current.planAt("endAt")?.let { text("Sfârșit · ${date(it)}") }
            }
            current.planString("location")?.let { text(it) }
            current.planString("description")?.let { text(it) }
            current.planString("meetingUrl")?.let { text(it).setTextIsSelectable(true) }
            if (!current.isNull("reminderMinutes")) text("Memento · ${current.getInt("reminderMinutes")} min înainte")
            if (current.getBoolean("editable") && can("calendar.write")) {
                button("Editează activitatea") { appointment(current, day, back, select, program) }
                button("Șterge activitatea", false) {
                    confirm("Ștergi activitatea?", current.getString("title"), "Șterge") {
                        load({ base -> fetch("$base/calendar-events/$id", "DELETE",
                            version = current.planVersion()) }) { back.invoke() }
                    }
                }
            }
        }
        else -> {
            page("Detalii", back, event.title)
            text(slot(item), true)
            text("${day.planDate()} · $zone")
            item.planString("location")?.let { text(it) }
            item.planString("description")?.let { text(it) }
            text("Această activitate se modifică în secțiunea de origine.")
        }
    }
}

private fun PlanSession.reviewProgram(day: LocalDate, entries: List<JSONObject>, back: () -> Unit,
                                      confirmed: Boolean = false): Unit = with(flow) {
    val title = event.title
    val expected = entries.map { it.getString("id") to it.optInt("version", -1) }
    fun content(rows: List<JSONObject>) = buildString {
        appendLine(title)
        appendLine("${day.planDate()} · $zone")
        rows.forEach {
            appendLine("${programTime(it, day)} · ${programName(it)}")
            it.planString("location")?.let { place -> appendLine(place) }
        }
    }.trim()
    val shown = content(entries)
    load({ base ->
        val boot = fetch("$base/bootstrap") as JSONObject
        val workspace = boot.getJSONObject("workspace")
        check(workspace.planId() == workspaceId)
        val grants = boot.getJSONObject("membership").getJSONArray("capabilities")
        val rights = List(grants.length(), grants::getString).toSet()
        if (workspace.getString("status") != "active" || "calendar.read" !in rights ||
            workspace.getString("title") != title || workspace.getString("timezone") != zone.id ||
            entries.any { !calendarSourceAllowed(it, rights::contains) } ||
            can("booking.read") != ("booking.read" in rights)) null
        else calendarWindow(this@reviewProgram, base, day, 1, true)
    }) { current ->
        val rows = current?.rows?.get(day).orEmpty()
        if (current == null || current.limited || rows.map { it.getString("id") to it.optInt("version", -1) } != expected ||
            content(rows) != shown) {
            confirm("Programul s-a schimbat", "Verifică activitățile și accesul înainte de distribuire.",
                "Reîncarcă programul") { planning { agenda(day, true, back) } }
        } else if (confirmed) {
            chooseShareApp("Distribuie programul", shown)
        } else confirm("Distribuie programul", shown, "Alege aplicația") {
            reviewProgram(day, rows, back, true)
        }
    }
}
