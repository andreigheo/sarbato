package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.Space
import org.json.JSONArray
import org.json.JSONObject
import java.math.BigDecimal
import java.math.RoundingMode

private fun WorkspaceFlow.calculatorMark() = object : View(activity) {
    private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = ui.brandColor
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeWidth = 3f
    }

    override fun onDraw(canvas: Canvas) {
        val size = minOf(ui.iconPx(54), height)
        canvas.save()
        canvas.translate((width - size) / 2f, (height - size) / 2f)
        canvas.scale(size / 54f, size / 54f)
        canvas.drawRoundRect(6f, 2f, 48f, 52f, 5f, 5f, stroke)
        canvas.drawLine(13f, 15f, 41f, 15f, stroke)
        for (x in 15..39 step 12) {
            canvas.drawCircle(x.toFloat(), 28f, 1.5f, stroke)
            canvas.drawCircle(x.toFloat(), 40f, 1.5f, stroke)
        }
        canvas.restore()
    }
}

internal fun PlanSession.calculator(): Unit = with(flow) {
    sectionPage("Unelte", { operationsMenu() }, startTitle = true)
    val roomy = ui.height >= ui.px(980) && activity.resources.configuration.fontScale <= 1.15f
    add(ui.text("Calculator", 46, 770, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, if (roomy) 54 else 26)
    text("Cost estimat per persoană").setPadding(0, 0, 0, ui.gap(22))
    directoryDivider()
    fun entry(label: String, icon: Int, decimal: Boolean): Pair<android.widget.EditText, FormIssue> {
        val field = android.widget.EditText(activity).apply {
            id = View.generateViewId()
            isSaveEnabled = false
            inputType = InputType.TYPE_CLASS_NUMBER
            if (decimal) {
                keyListener = android.text.method.DigitsKeyListener.getInstance("0123456789.,")
                setRawInputType(InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL)
            }
            filters = arrayOf(android.text.InputFilter.LengthFilter(if (decimal) 17 else 8))
            ui.style(this, 24, 560, false, INK)
            gravity = Gravity.END or Gravity.CENTER_VERTICAL
            background = ui.formOutline()
            minHeight = ui.minTouch
            setPadding(ui.px(16), ui.gap(8), ui.px(16), ui.gap(8))
        }
        val stack = activity.resources.configuration.fontScale > 1.2f || ui.width / ui.density < 340f
        val row = LinearLayout(activity).apply {
            orientation = if (stack) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            val inset = ui.gap(if (roomy && !stack) 26 else 16)
            setPadding(0, inset, 0, inset)
        }
        val caption = ui.text(label, 23, 560).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            labelFor = field.id
            val iconSide = ui.iconPx(38)
            val inset = (ui.px(48) - iconSide) / 2
            setPaddingRelative(inset, 0, 0, if (stack) ui.gap(10) else 0)
            compoundDrawablePadding = ui.px(68) - inset - iconSide
            setCompoundDrawablesRelative(requireNotNull(activity.getDrawable(icon)).mutate().apply {
                setTint(ui.ink)
                setBounds(0, 0, iconSide, iconSide)
            }, null,null,null)
        }
        if (stack) row.addView(caption,-1,-2)
        else row.addView(caption, LinearLayout.LayoutParams(0, -2, 1f))
        row.addView(android.widget.FrameLayout(activity).apply { addView(field,-1,-2) },
            if (stack) -1 else ui.px(196), -2)
        add(row, 0)
        return field to FormIssue(ui,field)
    }
    val (total, totalError) = entry("Buget", R.drawable.people_directory_budget, true)
    directoryDivider()
    val (count, countError) = entry("Persoane", R.drawable.workspace_people, false)
    val result = ui.text("", 58, 760, true).apply {
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    }
    val mark = calculatorMark()
    val divider = View(activity).apply { setBackgroundColor(ui.directoryMuted) }
    val amountRow = LinearLayout(activity).apply {
        background = ui.box(if (ui.dark) 0xff402840.toInt() else 0xffeadfe9.toInt())
        gravity = Gravity.CENTER_VERTICAL
        setPadding(0, ui.gap(16), ui.px(12), ui.gap(16))
        addView(mark, ui.px(126), ui.iconPx(54))
        addView(divider, ui.px(1).coerceAtLeast(1), ui.gap(60))
        addView(result, LinearLayout.LayoutParams(0, -2, 1f))
        visibility = View.GONE
        add(this, if (roomy) 26 else 12)
    }
    val unit = when (workspaceCurrency) {
        "RON" -> "lei"
        null -> "unități"
        else -> workspaceCurrency
    }
    fun display(amount: Long, guests: Int) {
        val value = BigDecimal.valueOf(amount, 2).divide(BigDecimal.valueOf(guests.toLong()),
            2, RoundingMode.HALF_UP)
        val formatter = java.text.NumberFormat.getNumberInstance(planRo).apply {
            minimumFractionDigits = if (value.remainder(BigDecimal.ONE).signum() == 0) 0 else 2
            maximumFractionDigits = 2
        }
        result.text = "${formatter.format(value)} $unit"
        result.contentDescription = "Cost estimat per persoană · ${result.text}"
        // Use the entire banner for long amounts and enlarged text.
        mark.visibility = if (result.paint.measureText(result.text.toString()) <= ui.px(286)) View.VISIBLE else View.GONE
        divider.visibility = mark.visibility
        amountRow.visibility = View.VISIBLE
    }
    val watcher = object : android.text.TextWatcher {
        override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
        override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
        override fun afterTextChanged(s: android.text.Editable?) {
            totalError.show(null)
            countError.show(null)
            amountRow.visibility = View.GONE
            result.text = ""
            val guests = count.clean().toIntOrNull()?.takeIf { it > 0 } ?: return
            total.minorOrNull()?.let { display(it, guests) }
        }
    }
    total.addTextChangedListener(watcher)
    count.addTextChangedListener(watcher)
    button("Calculează") {
        val amount = total.minorOrNull() ?: run {
            total.requestFocus()
            totalError.show("Introdu suma fără separatori de mii, cu cel mult două zecimale.")
            return@button
        }
        val guests = count.clean().toIntOrNull()?.takeIf { it > 0 }
        if (guests == null) {
            count.requestFocus()
            countError.show("Introdu cel puțin o persoană.")
        } else display(amount, guests)
    }
    text("Estimarea nu modifică bugetul salvat.").setPadding(0, 0, 0, ui.gap(20))
    directoryDivider()
    add(ui.text("Acces rapid", 32, 740, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, if (roomy) 52 else 22)
    fun shortcut(label: String, icon: Int, open: () -> Unit) {
        val row = linkRow(label, icon, action = open)
        if (roomy) row.minimumHeight = ui.controlHeight(118)
    }
    if (can("offer.read")) shortcut("Compară ofertele", R.drawable.tools_compare) { receivedOffers() }
    if (can("automation.read")) shortcut("Automatizări", R.drawable.tools_automation) { rules() }
    if (can("risk.read")) shortcut("Riscuri și planuri B", R.drawable.tools_risk) { risks() }
}

private const val RULES = "/automation-rules"
internal fun PlanSession.rules() {
    load({ (fetch(it + RULES) as JSONObject).planItems() to
        (fetch(it + "/automation-templates") as JSONObject).planItems() }) { (rules, templates) ->
        with(flow) {
            sectionPage("Automatizări", { operationsMenu() }, create =
                if (can("automation.write")) "Creează automatizare" to { ruleForm() } else null)
            directoryDivider()
            if (rules.isEmpty()) text("Nu ai reguli configurate.")
            for (rule in rules) {
                val name = rule.getString("name")
                val active = rule.state() == "ACTIVE"
                val transition = if (active) "pause" else "activate"
                val symbol = when (rule.getString("triggerType")) {
                    "MILESTONE_APPROACHING", "SCHEDULED" -> R.drawable.calendar
                    "TASK_OVERDUE" -> R.drawable.plan_task_state
                    "RISK_LEVEL_CHANGED" -> R.drawable.more_activity
                    else -> R.drawable.plan_task_bell
                }
                val row = LinearLayout(activity).apply {
                    gravity = Gravity.CENTER_VERTICAL
                    minimumHeight = ui.controlHeight(106)
                }
                val main = LinearLayout(activity).apply {
                    gravity = Gravity.CENTER_VERTICAL
                    isFocusable = true
                    minimumHeight = ui.minTouch
                    setOnClickListener { ruleDetail(rule.planId()) }
                    addView(ui.art(symbol).apply {
                        setColorFilter(ui.ink)
                        ui.fitIcon(this, 40, ui.px(50))
                    }, ui.px(50), ui.px(50))
                    addView(ruleLabels(name, rule.stateLabel() + " · " + rule.triggerLabel(), ui.px(24)), -1, -2)
                }
                row.addView(main, LinearLayout.LayoutParams(0, -2, 1f))
                if (rule.state() != "ARCHIVED" && (active || rule.getString("triggerType") != "SCHEDULED") &&
                    can("automation.$transition")) {
                    val label = if (active) "Oprește" else "Activează"
                    val toggle = object : android.widget.Switch(activity) {
                        // Only display the server state until the user confirms and the list reloads.
                        override fun toggle() = Unit
                    }.apply {
                        isChecked = active
                        styleCompactSwitch(this)
                        // Dragging the thumb calls setChecked directly, bypassing toggle().
                        setOnCheckedChangeListener { button, checked ->
                            if (checked != active) {
                                button.isChecked = active
                                button.performClick()
                            }
                        }
                        contentDescription = "$label regula · $name"
                        minHeight = ui.minTouch
                        minWidth = ui.minTouch
                        setOnClickListener {
                            confirm("$label regula", name, label) {
                                val version = rule.planVersion()
                                saveOperation("/automations/${rule.planId()}/$transition",
                                    body("version" to version), version, false) { rules() }
                            }
                        }
                    }
                    row.addView(toggle)
                }
                add(row, 0)
                directoryDivider()
            }
            if (can("payment.read") && can("budget.read"))
                linkRow("Memento de plată", R.drawable.calendar) { paymentReminders() }
            if (templates.isNotEmpty()) text("Șabloane disponibile", true).isAccessibilityHeading = true
            templates.forEach {
                add(ruleLabels(it.getString("name"), it.planString("description").orEmpty(), 0), 0)
                directoryDivider()
            }
            if (can("automation.write")) ruleCreateButton { ruleForm() }
        }
    }
}

private fun WorkspaceFlow.ruleCreateButton(open: () -> Unit) {
    val root = ui.scroll.parent as? FrameLayout
    val layout = ui.scroll.layoutParams as? FrameLayout.LayoutParams
    val title = "Creează automatizare"
    if (root == null || layout == null || ui.height < ui.px(710) ||
        activity.resources.configuration.fontScale > 1.3f) {
        ui.content.addView(Space(activity), LinearLayout.LayoutParams(1, 0, 1f))
        button(title, click = open)
        return
    }
    // Keep creation reachable below the scrolling template list. The next page
    // removes this footer and resets the viewport through removeNavigation().
    val create = formButton(title, true, open)
    val width = ui.px(444)
    val plus = ui.inlineIcon(R.drawable.people_directory_plus, 34).apply { setTint(ui.paper) }
    val gap = ui.gap(12)
    val side = (width - create.paint.measureText(title).toInt() - plus.bounds.width() - gap) / 2
    if (side > gap) {
        create.setCompoundDrawablesRelative(plus, null, null, null)
        create.compoundDrawablePadding = gap
        create.setPaddingRelative(side - 2, ui.gap(10), side - 2, ui.gap(10))
    }
    create.measure(View.MeasureSpec.makeMeasureSpec(width, View.MeasureSpec.EXACTLY),
        View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED))
    val inset = ui.gap(16)
    layout.bottomMargin = create.measuredHeight + 2 * inset
    ui.scroll.layoutParams = layout
    root.addView(create, FrameLayout.LayoutParams(width, -2, Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL).apply {
        bottomMargin = inset
    })
    navigation = create
}

