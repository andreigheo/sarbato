package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.ImageButton
import android.widget.LinearLayout
import kotlin.math.ceil
import org.json.JSONObject

internal fun JSONObject.planMilestones(): List<JSONObject> =
    planItems("phases").flatMap { it.planItems("milestones") } + planItems("unphasedMilestones")

private fun JSONObject.hasWork() = getInt("taskTotal") > 0 || planItems("milestones").isNotEmpty()

private fun JSONObject.finished() = (hasWork() || getString("status") == "completed") &&
    getInt("taskCompleted") == getInt("taskTotal") &&
    planItems("milestones").all { it.planString("status") == "completed" }

private fun WorkspaceFlow.phaseHeader(calendar: (() -> Unit)?, create: (() -> Unit)?) {
    beginPage("Plan") { home() }
    val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    fun command(image: Int, label: String, click: () -> Unit) {
        row.addView(ImageButton(activity).apply {
            setImageResource(image)
            ui.fitIcon(this, 36)
            setColorFilter(ui.brandColor)
            setBackgroundColor(android.graphics.Color.TRANSPARENT)
            contentDescription = label
            setOnClickListener { click() }
        }, ui.minTouch, ui.minTouch)
    }

    val width = ui.px(466)
    val title = ui.text("Plan", 42, 760, true).apply { isAccessibilityHeading = true }
    val subtitle = ui.text(event.title, 20, 510, explicitColor = ui.directoryMuted)
    val endSlots = listOfNotNull(calendar, create).size
    // Keep the heading centred regardless of permissions. Let long event names
    // use the full width below the controls instead of squeezing the title.
    val space = width - 2 * maxOf(1, endSlots) * ui.minTouch
    val inlineTitle = title.paint.measureText("Plan") <= space
    val inlineEvent = inlineTitle && subtitle.paint.measureText(event.title) <= space
    command(R.drawable.back, "Înapoi") { back() }
    val heading = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        if (inlineTitle) addView(title, -1, -2)
        if (inlineEvent) addView(subtitle, -1, -2)
    }
    row.addView(heading, LinearLayout.LayoutParams(0, -2, 1f).apply {
        if (inlineTitle && endSlots == 2) marginStart = ui.minTouch
        if (inlineTitle && endSlots == 0) marginEnd = ui.minTouch
    })
    if (calendar != null) command(R.drawable.calendar, "Deschide calendarul", calendar)
    if (create != null) command(R.drawable.people_directory_plus, "Adaugă sarcină", create)
    if (inlineEvent) {
        // Align the glyphs with Plan while keeping the full button targets.
        for (i in 0 until row.childCount) {
            val item = row.getChildAt(i) as? ImageButton ?: continue
            val shift = minOf(subtitle.lineHeight / 2, item.paddingTop)
            item.setPadding(item.paddingLeft, item.paddingTop - shift, item.paddingRight, item.paddingBottom + shift)
        }
    }
    ui.add(row, width, top = ui.gap(29))
    if (!inlineTitle) add(title, 0)
    if (!inlineEvent) add(subtitle, 4)
}

// The phase title and position are editable. A template or a suggested task by itself
// does not mean that this event has an invitation to edit.
private fun SarbatoApi.phaseInvitation(base: String, workspace: String, phase: JSONObject): JSONObject? {
    try {
        val relevant = allPlanTasks(base, phase.planId()).any {
            it.planString("category") == "invitations" && it.planString("status") in setOf("not_started", "in_progress")
        }
        if (!relevant) return null
        val site = fetch("$base/invitation-site") as? JSONObject ?: return null
        if (site.planString("workspaceId") != workspace || site.planString("status") != "draft") return null
        return site.optJSONObject("draft")?.takeIf { it.optJSONObject("settings") != null }
    } catch (error: ApiError) {
        if (error.status in setOf(401, 402, 403, 423)) throw error
        return null
    } catch (_: java.io.IOException) { return null }
}

private fun WorkspaceFlow.phaseCover(snapshot: JSONObject): View? {
    val settings = snapshot.getJSONObject("settings")
    val template = settings.optString("template")
    val preview = ui.coverOrnament(template, settings) ?: when {
        ui.stationery(settings) != null || template == "nocturne" ->
            StationeryImage(activity, template, 2, snapshot.openingHue(), portrait = JSONObject().put("focus", 0))
        else -> return null
    }
    preview.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    preview.background = ui.box(settings.studioInk("surface", ui.directoryTint), radius = 16)
    preview.clipToOutline = true
    return preview
}

