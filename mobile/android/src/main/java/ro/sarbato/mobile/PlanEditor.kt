package ro.sarbato.mobile

import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.RadioButton
import android.widget.RadioGroup
import org.json.JSONObject
import java.time.Instant
import java.time.LocalTime

private const val RELATIVE_DEADLINE_NOTICE =
    "Sarcina rămâne legată de data evenimentului. Dacă recalculezi planul, termenul ales aici se poate schimba."

private fun WorkspaceFlow.scheduleHeading(title: String, task: JSONObject, back: () -> Unit) {
    sectionPage(title,back)
    protectPrivateForm(blockCapture = false)
    add(ui.text(task.getString("title"),28,720,true).apply { gravity = Gravity.START },14)
    task.planString("assigneeName")?.let { add(ui.text("Responsabil · $it",20,520).apply { gravity = Gravity.START },6) }
}

private fun WorkspaceFlow.deadlineSummary() = ui.text("",34,760,true).apply {
    gravity = Gravity.START or Gravity.CENTER_VERTICAL
    accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    compoundDrawablePadding = ui.gap(16)
    setCompoundDrawablesRelative(requireNotNull(activity.getDrawable(R.drawable.plan_task_day)).mutate().apply {
        setTint(ui.brandColor)
        setBounds(0, 0, ui.iconPx(44), ui.iconPx(44))
    },null,null,null)
    setPadding(0,ui.gap(12),0,ui.gap(15))
    add(this)
}

private fun WorkspaceFlow.taskOption(label: String, icon: Int, click: () -> Unit): Button =
    button(label, false, click).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        val size = ui.iconPx(38)
        val symbol = requireNotNull(activity.getDrawable(icon)).mutate().apply {
            setBounds(0, 0, size, size)
            setTint(ui.brandColor)
        }
        val arrow = android.graphics.drawable.RotateDrawable().apply {
            drawable = requireNotNull(activity.getDrawable(R.drawable.back)).mutate().apply { setTint(ui.brandColor) }
            fromDegrees = 180f
            toDegrees = 180f
            level = 10000
            setBounds(0, 0, ui.iconPx(28), ui.iconPx(28))
        }
        compoundDrawablePadding = ui.gap(14)
        setCompoundDrawablesRelative(symbol, null, arrow, null)
        minimumHeight = ui.controlHeight(75)
        background = android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(0x337f627b), null, ui.box(PAPER))
        setPaddingRelative(ui.gap(6), ui.gap(8), ui.gap(6), ui.gap(8))
    }

private enum class ReminderKind(val label: String) {
    KEEP("Păstrează setarea"), NONE("Fără memento"), DUE("La termen"),
    HOUR("Cu o oră înainte"), DAY("Cu o zi înainte"), CUSTOM("Personalizat")
}

private class ReminderState(
    val kind: ReminderKind, val custom: Instant?, val dayTime: LocalTime, val email: Boolean,
    val chosenDay: Instant?
)

private class PlanReminder(edit: Boolean, saved: ReminderState?) {
    var kind = saved?.kind ?: if (edit) ReminderKind.KEEP else ReminderKind.NONE
    var custom: Instant? = saved?.custom
    var dayTime: LocalTime = saved?.dayTime ?: LocalTime.of(9, 0)
    var email = saved?.email ?: false

    var chosenDay = saved?.chosenDay
    lateinit var refresh: () -> Unit
    fun snapshot() = ReminderState(kind, custom, dayTime, email, chosenDay)

    fun instant(session: PlanSession, due: Instant?): Instant? = when (kind) {
        ReminderKind.KEEP, ReminderKind.NONE -> null
        ReminderKind.CUSTOM -> custom
        ReminderKind.DUE -> due
        ReminderKind.HOUR -> due?.minusSeconds(3600)
        ReminderKind.DAY -> due?.atZone(session.zone)?.toLocalDate()?.minusDays(1)?.atTime(dayTime)?.let { time ->
            // Preserve the occurrence explicitly chosen during the autumn overlap.
            chosenDay?.takeIf { it.atZone(session.zone).toLocalDateTime() == time }
                ?: session.zone.rules.getValidOffsets(time).singleOrNull()?.let { time.toInstant(it) }
        }
    }