private fun WorkspaceFlow.ruleLabels(title: String, detail: String, inset: Int) = LinearLayout(activity).apply {
    orientation = LinearLayout.VERTICAL
    setPaddingRelative(inset, ui.gap(12), ui.gap(8), ui.gap(12))
    addView(ui.text(title, 25, 710, true).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        minimumHeight = ui.gap(32)
    }, -1, -2)
    if (detail.isNotEmpty()) addView(ui.text(detail, 21).apply {
        gravity = Gravity.START
        setPadding(0, ui.gap(4), 0, 0)
    }, -1, -2)
}

private fun JSONObject.triggerLabel() = when (getString("triggerType")) {
    "SCHEDULED" -> "Programare fără declanșare automată"
    "MANUAL" -> "La cerere"
    "TASK_OVERDUE" -> "Sarcină restantă"
    "MILESTONE_APPROACHING" -> "Etapă apropiată"
    "RISK_LEVEL_CHANGED" -> "Schimbare de risc"
    else -> "Alt declanșator"
}

private fun WorkspaceFlow.reminderStep(symbol: Int, title: String, detail: String, first: Boolean = false,
                                       last: Boolean = false) {
    val side = ui.gap(72)
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.gap(if (ui.height >= ui.px(980)) 164 else 124)
    }
    val lane = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        fun connector(visible: Boolean) {
            addView(View(activity).apply {
                if (visible) setBackgroundColor(ui.directoryMuted)
            }, LinearLayout.LayoutParams(ui.gap(2).coerceAtLeast(1), 0, 1f))
        }
        connector(!first)
        addView(ui.art(symbol).apply {
            background = ui.box(ui.directoryTint, radius = 16)
            setColorFilter(ui.ink)
            ui.fitIcon(this, 40, side)
        }, LinearLayout.LayoutParams(side, side).apply {
            topMargin = ui.gap(7)
            bottomMargin = ui.gap(7)
        })
        connector(!last)
    }
    row.addView(lane, side, -1)
    row.addView(ruleLabels(title, detail, ui.gap(30)), LinearLayout.LayoutParams(0, -2, 1f))
    add(row, 0)
}