internal fun PlanSession.phases(): Unit = with(flow) {
    if (!can("timeline.read")) {
        when {
            can("task.read") -> taskList()
            can("calendar.read") -> agenda(today, false)
            else -> message("Nu ai acces la planul acestui eveniment.")
        }
        return@with
    }
    val mayEdit = can("task.read") && can("invitation.read") && can("invitation.write")
    load({ base ->
        val timeline = fetch("$base/timeline") as JSONObject
        val current = timeline.planItems("phases").firstOrNull { it.hasWork() && !it.finished() }
        val cover = if (mayEdit && current != null && current.getInt("taskCompleted") < current.getInt("taskTotal"))
            phaseInvitation(base, workspaceId, current) else null
        timeline to cover
    }) { (timeline, invitation) ->
        val createTask: (() -> Unit)? = if (can("task.write")) ({
            editTask(origin = TaskOrigin(fromPlan = true), back = { phases() })
        }) else null
        val openCalendar: (() -> Unit)? = if (can("calendar.read")) ({ agenda(today, false) }) else null
        phaseHeader(openCalendar, createTask)
        eventTabs("Plan")
        val links = listOfNotNull("Etape", "Sarcini".takeIf { can("task.read") },
            "Calendar".takeIf { can("calendar.read") })
        if (links.size > 1) segmentSelector(links, 0) { i ->
            if (links[i] == "Sarcini") taskList() else agenda(today, false)
        }
        val phases = timeline.planItems("phases")
        val next = phases.indexOfFirst { it.hasWork() && !it.finished() }
        val emptyPlan = phases.isEmpty() && timeline.planItems("unphasedMilestones").isEmpty()
        if (emptyPlan) {
            peopleStretch(.36f)
            // The generic planner belongs to setup. Never show an invitation cover
            // unless the selected event has an actual invitation to continue.
            if (ui.height >= ui.px(900) && activity.resources.configuration.fontScale <= 1.15f) {
                ui.add(ui.art(R.drawable.setup_first_plan).apply {
                    importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
                }, ui.gap(310), ui.gap(233))
            }
        }
        if (phases.isEmpty()) {
            text("Nu ai încă etape. Poți începe cu sarcini și repere individuale.")
        } else {
            val count = phases.count { it.finished() }
            val cover = invitation?.let { phaseCover(it) }
            val showFullBand = cover != null && ui.height >= ui.px(900) &&
                activity.resources.configuration.fontScale <= 1.15f
            val progressRow = LinearLayout(activity).apply {
                gravity = Gravity.CENTER_VERTICAL
                val vertical = resources.configuration.fontScale > 1.15f
                if (vertical) orientation = LinearLayout.VERTICAL
                val bar = onboardingBar().apply {
                    max = phases.size
                    progress = count
                    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
                }
                addView(bar, if (vertical) LinearLayout.LayoutParams(-1, ui.gap(14))
                    else LinearLayout.LayoutParams(0, ui.gap(14), 1f))
                val label = ui.text("$count din ${phases.size} etape finalizate", 20, 600)
                addView(label, LinearLayout.LayoutParams(-2,-2).apply {
                    if (vertical) topMargin = ui.gap(10) else marginStart = ui.gap(18)
                })
            }
            add(progressRow, if (showFullBand) 54 else 23)
            val markers = mutableListOf<View>()
            val rail = object : LinearLayout(activity) {
                val stroke = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                    color = ui.directoryMuted
                    strokeWidth = ui.gap(2).coerceAtLeast(1).toFloat()
                }
                override fun dispatchDraw(canvas: android.graphics.Canvas) {
                    if (markers.size > 1) {
                        val first = markers.first()
                        val last = markers.last()
                        val x = first.left + first.width / 2f
                        canvas.drawLine(x, (first.parent as View).top + first.top + first.height / 2f,
                            x, (last.parent as View).top + last.top + last.height / 2f, stroke)
                    }
                    super.dispatchDraw(canvas)
                }
            }.apply { orientation = LinearLayout.VERTICAL }
            add(rail, if (showFullBand) 35 else 16)
            // Use one rail axis, including double-digit stages at large font scales.
            val sample = ui.text("", 22, 670)
            val digits = phases.size.toString().length
            val widest = ('0'..'9').maxOf { sample.paint.measureText(it.toString()) }
            val markerSize = maxOf(ui.gap(48), sample.lineHeight + ui.gap(6),
                ceil(widest * digits).toInt() + ui.gap(10))
            phases.forEachIndexed { index, phase ->
                val row = android.widget.LinearLayout(activity).apply {
                    gravity = android.view.Gravity.CENTER_VERTICAL
                    minimumHeight = ui.controlHeight(if (showFullBand) 107 else 78)
                    isFocusable = true
                    setOnClickListener { phaseDetail(phase) }
                }
                val done = phase.finished()
                val current = index == next
                val fill = when {
                    done -> 0xff93bfa5.toInt()
                    current -> 0xfff47b62.toInt()
                    else -> ui.paper
                }
                val number = ui.text(if (done) "✓" else (index+1).toString(),22,670)
                if (done) ui.glyph(number, 22)
                number.background = ui.box(fill, if (done || current) android.graphics.Color.TRANSPARENT else ui.ink).apply {
                    shape = android.graphics.drawable.GradientDrawable.OVAL
                }
                if (current || done) number.setTextColor(INK)
                number.contentDescription = if (done) "Etapă finalizată" else if (current) "Etapa curentă" else "Etapa ${index+1}"
                markers.add(number)
                row.addView(number, markerSize, markerSize)
                val stack = android.widget.LinearLayout(activity).apply {
                    orientation = android.widget.LinearLayout.VERTICAL
                    setPaddingRelative(ui.gap(26), ui.gap(8), 0, ui.gap(8))
                }
                stack.addView(ui.text(phase.getString("title"),if (current) 36 else 28,720,true).apply {
                    gravity = android.view.Gravity.START
                },-1,-2)
                if (current || phase.getInt("delayedItems") > 0) {
                    val milestones = phase.planItems("milestones")
                    val summary = listOfNotNull(
                        phase.getInt("taskTotal").takeIf { it > 0 }?.let {
                            "${phase.getInt("taskCompleted")} din $it sarcini finalizate"
                        },
                        milestones.takeIf { it.isNotEmpty() }?.let { rows ->
                            "Repere · ${rows.count { it.planString("status") == "completed" }} din ${rows.size}"
                        },
                        phase.getInt("delayedItems").takeIf { it > 0 }?.let { "Întârzieri · $it" })
                    stack.addView(ui.text(summary.joinToString(" · "),20).apply { gravity = android.view.Gravity.START },-1,-2)
                }
                row.addView(stack, android.widget.LinearLayout.LayoutParams(0,-2,1f))
                rail.addView(row,-1,-2)
                if (current) {
                    val inset = markerSize + ui.gap(12)
                    if (cover != null) {
                        // Keep the whole embroidered flower in the strip, at the row's actual width.
                        val bandHeight = (ui.px(444) - inset) * 44 / 100
                        rail.addView(cover, LinearLayout.LayoutParams(-1, bandHeight).apply {
                            marginStart = inset
                            topMargin = ui.gap(6)
                        })
                    }
                    val action = if (invitation != null) "Continuă editarea" else "Continuă etapa"
                    val proceed = planAction(action) {
                        if (invitation != null) studio(fromPlan = true) else phaseDetail(phase)
                    }.apply {
                        val arrow = ui.inlineIcon(R.drawable.rsvp_next, 34).apply { setTint(currentTextColor) }
                        val space = ui.gap(18)
                        val group = ceil(paint.measureText(text.toString())).toInt() + space + arrow.bounds.width()
                        val padding = (ui.px(444) - inset - group) / 2 - ui.gap(2)
                        if (padding >= paddingStart) {
                            setPaddingRelative(padding, paddingTop, padding, paddingBottom)
                            compoundDrawablePadding = space
                            setCompoundDrawablesRelative(null, null, arrow, null)
                        }
                    }
                    rail.addView(proceed, LinearLayout.LayoutParams(-1,-2).apply {
                        marginStart = inset
                        topMargin = ui.gap(if (showFullBand) 18 else 8)
                        bottomMargin = ui.gap(15)
                    })
                }
            }
        }
        val unphased = timeline.planItems("unphasedMilestones")
        if (unphased.isNotEmpty()) text("Repere fără etapă", true)
        unphased.forEach { milestoneCard(it) { phases() } }
        if (createTask != null) {
            val create = planButton("Adaugă sarcină", primary = next < 0, click = createTask)
            if (emptyPlan) showAddIcon(create)
        }
        if (can("timeline.write")) planButton("Adaugă reper", false) { milestoneEditor(null, null) { phases() } }
        if (can("calendar.read")) planButton("Programul zilei", false) { agenda(eventDate ?: today, true) }
        if (can("timeline.recalculate")) planButton("Verifică termenele relative", false) {
            recalculate()
        }
        if (emptyPlan) peopleStretch(.64f)
    }
}

