package ro.sarbato.mobile

import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.InsetDrawable
import android.graphics.drawable.RippleDrawable
import android.net.Uri
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.ImageButton
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.time.DayOfWeek
import java.time.Instant
import java.time.temporal.TemporalAdjusters
import java.util.UUID

internal val taskPriorityLabels = linkedMapOf("low" to "Mică", "medium" to "Medie",
    "high" to "Mare", "urgent" to "Urgentă")
private val taskStatuses = mapOf("not_started" to "De făcut", "in_progress" to "În lucru",
    "waiting" to "În așteptare", "blocked" to "Blocată", "completed" to "Finalizată", "archived" to "Arhivată")

internal fun SarbatoApi.allPlanTasks(base: String, phase: String? = null): List<JSONObject> {
    val result = linkedMapOf<String, JSONObject>()
    val pages = mutableSetOf<String>()
    var cursor: String? = null
    do {
        val url = Uri.parse("$base/tasks").buildUpon()
        phase?.let { url.appendQueryParameter("phase", it) }
        cursor?.let { url.appendQueryParameter("cursor", it) }
        val page = fetch(url.toString()) as JSONObject
        for (task in page.planItems()) {
            check(phase == null || phase == task.planString("phaseId"))
            result[task.planId()] = task
        }
        cursor = page.planString("nextCursor")
        check(cursor == null || pages.add(cursor))
    } while (cursor != null)
    return result.values.toList()
}

internal fun PlanSession.taskList(
    phase: JSONObject? = null,
    back: () -> Unit = { if (can("timeline.read")) phases() else flow.home() },
    filter: Int = 0
): Unit = with(flow) {
    if (!requireAccess("task.read")) return@with
    val phaseId = phase?.planId()
    val reload: () -> Unit = { taskList(phase, back, filter) }
    load({ base -> allPlanTasks(base, phaseId) }) { tasks ->
        val create: (() -> Unit)? = if (can("task.write")) ({
            editTask(phaseId = phaseId, origin = TaskOrigin(phaseId, filter), back = reload)
        }) else null
        sectionPage("Sarcini", back, create = create?.let { "Adaugă sarcină" to it })
        phase?.planString("title")?.let { text(it) }
        segmentSelector(listOf("De făcut", "Finalizate", "Arhivate"), filter) { taskList(phase, back, it) }
        val weekEnd = today.with(TemporalAdjusters.nextOrSame(DayOfWeek.SUNDAY))
        var previous: String? = null
        val now = Instant.now()
        tasks.filter {
            val group = when (it.getString("status")) { "completed" -> 1; "archived" -> 2; else -> 0 }
            group == filter
        }.sortedBy { it.planAt("dueAt") ?: Instant.MAX }.forEach { task ->
            val due = task.planAt("dueAt")
            val group = when {
                filter == 1 -> "Sarcini finalizate"
                filter == 2 -> "Sarcini arhivate"
                due == null -> "Fără termen"
                due < now -> "Întârziate"
                due.atZone(zone).toLocalDate() <= weekEnd -> "Săptămâna asta"
                else -> "Mai târziu"
            }
            if (group != previous) add(ui.text(group, 44, 760, true).apply { gravity = Gravity.START; isAccessibilityHeading = true }, 34)
            previous = group
            val status = task.getString("status")
            val caption = listOfNotNull(due?.let { date(it, "EEE, d MMM · HH:mm") },
                task.planString("assigneeName"), taskStatuses[status]).joinToString(" · ")
            val label = (if (!task.isNull("parentTaskId")) "Subpas · " else "") + task.getString("title")
            val toggle: (() -> Unit)? = if (can("task.write") && status != "blocked") ({
                transition(task, if (filter == 0) "COMPLETE" else "REOPEN", reload)
            }) else null
            taskLine(label, caption, status, task.planString("assigneeName"), toggle) { detail(task.planId(), reload) }
        }
        if (previous == null) text(when (filter) {
            1 -> "Nu ai sarcini finalizate."
            2 -> "Nu ai sarcini arhivate."
            else -> "Nu ai sarcini de făcut."
        })
        if (create != null) peopleStretch()
        if (can("calendar.read")) planButton("Calendar", false) { agenda(today, false, reload) }
        if (create != null) showAddIcon(planButton("Adaugă sarcină", click = create))
    }
}