private fun PlanSession.paymentReminders() {
    flow.openBudget {
        flow.sectionPage("Termene de plată", { this@paymentReminders.rules() })
        fun space(weight: Float) = flow.ui.content.addView(Space(flow.activity), LinearLayout.LayoutParams(1, 0, weight))
        space(.12f)
        flow.directoryDivider()
        flow.reminderStep(R.drawable.calendar, "Când", "Cu 24 de ore înainte de scadență", first = true)
        flow.reminderStep(R.drawable.plan_task_bell, "Ce se întâmplă",
            "Primești o notificare în aplicație. Dacă la creare mai sunt sub 24 de ore, notificarea se programează imediat.")
        flow.reminderStep(R.drawable.workspace_people, "Cine o primește", "Persoana care a creat tranșa.", last = true)
        flow.directoryDivider()
        space(.12f)
        flow.text("Dacă tranșa se schimbă, se achită sau se anulează, notificarea inițială nu se mai trimite.")
        space(.18f)
        flow.text("Tranșe", true).isAccessibilityHeading = true
        val pending = schedules.filter { it.state() !in setOf("PAID", "CANCELLED") }.sortedBy { it.planAt("dueAt") }
        if (pending.isEmpty()) flow.text("Nu ai tranșe de plată.").apply {
            setPadding(0, flow.ui.gap(4), 0, flow.ui.gap(4))
        }
        for (row in pending) {
            scheduleCard(row) { this@paymentReminders.paymentReminders() }
            val sent = row.planAt("reminderSentAt")
            when {
                sent != null -> flow.text("Notificare creată · ${controls.date(sent)}")
                row.planVersion() > 1 -> flow.text("Tranșă modificată. Nu există o notificare nouă confirmată.")
                else -> flow.text("Trimiterea nu a fost confirmată.")
            }
        }
        space(.58f)
        flow.button("Vezi bugetul") { flow.budget() }
    }
}

