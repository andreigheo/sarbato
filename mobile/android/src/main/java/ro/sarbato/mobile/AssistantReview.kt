package ro.sarbato.mobile

import android.view.Gravity
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.math.BigDecimal

private val proposalSubjects = mapOf(
    "TASK" to "sarcină", "CALENDAR_EVENT" to "activitate în calendar", "RISK" to "risc",
    "CONTINGENCY_PLAN" to "plan de rezervă", "BUDGET_CATEGORY" to "categorie de buget",
    "BUDGET_ITEM" to "poziție în buget", "EXPENSE" to "cheltuială", "HOUSEHOLD" to "grup",
    "GUEST" to "persoană", "MENU" to "meniu", "SEATING_PLAN" to "plan de mese",
    "SEATING_TABLE" to "masă", "VENDOR_SHORTLIST" to "listă de furnizori",
    "TRANSPORT_PLAN" to "plan de transport", "TRANSPORT_STOP" to "oprire",
    "ACCOMMODATION_PROPERTY" to "unitate de cazare", "ACCOMMODATION_STAY" to "cazare",
    "RFQ" to "cerere de ofertă", "CAMPAIGN_DRAFT" to "schiță de campanie",
    "WEDDING_DAY_INCIDENT" to "incident", "WEDDING_DAY_ANNOUNCEMENT_DRAFT" to "schiță de anunț"
)

internal fun String.proposalTitle(): String? = when (this) {
    "UPSERT_BUDGET_PLAN" -> "Stabilește bugetul"
    "REPLACE_SEATING_ASSIGNMENTS" -> "Înlocuiește repartizarea la mese"
    "ADD_VENDOR_TO_SHORTLIST" -> "Adaugă furnizorul în listă"
    "FAVORITE_VENDOR" -> "Adaugă furnizorul la favorite"
    "SYNC_INVITATION_DATA" -> "Sincronizează datele invitației"
    else -> proposalSubjects[substringAfter('_')]?.let {
        when (substringBefore('_')) {
            "CREATE" -> "Adaugă · $it"
            "UPDATE" -> "Modifică · $it"
            else -> null
        }
    }
}

private val proposalKeys = mapOf(
    "title" to "Titlu", "name" to "Nume", "description" to "Descriere", "category" to "Categorie",
    "dueAt" to "Termen", "startAt" to "Început", "endAt" to "Sfârșit", "allDay" to "Toată ziua",
    "priority" to "Prioritate", "status" to "Stare", "isPrivate" to "Privat", "position" to "Poziție",
    "location" to "Loc", "timezone" to "Fus orar", "targetVersion" to "Versiune", "targetId" to "Identificator",
    "probability" to "Probabilitate", "impact" to "Impact", "assigneeMembershipId" to "Responsabil",
    "firstName" to "Prenume", "lastName" to "Nume", "phone" to "Telefon", "email" to "Email",
    "amountMinor" to "Sumă", "estimatedMinor" to "Estimat", "committedMinor" to "Angajat",
    "quotedMinor" to "Ofertă", "allocatedMinor" to "Alocat", "targetTotalMinor" to "Buget total",
    "currency" to "Monedă", "actions" to "Acțiuni", "triggers" to "Condiții", "body" to "Text",
    "message" to "Mesaj", "subject" to "Subiect", "paths" to "Câmpuri", "notes" to "Notițe"
)