internal fun WorkspaceFlow.taskLine(label: String, caption: String, status: String, assignee: String?,
    toggle: (() -> Unit)?, open: () -> Unit) {
    val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val complete = status == "completed"
    val hit = ui.minTouch
    val dot = ImageButton(activity).apply {
        val shape = GradientDrawable().apply {
            this.shape = GradientDrawable.OVAL
            if (complete) setColor(ui.brandColor) else setStroke(maxOf(1,ui.px(2)),ui.ink)
        }
        val inset = ((hit - ui.iconPx(36)) / 2).coerceAtLeast(0)
        val offset = (hit / 2 - ui.px(20)).coerceIn(0, inset)
        background = InsetDrawable(shape, inset - offset, inset, inset + offset, inset)
        if (complete) {
            setImageResource(R.drawable.plan_task_tick)
            setColorFilter(ui.paper)
            ui.fitIcon(this, 24, hit)
            val shift = minOf(offset, paddingLeft)
            setPadding(paddingLeft - shift, paddingTop, paddingRight + shift, paddingBottom)
        }
        contentDescription = if (toggle == null) taskStatuses[status] else
            (if (complete || status == "archived") "Redeschide" else "Finalizează") + " · $label"
        isFocusable = toggle != null
        isClickable = toggle != null
        if (toggle != null) setOnClickListener { toggle() }
    }
    row.addView(dot, hit, hit)
    val main = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(92)
        setPadding(ui.gap(12), ui.gap(8), ui.gap(12), ui.gap(8))
        addView(ui.text(label,24,660).apply { gravity = Gravity.START }, -1,-2)
        if (caption.isNotBlank()) addView(ui.text(caption,19,480).apply {
            gravity = Gravity.START
            setPadding(0, ui.gap(5), 0, 0)
        },-1,-2)
        isFocusable = true
        setOnClickListener { open() }
    }
    row.addView(main,LinearLayout.LayoutParams(0,-2,1f))
    if (assignee != null) {
        val letters = assignee.split(" ").filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1).uppercase(planRo) }
        val size = ui.gap(50)
        row.addView(ui.text(letters,18,650).apply {
            setSingleLine()
            setAutoSizeTextTypeUniformWithConfiguration(ui.gap(10).coerceAtLeast(1),
                ui.gap(21).coerceAtLeast(2), 1, TypedValue.COMPLEX_UNIT_PX)
            background = ui.box(if (ui.dark) 0xff49324a.toInt() else 0xffefdfec.toInt(),radius = 28)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, size, size)
    }
    add(row,0)
    taskDivider()
}

private fun WorkspaceFlow.taskDivider() {
    ui.add(View(activity).apply {
        setBackgroundColor(if (ui.dark) 0xff4b3c50.toInt() else 0xffddd6dc.toInt())
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, ui.px(448), ui.gap(1).coerceAtLeast(1))
}

private fun WorkspaceFlow.taskHeading(task: JSONObject, action: String?, activate: () -> Unit) {
    val completed = task.getString("status") == "completed"
    val roomy = roomyPortrait
    val line = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(107)
        setPadding(0, ui.gap(10), 0, ui.gap(10))
    }
    val hit = ui.minTouch
    val mark = ImageButton(activity).apply {
        background = null
        val inset = (hit - ui.iconPx(if (roomy) 82 else 48)).coerceAtLeast(0) / 2
        val circle = GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            if (completed) setColor(ui.brandColor)
            else setStroke(ui.gap(3), if (ui.dark) ui.brandColor else 0xff65515f.toInt())
        }
        background = InsetDrawable(circle, inset)
        ui.fitIcon(this, if (roomy) 46 else 32, hit)
        if (completed) {
            setImageResource(R.drawable.plan_task_tick)
            setColorFilter(ui.paper)
        }
        stateDescription = taskStatuses.getValue(task.getString("status"))
        contentDescription = action ?: "Starea sarcinii"
        isFocusable = action != null
        isClickable = action != null
        if (action != null) {
            foreground = RippleDrawable(ColorStateList.valueOf(0x337f627b), null, ui.box(Color.WHITE, radius = 32))
            setOnClickListener { activate() }
        }
    }
    line.addView(mark, hit, hit)
    val title = ui.text(task.getString("title"), if (roomy) 79 else 46, 770, true).apply {
        isAccessibilityHeading = true
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
    }
    line.addView(title, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = ui.gap(22) })
    // Let long notes, larger text and expanded commands reclaim this space.
    ui.content.addView(line, LinearLayout.LayoutParams(ui.px(460), -2, .26f).apply {
        topMargin = ui.gap(16)
    })
    taskDivider()
}

