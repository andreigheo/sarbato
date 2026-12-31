package ro.sarbato.mobile

import android.app.Dialog
import android.graphics.Canvas
import android.graphics.Paint
import android.text.InputType
import android.view.Gravity
import android.widget.EditText
import android.widget.ScrollView
import android.view.View
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject

private const val RESERVES = "/contingency-plans"
private val riskTypes = mapOf("LOGISTICS" to "Logistică", "SCHEDULE" to "Program", "VENDOR" to "Furnizor",
    "BUDGET" to "Buget", "GUEST" to "Participanți", "WEATHER" to "Vreme", "SAFETY" to "Siguranță", "OTHER" to "Altele")

internal fun PlanSession.risks(cursor: String? = null) {
    readOperation("/risks" + (cursor?.let { "?cursor=$it" } ?: "")) { list ->
        with(flow) {
            val create = if (can("risk.write")) "Risc nou" to { riskForm(null) } else null
            val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
            sectionPage("Riscuri", { operationsMenu() }, create = create, createBackground = ui.directoryTint,
                titleSize = if (roomy) 62 else 32)
            if (can("contingency.read")) segmentSelector(listOf("Riscuri", "Planuri B"), prominent = true) { reserves() }
            if (create == null) text("Ai acces doar pentru consultare. Rolul și abonamentul evenimentului stabilesc cine poate modifica riscurile.")

            if (list.planItems().isEmpty()) text("Nu sunt înregistrate riscuri.")
            if (list.planItems().isNotEmpty()) {
                ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) },
                    ui.px(452), maxOf(1, ui.px(1)), ui.gap(33))
                add(ui.text("DE URMĂRIT", if (roomy) 29 else 21, 720, explicitColor = ui.directoryMuted).apply {
                    gravity = Gravity.START
                    isAccessibilityHeading = true
                    letterSpacing = .12f
                    setPaddingRelative(ui.gap(5), 0, 0, ui.gap(10))
                }, 24)
            }
            list.planItems().sortedByDescending { it.getInt("score") }.forEach { row ->
                val level = when (row.optString("level").uppercase()) {
                    "LOW" -> "Risc redus"
                    "MEDIUM" -> "Risc mediu"
                    "HIGH" -> "Risc ridicat"
                    "CRITICAL" -> "Risc critic"
                    else -> "Scor"
                }
                val detail = "${row.getInt("score")}/25 · ${row.stateLabel()}"
                if (!roomy) {
                    card(row.getString("title"), "$level · $detail") { risk(row.planId()) }
                    return@forEach
                }
                val symbol = when (row.planString("category")?.uppercase()) {
                    "BUDGET" -> R.drawable.people_directory_budget
                    "GUEST" -> R.drawable.people_directory_guests
                    "VENDOR" -> R.drawable.more_suppliers
                    "SCHEDULE" -> R.drawable.reset_clock
                    else -> R.drawable.login_warning
                }
                val line = LinearLayout(activity).apply {
                    gravity = Gravity.CENTER_VERTICAL
                    minimumHeight = ui.px(100)
                    background = ui.box(ui.paper, ui.directoryRule, 21)
                    setPaddingRelative(ui.gap(22), ui.gap(13), ui.gap(12), ui.gap(13))
                    isFocusable = true
                    setOnClickListener(pageClick { risk(row.planId()) })
                }
                line.addView(ui.art(symbol).apply {
                    setColorFilter(ui.ink)
                    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
                }, ui.iconPx(62), ui.iconPx(62))
                line.addView(View(activity).apply { setBackgroundColor(ui.directoryRule) },
                    LinearLayout.LayoutParams(maxOf(1, ui.px(1)), ui.gap(80)).apply { marginStart = ui.gap(19) })
                val labels = LinearLayout(activity).apply {
                    orientation = LinearLayout.VERTICAL
                    addView(ui.text(row.getString("title"), 38, 730).apply { gravity = Gravity.START })
                    addView(ui.text(detail, 23, 490, explicitColor = ui.directoryMuted).apply {
                        gravity = Gravity.START
                        setPadding(0, ui.gap(6), 0, 0)
                    })
                }
                line.addView(labels, LinearLayout.LayoutParams(0, -2, 1f).apply {
                    marginStart = ui.gap(19)
                    marginEnd = ui.gap(8)
                })
                val tone = when (row.planString("level")?.uppercase()) {
                    "LOW" -> if (ui.dark) 0xff26402d.toInt() else 0xffe6f0df.toInt()
                    "MEDIUM" -> if (ui.dark) 0xff493421.toInt() else 0xffffe8be.toInt()
                    "HIGH", "CRITICAL" -> if (ui.dark) 0xff622b26.toInt() else 0xffffd9d0.toInt()
                    else -> ui.directoryTint
                }
                line.addView(ui.text(level, 21, 650).apply {
                    background = ui.box(tone, radius = 20)
                    setPadding(ui.gap(12), ui.gap(8), ui.gap(12), ui.gap(8))
                }, -2, -2)
                line.addView(ui.art(R.drawable.people_directory_next).apply {
                    setColorFilter(ui.ink)
                    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
                }, LinearLayout.LayoutParams(ui.iconPx(36), ui.iconPx(36)).apply { marginStart = ui.gap(10) })
                ui.add(line, ui.px(454), top = ui.gap(22))
            }
            list.planString("nextCursor")?.let { button("Următoarele", false) { risks(list.planId("nextCursor")) } }
            if (create != null) {
                ui.content.addView(View(activity), LinearLayout.LayoutParams(1, 0, 1f))
                button(create.first, click = create.second).apply {
                    if (roomy) {
                        minHeight = maxOf(ui.minTouch, ui.px(76))
                        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(36))
                        setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.people_directory_plus, 40).apply {
                            setTint(ui.paper)
                        }, null, null, null)
                        compoundDrawablePadding = ui.gap(12)
                        val inset = (ui.px(444) - compoundPaddingStart - paint.measureText(text.toString()).toInt()) / 2
                        setPaddingRelative(inset.coerceAtLeast(0), paddingTop, 0, paddingBottom)
                        gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    }
                }
            }
        }
    }
}