internal fun PlanSession.phaseDetail(phase: JSONObject, returnTo: () -> Unit = { phases() }): Unit = with(flow) {
    val id = phase.planId()
    val reload: () -> Unit = {
        load({ base -> (fetch("$base/timeline") as JSONObject).planItems("phases").find { it.planId() == id } }) {
            if (it == null) returnTo() else phaseDetail(it, returnTo)
        }
    }
    page(phase.getString("title"), returnTo, event.title)
    phase.planString("description")?.let { text(it) }
    val start = phase.planAt("startAt")
    val end = phase.planAt("endAt")
    if (start != null || end != null) text("${date(start, "d MMM yyyy")} – ${date(end, "d MMM yyyy")}")
    if (can("task.read")) {
        button("Sarcini · ${phase.getInt("taskCompleted")} din ${phase.getInt("taskTotal")} finalizate") {
            taskList(phase = phase, back = reload)
        }
    }
    val milestones = phase.planItems("milestones")
    if (milestones.isNotEmpty()) text("Repere", true)
    milestones.forEach { milestoneCard(it, reload) }
    if (can("timeline.write")) button("Adaugă reper", false) { milestoneEditor(null, id, reload) }
}

internal fun PlanSession.milestoneCard(item: JSONObject, back: () -> Unit) {
    val status = when (item.getString("status")) {
        "completed" -> "Finalizat"
        "missed" -> "Întârziat"
        "in_progress" -> "În lucru"
        else -> "Urmează"
    }
    val detail = listOfNotNull("$status · ${date(item.planAt("targetAt"))}", item.planString("description"))
    flow.card(item.getString("title"), detail.joinToString("\n"), if (can("timeline.write")) {
        { milestoneEditor(item, item.planString("phaseId"), back) }
    } else null)
}