    fun apply(session: PlanSession, data: JSONObject, due: Instant?, edit: Boolean, changed: Boolean): Boolean {
        if (kind == ReminderKind.KEEP) {
            if (!changed) return true
            session.flow.message("Schimbarea termenului dezactivează mementourile vechi. Alege un memento nou sau „Fără memento”.")
            return false
        }
        if (kind == ReminderKind.NONE) {
            if (edit) data.put("reminder", JSONObject.NULL)
            return true
        }
        val at = instant(session, due)
        if (at == null || !at.isAfter(Instant.now()) || (due != null && at > due)) {
            session.flow.message("Alege o oră validă în viitor, cel târziu la termenul sarcinii.")
            return false
        }
        data.put("reminder", body("scheduledAt" to at.toString(), "channel" to if (email) "email" else "in_app"))
        return true
    }
}

private fun PlanSession.reminderControls(
    edit: Boolean, saved: ReminderState? = null, expanded: Boolean = false,
    original: Instant? = null, due: () -> Instant?
): PlanReminder = with(flow) {
    val reminder = PlanReminder(edit, saved)
    val options = if (expanded) listOf(ReminderKind.DUE,ReminderKind.DAY,ReminderKind.CUSTOM,
        ReminderKind.HOUR,ReminderKind.NONE,ReminderKind.KEEP)
        else ReminderKind.entries.filter { edit || it != ReminderKind.KEEP }
    fun selectOption(kind: ReminderKind) {
        reminder.kind = kind
        reminder.refresh()
    }
    val control = if (expanded) null else taskOption("Memento", R.drawable.plan_task_bell) {
        choose("Amintește-mi", options.map { it.label }) { selectOption(options[it]) }
    }
    if (expanded) {
        val group = RadioGroup(activity)
        options.forEachIndexed { index,kind ->
            val option = RadioButton(activity).apply {
                id = View.generateViewId()
                text = kind.label
                minHeight = ui.controlHeight(64)
                buttonTintList = android.content.res.ColorStateList(
                    arrayOf(intArrayOf(android.R.attr.state_checked),intArrayOf()),
                    intArrayOf(if (ui.dark) 0xffffa891.toInt() else 0xffc44229.toInt(),ui.ink))
                ui.style(this, 26, 710, true, INK)
                gravity = Gravity.CENTER_VERTICAL or Gravity.START
                setPaddingRelative(ui.gap(14), ui.gap(8), ui.gap(8), ui.gap(8))
                setOnClickListener { selectOption(kind) }
            }
            if (index > 0) group.addView(View(activity).apply {
                setBackgroundColor(ui.directoryRule)
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            },-1,maxOf(1,ui.px(1)))
            group.addView(option,-1,-2)
            if (kind == reminder.kind) group.check(option.id)
        }
        add(group)
    }
    val clock = taskOption("Ora",R.drawable.reset_clock) {
        if (reminder.kind == ReminderKind.DAY) {
            val day = due()?.atZone(zone)?.toLocalDate()?.minusDays(1)
            if (day == null) message("Alege mai întâi termenul sarcinii.")
            else pickTime(day, reminder.dayTime) {
                reminder.dayTime = it.atZone(zone).toLocalTime()
                reminder.chosenDay = it
                reminder.refresh()
            }
        } else pickInstant(reminder.custom, due()?.atZone(zone)?.toLocalDate() ?: today) {
            reminder.custom = it
            reminder.refresh()
        }
    }
    val email = check("Trimite mementoul prin email", reminder.email)
    val emailNotice = text("Emailul depinde de preferințele tale și de orele de liniște. Poți primi și o notificare în aplicație.")
    val preview = text("").apply { accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
    if (edit) text("Mementourile anterioare nu sunt afișate. Editarea sarcinii le anulează.")
    reminder.refresh = {
        val kind = reminder.kind
        val deadline = due()
        val at = reminder.instant(this@reminderControls, deadline)
        val activeReminder = kind != ReminderKind.NONE && kind != ReminderKind.KEEP
        control?.text = "Memento · ${kind.label}"
        clock.visibility = if (kind == ReminderKind.DAY || kind == ReminderKind.CUSTOM) View.VISIBLE else View.GONE
        clock.text = if (kind == ReminderKind.DAY) "Ora · ${reminder.dayTime}" else "Data și ora · ${date(reminder.custom)}"
        email.visibility = if (activeReminder) View.VISIBLE else View.GONE
        emailNotice.visibility = if (activeReminder && reminder.email) View.VISIBLE else View.GONE
        val hint = when {
            kind == ReminderKind.KEEP && deadline != original -> "Termen schimbat. Alege un memento nou sau „Fără memento”."
            !activeReminder -> ""
            kind == ReminderKind.CUSTOM && at == null -> "Alege data și ora mementoului."
            at == null && deadline == null -> "Alege mai întâi termenul sarcinii."
            at == null -> "Ora nu există sau apare de două ori. Alege ora pentru ziua anterioară."
            !at.isAfter(Instant.now()) -> "Ora mementoului a trecut. Alege o oră în viitor."
            deadline != null && at > deadline -> "Mementoul depășește termenul sarcinii."
            else -> "Pentru tine · ${if (reminder.email) "email" else "în aplicație"}\n${date(at, "d MMM yyyy · HH:mm XXX")} · $zone"
        }
        preview.text = hint
        preview.visibility = if (hint.isEmpty()) View.GONE else View.VISIBLE
    }
    email.setOnCheckedChangeListener { _, value ->
        reminder.email = value
        reminder.refresh()
    }
    reminder.refresh()
    reminder
}

private fun PlanSession.option(label: String, data: List<Pair<String?, String>>, initial: String?): () -> String? {
    var selected = initial
    fun caption() = "$label · " + (data.firstOrNull { it.first == selected }?.second ?: "Setarea actuală")
    lateinit var control: Button
    val icon = when (label) {
        "Etapă" -> R.drawable.studio_layers
        "Responsabil" -> R.drawable.plan_task_assignee
        else -> R.drawable.plan_task_state
    }
    control = flow.taskOption(caption(), icon) {
        choose(label, data.map { it.second }) {
            selected = data[it].first
            control.text = caption()
        }
    }
    return { selected }
}

// Only the active form owns callbacks. Its retained snapshot contains plain values.
internal class TaskOrigin(val phaseId: String? = null, val listFilter: Int? = null, val fromPlan: Boolean = false, val afterEvent: Boolean = false) {
    fun open(session: PlanSession): Unit = with(session) {
        when {
            afterEvent && can("task.read") -> finalTasks { closing() }
            listFilter != null && can("task.read") -> {
                if (phaseId == null || !can("timeline.read")) taskList(filter = listFilter)
                else load({ base ->
                    (fetch("$base/timeline") as JSONObject).planItems("phases").find { it.planId() == phaseId }
                }) { phase ->
                    if (phase == null) taskList(filter = listFilter)
                    else taskList(phase, { phaseDetail(phase) }, listFilter)
                }
            }
            fromPlan && can("timeline.read") -> phases()
            else -> flow.home()
        }
    }
}

private class TaskFormDraft(
    val title: String, val notes: String, val due: Instant?, val reminder: ReminderState,
    val priority: String, val phaseId: String?, val assigneeId: String?, val substeps: List<String>,
    val intent: PlanIntent.State?, val children: List<PlanIntent.State?>, val origin: TaskOrigin, val zoneId: String,
    val taskId: String?, val version: Int?, val parent: String?
) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || flow.event.status != "active" || "task.write" !in flow.event.capabilities) return false
        if ((taskId != null || parent != null) && "task.read" !in flow.event.capabilities) {
            flow.restricted(AccessRestriction.TASK)
            return true
        }
        // A network failure must leave a retry path, even on a newly created Activity.
        flow.page("Reluarea sarcinii", { flow.home() }, flow.event.title)
        flow.retainDuringRestore(this)
        flow.saveForm = { this }
        flow.button("Reîncarcă formularul", false) { restore(flow) }
        flow.planning {
            if (!can("task.write")) {
                flow.home()
                return@planning
            }
            val target = taskId ?: parent
            val back: () -> Unit = {
                if (target == null) origin.open(this) else detail(target) { flow.home() }
            }
            if (taskId == null) taskEditor(null, phaseId, parent, origin, this@TaskFormDraft, back)
            else load({ base -> readableTask(base, taskId) }) { fresh ->
                if (fresh.planVersion() != version || fresh.getString("status") in setOf("completed", "archived")) {
                    flow.sectionPage("Sarcina s-a schimbat", back)
                    flow.protectPrivateForm(blockCapture = false)
                    flow.saveForm = { this@TaskFormDraft }
                    flow.text("Modificările tale nu au fost trimise. Poți copia textul înainte de a deschide versiunea actuală.")
                    flow.text(title).setTextIsSelectable(true)
                    flow.text(notes).setTextIsSelectable(true)
                    flow.button("Verifică sarcina", click = back)
                } else taskEditor(fresh, fresh.planString("phaseId"), null, origin, this@TaskFormDraft, back)
            }
        }
        return true
    }
}