private fun WorkspaceFlow.reserveHall(detail: Boolean = false) {
    val art = object : View(activity) {
        private val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            color = ui.brandColor
            strokeWidth = 2.3f
            strokeJoin = Paint.Join.ROUND
            strokeCap = Paint.Cap.ROUND
        }
        override fun onDraw(canvas: Canvas) {
            val scale = minOf(width/420f,height/220f)
            canvas.translate((width - 420*scale)/2f,0f)
            canvas.scale(scale,scale)
            fun line(x: Int,y: Int,x2: Int,y2: Int) {
                canvas.drawLine(x.toFloat(),y.toFloat(),x2.toFloat(),y2.toFloat(),pen)
            }
            line(76,51,210,6); line(210,6,344,51)
            line(76,51,76,197); line(344,51,344,197)
            line(86,57,334,57); line(86,57,210,16); line(210,16,334,57)
            line(86,57,86,196); line(334,57,334,196)
            line(86,196,334,196); line(124,204,296,204)
            line(186,211,235,211)
            for (x in listOf(134,210,286)) {
                line(x,57,x,75)
                canvas.drawArc(x-10f,75f,x+10f,91f,180f,180f,false,pen)
                line(x-10,83,x+10,83)
            }
            for (side in 0..1) {
                val save = canvas.save()
                if (side == 1) canvas.scale(-1f,1f,210f,110f)
                line(95,94,125,101); line(95,94,95,199); line(95,199,125,189); line(125,101,125,189)
                canvas.drawRect(102f,106f,118f,177f,pen)
                line(102,143,118,143); line(110,106,110,177)
                for (x in listOf(139,160,181)) {
                    canvas.drawRoundRect(x-7f,149f,x+7f,167f,3f,3f,pen)
                    line(x-8,168,x+8,168); line(x-7,168,x-7,183); line(x+7,168,x+7,183)
                }
                line(43,171,66,171); line(43,171,47,197); line(66,171,62,197); line(47,197,62,197)
                line(55,171,55,126)
                for (i in 0..3) {
                    val y = 158f - i*10
                    val path = android.graphics.Path().apply {
                        moveTo(55f,y); quadTo(51f,y-11,36f,y-12); quadTo(43f,y,55f,y)
                        moveTo(55f,y); quadTo(58f,y-11,71f,y-12); quadTo(66f,y,55f,y)
                    }
                    canvas.drawPath(path,pen)
                }
                canvas.restoreToCount(save)
            }
        }
    }
    art.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    if (detail && roomyPortrait && activity.resources.configuration.fontScale <= 1.15f) {
        ui.add(art, ui.px(444), ui.px(229), ui.gap(20))
    } else ui.add(art,ui.gap(444),ui.gap(173),ui.px(10))
}