private fun proposalValue(value: Any, key: String, depth: Int): String {
    if (depth > 6) return value.toString()
    return when (value) {
        JSONObject.NULL -> "Se șterge valoarea"
        is JSONObject -> value.keys().asSequence().joinToString("\n") { field ->
            val label = proposalKeys[field] ?: field
            "  ".repeat(depth) + label + " · " + proposalValue(value.get(field), field, depth+1)
        }.ifBlank { "Fără detalii" }
        is JSONArray -> (0 until value.length()).joinToString("\n") { index ->
            "\n${index+1}. " + proposalValue(value.get(index), key, depth+1)
        }.ifBlank { "Listă goală" }
        is Boolean -> if (value) "Da" else "Nu"
        is Number -> if (key.endsWith("Minor")) BigDecimal.valueOf(value.toLong(),2).toPlainString().replace('.',',')
            else value.toString()
        else -> if (key == "category" && value == "planning") "Planificare"
        else if (key in setOf("dueAt", "startAt", "endAt"))
            runCatching { java.time.Instant.parse(value.toString()).officeDate() }.getOrDefault(value.toString())
        else if (key in setOf("priority","status")) when (value.toString().uppercase()) {
            "HIGH" -> "Mare"
            "MEDIUM" -> "Medie"
            "LOW" -> "Mică"
            "URGENT" -> "Urgentă"
            "COMPLETED" -> "Finalizată"
            "NOT_STARTED" -> "De făcut"
            "IN_PROGRESS" -> "În lucru"
            else -> value.toString()
        } else value.toString()
    }
}

internal fun JSONObject.describeProposal() = proposalValue(this, "", 0)