internal fun PlanSession.editTask(
    task: JSONObject? = null,
    phaseId: String? = task?.planString("phaseId"),
    parent: String? = null,
    origin: TaskOrigin = TaskOrigin(),
    back: () -> Unit
) = taskEditor(task, phaseId, parent, origin, null, back)

private fun PlanSession.taskEditor(
    task: JSONObject?, phaseId: String?, parent: String?, origin: TaskOrigin, saved: TaskFormDraft?,
    back: () -> Unit
): Unit = with(flow) {
    if (!requireAccess("task.write")) return@with
    if ((task != null || parent != null) && !can("task.read")) return@with restricted(AccessRestriction.TASK)
    load({ base ->
        if (parent != null) readableTask(base, parent)
        if (task != null && saved == null) {
            val fresh = readableTask(base, task.planId())
            if (fresh.planVersion() != task.planVersion()) return@load null
        }
        val phases = if (can("timeline.read")) (fetch("$base/timeline") as JSONObject)
            .planItems("phases").map { it.planId() to it.getString("title") } else emptyList()
        val members = if (can("team.read") && can("task.assign")) (fetch("$base/members") as JSONObject)
            .planItems("members").filter { it.getString("status") == "active" }
            .map { it.planId() to it.getString("name") } else emptyList()
        phases to members
    }) { options ->
        if (options == null) {
            sectionPage("Sarcina s-a schimbat", back)
            button("Verifică sarcina", click = back)
            return@load
        }
        val (phases, members) = options
        val creating = task == null
        sectionPage(when {
            !creating -> "Editează sarcina"
            parent != null -> "Subpas nou"
            origin.afterEvent -> "Sarcină după eveniment"
            else -> "Sarcină nouă"
        }, back)
        protectPrivateForm(blockCapture = false)
        if (saved != null && saved.zoneId != zone.id && (saved.due != null || saved.reminder.custom != null))
            text("Fusul orar al evenimentului s-a schimbat. Verifică termenul și mementoul în $zone.")
        val selectedPhaseId = if (saved == null) phaseId else saved.phaseId
        val initialPhase = selectedPhaseId?.takeIf { id -> saved == null || phases.any { it.first == id } || id == task?.planString("phaseId") }
        val originalAssignee = task?.planString("assigneeMembershipId")
        val initialOwner = if (saved == null) originalAssignee
            else saved.assigneeId?.takeIf { id -> members.any { it.first == id } || id == originalAssignee }
        if (initialPhase != selectedPhaseId) text("Etapa aleasă nu mai este disponibilă. Sarcina nu are etapă.")
        if (saved?.assigneeId != null && initialOwner == null)
            text("Responsabilul ales nu mai este disponibil. Sarcina este neatribuită.")
        val titleField = input("Titlu", saved?.title ?: task?.getString("title").orEmpty(), limit = 240)
        titleField.typeface = activity.resources.getFont(R.font.afacadflux)
        titleField.fontVariationSettings = "'wght' 720"
        titleField.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(32))
        val phase = if (phases.isNotEmpty()) option("Etapă", listOf(null to "Fără etapă") + phases, initialPhase)
            else ({ initialPhase })
        val owner = if (members.isNotEmpty()) option("Responsabil",
            listOf(null to "Neatribuită") + members, initialOwner) else ({ initialOwner })
        val initialDue = task?.planAt("dueAt")
        var due = if (saved == null) initialDue else saved.due
        lateinit var deadline: Button
        lateinit var clear: Button
        lateinit var reminder: PlanReminder
        lateinit var dueWarning: android.widget.TextView
        fun notices() {
            val current = due
            val warning = listOfNotNull(
                if (current != null && task?.planAt("startAt")?.isAfter(current) == true)
                    "Termenul precedă începutul sarcinii." else null,
                if (current?.isBefore(Instant.now()) == true) "Termenul este în trecut." else null,
                if (current != initialDue && task?.isNull("relativeDueOffsetDays") == false)
                    RELATIVE_DEADLINE_NOTICE else null,
                if (current != null && eventDate != null && current.atZone(zone).toLocalDate() > eventDate && !origin.afterEvent)
                    "Termenul depășește data evenimentului." else null
            )
            dueWarning.text = warning.joinToString("\n")
            dueWarning.visibility = if (warning.isEmpty()) View.GONE else View.VISIBLE
        }
        fun updateDue(value: Instant?) {
            due = value
            deadline.text = "Termen · ${date(value)}"
            clear.visibility = if (value == null) View.GONE else View.VISIBLE
            notices()
            reminder.refresh()
        }
        deadline = taskOption("Termen · ${date(due)}", R.drawable.plan_task_day) { pickInstant(due, chosen = ::updateDue) }
        dueWarning = text("").apply { accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
        notices()
        reminder = reminderControls(!creating, saved?.reminder, original = initialDue) { due }
        text("Fus orar · $zone")
        clear = button("Elimină termenul", false) { updateDue(null) }
        clear.visibility = if (due == null) View.GONE else View.VISIBLE
        val priority = option("Prioritate", taskPriorityLabels.toList(), saved?.priority ?: task?.getString("priority") ?: "medium")
        val notes = input("Notițe", saved?.notes ?: task?.planString("description").orEmpty(),
            InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE, 4000)
        val substeps = mutableListOf<EditText>()
        lateinit var submit: Button
        val intent = PlanIntent(saved?.intent)
        val children = saved?.children.orEmpty().map { PlanIntent(it) }.toMutableList()
        if (parent == null && creating) {
            fun addStep(value: String) = input("Subpas ${substeps.size + 1}", value, limit = 240)
                .also { substeps.add(it) }
            button("Adaugă subpas", false) {
                val child = addStep("")
                ui.content.removeView(submit)
                ui.content.addView(submit)
                child.requestFocus()
            }
            saved?.substeps?.forEach { addStep(it) }
        }
        flow.saveForm = {
            TaskFormDraft(titleField.text.toString(), notes.text.toString(), due, reminder.snapshot(),
                requireNotNull(priority()), phase(), owner(), substeps.map { it.text.toString() },
                intent.snapshot(), children.map { it.snapshot() }, origin, zone.id,
                task?.planId(), task?.planVersion(), parent)
        }
        submit = button(if (creating) "Creează sarcina" else "Salvează modificările") {
            val title = titleField.text.toString().trim()
            if (title.isBlank()) {
                titleField.error = "Completează titlul."
                titleField.requestFocus()
                return@button
            }
            val dueDate = due
            val start = task?.planAt("startAt")
            if (start != null && dueDate != null && dueDate < start) {
                message("Termenul nu poate fi înainte de data de început.")
                return@button
            }
            val data = JSONObject()
            val description = notes.text.toString().trim()
            val selectedPriority = requireNotNull(priority())
            if (creating || task.planString("title")?.trim() != title) data.put("title",title)
            if (creating || task.planString("description").orEmpty().trim() != description) data.put("description",description)
            if (creating || task.planString("priority") != selectedPriority) data.put("priority",selectedPriority)
            if (creating && origin.afterEvent) data.put("category","post_wedding")
            val selectedPhase = phase()
            val assignee = owner()
            if (creating || selectedPhase != phaseId) {
                data.put("phaseId", selectedPhase ?: JSONObject.NULL)
                if (!creating) data.put("milestoneId", JSONObject.NULL)
            }
            if (assignee != originalAssignee) data.put("assigneeMembershipId", assignee ?: JSONObject.NULL)
            if (dueDate != initialDue) data.put("dueAt", dueDate?.toString() ?: JSONObject.NULL)
            if (!reminder.apply(this@taskEditor, data, dueDate, !creating, dueDate != initialDue)) return@button
            if (!creating && data.length() == 0) {
                back.invoke()
                return@button
            }
            val key = intent.keyFor(data)
            while (children.size < substeps.size) children.add(PlanIntent())
            val additions = substeps.mapIndexedNotNull { index, field ->
                val label = field.text.toString().trim()
                if (label.isBlank()) null else {
                    val child = body("title" to label, "phaseId" to (selectedPhase ?: JSONObject.NULL))
                    if (origin.afterEvent) child.put("category","post_wedding")
                    child to children[index].keyFor(child)
                }
            }
            fun submitChanges() = load({ base ->
                (task?.planId() ?: parent)?.let { readableTask(base, it) }
                val result = when {
                    task != null -> fetch("$base/tasks/${task.planId()}", "PATCH", data, task.planVersion())
                    parent != null -> fetch("$base/tasks/$parent/subtasks", "POST", data, key = key)
                    else -> fetch("$base/tasks", "POST", data, key = key)
                } as JSONObject
                result.planId()
            }) { id ->
                if (additions.isEmpty()) {
                    if (creating && parent == null) detail(id, back) else back.invoke()
                } else createSteps(id, additions, back)
            }
            if (!creating && reminder.kind == ReminderKind.KEEP)
                confirm("Salvezi fără memento?", "Salvarea dezactivează mementourile vechi. Pentru a primi un memento, revino și alege o oră nouă.",
                    "Salvează fără memento") { submitChanges() }
            else submitChanges()
        }

    }
}