private fun riskBand(score: Int) = when {
    score >= 20 -> "Risc critic"
    score >= 12 -> "Risc ridicat"
    score >= 6 -> "Risc mediu"
    else -> "Risc redus"
}

private fun PlanSession.riskForm(existing: JSONObject?) {
    with(flow) {
        sectionPage(existing?.getString("title") ?: "Risc nou", {
            if (existing == null) risks() else risk(existing.planId())
        })
        val title = if (existing == null) input("Titlu", limit = 180) else null
        var category = existing?.planString("category")?.uppercase() ?: riskTypes.keys.first()
        if (existing == null) {
            val control = button("Categorie · " + riskTypes[category],false) {}
            val rain = object : View(activity) {
                private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    strokeWidth = 4f
                    style = Paint.Style.STROKE
                    strokeCap = Paint.Cap.ROUND
                    color = ui.brandColor
                }
                override fun onDraw(canvas: Canvas) {
                    val scale = minOf(width/136f,height/152f)
                    canvas.translate((width-136f*scale)/2f,0f)
                    canvas.scale(scale,scale)
                    canvas.drawArc(14f,47f,122f,153f,180f,180f,false,stroke)
                    for (n in 0..2) canvas.drawArc(14f+n*36,91f,50f+n*36,109f,180f,180f,false,stroke)
                    canvas.drawLine(68f,41f,68f,47f,stroke)
                    canvas.drawLine(68f,91f,68f,135f,stroke)
                    canvas.drawArc(47f,125f,68f,145f,0f,180f,false,stroke)
                    stroke.strokeWidth = 2f
                    for (n in 0..6) {
                        val x = 20f + n*16
                        val y = 5f + ((n+1)%3)*8
                        canvas.drawLine(x,y,x-9,y+16,stroke)
                    }
                    stroke.strokeWidth = 4f
                }
            }
            rain.visibility = View.GONE
            rain.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            ui.add(rain,ui.gap(152),ui.gap(137))
            control.setOnClickListener {
                choose("Categorie",riskTypes.values.toList()) { index ->
                    category = riskTypes.keys.elementAt(index)
                    control.text = "Categorie · " + riskTypes[category]
                    rain.visibility = if (category == "WEATHER") View.VISIBLE else View.GONE
                }
            }
        }
        val desc = input(if (existing == null) "Descriere" else "Motivul reevaluării",
            type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE,
            limit = if (existing == null) 4000 else 2000)
        var p = existing?.getInt("probability") ?: 1
        var i = existing?.getInt("impact") ?: 1
        val score = ui.text("",27,700,true).apply {
            setPadding(ui.gap(12),ui.gap(10),ui.gap(12),ui.gap(10))
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        fun refresh() {
            val value = p*i
            val danger = value >= 12
            val backgroundColor = if (ui.dark) {
                if (danger) 0xff622b26.toInt() else 0xff443545.toInt()
            } else if (danger) 0xffffd9d0.toInt() else if (value >= 6) 0xffffe8be.toInt() else 0xffe6f0df.toInt()
            score.background = ui.box(backgroundColor,radius = 14)
            score.setTextColor(ui.ink)
            score.text = riskBand(value) + " · $value/25"
        }
        fun scale(label: String, icon: Int, initial: Int, select: (Int) -> Unit) {
            val control = button("$label · $initial",false) {}
            val image = ui.inlineIcon(icon, 32).apply { setTint(ui.brandColor) }
            control.setCompoundDrawablesRelative(image, null, null, null)
            control.compoundDrawablePadding = ui.gap(16)
            control.gravity = Gravity.START or Gravity.CENTER_VERTICAL
            control.setOnClickListener {
                choose(label,(1..5).map { it.toString() }) { index ->
                    select(index + 1)
                    control.text = "$label · ${index+1}"
                    refresh()
                }
            }
        }
        scale("Probabilitate din 5",R.drawable.workspace_plan,p) { p = it }
        scale("Impact din 5",R.drawable.form_error,i) { i = it }
        add(score)
        refresh()
        val owner = if (existing == null) memberPicker() else null
        var due: java.time.Instant? = null
        if (existing == null) {
            val control = button("Termen, opțional", false) {}
            val clear = button("Șterge termenul",false) {}
            clear.visibility = View.GONE
            clear.setOnClickListener {
                due = null
                control.text = "Termen, opțional"
                clear.visibility = View.GONE
            }
            control.setOnClickListener {
                pickInstant(due, eventDate ?: today) {
                    due = it
                    control.text = "Termen · " + date(it)
                    clear.visibility = View.VISIBLE
                }
            }
        }
        val follow = if (existing == null && can("contingency.write") && can("contingency.read"))
            check("Adaugă un plan de rezervă după salvare") else null
        button("Verifică scorul") {
            val payload = body("probability" to p, "impact" to i)
            if (existing == null) {
                owner?.invoke()?.let { payload.put("ownerMembershipId", it) }
                due?.let { payload.put("dueAt", it.toString()) }
                payload.put("title", title!!.requiredText(1) ?: return@button)
                    .put("category",category).put("description",desc.clean())
            } else payload.put("reason", desc.clean()).put("version", existing.planVersion())
            val next = follow?.isChecked == true
            val review = listOfNotNull(payload.planString("title") ?: existing?.planString("title"),
                riskBand(p*i), "Probabilitate $p din 5 · impact $i din 5",due?.let { date(it) },
                if (next) "Planul se salvează separat." else null).joinToString("\n")
            confirm("Scor ${p * i}/25",review,"Salvează") {
                if (existing == null) saveOperation("/risks", payload) {
                    if (next) reserveForm(it.planId()) else risk(it.planId())
                } else saveOperation("/risks/${existing.planId()}/assessments", payload,
                    existing.planVersion(), false) { risk(existing.planId()) }
            }
        }
    }
}