private fun PlanSession.ruleForm() = with(flow) {
    page("Regulă nouă", { rules() })
    val label = input("Nume", limit = 180)
    val title = input("Mesaj", limit = 180)
    val at = options("Când", mapOf("MANUAL" to "La cerere",
        "TASK_OVERDUE" to "Sarcină restantă", "MILESTONE_APPROACHING" to "Etapă apropiată",
        "RISK_LEVEL_CHANGED" to "Schimbare de risc"))
    val action = options("Acțiune", mapOf("CREATE_NOTIFICATION" to "Notificare pentru cel care execută",
        "CREATE_TASK" to "Sarcină în eveniment"))
    text("Regula se salvează oprită. Execuția cere aprobare. Verifică istoricul.")
    button("Salvează") {
        val value = label.requiredText() ?: return@button
        val message = title.requiredText() ?: return@button
        val config = JSONObject()
        val payload = body("name" to value, "triggerType" to at(),
            "triggerConfiguration" to config, "conditions" to JSONArray(), "requiresApproval" to true,
            "actions" to JSONArray().put(body("type" to action(), "configuration" to body("title" to message),
                "position" to 0)))
        saveOperation(RULES, payload) { ruleDetail(it.planId()) }
    }
}

private fun PlanSession.ruleDetail(id: String) {
    val endpoint = "$RULES/$id"
    val showHistory = can("automation.view_executions")
    load({ (fetch(it + endpoint) as JSONObject) to if (showHistory)
        (fetch(it + endpoint + "/executions") as JSONObject).planItems() else emptyList() }) { (rule, history) ->
        with(flow) {
            val name = rule.getString("name")
            val active = rule.state() == "ACTIVE"
            val version = rule.planVersion()
            page(name, { rules() }, rule.stateLabel())
            rule.planString("description")?.let { text(it) }
            text(rule.triggerLabel())
            val manual = rule.getString("triggerType") == "MANUAL" && rule.planItems("conditions").isEmpty()
            val scheduled = rule.getString("triggerType") == "SCHEDULED"
            if (scheduled) text("Această regulă nu poate programa notificări. Mementourile se stabilesc la crearea tranșelor.")
            rule.planItems("actions").forEach {
                val label = when (it.getString("actionType")) {
                    "CREATE_TASK" -> "Sarcină nouă"
                    "CREATE_NOTIFICATION" -> "Notificare"
                    "CREATE_RISK" -> "Risc nou"
                    "UPDATE_RISK_STATUS" -> "Actualizare risc"
                    else -> "Eveniment în calendar"
                }
                card(label, it.optJSONObject("configuration")?.planString("title") ?: name)
            }
            text(if (rule.getBoolean("requiresApproval")) "Execuția necesită aprobare." else "Execuție fără aprobare suplimentară.")
            if (rule.state() == "DRAFT" && can("automation.write")) button("Editează ciorna", false) {
                sectionPage("Modifică regula", { ruleDetail(id) })
                val label = input("Nume", name, limit = 180)
                val desc = input("Descriere", rule.planString("description").orEmpty(), limit = 2000)
                button("Salvează") {
                    val payload = body("name" to (label.requiredText() ?: return@button), "description" to desc.clean())
                    saveOperation(endpoint, payload, version, false, "PATCH") { ruleDetail(id) }
                }
            }
            val change = if (active) "pause" else "activate"
            val label = if (active) "Oprește" else "Activează"
            if (rule.state() != "ARCHIVED" && (!scheduled || active) && can("automation.$change")) button(label) {
                confirm("$label regula", name, label) {
                    saveOperation("/automations/$id/$change", body("version" to version), version, false) { ruleDetail(id) }
                }
            }
            fun execute(mode: String) {
                saveOperation("$endpoint/executions", body("version" to version, "mode" to mode)) {
                    ruleDetail(id)
                }
            }
            if (can("automation.execute")) {
                button("Simulează", false) { execute("DRY_RUN") }
                if (active && manual) button("Execută", false) {
                    confirm("Execută regula", if (rule.getBoolean("requiresApproval"))
                        "Se va solicita aprobarea pentru $name." else "Se vor aplica acțiunile afișate.", "Continuă") {
                        execute("EXECUTE")
                    }
                }
            }
            if (showHistory) text("Istoricul execuțiilor · ${history.size}", true)
            button("Reîncarcă", false) { ruleDetail(id) }
            history.forEach { run ->
                val simulation = run.getString("mode") == "DRY_RUN"
                val status = if (run.state() == "WAITING_APPROVAL") "Necesită aprobare" else run.stateLabel()
                val result = run.optJSONObject("result")
                val outcome = when {
                    result?.has("wouldExecute") == true -> "Acțiuni prevăzute · ${result.planItems("wouldExecute").size}\n" +
                        "Efecte aplicate · ${result.optInt("sideEffects")}"
                    result?.has("completedSteps") == true -> "Pași finalizați · ${result.getInt("completedSteps")}"
                    else -> null
                }
                card(if (simulation) "Simulare · $status" else "Execuție · $status",
                    listOfNotNull(date(run.planAt("createdAt")), run.planString("reviewer"), outcome).joinToString("\n"))
                fun decide(code: String, label: String) {
                    button(label, false) {
                        confirm("$label execuția?", name, label) {
                            saveOperation("/automation-executions/${run.planId()}/$code", JSONObject(), run.planVersion()) {
                                ruleDetail(id)
                            }
                        }
                    }
                }
                if (run.state() == "WAITING_APPROVAL" && can("automation.approve")) {
                    if (active) decide("approve", "Aprobă")
                    decide("reject", "Respinge")
                }
                if (!simulation && active && run.state() == "FAILED" && can("automation.execute")) decide("retry", "Reîncearcă")
            }
        }
    }
}