private fun PlanSession.createSteps(id: String, items: List<Pair<JSONObject, String>>, back: () -> Unit): Unit = with(flow) {
    val open: () -> Unit = { detail(id, back) }
    page("Sarcina a fost creată", open, event.title)
    text("Salvarea subpașilor este separată. Dacă se întrerupe, verifică ce s-a salvat sau reia cu aceleași date.")
    fun submit() {
        load({ base ->
            items.forEach { (data, key) -> fetch("$base/tasks/$id/subtasks", "POST", data, key = key) }
        }) { open() }
    }
    button("Reia salvarea subpașilor") { submit() }
    button("Verifică sarcina", false) { open() }
    submit()
}

private class ScheduleDraft(
    val id: String, val version: Int, val zoneId: String, val reminder: ReminderState,
    val move: Boolean, val due: Instant?, val share: Boolean
) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || flow.event.status != "active" ||
            !flow.event.capabilities.containsAll(listOf("task.read", "task.write"))) return false
        flow.page("Reluarea sarcinii", { flow.home() }, flow.event.title)
        flow.retainDuringRestore(this)
        flow.saveForm = { this }
        flow.button("Reîncarcă formularul", false) { restore(flow) }
        flow.planning {
            if (!can("task.read") || !can("task.write")) {
                flow.home()
                return@planning
            }
            load({ base -> (fetch("$base/tasks/$id") as JSONObject).also { check(it.planId() == id) } }) { task ->
                val reload: () -> Unit = { detail(id) { flow.home() } }
                if (task.planVersion() != version || zone.id != zoneId ||
                    task.getString("status") in setOf("completed", "archived")) {
                    flow.page("Sarcina s-a schimbat", reload, flow.event.title)
                    flow.text("Verifică termenul și fusul orar înainte de a alege un memento nou.")
                    flow.button("Verifică sarcina") { reload() }
                } else if (move) moveTask(task, this@ScheduleDraft, reload)
                else editReminder(task, reminder, reload)
            }
        }
        return true
    }
}