private fun WorkspaceFlow.taskAttribute(icon: Int, title: String, value: String,
                                        initials: String? = null, action: (() -> Unit)? = null) {
    val roomy = roomyPortrait
    val muted = if (ui.dark) 0xffcebdca.toInt() else 0xff645563.toInt()
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(96)
        setPadding(0, ui.gap(7), 0, ui.gap(7))
        if (action != null) {
            isFocusable = true
            foreground = RippleDrawable(ColorStateList.valueOf(0x337f627b), null, ui.box(Color.WHITE))
            setOnClickListener { action() }
        }
    }
    row.addView(ui.art(icon).apply {
        if (ui.dark) setColorFilter(ui.brandColor)
        ui.fitIcon(this, if (roomy) 68 else 40, ui.px(40))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, ui.px(40), ui.px(40))
    val labels = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(ui.text(title, if (roomy) 43 else 24, 710, explicitColor = ui.brandColor).apply { gravity = Gravity.START }, -1, -2)
    }
    val detail = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    if (!initials.isNullOrBlank()) {
        val size = if (roomy) ui.px(45) else ui.gap(45)
        detail.addView(ui.text(initials, 19, 690, explicitColor = ui.brandColor).apply {
            background = ui.box(if (ui.dark) 0xff442a40.toInt() else 0xffe6d5e5.toInt(), radius = 28)
            setSingleLine()
            setAutoSizeTextTypeUniformWithConfiguration(ui.gap(10).coerceAtLeast(1),
                (if (roomy) ui.px(20) else ui.gap(20)).coerceAtLeast(2), 1, TypedValue.COMPLEX_UNIT_PX)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, LinearLayout.LayoutParams(size, size).apply { marginEnd = ui.gap(14) })
    }
    detail.addView(ui.text(value, if (roomy) 36 else 21, 480, explicitColor = muted).apply { gravity = Gravity.START },
        LinearLayout.LayoutParams(0, -2, 1f))
    labels.addView(detail, LinearLayout.LayoutParams(-1, -2).apply { topMargin = ui.gap(6) })
    row.addView(labels, LinearLayout.LayoutParams(0, -2, 1f).apply {
        marginStart = ui.px(37)
        marginEnd = ui.px(8)
    })
    if (action != null) row.addView(ui.art(R.drawable.chevron).apply {
        rotation = -90f
        if (ui.dark) setColorFilter(ui.brandColor)
        ui.fitIcon(this, if (roomy) 44 else 26, ui.px(26))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, ui.px(26), ui.px(26))
    ui.content.addView(row, LinearLayout.LayoutParams(ui.px(448), -2, .145f))
    taskDivider()
}

private fun WorkspaceFlow.taskPrimary(label: String, tick: Boolean, run: () -> Unit) {
    val primary = planButton(label, click = run)
    primary.apply {
        ui.style(this, if (roomyPortrait) 43 else 24, 680, false, PAPER)
        if (roomyPortrait) {
            ui.content.setPadding(0, 0, 0, ui.px(12))
            minimumHeight = maxOf(ui.minTouch, ui.px(84))
        }
        setPadding(ui.gap(12), ui.gap(15), ui.gap(12), ui.gap(15))
        layoutParams = (layoutParams as LinearLayout.LayoutParams).apply {
            width = ui.px(454)
            topMargin = ui.gap(30)
        }
        addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
            if (tick && compoundDrawablesRelative[0] == null) {
                val size = ui.iconPx(if (roomyPortrait) 50 else 32)
                val space = ui.gap(18)
                val pad = (width - paint.measureText(label).toInt() - size - space) / 2 - ui.px(3)
                if (pad >= ui.px(8)) {
                    val icon = requireNotNull(activity.getDrawable(R.drawable.plan_task_tick)).mutate()
                    icon.setTint(ui.paper)
                    icon.setBounds(0, 0, size, size)
                    setPaddingRelative(pad, paddingTop, pad, paddingBottom)
                    compoundDrawablePadding = space
                    setCompoundDrawablesRelative(icon, null, null, null)
                }
            }
        }
    }
}

// A transient overlay may hide the task without stopping the activity. Retain
// only its identifier so a resumed screen has to fetch the current version.
private class TaskDetailReturn(val id: String) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if ("task.read" !in flow.event.capabilities) flow.restricted(AccessRestriction.TASK)
        else flow.planning {
            restrictSearchAccess()
            if (!can("task.read")) flow.restricted(AccessRestriction.TASK)
            else readTask(id, { flow.home() }, true)
        }
        return true
    }
}