/** A shortcut edits the proposal version, never the task collection. */
internal fun WorkspaceFlow.taskProposalPanel(proposal: JSONObject, action: JSONObject,
    state: String, risk: String, prompt: String?, eventZone: java.time.ZoneId, team: List<JSONObject>,
    editable: Boolean, refresh: () -> Unit) {
    val source = action.getJSONObject("payload")
    val due = source.planAt("dueAt")
    val local = due?.atZone(eventZone)
    val member = source.planString("assigneeMembershipId")
    val memberName = team.firstOrNull { it.planId() == member }?.planString("name")
    val owner = memberName ?: if (member == null) "Neatribuită" else "Responsabil desemnat"
    val tall = ui.height >= ui.px(1020) && activity.resources.configuration.fontScale <= 1.15f
    val interactive = editable && source.isNull("reminder")
    fun propose(field: String, value: String?, summary: String) {
        if (!editable || value == source.planString(field)) return
        val changed = source.studioCopy().put(field, value ?: JSONObject.NULL)
        val start = changed.planAt("startAt")
        val end = changed.planAt("dueAt")
        if (start != null && end != null && end.isBefore(start))
            return message("Termenul trebuie să fie după începutul sarcinii.")
        val patch = body("actionType" to "CREATE_TASK", "payload" to changed,
            "position" to action.getInt("position"), "riskLevel" to action.getString("riskLevel").uppercase())
        confirm("Actualizezi propunerea?", source.getString("title") + "\n" + summary +
            "\nSe modifică doar propunerea. Sarcina se va crea după aprobare și aplicare.", "Salvează") {
            changeProposal(proposal, "edit", body("actions" to JSONArray().put(patch)), refresh)
        }
    }
    fun changeDate(timeOnly: Boolean) {
        if (!interactive) return
        planning {
            if (!requireAccess("copilot.create_proposal") || !requireAccess("task.write")) return@planning
            if (zone != eventZone) return@planning flow.message("Fusul orar s-a schimbat. Actualizează propunerea.")
            val save: (java.time.Instant) -> Unit = {
                propose("dueAt", it.toString(), "Termen · " + date(it) + " · $zone")
            }
            if (timeOnly && local != null) pickTime(local.toLocalDate(), local.toLocalTime(), save)
            else pickInstant(due, eventDate ?: today, save)
        }
    }

    fun icon(image: Int) = ImageView(activity).apply {
        setImageResource(image)
        setColorFilter(ui.brandColor)
        importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    val full = tall && roomyPortrait
    val bubble = ui.text(prompt ?: event.title,if (full) 39 else 23,490).apply {
        maxWidth = ui.px(393)
        maxLines = 3
        ellipsize = android.text.TextUtils.TruncateAt.END
        gravity = Gravity.START
        background = ui.box(if (ui.dark) 0xff402840.toInt() else 0xffecdfeb.toInt(),radius=24)
        val padding = if (full) ui.px(19) else ui.gap(17)
        setPadding(ui.px(22),padding,ui.px(22),padding)
    }
    val line = LinearLayout(activity).apply {
        gravity = Gravity.END
        addView(bubble,-2,-2)
    }
    ui.add(line,ui.px(462),top=ui.gap(if (tall) 61 else 26))
    if (prompt != null) ui.add(ui.text(event.title,19,540).apply {
        gravity = Gravity.END
    },ui.px(442),top=ui.gap(7))
    val info = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        val tone = if (ui.dark) 0xff372e34.toInt() else 0xfff0ebe7.toInt()
        val side = minOf(ui.px(54), ui.minTouch)
        addView(icon(R.drawable.studio_spark).apply {
            background = ui.box(if (ui.dark) 0xff402840.toInt() else 0xffecdfeb.toInt(), radius = 18)
            ui.fitIcon(this, 50, side, side)
        }, LinearLayout.LayoutParams(side, side).apply { marginEnd = ui.px(12) })
        addView(ui.text(state,if (full) 32 else 22,590).apply {
            background = ui.box(tone,radius=21)
            setPadding(ui.px(14),ui.gap(16),ui.px(14),ui.gap(16))
        }, LinearLayout.LayoutParams(0,-2,1f))
        addView(ui.text(risk,if (full) 32 else 21,660,true),ui.px(if (tall) 115 else 134),-2)
    }
    ui.add(info,ui.px(462),top=ui.gap(16))
    val panel = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        background = ui.box(PAPER,if (ui.dark) 0xff665460.toInt() else 0xffe2dadd.toInt(),20)
        setPadding(ui.px(23),ui.gap(18),ui.px(23),ui.gap(21))
    }
    val heading = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        addView(icon(R.drawable.plan_task_tick).apply {
            background = ui.box(PAPER,PLUM,12)
            ui.fitIcon(this, 40, ui.px(45))
        },ui.px(45),ui.px(45))
        addView(ui.text(source.getString("title"), if (roomyPortrait) 67 else 32,740,true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        },LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.px(20) })
    }
    panel.addView(heading,-1,-2)
    fun field(image: Int, label: String, value: String, enabled: Boolean,
              avatar: String? = null, change: () -> Unit) {
        val row = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = ui.minTouch
            contentDescription = "$label · $value"
            background = ui.box(if (ui.dark) 0xff302630.toInt() else 0xfff1eeec.toInt(),
                if (ui.dark) 0xff564653.toInt() else 0xffe6dfe2.toInt(),16)
            setPadding(ui.px(21),ui.px(10),ui.px(16),ui.px(10))
            if (avatar != null) addView(directoryAvatar(avatar, 58).apply {
                importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }) else addView(icon(image).apply { ui.fitIcon(this, 50, ui.px(32)) },ui.px(32),ui.px(32))
            addView(ui.text(value, if (roomyPortrait) 41 else 23,510).apply { gravity = Gravity.START },
                LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.px(22) })
            if (enabled) {
                addView(icon(R.drawable.chevron).apply { ui.fitIcon(this, 40, ui.px(24)) },ui.px(24),ui.px(24))
                isFocusable = true
                setOnClickListener { change() }
            }
        }
        panel.addView(row,LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(11) })
    }
    field(R.drawable.plan_task_day,"Termen",local?.toLocalDate()?.planDate() ?: "Fără termen",interactive) { changeDate(false) }
    val clock = local?.format(java.time.format.DateTimeFormatter.ofPattern("HH:mm z",planRo)) ?: "Fără oră"
    field(R.drawable.reset_clock,"Ora",clock,interactive) { changeDate(true) }
    field(R.drawable.plan_task_assignee,"Responsabil",owner,editable && team.isNotEmpty(),memberName) {
        val names = listOf("Neatribuită") + team.map { it.getString("name") }
        selectOption("Responsabil",names) { index ->
            propose("assigneeMembershipId",team.getOrNull(index-1)?.planId(),"Responsabil · " + names[index])
        }
    }
    ui.add(panel,ui.px(462),top=ui.gap(16))
    // Preserve all effects, including private tasks, reminders and extra metadata.
    val extra = source.studioCopy()
    listOf("title","dueAt","assigneeMembershipId").forEach { extra.remove(it) }
    if (extra.optInt("position",-1) == 0) extra.remove("position")
    val details = listOfNotNull(
        extra.planString("category")?.let { proposalValue(it,"category",0) },
        extra.planString("priority")?.let { "Prioritate " + proposalValue(it,"priority",0).lowercase(planRo) },
        if (extra.optBoolean("isPrivate")) "Privată" else "Vizibilă echipei"
    )
    // Keep every effect visible before approval, including the privacy level.
    // Shorten the gaps here to leave room for the original message above.
    fun effect(value: String) {
        val line = text(value)
        if (full) line.layoutParams = (line.layoutParams as LinearLayout.LayoutParams).apply { topMargin = ui.px(2) }
    }
    effect(details.joinToString(" · "))
    listOf("category","priority","isPrivate").forEach { extra.remove(it) }
    if (extra.length() > 0) effect(extra.describeProposal())
    if (editable && !interactive) text("Termenul este legat de un memento. Cere o propunere nouă pentru altă dată.")
}