internal fun PlanSession.reminderEditor(task: JSONObject, back: () -> Unit) = editReminder(task, null, back)

private fun PlanSession.editReminder(task: JSONObject, saved: ReminderState?, back: () -> Unit): Unit = with(flow) {
    if (!can("task.write") || task.state() in setOf("COMPLETED","ARCHIVED")) return@with restricted()
    scheduleHeading("Amintește-mi",task,back)
    val due = task.planAt("dueAt")
    text("Termen · ${date(due)}")
    val reminder = reminderControls(true, saved, expanded = true, original = due) { due }
    saveForm = { ScheduleDraft(task.planId(), task.planVersion(), zone.id, reminder.snapshot(), false, due, false) }
    button("Gata") {
        val data = JSONObject()
        if (!reminder.apply(this@editReminder, data, due, true, false)) return@button
        if (data.length() == 0) back.invoke()
        else scheduleChange(task,data,due,back) { back.invoke() }
    }
}

internal fun PlanSession.reschedule(task: JSONObject, back: () -> Unit) = moveTask(task, null, back)

private fun PlanSession.scheduleChange(task: JSONObject, payload: JSONObject, expected: Instant?,
    back: () -> Unit, done: (JSONObject) -> Unit): Unit = with(flow) {
    val id = task.planId()
    val endpoint = path("/tasks/$id")
    val version = task.planVersion()
    val owner = task.planString("assigneeMembershipId")
    fun matches(row: JSONObject) = row.planId() == id && row.planVersion() == version + 1 &&
        row.planAt("dueAt") == expected && row.planString("assigneeMembershipId") == owner &&
        row.planString("status") == task.planString("status")
    fun verify() {
        page("Verifică reprogramarea",back,event.title)
        text("Termenul, responsabilul sau versiunea nu au putut fi confirmate. Verifică sarcina înainte de o nouă modificare.")
        button("Înapoi la sarcină") { back.invoke() }
    }
    request(call = {
        readableTask(path(""), id)
        val saved = fetch(endpoint,"PATCH",payload,version) as JSONObject
        check(matches(saved))
        (fetch(endpoint) as JSONObject).also { check(matches(it)) }
    },failure = { error ->
        when {
            error is ApiError && error.status == 403 -> restricted()
            error is ApiError && error.status in listOf(400,422) -> message(error.explanation)
            else -> verify()
        }
    }) { saved -> if (event.id == workspaceId) done(saved) }
}