internal fun PlanSession.milestoneEditor(item: JSONObject?, phase: String?, back: () -> Unit): Unit = with(flow) {
    if (!requireAccess("timeline.write")) return@with
    page(if (item == null) "Reper nou" else "Editează reperul", back, event.title)
    val titleField = input("Titlu", item?.getString("title").orEmpty(), limit = 240)
    val notes = input("Notițe", item?.planString("description").orEmpty(),
        type = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE or
            android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES, limit = 4000).apply {
        minLines = 2
        maxLines = 6
        gravity = Gravity.TOP or Gravity.START
        setSelection(0)
    }
    val initialTarget = item?.planAt("targetAt")
    var target = initialTarget
    val relative = item != null && !item.isNull("relativeOffsetDays")
    lateinit var pick: android.widget.Button
    pick = button("Termen · ${date(target)}", false) {
        pickInstant(target) { target = it; pick.text = "Termen · ${date(it)}" }
    }
    text("Fus orar · $zone")
    if (relative) text("Acest termen depinde de data evenimentului. Dacă alegi altă dată sau oră, termenul devine fix.")
    val completed = item?.let { check("Finalizat", it.getString("status") == "completed") }
    val intent = PlanIntent()
    button("Salvează reperul") {
        val label = titleField.text.toString().trim()
        if (label.isBlank()) {
            titleField.error = "Completează titlul."
            titleField.requestFocus()
            return@button
        }
        val data = body("title" to label, "description" to notes.text.toString().trim(),
            "targetAt" to (target?.toString() ?: JSONObject.NULL))
        if (item == null && phase != null) data.put("phaseId", phase)
        val fixDate = relative && target != initialTarget
        if (fixDate) data.put("relativeOffsetDays", JSONObject.NULL)
        if (item != null && completed != null && completed.isChecked != (item.getString("status") == "completed")) {
            data.put("status", if (completed.isChecked) "completed" else "upcoming")
        }
        val key = intent.keyFor(data)
        load({ base ->
            val result = (if (item == null) fetch("$base/milestones", "POST", data, key = key)
                else fetch("$base/milestones/${item.planId()}", "PATCH", data, item.planVersion())) as JSONObject
            check(item == null || result.planId() == item.planId())
            check(result.planString("phaseId") == phase && result.planAt("targetAt") == target)
            if (fixDate) check(result.isNull("relativeOffsetDays"))
        }) { back.invoke() }
    }
    if (item != null) button("Șterge reperul", false) {
        confirm("Ștergi reperul?", item.getString("title"), "Șterge") {
            load({ base -> fetch("$base/milestones/${item.planId()}", "DELETE",
                version = item.planVersion()) }) { back.invoke() }
        }
    }
}