internal class TaskAccessLost : java.io.IOException()

// task.write can survive the loss of task.read. Before using a retained
// task for an edit, ask the detail endpoint (including its privacy rules).
internal fun SarbatoApi.readableTask(base: String, id: String): JSONObject {
    val task = try {
        fetch("$base/tasks/$id") as JSONObject
    } catch (error: ApiError) {
        if (error.status == 404 || error.status == 403) throw TaskAccessLost()
        throw error
    }
    check(task.planId() == id)
    return task
}

internal fun PlanSession.detail(id: String, back: () -> Unit) = readTask(id, back, false)

private fun PlanSession.readTask(id: String, back: () -> Unit, refreshing: Boolean): Unit = with(flow) {
    if (!requireAccess("task.read")) return@with
    if (event.id != workspaceId) return@with
    val taskId = UUID.fromString(id).toString()
    val reload: () -> Unit = { readTask(taskId, back, true) }
    // Drop the editor and old actions before reading back a possible write.
    // A retry must issue only a GET, even if the previous write succeeded.
    if (refreshing) sectionPage("Sarcină", back)
    val base = path("")
    val onError: ((Throwable) -> Unit)? = if (!refreshing) null else { error ->
        if (error is ApiError && error.status in setOf(403, 404)) {
            text("Sarcina nu mai este disponibilă.")
        } else {
            text("Nu am putut reciti sarcina.")
            button("Reîncarcă sarcina") { reload() }
        }
    }
    request(call = {
        (fetch("$base/tasks/$taskId") as JSONObject).also { check(it.planId() == taskId) }
    }, failure = onError) { task ->
        if (event.id != workspaceId) return@request
        val status = task.getString("status")
        val writable = can("task.write")
        val end = task.planAt("dueAt")
        val closed = status == "completed" || status == "archived"
        val edit: (() -> Unit)? = if (writable && !closed) ({ editTask(task, back = reload) }) else null
        sectionPage("Sarcină", back, edit, titleSize = if (roomyPortrait) 69 else 32)
        protectPrivateForm(blockCapture = false)
        saveForm = { TaskDetailReturn(taskId) }
        val primary = when {
            !writable -> null
            closed -> "Redeschide sarcina" to "REOPEN"
            status == "blocked" -> "Deblochează" to "UNBLOCK"
            else -> "Marchează ca finalizată" to "COMPLETE"
        }
        val activate: () -> Unit = { if (primary != null) transition(task, primary.second, reload) }
        taskHeading(task, primary?.first, activate)
        val dueLabel = end?.let {
            date(it, if (it.atZone(zone).year == today.year) "d MMMM · HH:mm" else "d MMMM yyyy · HH:mm")
        } ?: "Fără termen"
        taskAttribute(R.drawable.plan_task_day, "Termen", dueLabel,
            action = if (edit != null) ({ reschedule(task, reload) }) else null)
        val name = task.planString("assigneeName")
        val initials = name?.split(Regex("\\s+"))?.filter { it.isNotBlank() }?.take(2)
            ?.joinToString("") { it.take(1).uppercase(planRo) }
        taskAttribute(R.drawable.plan_task_assignee, "Responsabil", name ?: "Neatribuită", initials, edit)
        if (edit != null) taskAttribute(R.drawable.plan_task_bell, "Notificare", "Configurează un memento") {
            reminderEditor(task, reload)
        }
        val priority = taskPriorityLabels.getValue(task.getString("priority")).lowercase(planRo)
        taskAttribute(R.drawable.plan_task_state, "Stare", "${taskStatuses.getValue(status)} · Prioritate $priority")
        task.planString("blockedReason")?.let { text(it) }
        val muted = if (ui.dark) 0xffcebdca.toInt() else 0xff675563.toInt()
        ui.add(ui.text("NOTIȚE", if (roomyPortrait) 28 else 18, 690, explicitColor = muted).apply {
            gravity = Gravity.START
            letterSpacing = .105f
            isAccessibilityHeading = true
        }, ui.px(448), top = ui.gap(22))
        val note = task.planString("description")
        ui.add(ui.text(note ?: "Fără notițe", if (roomyPortrait) 38 else 22, 470, explicitColor = if (note == null) muted else ui.ink).apply {
            gravity = Gravity.START
        }, ui.px(448), top = ui.gap(17))
        text(event.title, true)
        task.planAt("startAt")?.let { text("Început · ${date(it)}") }
        task.planString("parentTaskId")?.let { parent ->
            button("Sarcina principală", false) { detail(parent, reload) }
        }
        val children = task.planItems("subtasks")
        if (children.isNotEmpty()) {
            val active = children.count { it.getString("status") != "archived" }
            if (active > 0) text("Subpași · ${task.getInt("subtaskCompleted")} din $active", true)
            if (active < children.size) text("Subpași arhivați · ${children.size - active}")
        }
        children.forEach { child ->
            card(child.getString("title"), taskStatuses.getValue(child.getString("status"))) {
                detail(child.planId(), reload)
            }
        }
        val dependenciesLabel = "Dependențe · ${task.getInt("dependencyCount")}"
        val showDependencies = { dependencies(task, reload, writable && !closed) }
        val pairDependencies = writable && !closed && task.isNull("parentTaskId")
        if (!pairDependencies && (task.getInt("dependencyCount") > 0 || writable && !closed)) {
            button(dependenciesLabel, false, showDependencies)
        }
        val hasMore = writable && status != "archived" || can("task.delete")
        val showCalendar: (() -> Unit)? = if (end != null && can("calendar.read"))
            ({ agenda(end.atZone(zone).toLocalDate(), false, reload) }) else null
        val more = when {
            hasMore && showCalendar != null -> pairedActions("Vezi în calendar", showCalendar,
                "Alte acțiuni", {}, longerSecond = "Ascunde acțiunile")
            hasMore -> planButton("Alte acțiuni", false) {}
            else -> {
                if (showCalendar != null) button("Vezi în calendar", false, showCalendar)
                null
            }
        }
        val firstExtra = ui.content.childCount
        if (pairDependencies) {
            pairedActions("Adaugă subpas", {
                editTask(parent = taskId, phaseId = task.planString("phaseId"), back = reload)
            }, dependenciesLabel, showDependencies)
        }
        if (writable) {
            if (!closed && status != "blocked") {
                val started = status == "in_progress"
                pairedActions(if (started) "Pune în așteptare" else "Începe sarcina", {
                    transition(task, if (started) "WAIT" else "START", reload)
                }, "Blochează sarcina", {
                    page("Blochează sarcina", reload, task.getString("title"))
                    protectPrivateForm(blockCapture = false)
                    val reason = input("Motiv", limit = 1000)
                    button("Blochează") {
                        val value = reason.text.toString().trim()
                        if (value.isBlank()) reason.error = "Completează motivul."
                        else transition(task, "BLOCK", reload, value)
                    }
                })
            }
            val archive: () -> Unit = {
                confirm("Arhivezi sarcina?", task.getString("title"), "Arhivează") {
                    transition(task, "ARCHIVE", back)
                }
            }
            if (!closed) pairedActions("Editează sarcina", { editTask(task, back = reload) }, "Arhivează", archive)
            else if (status != "archived") button("Arhivează", false, archive)
        }
        if (can("task.delete")) button("Șterge sarcina", false) {
            confirm("Ștergi sarcina?", task.getString("title"), "Șterge") {
                load({ base ->
                    readableTask(base, taskId)
                    fetch("$base/tasks/$taskId", "DELETE", version = task.planVersion())
                }) { back.invoke() }
            }
        }
        if (more != null) {
            val extras = (firstExtra until ui.content.childCount).map { ui.content.getChildAt(it) }
            var expanded = false
            fun displayActions() {
                more.text = if (expanded) "Ascunde acțiunile" else "Alte acțiuni"
                more.stateDescription = if (expanded) "Extins" else "Restrâns"
                extras.forEach { it.visibility = if (expanded) View.VISIBLE else View.GONE }
            }
            displayActions()
            more.setOnClickListener {
                expanded = !expanded
                displayActions()
            }
        }
        peopleStretch(.16f)
        if (primary != null) taskPrimary(primary.first, primary.second == "COMPLETE", activate)
    }
}