private fun PlanSession.moveTask(task: JSONObject, draft: ScheduleDraft?, back: () -> Unit): Unit = with(flow) {
    if (!can("task.write") || task.state() in setOf("COMPLETED","ARCHIVED")) return@with restricted()
    scheduleHeading("Reprogramare",task,back)
    val old = task.planAt("dueAt")
    var due = old
    val summary = deadlineSummary().apply { text = date(old) }
    directoryDivider()
    lateinit var reminder: PlanReminder
    lateinit var clock: Button
    lateinit var warnings: android.widget.TextView
    fun update(value: Instant) {
        due = value
        val format = when {
            old == null || old.atZone(zone).year != value.atZone(zone).year -> "d MMM yyyy"
            old.atZone(zone).toLocalDate() != value.atZone(zone).toLocalDate() -> "d MMM"
            else -> "HH:mm XXX"
        }
        summary.text = "${date(old,format)} → ${date(value,format)}"
        summary.contentDescription = "Termen anterior · ${date(old,"d MMMM yyyy HH:mm XXX")}. Termen nou · ${date(value,"d MMMM yyyy HH:mm XXX")}."
        clock.text = "Ora · ${date(value, "HH:mm")}"
        reminder.refresh()
        val day = value.atZone(zone).toLocalDate()
        val notices = mutableListOf("Fus orar · $zone",date(value,"d MMMM yyyy · HH:mm XXX"))
        if (task.planAt("startAt")?.isAfter(value) == true) notices.add("Termenul precedă începutul sarcinii.")
        if (value.isBefore(Instant.now())) notices.add("Termenul este în trecut.")
        if (value != old && !task.isNull("relativeDueOffsetDays")) notices.add(RELATIVE_DEADLINE_NOTICE)
        if (eventDate != null && day > eventDate && task.planString("category") != "post_wedding")
            notices.add("Termenul depășește data evenimentului.")
        warnings.text = notices.joinToString("\n")
        if (can("calendar.read")) {
            // onStop cannot checkpoint during a request. Restore the selected
            // date if interrupted while the calendar is being read.
            checkpointEditor()
            warnings.text = (notices + "Calendar neverificat.").joinToString("\n")
            load({ base -> (fetch(base + range(day.minusDays(1), 3)) as JSONObject).planItems()
                .filter { item ->
                    if (!calendarEntryPermitted(item)) return@filter false
                    val start = item.planAt("startAt") ?: return@filter false
                    when (item.getString("sourceType")) {
                        "payment_schedule" -> start.atZone(zone).toLocalDate() >= day
                        "task_start", "task_due" -> item.planString("sourceId") != task.planId() && start == value
                        "native_event", "wedding_event" -> start == value ||
                            (start < value && item.planAt("endAt")?.isAfter(value) == true) ||
                            (item.optBoolean("allDay") && start.atZone(zone).toLocalDate() == day)
                        else -> start == value
                    }
                }.sortedBy { it.planAt("startAt") } }) { entries ->
                if (entries.isNotEmpty()) notices.add("Suprapuneri sau plăți apropiate")
                entries.take(6).forEach { notices.add("${it.getString("title")} · ${date(it.planAt("startAt"))}") }
                if (entries.size > 6) notices.add("Alte ${entries.size - 6} înregistrări în calendar.")
                warnings.text = notices.joinToString("\n")
            }
        }
    }
    button("Schimbă data și ora", false) { pickInstant(due, chosen = ::update) }
    clock = taskOption("Ora · ${date(due, "HH:mm")}",R.drawable.reset_clock) {
        val local = due?.atZone(zone)
        if (local == null) pickInstant(null, chosen = ::update)
        else pickTime(local.toLocalDate(), local.toLocalTime(), ::update)
    }
    warnings = text("Fus orar · $zone").apply {
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        background = ui.box(ui.directoryTint,radius = 14)
        setPadding(ui.gap(16),ui.gap(12),ui.gap(16),ui.gap(12))
    }
    reminder = reminderControls(true, draft?.reminder, original = old) { due }
    val shareAfter = check("Alege cum anunți echipa după salvare", draft?.share == true)
    saveForm = { ScheduleDraft(task.planId(), task.planVersion(), zone.id, reminder.snapshot(), true, due, shareAfter.isChecked) }
    button("Mută sarcina") {
        val value = due
        if (value == null || value == old) return@button message("Alege un termen nou.")
        if (task.planAt("startAt")?.isAfter(value) == true) return@button message("Termenul precedă începutul sarcinii.")
        val data = body("dueAt" to value.toString())
        if (!reminder.apply(this@moveTask, data, value, true, true)) return@button
        val notify = shareAfter.isChecked
        val snapshot = saveForm
        saveForm = null
        checkpointEditor()
        saveForm = snapshot
        scheduleChange(task,data,value,back) { saved ->
            if (!notify) back.invoke()
            else {
                page("Sarcina a fost mutată", back, event.title)
                val note = "${saved.getString("title")} · termen nou ${date(saved.planAt("dueAt"))} · $zone"
                text(note)
                button("Distribuie către echipă") { share("Distribuie termenul", note) }
                button("Înapoi la sarcină", false) { back.invoke() }
            }
        }
    }
    draft?.due?.takeIf { it != old }?.let(::update)
}