private class ProposedFields(val plan: PlanSession, val action: JSONObject) {
    val source = action.getJSONObject("payload")
    val updating = action.getString("actionType").startsWith("UPDATE_")
    val fields = mutableListOf<(JSONObject) -> Boolean>()
    val flow get() = plan.flow

    private fun field(key: String, label: String, render: () -> (JSONObject) -> Boolean) {
        if (updating && !source.has(key)) return
        val include = if (updating) flow.check("Include · $label", true) else null
        val read = render()
        fields += { result ->
            if (include?.isChecked == false) { result.remove(key); true }
            else read(result)
        }
    }

    fun title(max: Int) = field("title", "Titlu") {
        val input = flow.input("Titlu", source.planString("title").orEmpty(), limit = max)
        val save: (JSONObject) -> Boolean = save@{ result ->
            result.put("title", input.requiredText(1) ?: return@save false)
            true
        }
        save
    }

    fun note(key: String = "description", label: String = "Descriere", max: Int = 4000) = field(key, label) {
        val previous = source.planString(key).orEmpty()
        val editor = flow.officeNote(label, previous, max)
        val save: (JSONObject) -> Boolean = { result ->
            if (previous != editor.clean()) result.put(key, editor.clean())
            true
        }
        save
    }

    fun choice(key: String, label: String, values: Map<String, String>, numeric: Boolean = false) = field(key, label) {
        val original = source.optString(key)
        val spinner = flow.peopleChoice(label, values.values.toList(), values.keys.indexOf(original).coerceAtLeast(0))
        val save: (JSONObject) -> Boolean = { result ->
            val selected = values.keys.elementAt(spinner.selectedItemPosition)
            if (numeric) result.put(key, selected.toInt()) else result.put(key, selected)
            true
        }
        save
    }

    fun moment(key: String, label: String, required: Boolean = false, nullable: Boolean = true) = field(key, label) {
        var time = source.planAt(key)
        val button = flow.button("$label · " + plan.date(time), false) {}
        button.setOnClickListener {
            plan.pickInstant(time, plan.eventDate ?: plan.today) {
                time = it
                button.text = "$label · " + plan.date(it)
            }
        }
        if (!required) flow.button(if (key == "dueAt") "Fără termen" else "Elimină · $label", false) {
            time = null
            button.text = "$label · Fără dată"
        }
        val save: (JSONObject) -> Boolean = { result ->
            val value = time
            if (value == null && required) { flow.message("Alege o dată pentru $label."); false }
            else {
                if (value != source.planAt(key)) {
                    if (value == null && !nullable) result.remove(key)
                    else result.put(key, value?.toString() ?: JSONObject.NULL)
                }
                true
            }
        }
        save
    }

    fun assignee(team: List<JSONObject>) = field("assigneeMembershipId", "Responsabil") {
        val original = source.planString("assigneeMembershipId")
        var assigned = original
        fun responsible() = team.firstOrNull { it.planId() == assigned }?.planString("name")
            ?: if (assigned == null) "Neatribuită" else "Responsabilul actual"
        val owner = flow.button("Responsabil · " + responsible(), false) {}
        owner.setOnClickListener {
            plan.choose("Responsabil", listOf("Neatribuită") + team.map { it.getString("name") }) { index ->
                assigned = team.getOrNull(index - 1)?.planId()
                owner.text = "Responsabil · " + responsible()
            }
        }
        val save: (JSONObject) -> Boolean = { result ->
            if (assigned != original) result.put("assigneeMembershipId", assigned ?: JSONObject.NULL)
            true
        }
        save
    }