internal fun PlanSession.risk(id: String, returnTo: () -> Unit = { risks() }) {
    load({ base ->
        val risk = fetch("$base/risks/$id") as JSONObject
        val members = if (can("team.read") && (risk.planString("ownerMembershipId") != null || risk.planItems("mitigations").isNotEmpty()))
            (fetch("$base/members") as JSONObject).planItems("members").associate { it.planId() to it.getString("name") } else emptyMap()
        risk to members
    }) { (row, members) ->
        with(flow) {
            val edit = if (can("risk.write") && row.state() !in setOf("ARCHIVED","RESOLVED","ACCEPTED"))
                ({ editRisk(row, members) }) else null
            sectionPage(row.getString("title"), returnTo, edit)
            text(row.stateLabel())
            row.planString("description")?.let { text(it) }
            card("Scor ${row.getInt("score")}/25",
                "Probabilitate ${row.getInt("probability")} · Impact ${row.getInt("impact")}")
            row.planString("ownerMembershipId")?.let { members[it] }?.let { text("Responsabil · $it") }
            row.planAt("dueAt")?.let { text("Termen · ${date(it)}") }
            for (entry in row.planItems("mitigations")) {
                val task = entry.optJSONObject("task")
                val summary = listOfNotNull(entry.planString("ownerMembershipId")?.let { members[it] },
                    entry.planString("description"), entry.planAt("dueAt")?.let { date(it) }, task?.stateLabel()).joinToString(" · ")
                card(entry.getString("title"), summary)
                if (task != null && can("task.read")) button("Vezi sarcina", false) {
                    detail(task.planId()) { risk(id) }
                }
                if (task == null && can("risk.write") && can("task.write")) button("Transformă în sarcină", false) {
                    confirm("Creezi o sarcină?", entry.getString("title"), "Creează") {
                        saveOperation("/risks/$id/mitigations/${entry.planId()}/task", JSONObject(), keyed = false) { risk(id) }
                    }
                }
            }
            if (can("risk.write") && row.state() !in setOf("ARCHIVED","RESOLVED","ACCEPTED")) button("Adaugă o măsură", false) {
                sectionPage("Măsură de prevenire", { risk(id) })
                val title = input("Titlu", limit = 180)
                val notes = input("Descriere", limit = 2000)
                val owner = memberPicker()
                button("Salvează") {
                    val payload = body("title" to (title.requiredText() ?: return@button), "description" to notes.clean())
                    owner()?.let { payload.put("ownerMembershipId", it) }
                    saveOperation("/risks/$id/mitigations", payload, keyed = false) { risk(id) }
                }
            }
            if (can("risk.assess")) button("Reevaluează", false) { riskForm(row) }
            val assessments = row.planItems("assessments")
            if (assessments.isNotEmpty()) button("Istoricul evaluărilor (${assessments.size})",false) {
                sectionPage("Istoricul evaluărilor",{ risk(id) })
                text(row.getString("title"),true)
                for (assessment in assessments) {
                    val score = assessment.getInt("score")
                    card(riskBand(score) + " · $score/25",listOfNotNull(date(assessment.planAt("createdAt")),
                        "Probabilitate ${assessment.getInt("probability")} · Impact ${assessment.getInt("impact")}",
                        assessment.planString("reason")).joinToString("\n"))
                }
            }
            if (can("contingency.read")) row.planItems("contingencyPlans").forEach { plan ->
                card(plan.getString("title"), plan.stateLabel()) { reserve(plan.planId()) }
            }
            if (can("contingency.write")) button("Plan de rezervă") { reserveForm(id) }
            if (can("risk.write")) {
                val reason = input("Motivul schimbării", limit = 2000)
                val changes = if (row.state() in setOf("RESOLVED", "ACCEPTED", "ARCHIVED"))
                    mapOf("REOPEN" to "Redeschide") else mapOf("MONITOR" to "Monitorizează",
                    "START_MITIGATION" to "Începe reducerea riscului", "RESOLVE" to "Rezolvă",
                    "ACCEPT" to "Acceptă riscul", "ARCHIVE" to "Arhivează")
                val next = options("Stare", changes)
                button("Modifică starea", false) {
                    val value = reason.requiredText() ?: return@button
                    confirm(changes.getValue(next()), value, "Confirmă") {
                        saveOperation("/risks/$id/transitions", body("transition" to next(), "reason" to value,
                            "version" to row.planVersion()), row.planVersion(), false) { risk(id) }
                    }
                }
            }
        }
    }
}