internal fun PlanSession.transition(task: JSONObject, action: String, done: () -> Unit, reason: String? = null) {
    val version = task.planVersion()
    val data = body("transition" to action, "version" to version)
    reason?.let { data.put("reason", it) }
    fun submit(confirmChildren: Boolean = false) {
        if (confirmChildren) data.put("confirmIncompleteSubtasks", true)
        load({ base ->
            readableTask(base, task.planId())
            try {
                fetch("$base/tasks/${task.planId()}/transitions", "POST", data, version)
                true
            } catch (error: ApiError) {
                if (action != "COMPLETE" || error.status != 409 || error.code != "VALIDATION_FAILED") throw error
                false
            }
        }) { accepted ->
            if (accepted) done()
            else checkCompletion(task, done, null)
        }
    }
    if (action == "COMPLETE" && (task.getInt("dependencyCount") > 0 ||
            task.getInt("subtaskCompleted") < task.getInt("subtaskTotal")))
        checkCompletion(task, done, ::submit)
    else submit()
}

// The list counts archived children. Nest ignores them for COMPLETE but still
// requires an archived dependency to be resolved. Never auto-retry a rejected POST.
private fun PlanSession.checkCompletion(task: JSONObject, back: () -> Unit, submit: ((Boolean) -> Unit)?) {
    if (!requireAccess("task.read")) return
    val id = task.planId()
    load({ base ->
        val current = fetch("$base/tasks/$id") as JSONObject
        check(current.planId() == id)
        val ids = current.dependencyIds()
        val blockers = if (ids.isEmpty()) emptyList() else allPlanTasks(base).filter {
            it.planId() in ids && it.getString("status") != "completed"
        }
        current to blockers
    }) { (current, blockers) ->
        val open = current.planItems("subtasks").filter { it.getString("status") !in setOf("completed", "archived") }
        when {
            current.planVersion() != task.planVersion() ||
                current.getString("status") !in setOf("not_started", "in_progress", "waiting") ->
                flow.confirm("Sarcina s-a schimbat", "Verifică starea actuală înainte de finalizare.", "Reîncarcă", back)
            blockers.isNotEmpty() -> {
                flow.page("Finalizare blocată", back, current.getString("title"))
                flow.text("Rezolvă mai întâi dependențele de mai jos.")
                for (other in blockers) {
                    val status = other.getString("status")
                    val label = if (status == "archived") "Arhivată · Redeschide sarcina sau elimină dependența."
                        else taskStatuses.getValue(status)
                    flow.card(other.getString("title"), label) { detail(other.planId(), back) }
                }
                if (can("task.write")) flow.button("Editează dependențele") { dependencies(current, back, true) }
                flow.button("Înapoi", false, back)
            }
            submit == null -> flow.confirm("Finalizare neconfirmată",
                "Verifică subpașii și dependențele actuale înainte să încerci din nou.", "Reîncarcă", back)
            open.isNotEmpty() -> flow.confirm("Finalizezi sarcina?",
                "Subpași nefinalizați · ${open.size}\n" + open.joinToString("\n") { "• " + it.getString("title") },
                "Finalizează") { submit(true) }
            else -> submit(false)
        }
    }
}

