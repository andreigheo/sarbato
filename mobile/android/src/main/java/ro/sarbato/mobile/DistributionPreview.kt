package ro.sarbato.mobile

import android.view.View
import android.widget.LinearLayout
import org.json.JSONObject

/** Use organizer reads only. A preview never requests a guest link or submits an RSVP. */
internal fun PlanSession.testForm(config: JSONObject, back: () -> Unit, settings: WorkspaceDraft? = null): Unit = with(flow) {
    if (!requireAccess("rsvp.read")) return@with
    val deadline = config.planAt("deadline")
    fun closed(): Boolean {
        val reason = config.rsvpClosedReason() ?: return false
        page("Test formular",back,event.title)
        if (settings != null) saveForm = { settings }
        text(reason, true)
        deadline?.let { text(date(it) + " · $zone") }
        text(config.planString("closedMessage") ?: "Confirmările sunt închise.")
        button("Înapoi la formular",click=back)
        return true
    }
    if (closed()) return@with
    load({ base ->
        val events = (fetch("$base/rsvp-dashboard?limit=1") as JSONObject).planItems("events")
        val menus = if (config.getBoolean("menuSelection") && can("menu.read"))
            (fetch("$base/menus") as JSONObject).planItems().filter {
                it.planString("workspaceId") == workspaceId && it.optString("status") == "active"
            } else emptyList()
        events to menus
    }) { (events, menus) ->
        if (closed()) return@load
        val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
        sectionPage("Test formular",back, titleSize = if (roomy) 62 else 32)
        if (settings != null) saveForm = { settings }
        add(ui.text("Previzualizare fără salvarea răspunsurilor", if (roomy) 28 else 22, 590).apply {
            background = ui.box(ui.directoryTint, radius=16)
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info, 44).apply { setTint(ui.ink) }, null, null, null)
            compoundDrawablePadding = ui.gap(16)
            setPadding(ui.px(16),ui.gap(15),ui.px(16),ui.gap(15))
        }, if (roomy) 28 else 14)
        if (events.isEmpty()) {
            text("Adaugă un moment în program pentru a primi confirmări.")
            button("Înapoi la formular",click=back)
            return@load
        }
        deadline?.let { limit ->
            val label = text("Termen · " + date(limit) + " · $zone")
            fun watchDeadline() {
                if (!label.isAttachedToWindow || !hasEvent || event.id != workspaceId || closed()) return
                val remaining = java.time.Duration.between(java.time.Instant.now(), limit).toMillis()
                label.postDelayed({ watchDeadline() }, remaining.coerceIn(1L, 60_000L))
            }
            label.post { watchDeadline() }
        }
        val audience = if (config.getBoolean("menuSelection") && menus.isNotEmpty())
            peopleChoice("Previzualizează pentru", listOf("Adult","Copil")) else null
        if (audience != null) ui.add(View(activity), 1, ui.gap(15))
        directoryDivider()
        val prompts = if (config.getBoolean("perEventAttendance")) events.map { it.getString("title") }
            else listOf(event.title)
        val answers = IntArray(prompts.size) { -1 }
        val rows = mutableListOf<List<android.widget.Button>>()
        val dependent = mutableListOf<View>()
        var companion: (() -> Unit)? = null
        var companionValid: () -> Boolean = { true }
        var companionSummary: () -> String? = { null }
        fun momentTime(moment: JSONObject) = moment.planAt("startAt")?.let { date(it) + " · $zone" }
        fun menuAnswer(choice: android.widget.Spinner) =
            choice.selectedItem?.toString()?.takeIf { choice.selectedItemPosition > 0 } ?: "Fără selecție"
        fun visibility(view: View, show: Boolean) {
            if (!show && view.hasFocus()) view.clearFocus()
            view.visibility = if (show) View.VISIBLE else View.GONE
        }
        fun redraw() {
            for ((i, group) in rows.withIndex()) group.forEachIndexed { index, control ->
                val selected = index == answers[i]
                control.isSelected = selected
                control.background = ui.box(if (selected) ui.brandColor else ui.paper, ui.directoryRule,14)
                control.setTextColor(if (selected) ui.paper else ui.ink)
            }
            dependent.forEach { visibility(it, 0 in answers) }
            companion?.invoke()
        }
        for ((i, prompt) in prompts.withIndex()) {
            add(ui.text(prompt, if (roomy) 45 else 26, 710, true).apply {
                gravity = android.view.Gravity.START
                isAccessibilityHeading = true
            }, 24)
            if (config.getBoolean("perEventAttendance")) {
                momentTime(events[i])?.let { text(it) }
            } else {
                text("Același răspuns pentru toate momentele.")
                for (event in events) text(listOfNotNull(event.getString("title"), momentTime(event)).joinToString(" · "))
            }
            val group = LinearLayout(activity).apply { isBaselineAligned = false }
            val stack = activity.resources.configuration.fontScale > 1.24f || ui.width / ui.density < 340f
            if (stack) group.orientation = LinearLayout.VERTICAL
            rows.add(listOf("Particip","Nu particip","Nu știu încă").mapIndexed { index, caption ->
                ui.action(caption,false) { if (!closed()) { answers[i] = index; redraw() } }.apply {
                    contentDescription = "$prompt · $caption"
                    setPadding(ui.px(3),ui.px(6),ui.px(3),ui.px(6))
                    if (roomy) setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(31))
                    if (stack) group.addView(this, LinearLayout.LayoutParams(-1, -2).apply {
                        if (index > 0) topMargin = ui.gap(7)
                    })
                    else group.addView(this,LinearLayout.LayoutParams(0,-1,1f).apply {
                        if (index > 0) marginStart = ui.gap(7)
                    })
                }
            })
            add(group, if (roomy) 21 else 14)
            ui.add(View(activity), 1, ui.gap(16))
            directoryDivider()
        }
        if (config.getBoolean("plusOneQuestion")) {
            val allowed = check("Testez un grup care permite însoțitor")
            dependent.add(allowed)
            val extra = check("Vin cu un însoțitor")
            val before = ui.content.childCount
            text("Însoțitorul participă la aceleași momente.")
            val first = input("Prenumele însoțitorului", limit = 100)
            input("Numele însoțitorului", limit = 100)
            val choices = menus.filter { it.planString("audience") in listOf("all", "adult") }
            val companionMenu = if (choices.isNotEmpty()) peopleChoice("Meniul însoțitorului", listOf("Fără selecție") +
                choices.map { it.getString("name") }) else null
            val fields = (before until ui.content.childCount).map { ui.content.getChildAt(it) }
            companion = {
                val permitted = allowed.isChecked && 0 in answers
                visibility(extra, permitted)
                fields.forEach { visibility(it, permitted && extra.isChecked) }
            }
            companionValid = { !allowed.isChecked || !extra.isChecked || first.requiredText(1) != null }
            companionSummary = {
                when {
                    !allowed.isChecked -> null
                    !extra.isChecked -> "Însoțitor · Nu"
                    else -> listOfNotNull("Însoțitor · Da", companionMenu?.let { "Meniul însoțitorului · " + menuAnswer(it) })
                        .joinToString("\n")
                }
            }
            allowed.setOnCheckedChangeListener { _, _ -> redraw() }
            extra.setOnCheckedChangeListener { _, _ -> redraw() }
        }
        val rest = ui.content.childCount
        var selectedMenu: android.widget.Spinner? = null
        if (config.getBoolean("childrenConfirmation")) text("Copiii din grup vor avea propriile opțiuni de participare.")
        if (config.getBoolean("menuSelection")) {
            if (!can("menu.read")) text("Nu ai acces la lista de meniuri.")
            else if (menus.isEmpty()) text("Nu există meniuri active.")
            else {
                val menu = peopleChoice("Meniu",listOf("Fără selecție"))
                selectedMenu = menu
                fun filterMenus(child: Boolean) {
                    val type = if (child) "child" else "adult"
                    val names = menus.filter { it.planString("audience") in listOf("all",type) }
                        .map { it.getString("name") }
                    val label = if (names.isEmpty()) "Nu există meniuri potrivite" else "Fără selecție"
                    menu.adapter = ui.choiceAdapter(listOf(label) + names)
                    menu.isEnabled = names.isNotEmpty()
                    menu.setSelection(0)
                }
                filterMenus(false)
                audience?.onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
                    override fun onItemSelected(parent: android.widget.AdapterView<*>?, view: View?, position: Int, id: Long) =
                        filterMenus(position == 1)
                    override fun onNothingSelected(parent: android.widget.AdapterView<*>?) = Unit
                }
            }
        }
        val allergies = if (config.getBoolean("allergyCollection")) officeNote("Alergii, câte una pe rând",limit=2420) else null
        val accessNotes = if (config.getBoolean("accessibilityCollection")) input("Cerințe de accesibilitate",limit=2000) else null
        val transport = if (config.getBoolean("transportQuestion")) check("Am nevoie de transport") else null
        val accommodation = if (config.getBoolean("accommodationQuestion")) check("Am nevoie de cazare") else null
        for (i in rest until ui.content.childCount) dependent.add(ui.content.getChildAt(i))
        val guestMessage = if (config.getBoolean("guestMessage")) input("Mesaj pentru gazde",limit=2000) else null
        if (!config.getBoolean("allowEdits")) text("Răspunsul nu se poate modifica după trimitere.")
        peopleStretch()
        button("Verifică răspunsul de test", false) {
            if (closed()) return@button
            val missing = answers.indexOf(-1)
            if (missing >= 0) {
                message("Alege un răspuns pentru „" + prompts[missing] + "”.")
                return@button
            }
            val results = listOf("Particip", "Nu particip", "Nu știu încă")
            val summary = events.mapIndexed { i, moment ->
                val answer = if (config.getBoolean("perEventAttendance")) answers[i] else answers[0]
                listOfNotNull(moment.getString("title"), momentTime(moment), results[answer]).joinToString(" · ")
            }.toMutableList()
            fun yesNo(value: Boolean) = if (value) "Da" else "Nu"
            if (0 in answers) {
                if (!companionValid()) return@button
                companionSummary()?.let { summary.add(it) }
                selectedMenu?.takeIf { it.isEnabled }?.let { summary.add("Meniu · " + menuAnswer(it)) }
                if (allergies != null) {
                    val values = allergies.text.lines().map(String::trim).filter(String::isNotEmpty).distinct()
                    if (values.size > 20 || values.any { it.length > 120 }) {
                        allergies.error = "Cel mult 20 de alergii, fiecare cu maximum 120 de caractere."
                        allergies.requestFocus()
                        return@button
                    }
                    summary.add("Alergii menționate · " + values.size)
                }
                accessNotes?.let { summary.add("Cerințe de accesibilitate menționate · " + yesNo(it.text.isNotBlank())) }
                transport?.let { summary.add("Transport · " + yesNo(it.isChecked)) }
                accommodation?.let { summary.add("Cazare · " + yesNo(it.isChecked)) }
            }
            guestMessage?.let { summary.add("Mesaj completat · " + yesNo(it.text.isNotBlank())) }
            message(summary.joinToString("\n") + "\n\nTest local. Nu s-a trimis niciun răspuns.")
        }
        button("Înapoi la formular",click=back)
        redraw()
    }
}