internal fun PlanSession.reserves() {
    readOperation(RESERVES) { result ->
        with(flow) {
            sectionPage("Planuri de rezervă", { operationsMenu() })
            if (can("risk.read")) segmentSelector(listOf("Riscuri", "Planuri B"), 1, prominent = true) { risks() }
            if (can("contingency.write")) button("Plan nou") { reserveForm(null) }
            if (result.planItems().isEmpty()) text("Nu sunt planuri pentru acest eveniment.")
            result.planItems().forEach { row ->
                card(row.getString("title"), row.stateLabel()) { reserve(row.planId()) }
            }
        }
    }
}

private fun WorkspaceFlow.reserveAction(index: Int, title: String, description: String? = null) {
    val badge = ui.text(index.toString(),22,670,true).apply {
        background = ui.box(ui.directoryTint,radius = 24)
        minimumWidth = ui.gap(48)
        minimumHeight = ui.gap(48)
        setPadding(ui.gap(6), ui.gap(4), ui.gap(6), ui.gap(4))
    }
    val line = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.gap(69)
    }
    line.addView(badge, -2, -2)
    line.addView(ui.text(title,25,590).apply { gravity = Gravity.START },
        LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(18) })
    add(line,6)
    if (!description.isNullOrBlank()) text(description)
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) },
        ui.px(444),maxOf(1,ui.px(1)),ui.gap(5))
}