private fun JSONObject.dependencyIds(): Set<String> {
    val ids = getJSONArray("dependencies")
    return List(ids.length(), ids::getString).toSet()
}

private fun PlanSession.dependencies(task: JSONObject, back: () -> Unit, edit: Boolean): Unit = with(flow) {
    val id = task.planId()
    val selected = task.dependencyIds()
    load({ base -> allPlanTasks(base) }) { tasks ->
        page("Dependențe", back, task.getString("title"))
        val choices = tasks.filter { it.planId() != id && (it.planId() in selected ||
            edit && it.getString("status") != "archived") }
        val missing = selected - choices.map { it.planId() }.toSet()
        if (missing.isNotEmpty()) text("Unele sarcini nu mai sunt disponibile. La salvare vor fi eliminate din listă.")
        val archived = choices.filter { it.getString("status") == "archived" }.map { it.planId() }.toSet()
        if (edit && archived.isNotEmpty()) text("Debifează dependențele arhivate sau redeschide sarcinile respective înainte de salvare.")
        val checks = choices.map { candidate ->
            val label = candidate.getString("title") + " · " + taskStatuses.getValue(candidate.getString("status"))
            if (!edit) card(label) { detail(candidate.planId(), back) }
            candidate.planId() to if (edit) check(label, candidate.planId() in selected) else null
        }
        if (edit && (checks.isNotEmpty() || missing.isNotEmpty())) button("Salvează dependențele") {
            val ids = checks.filter { it.second?.isChecked == true }.map { it.first }
            if (ids.size > 100) return@button message("Poți selecta cel mult 100 de sarcini.")
            if (ids.any { it in archived }) return@button message("Debifează dependențele arhivate înainte de salvare.")
            val data = body("dependsOnTaskIds" to JSONArray(ids), "version" to task.planVersion())
            load({ base -> fetch("$base/tasks/$id/dependencies", "PUT", data, task.planVersion()) }) { back.invoke() }
        }
        if (checks.isEmpty()) text("Nu există alte sarcini disponibile.")
    }
}