    fun saveTo(proposal: JSONObject, back: () -> Unit) = with(flow) {
        if (updating) text("Dacă debifezi un câmp, propunerea nu va schimba valoarea lui în eveniment.")
        button("Salvează propunerea") save@{
            val changed = source.studioCopy()
            if (!fields.all { it(changed) }) return@save
            if (updating && changed.keys().asSequence().none { it !in setOf("targetId", "targetVersion") })
                return@save message("Păstrează cel puțin o modificare.")
            val start = changed.planAt("startAt")
            val due = changed.planAt("dueAt")
            val end = changed.planAt("endAt")
            if (start != null && ((due != null && due.isBefore(start)) || (end != null && !end.isAfter(start))))
                return@save message("Verifică ordinea datelor de început și de sfârșit.")
            if (!source.isNull("reminder") && (due != source.planAt("dueAt") || start != source.planAt("startAt")))
                return@save message("Propunerea conține un memento. Păstrează datele sau cere o propunere nouă.")
            val actionData = body("actionType" to action.getString("actionType"), "payload" to changed,
                "position" to action.getInt("position"), "riskLevel" to action.getString("riskLevel").uppercase())
            val update = body("actions" to JSONArray().put(actionData))
            confirm("Actualizezi propunerea?", changed.describeProposal(), "Salvează") {
                changeProposal(proposal, "edit", update, back)
            }
        }
        button("Renunță", false, back)
    }
}

internal fun PlanSession.editTaskProposal(proposal: JSONObject, action: JSONObject,
                                          back: () -> Unit): Unit = with(flow) {
    if (!can("copilot.create_proposal") || !can("task.write")) return@with restricted()
    val members = can("team.read")
    load({ base ->
        if (members) (fetch("$base/members") as JSONObject).planItems("members").filter { it.optString("status") == "active" }
        else emptyList()
    }) { team ->
        sectionPage("Sarcină propusă", back)
        text("Modifici doar propunerea. Vei confirma separat aplicarea în eveniment.")
        text("Fus orar · $zone")
        ProposedFields(this@editTaskProposal, action).apply {
            title(240)
            note()
            moment("dueAt", "Termen")
            if (members) assignee(team)
            moment("startAt", "Început")
            choice("priority", "Prioritate", linkedMapOf("medium" to "Medie", "low" to "Mică",
                "high" to "Mare", "urgent" to "Urgentă"))
            saveTo(proposal, back)
        }
    }
}

internal fun PlanSession.editRiskProposal(proposal: JSONObject, action: JSONObject,
                                          back: () -> Unit): Unit = with(flow) {
    if (!can("copilot.create_proposal") || !can("risk.write")) return@with restricted()
    sectionPage("Risc propus", back)
    text("Modifici doar propunerea. Evaluarea se aplică separat.")
    val values = (1..5).associate { it.toString() to it.toString() }
    ProposedFields(this@editRiskProposal, action).apply {
        title(180)
        note()
        choice("probability", "Probabilitate din 5", values, true)
        choice("impact", "Impact din 5", values, true)
        moment("dueAt", "Termen", nullable = false)
        saveTo(proposal, back)
    }
}

internal fun PlanSession.editAppointmentProposal(proposal: JSONObject, action: JSONObject,
                                                 back: () -> Unit): Unit = with(flow) {
    if (!can("copilot.create_proposal") || !can("calendar.write")) return@with restricted()
    sectionPage("Activitate propusă", back)
    text("Orele sunt afișate în fusul evenimentului · $zone")
    ProposedFields(this@editAppointmentProposal, action).apply {
        title(240)
        note()
        note("location", "Loc", 500)
        moment("startAt", "Început", required = true)
        moment("endAt", "Sfârșit")
        saveTo(proposal, back)
    }
}