private fun PlanSession.reserveForm(riskId: String?, existing: JSONObject? = null) {
    with(flow) {
        sectionPage("Plan de rezervă", {
            when {
                existing != null -> reserve(existing.planId())
                riskId != null -> risk(riskId)
                else -> reserves()
            }
        })
        reserveHall()
        val title = input("Titlu", existing?.planString("title").orEmpty(), limit = 180)
        val summary = input("Rezumat", existing?.planString("summary").orEmpty(),
            InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE,4000)
        val saved = existing?.planItems("actions").orEmpty()
        val previous = mutableListOf<() -> JSONObject?>()
        for ((i,item) in saved.withIndex()) {
            val include = check("Păstrează sarcina ${i+1}",true)
            val label = input("Sarcina ${i+1}", item.getString("title"),limit = 180)
            val description = input("Detalii pentru sarcina ${i+1}",item.planString("description").orEmpty(),
                InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE,2000)
            include.setOnCheckedChangeListener { _,yes ->
                label.isEnabled = yes
                description.isEnabled = yes
            }
            previous.add {
                if (!include.isChecked) null else body("title" to label.clean()).also {
                    if (description.clean().isNotBlank()) it.put("description",description.clean())
                }
            }
        }
        if (existing != null) text("Sarcini suplimentare",true)
        val actions = input("Sarcini de rezervă, câte una pe rând",
            type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE,limit = 18100)
        actions.setSingleLine(false)
        actions.minLines = 3
        actions.gravity = Gravity.TOP or Gravity.START
        fun lines() = actions.clean().lines().map(String::trim).filter(String::isNotBlank)
        val count = text("Sarcini noi · 0",true)
        actions.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: android.text.Editable?) {
                count.text = "Sarcini noi · ${lines().size}"
            }
        })
        text("Salvarea creează o ciornă. Sarcinile apar în planul evenimentului numai după aprobare și activare.")
        peopleStretch()
        button("Salvează planul") {
            val name = title.requiredText(1) ?: return@button
            val rows = previous.mapNotNull { it() } + lines().map { body("title" to it) }
            if (rows.size !in 1..100 || rows.any { it.getString("title").length !in 1..180 }) {
                activity.editError(actions,"Introdu 1–100 de sarcini de câte 1–180 de caractere.")
                return@button
            }
            val payload = body("title" to name,"summary" to summary.clean(),
                "actions" to JSONArray(rows.mapIndexed { i,item -> item.put("position",i) }))
            if (existing == null) {
                payload.put("triggers",JSONArray().put(body("type" to "MANUAL","configuration" to JSONObject())))
                riskId?.let { payload.put("riskId",it) }
                saveOperation(RESERVES,payload) { reserve(it.planId()) }
            } else {
                val key = existing.planId()
                val removed = saved.size - previous.count { it() != null }
                val total = if (rows.size == 1) "1 sarcină" else "${rows.size} sarcini"
                val deleted = if (removed == 1) "1 eliminată" else "$removed eliminate"
                confirm("Actualizezi ciorna?", "$name\n$total · $deleted\nAprobarea și activarea se fac separat.", "Salvează") {
                    saveOperation("$RESERVES/$key",payload,existing.planVersion(),false,"PATCH") { reserve(key) }
                }
            }
        }
    }
}

