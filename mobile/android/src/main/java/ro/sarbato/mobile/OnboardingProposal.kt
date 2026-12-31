package ro.sarbato.mobile

import android.app.AlertDialog
import android.graphics.drawable.LayerDrawable
import android.graphics.drawable.StateListDrawable
import android.text.InputFilter
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ImageButton
import android.view.Gravity
import android.view.View
import org.json.JSONArray
import org.json.JSONObject

internal fun JSONObject.proposedTasks(): List<JSONObject> = buildList {
    fun visit(parent: JSONObject) {
        for (item in parent.planItems()) {
            if (item.getString("type") == "task") add(item)
            visit(item)
        }
    }
    visit(this@proposedTasks)
}

private fun WorkspaceFlow.proposalInput(
    label: String, value: String, limit: Int, minimum: Int = 1,
    onOpen: ((EditText) -> Unit)? = null, accept: (String) -> Unit
) {
    val editor = EditText(activity).apply {
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(23))
        contentDescription = label
        isSaveEnabled = false
        filters = arrayOf(InputFilter.LengthFilter(limit))
        setText(value)
        setSelection(length())
    }
    val error = android.widget.TextView(activity).apply {
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(20))
        text = if (minimum == 1) "Introdu titlul sarcinii." else "Introdu cel puțin $minimum caractere."
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        visibility = View.GONE
        setTextColor(activity.getColor(android.R.color.holo_red_dark))
    }
    val fields = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(ui.px(22), ui.px(8), ui.px(22), 0)
        addView(editor, -1, -2)
        addView(error, -1, -2)
    }
    editor.maxLines = 4
    editor.addTextChangedListener(object : android.text.TextWatcher {
        override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
        override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
        override fun afterTextChanged(s: android.text.Editable?) {
            if (s.toString().trim().length >= minimum) error.visibility = View.GONE
        }
    })
    val dialog = AlertDialog.Builder(activity).setTitle(label).setView(fields)
        .setNegativeButton("Anulează", null).setPositiveButton("Confirmă", null).create()
    showEditorDialog(dialog)
    if (!dialog.isShowing) return
    onOpen?.invoke(editor)
    dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
        val content = editor.text.toString().trim()
        if (content.length < minimum) {
            editor.requestFocus()
            error.visibility = View.VISIBLE
        } else {
            dialog.dismiss()
            if (activity.workspace === this) accept(content)
        }
    }
}

private data class ProposedTask(val original: JSONObject, val control: CheckBox) {
    val title get() = control.text.toString()
    val included get() = control.isChecked
    val isNew get() = !original.has("id")
}