internal fun PlanSession.reserve(id: String, activation: JSONObject? = null) {
    val endpoint = "$RESERVES/$id"
    readOperation(endpoint) { row ->
        with(flow) {
            val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
            sectionPage(row.getString("title"), { reserves() }, titleSize = if (roomy) 38 else 32)
            reserveHall(detail = true)
            text(row.stateLabel()).apply {
                setTextColor(ui.directoryMuted)
                gravity = Gravity.CENTER
            }
            row.planString("summary")?.let { summary ->
                add(ui.text(summary, if (roomy) 42 else 30, 750, true).apply {
                    gravity = Gravity.START
                    setPadding(0, ui.gap(6), 0, ui.gap(18))
                })
            }
            directoryDivider()
            val records = row.planItems("actions")
            val actions = records.map { it.getString("title") }
            text("Sarcini de rezervă · ${actions.size}", true).apply {
                isAccessibilityHeading = true
                minimumHeight = ui.gap(36)
                setTextColor(ui.directoryMuted)
                letterSpacing = .055f
            }
            records.forEachIndexed { index, item -> reserveAction(index+1,item.getString("title"),item.planString("description")) }
            if (row.state() == "DRAFT" && can("contingency.write"))
                button("Editează ciorna",false) { reserveForm(row.planString("riskId"),row) }
            if (row.state() in setOf("READY","DRAFT"))
                text("La activare, sarcinile sunt create fără responsabil. Le poți atribui ulterior din lista de sarcini.")
            row.planAt("activatedAt")?.let { text("Activat la " + date(it)) }
            val history = row.planItems("activations")
            if (history.isNotEmpty()) button("Istoricul activărilor (${history.size})",false) {
                sectionPage("Istoricul activărilor",{ reserve(id,activation) })
                text(row.getString("title"),true)
                for (run in history) {
                    val snapshot = run.optJSONObject("snapshot")
                    val size = snapshot?.optJSONArray("actions")?.length()
                    card(date(run.planAt("createdAt")),listOfNotNull(run.planString("reason"),
                        size?.let { "Sarcini prevăzute la activare · $it" }).joinToString("\n"))
                }
            }
            if (activation != null && row.planItems("activations").any { it.planId() == activation.planId("activationId") }) {
                if (activation.has("resources")) {
                    val tasks = activation.planItems("resources").filter { it.optString("type") == "Task" }.distinctBy { it.planId() }
                    text("Sarcini create · ${tasks.size} din ${actions.size}", true)
                    if (can("task.read")) tasks.forEachIndexed { index, item ->
                        button("Vezi sarcina ${index + 1}", false) { task(item.planId()) }
                    }
                } else text("Activare deja înregistrată. Verifică lista de sarcini.")
            }
            row.planItems("simulations").forEach { run ->
                val summary = run.optJSONObject("result")
                val detail = if (summary != null && summary.has("actionCount"))
                    "Versiunea ${summary.getInt("planVersion")} · ${summary.getInt("actionCount")} sarcini posibile" +
                        if (summary.optString("outcome") == "READY") " · fără activare" else " · plan incomplet"
                else null
                card("Simulare · ${run.stateLabel()}", listOfNotNull(date(run.planAt("createdAt")), detail).joinToString("\n"))
            }
            button("Reîncarcă", false) { reserve(id, activation) }
            if (row.state() !in setOf("DRAFT", "READY", "ACTIVE")) return@with
            if (can("contingency.write") && row.state() != "ACTIVE") button("Simulează", false) {
                saveOperation("$endpoint/simulations", body("triggerType" to "MANUAL", "assumptions" to JSONArray())) {
                    reserve(id)
                }
            }
            val decision = when (row.state()) {
                "DRAFT" -> "approve"
                "READY" -> "activate"
                else -> "complete"
            }
            if (!can("contingency.$decision") && !can("contingency.write")) return@with
            val reason = input("Motivul deciziei", limit = 1000)
            fun transition(code: String, label: String) {
                if (!can("contingency." + if (code == "cancel") "write" else code)) return
                button(label, code != "cancel") {
                    val value = reason.requiredText(1) ?: return@button
                    fun commit() {
                        saveOperation("$endpoint/$code", body("reason" to value, "version" to row.planVersion()),
                            row.planVersion()) { reserve(id, it.takeIf { code == "activate" }) }
                    }
                    if (code == "activate") {
                        readOperation(endpoint) { fresh ->
                            if (fresh.planId() != id || fresh.state() != "READY" ||
                                fresh.planVersion() != row.planVersion() || fresh.planItems("actions").map { it.planId() } != records.map { it.planId() }) {
                                confirm("Planul s-a schimbat","Verifică ultima versiune înainte de activare.","Reîncarcă") { reserve(id) }
                            } else if (reason.clean() != value) message("Motivul s-a schimbat. Verifică textul și confirmă din nou.")
                            else confirmReserve(fresh,reason,::commit)
                        }
                    } else {
                        val effect = when {
                            code == "approve" -> "Aprobarea închide editarea ciornei. Nu creează sarcini."
                            row.state() == "ACTIVE" -> "Sarcinile deja create rămân în planul evenimentului."
                            else -> "Planul va fi arhivat fără activare."
                        }
                        confirm("$label planul?",row.getString("title") + "\n$value\n$effect",label,::commit)
                    }
                }
            }
            when (row.state()) {
                "DRAFT" -> transition("approve", "Aprobă")
                "READY" -> transition("activate", "Activează")
                "ACTIVE" -> transition("complete", "Finalizează")
            }
            transition("cancel", "Anulează")
        }
    }
}

private fun PlanSession.confirmReserve(row: JSONObject, field: EditText, commit: () -> Unit) {
    val plan = this
    with(flow) {
        val actions = row.planItems("actions")
        if (actions.isEmpty()) return@with message("Nu există sarcini de activat.")
        if (!field.isAttachedToWindow || activity.workspace !== flow || !plan.requireAccess("contingency.activate")) return@with
        val reason = field.clean()
        val sheet = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(ui.gap(18),ui.gap(20),ui.gap(18),ui.gap(14))
            setBackgroundColor(ui.paper)
        }
        val mark = object : View(activity) {
            private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                style = Paint.Style.STROKE
                strokeWidth = ui.iconPx(6).coerceAtLeast(1).toFloat()
                strokeCap = Paint.Cap.ROUND
                color = if (ui.dark) 0xff9bdd92.toInt() else 0xff307536.toInt()
            }
            override fun onDraw(canvas: Canvas) {
                val r = minOf(ui.iconPx(88), width, height) / 2f
                canvas.translate(width / 2f - r, height / 2f - r)
                canvas.drawCircle(r,r,r-stroke.strokeWidth,stroke)
                canvas.drawLine(.58f*r,r,.9f*r,1.3f*r,stroke)
                canvas.drawLine(.9f*r,1.3f*r,1.48f*r,.71f*r,stroke)
            }
        }
        mark.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        sheet.addView(mark,ui.gap(88),ui.gap(88))
        fun line(value: String, size: Int, bold: Boolean = false, info: Boolean = false) {
            sheet.addView(ui.text(value,size,if (bold) 740 else 490,bold).apply {
                setPadding(0,ui.gap(11),0,ui.gap(5))
                if (info) {
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    compoundDrawablePadding = ui.gap(14)
                    setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info, 32).apply {
                        setTint(ui.brandColor)
                    }, null, null, null)
                }
            },-1,-2)
        }
        line("Activează planul?",39,true)
        line(row.getString("title"),26,true)
        line(event.title,22)
        line(if (actions.size == 1) "O sarcină nouă · fără responsabil"
            else "${actions.size} sarcini noi · fără responsabili",23,true)
        line("Motiv · $reason",21)
        line("Invitații nu primesc mesaje automat. Notificarea de activare îți este adresată doar ție.",21, info = true)
        for ((i,item) in actions.withIndex()) line("${i + 1}. ${item.getString("title")}",22)
        val dialog = Dialog(activity)
        dialog.requestWindowFeature(android.view.Window.FEATURE_NO_TITLE)
        val content = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(ui.paper)
            setPadding(ui.px(18),ui.px(16),ui.px(18),ui.px(12))
        }
        val scroll = ScrollView(activity).apply {
            isFillViewport = true
            sheet.gravity = Gravity.CENTER
            addView(sheet,-1,-2)
        }
        content.addView(scroll, LinearLayout.LayoutParams(-1,0,1f))
        val accept = ui.action("Activează") {
            if (!dialog.isShowing) return@action
            dialog.dismiss()
            if (field.isAttachedToWindow && activity.workspace === flow && hasEvent && event.id == plan.workspaceId &&
                field.clean() == reason && plan.requireAccess("contingency.activate")) commit()
        }.apply { id = android.R.id.button1 }
        content.addView(accept,-1,-2)
        content.addView(ui.action("Anulează",false,true) { dialog.dismiss() }.apply {
            id = android.R.id.button2
        },-1,-2)
        dialog.setContentView(content)
        val lifecycle = object : View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(v: View) = Unit
            override fun onViewDetachedFromWindow(v: View) { dialog.dismiss() }
        }
        field.addOnAttachStateChangeListener(lifecycle)
        dialog.setOnDismissListener { field.removeOnAttachStateChangeListener(lifecycle) }
        dialog.show()
        dialog.window?.apply {
            setBackgroundDrawable(android.graphics.drawable.ColorDrawable(ui.paper))
            setLayout(android.view.ViewGroup.LayoutParams.MATCH_PARENT,android.view.ViewGroup.LayoutParams.MATCH_PARENT)
        }

    }
}

private fun PlanSession.editRisk(row: JSONObject, members: Map<String, String>): Unit = with(flow) {
    val id = row.planId()
    sectionPage("Modifică riscul", { risk(id) })
    val title = input("Titlu", row.getString("title"), limit = 180)
    val description = input("Descriere", row.planString("description").orEmpty(),
        InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE, 4000)
    val original = row.planString("ownerMembershipId")
    val owner = if (can("team.read")) memberPicker("Responsabil",
        original, original?.let { members[it] } ?: if (original == null) "Neatribuit" else "Responsabilul actual") else null
    val previous = row.planAt("dueAt")
    var due = previous
    val control = button(previous?.let { "Termen · ${date(it)}" } ?: "Adaugă termen", false) {}
    control.setOnClickListener {
        pickInstant(due, eventDate ?: today) { due = it; control.text = "Termen · ${date(it)}" }
    }
    button("Salvează modificările") {
        val name = title.requiredText() ?: return@button
        val patch = JSONObject()
        if (name != row.getString("title")) patch.put("title", name)
        if (description.clean() != row.planString("description").orEmpty()) patch.put("description", description.clean())
        owner?.invoke()?.takeIf { it != original }?.let { patch.put("ownerMembershipId", it) }
        due?.takeIf { it != previous }?.let { patch.put("dueAt", it.toString()) }
        if (patch.length() == 0) return@button risk(id)
        confirm("Actualizezi riscul?", name, "Salvează") {
            saveOperation("/risks/$id", patch, row.planVersion(), false, "PATCH") { risk(id) }
        }
    }
}