internal fun WorkspaceFlow.reviewSetupPlan(
    proposal: JSONObject, restored: List<ProposalChoice> = emptyList(),
    titleDraft: ProposalTitleDraft? = null, initiallyExpanded: Boolean = false
) {
    if (proposal.getString("workspaceId") != event.id || proposal.getString("status") != "ready_for_review") return
    val id = proposal.planId()
    val endpoint = path("/plan-proposals/$id")
    val version = proposal.planVersion()
    val writable = "planning.write" in event.capabilities && event.status == "active"
    val canApply = "planning.apply" in event.capabilities && event.status == "active"
    val warnings = proposal.getJSONArray("warnings").let { values -> List(values.length(), values::getString) }
    val tasks = mutableListOf<ProposedTask>()
    var expanded = initiallyExpanded
    var pendingTitle: (() -> ProposalTitleDraft?)? = null
    fun rememberTitle(index: Int?, field: EditText) {
        pendingTitle = {
            if (field.isAttachedToWindow) ProposalTitleDraft(index, field.text.toString()) else null
        }
    }
    fun snapshot(): ProposalRecovery {
        val choices = tasks.map { ProposalChoice(it.original.planString("id"), it.title, it.included) }
        val edited = tasks.any { if (it.isNew) it.included else
            it.title != it.original.getString("title") || it.included != it.original.getBoolean("included") }
        return ProposalRecovery(id, proposal.planId("onboardingDraftId"), proposal.getInt("onboardingVersion"),
            version, choices, tasks.filterNot { it.isNew }.associate {
                val source = it.original
                val key = source.planId()
                key to ProposalChoice(key, source.getString("title"), source.getBoolean("included"))
            }, edited, pendingTitle?.invoke(), expanded)
    }
    sectionPage("Propunere de plan", {
        if (snapshot().edited) confirm("Renunți la modificări?",
            "Pentru a salva selecția fără să aplici planul, alege „Decid mai târziu”.", "Renunță") { select(event.id) }
        else select(event.id)
    }, startTitle = true)
    saveForm = ::snapshot
    // Keep normal-size touch targets even when a cutout reduces the usable height.
    val gaps = mutableListOf<Triple<View, Int, Int>>()
    fun View.spacing(regular: Int, compact: Int) {
        gaps += Triple(this, regular, compact)
    }
    // Let these gaps collapse when the list is expanded or the keyboard is visible.
    fun spacer(weight: Float) {
        ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(1, 0, weight))
    }
    spacer(1f)
    val progress = onboardingBar()
    ui.add(progress,ui.px(444),ui.gap(11),ui.gap(29))
    progress.spacing(29, 19)
    spacer(1f)
    add(ui.text("Cu ce începeți?",55,780,true).apply {
        spacing(54, 22)
        gravity = Gravity.START
        isAccessibilityHeading = true
    },54)
    if (writable) text("Poți modifica sarcinile înainte să aplici planul.").apply {
        (layoutParams as LinearLayout.LayoutParams).topMargin = ui.gap(23)
        spacing(23, 13)
    }
    val summary = text("",true).apply { accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
    summary.spacing(24, 10)
    fun countSelected() {
        val n = tasks.count { it.included }
        progress.max = tasks.size.coerceAtLeast(1)
        progress.progress = n
        progress.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        summary.text = "Sarcini selectate · $n din ${tasks.size}"
    }
    if (warnings.isNotEmpty()) card("De verificat", warnings.joinToString("\n"))

    var reopenTitle: (() -> Unit)? = null
    fun showTask(item: JSONObject) {
        val line = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            background = ui.box(ui.paper,ui.directoryRule,14)
            setPadding(ui.px(20),0,ui.px(4),0)
            minimumHeight = ui.controlHeight(80)
        }
        val previous = item.planString("id")?.let { id -> restored.firstOrNull { it.id == id } }
        val control = activity.check(previous?.title ?: item.getString("title")).apply {
            isEnabled = writable
            isChecked = previous?.included ?: item.getBoolean("included")
            buttonDrawable = null
            val inset = ui.iconPx(5)
            val tick = LayerDrawable(arrayOf(ui.box(ui.brandColor, radius = 6),
                ui.setupIcon("tick", 24, ui.paper))).apply {
                setLayerInset(1, inset, inset, inset, inset)
            }
            val mark = StateListDrawable().apply {
                addState(intArrayOf(android.R.attr.state_checked), tick)
                addState(intArrayOf(), ui.box(ui.paper, ui.brandColor, 6))
                setBounds(0, 0, ui.iconPx(34), ui.iconPx(34))
            }
            setCompoundDrawablesRelative(mark, null, null, null)
            compoundDrawablePadding = ui.gap(if (resources.configuration.fontScale > 1.15f) 14 else 32)
            ui.style(this,24,650,false,ui.ink)
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            setPaddingRelative(0,ui.gap(6),0,ui.gap(6))
            minimumHeight = ui.controlHeight(76)
            setOnCheckedChangeListener { _,_ -> countSelected() }
        }
        line.addView(control,LinearLayout.LayoutParams(0,-2,1f))
        val row = ProposedTask(item, control)
        tasks.add(row)
        if (writable) {
            val edit = ImageButton(activity).apply {
                setImageDrawable(ui.setupIcon("edit",32))
                ui.fitIcon(this, 32)
                setBackgroundColor(android.graphics.Color.TRANSPARENT)
                contentDescription = "Modifică sarcina ${row.title}"
                val index = tasks.lastIndex
                fun rename(text: String) {
                    proposalInput("Titlul sarcinii", text, 240, onOpen = { rememberTitle(index, it) }) { value ->
                        control.text = value
                        contentDescription = "Modifică sarcina $value"
                    }
                }
                setOnClickListener { rename(row.title) }
                if (titleDraft?.index == index) reopenTitle = { rename(titleDraft.text) }
            }
            line.addView(edit,ui.minTouch,ui.minTouch)
        }
        ui.add(line, ui.px(450), top = ui.gap(if (tasks.size == 1) 10 else 15))
    }
    val original = proposal.proposedTasks()
    spacer(2f)
    original.forEach(::showTask)
    countSelected()
    var updateLabel: () -> Unit = {}
    var expandControl: android.widget.Button? = null
    if (original.size > 4) {
        val rest = tasks.drop(4).map { it.control.parent as View }
        fun expandLabel(): String {
            val count = tasks.size
            val noun = if (count % 100 == 0 || count % 100 >= 20) "de sarcini" else "sarcini"
            return "Vezi toate cele $count $noun"
        }
        val toggle = ui.action(expandLabel(), false, true) {}
        expandControl = toggle
        fun display() {
            rest.forEach { it.visibility = if (expanded) View.VISIBLE else View.GONE }
            toggle.text = if (expanded) "Restrânge lista" else expandLabel()
        }
        updateLabel = { display() }
        toggle.setOnClickListener {
            expanded = !expanded
            display()
            if (!expanded) ui.scroll.post { ui.scroll.smoothScrollTo(0,0) }
        }
        display()
    }
    if (writable) {
        restored.filter { it.id == null }.forEach {
            showTask(body("title" to it.title, "included" to it.included))
        }
        // Insert subsequent additions after recovered ones, in the same order as the payload.
        val anchor = View(activity)
        ui.add(anchor,1,1)
        countSelected()
        updateLabel()
        fun addTitle(text: String) {
            if (tasks.count { it.isNew } >= 50) message("Salvează sarcinile adăugate înainte de a continua.")
            else proposalInput("Sarcină nouă", text, 240, onOpen = { rememberTitle(null, it) }) { title ->
                showTask(body("title" to title, "included" to true))
                val line = ui.content.getChildAt(ui.content.childCount-1)
                ui.content.removeView(line)
                ui.content.addView(line,ui.content.indexOfChild(anchor))
                countSelected()
                updateLabel()
                line.post { line.requestRectangleOnScreen(android.graphics.Rect(0,0,line.width,line.height)) }
            }
        }
        val create = ui.action("Adaugă o sarcină",false,true) { addTitle("") }
        if (titleDraft != null && titleDraft.index == null) reopenTitle = { addTitle(titleDraft.text) }
        create.gravity = Gravity.START or Gravity.CENTER_VERTICAL
        create.setPaddingRelative(ui.px(6), 0, ui.px(6), 0)
        create.setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.people_directory_plus, 32).apply {
            setTint(ui.brandColor)
        }, null, null, null)
        create.compoundDrawablePadding = ui.gap(18)
        add(create, 25)
        create.spacing(25, 12)
    }
    expandControl?.let { add(it, 5) }

    fun persist(apply: Boolean, reason: String?) {
        val edits = JSONArray()
        val additions = JSONArray()
        var position = original.maxOfOrNull { it.getInt("position") } ?: 0
        for (row in tasks) {
            val source = row.original
            if (row.isNew) {
                if (row.included) additions.put(body("type" to "task", "title" to row.title,
                    "position" to ++position, "included" to true, "required" to false))
                continue
            }
            val change = body("id" to source.planId())
            if (row.title != source.getString("title")) change.put("title", row.title)
            if (row.included != source.getBoolean("included")) {
                change.put("included", row.included)
                if (!row.included && source.getBoolean("required")) {
                    change.put("confirmRequiredExclusion", true).put("exclusionReason", requireNotNull(reason))
                }
            }
            if (change.length() > 1) edits.put(change)
        }
        val payload = JSONObject()
        if (edits.length() > 0) payload.put("itemUpdates", edits)
        if (additions.length() > 0) payload.put("addItems", additions)
        if (payload.length() == 0 && !apply) {
            select(event.id)
            return
        }
        val selected = tasks.filter { it.included }.map { it.title }.sorted()
        val workspace = event.id
        val target = path("/tasks")
        val params = body("confirmWarnings" to warnings.isNotEmpty())
        val checkpoint = snapshot()
        val context = activity.applicationContext
        val user = access.identity.userId
        retainDuringRestore(checkpoint)
        request(call = {
            val existing = setupProposal(workspace, checkpoint.draftId, checkpoint.draftVersion)
            if (existing?.planString("status") == "applied") return@request true
            if (existing?.planString("id") == id && existing.planVersion() != version)
                throw ApiError("VERSION_CONFLICT", 412)
            val saved = if (payload.length() == 0) proposal else
                fetch(endpoint, "PATCH", payload, version) as JSONObject
            val current = fetch(endpoint) as JSONObject
            check(current.getString("workspaceId") == workspace && current.planId() == id)
            if (current.planVersion() != saved.planVersion() ||
                current.getString("status") != "ready_for_review" || !checkpoint.matches(current))
                throw ApiError("VERSION_CONFLICT", 412)
            if (apply) {
                val revision = current.planVersion()
                val intent = EventEntryIntent(context, user, "$endpoint/apply/$revision", params)
                val response = try {
                    fetch("$endpoint/apply", "POST", params, revision, intent.key()) as JSONObject
                } catch (failure: java.io.IOException) {
                    if (failure is ApiError && failure.status < 500) throw failure
                    // A lost response is ambiguous. Read the committed state, never replay the write here.
                    null
                }
                val applied = fetch(endpoint) as JSONObject
                val expected = current.proposedTasks().associate { it.planId() to
                    (it.getString("title") to it.getBoolean("included")) }
                val actual = applied.proposedTasks().associate { it.planId() to
                    (it.getString("title") to it.getBoolean("included")) }
                check(applied.planId() == id && applied.getString("workspaceId") == workspace &&
                    applied.getString("status") == "applied" && applied.planVersion() == revision + 1 &&
                    applied.planString("appliedAt") != null && actual == expected)
                if (response != null) check(response.planId("proposalId") == id &&
                    response.getInt("taskCount") == selected.size)
                // The task list exposes titles but not proposal-item IDs.
                val outstanding = selected.toMutableList()
                var cursor: String? = null
                val seen = mutableSetOf<String>()
                do {
                    val list = fetch(target + (cursor?.let { "?cursor=$it" } ?: "")) as JSONObject
                    for (task in list.planItems()) outstanding.remove(task.getString("title"))
                    cursor = list.planString("nextCursor")
                } while (outstanding.isNotEmpty() && cursor != null && seen.add(cursor))
                check(outstanding.isEmpty())
                intent.complete()
            }
            apply
        }, failure = { error ->
            if (error is ApiError && error.status in listOf(401, 403, 404)) setupFailure(error)
            else if (error is ApiError && error.status in listOf(409, 412)) checkpoint.restore(this)
            else confirm("Verifică propunerea",
                "Nu am putut confirma rezultatul. Verifică versiunea salvată înainte de a continua.",
                "Verifică") { checkpoint.restore(this) }
        }) { applied ->
            if (applied) openAppliedPlan() else select(event.id)
        }
    }

    fun save(apply: Boolean) {
        val selected = tasks.count { it.included }
        if (apply && selected == 0) {
            message("Alege cel puțin o sarcină sau decide mai târziu.")
            return
        }
        val required = tasks.filter { !it.isNew && it.original.getBoolean("required") &&
            it.original.getBoolean("included") && !it.included }
        fun proceed(reason: String?) {
            if (!apply) persist(false, reason)
            else confirm("Aplici planul?", (warnings + "Sarcini selectate · $selected" +
                tasks.filter { it.included }.map { "• " + it.title }).joinToString("\n"),
                "Aplică planul") { persist(true, reason) }
        }
        if (required.isEmpty()) proceed(null)
        else proposalInput("De ce excluzi sarcinile obligatorii?\n" + required.joinToString("\n") { it.title },
            "", 500, minimum = 3) { proceed(it) }
    }
    fun decision(action: View) {
        action.minimumHeight = ui.controlHeight(69)
        ui.add(action, ui.px(450), top = ui.gap(22))
        action.spacing(22, 12)
    }
    val later = formButton("Decid mai târziu", false) { save(false) }
    val reject = if (writable) formButton("Respinge propunerea", false) {
        confirm("Respingi propunerea?", "Sarcinile existente rămân neschimbate.", "Respinge") {
            request(call = {
                fetch("$endpoint/reject", "POST", JSONObject(), version)
                val updated = fetch(endpoint) as JSONObject
                check(updated.planId() == id && updated.getString("status") == "rejected")
            }, failure = ::setupFailure) { select(event.id) }
        }
    } else null
    spacer(4f)
    if (canApply) decision(formButton("Aplică planul", true) { save(true) })
    val gap = ui.gap(18)
    val half = (ui.px(450) - gap) / 2
    if (reject != null && half >= ui.minTouch && listOf(later, reject).all {
            it.paint.measureText(it.text.toString()) + it.compoundPaddingLeft + it.compoundPaddingRight <= half
        }) {
        decision(LinearLayout(activity).apply {
            addView(later, LinearLayout.LayoutParams(0, -2, 1f))
            addView(reject, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = gap })
        })
    } else {
        decision(later)
        if (reject != null) decision(reject)
    }
    progress.fitSetupViewport(ui.scroll) { height ->
        val compact = height < ui.px(1020) || activity.resources.configuration.fontScale > 1.15f
        for ((view, regular, small) in gaps) {
            val margin = ui.gap(if (compact) small else regular)
            val params = view.layoutParams as LinearLayout.LayoutParams
            if (params.topMargin != margin) view.layoutParams = params.apply { topMargin = margin }
        }
    }
    // Only the same proposal version with current write access can restore an open editor.
    reopenTitle?.invoke()
}
