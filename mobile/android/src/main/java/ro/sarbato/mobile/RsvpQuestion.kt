package ro.sarbato.mobile

import org.json.JSONObject

// Nest accepts only the enabled flag. Prompts, response types and conditions are fixed.
private enum class RsvpPrompt(val key: String, val label: String, val question: String) {
    TRANSPORT("transportQuestion", "Transport", "Ai nevoie de transport?"),
    LODGING("accommodationQuestion", "Cazare", "Ai nevoie de cazare?"),
    MESSAGE("guestMessage", "Mesaj", "Mesaj pentru gazde")
}

internal data class RsvpQuestionState(val selected: Int, val enabled: List<Boolean>)

internal fun PlanSession.rsvpQuestion(
    values: JSONObject,
    retained: WorkspaceDraft,
    back: () -> Unit,
    applyChoice: (String, Boolean) -> Unit
): Unit = with(flow) {
    if (!hasEvent || event.id != workspaceId || !requireAccess("rsvp.configure")) return@with
    val questions = RsvpPrompt.values()
    val settings = retained as? RsvpSettingsDraft
    val previous = settings?.question
    val enabled = BooleanArray(questions.size) { index ->
        previous?.enabled?.getOrNull(index) ?: values.optBoolean(questions[index].key, true)
    }
    val accepting = values.optBoolean("attendanceEnabled", true)
    val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
    fun show(index: Int) {
        val item = questions[index]
        sectionPage("Întrebare nouă", back, titleSize = if (roomy) 62 else 32)
        saveForm = { settings?.copy(question = RsvpQuestionState(index, enabled.toList())) ?: retained }
        segmentSelector(questions.map { it.label }, index, prominent = true) { show(it) }
        fun heading(caption: String) {
            add(ui.text(caption, if (roomy) 45 else 25, 710, true).apply {
                gravity = android.view.Gravity.START
                isAccessibilityHeading = true
            }, if (roomy) 36 else 24)
        }
        heading("Întrebare")
        add(ui.text(item.question, if (roomy) 37 else 25, 540).apply {
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            background = ui.formOutline()
            val pad = ui.px(16)
            setPadding(pad, pad, pad, pad)
        })
        heading("Tip răspuns")
        text(if (item == RsvpPrompt.MESSAGE) "Text opțional · maximum 2.000 de caractere" else "Da / Nu · opțional").apply {
            if (roomy) setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(36))
            setPadding(0, ui.gap(6), 0, ui.gap(23))
        }
        directoryDivider()
        heading("Afișează dacă")
        text(when {
            item == RsvpPrompt.MESSAGE -> "Formularul acceptă răspunsuri, indiferent de participare."
            values.optBoolean("perEventAttendance", true) -> "Participă la cel puțin un moment."
            else -> "Participă la eveniment."
        }).apply {
            if (roomy) setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(36))
            setPadding(0, ui.gap(6), 0, ui.gap(23))
        }
        directoryDivider()
        val toggle = notificationSwitch("Include în formular", enabled[index], ui.brandColor).apply {
            if (roomy) {
                minHeight = ui.controlHeight(106)
                setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(38))
            }
            isSaveEnabled = false
            isEnabled = accepting
            setTextColor(ui.ink)
            setOnCheckedChangeListener { _, checked -> enabled[index] = checked }
        }
        directoryDivider()
        if (accepting) text("Aplici doar întrebarea selectată. Salvează apoi schița din formular.")
        else text("Activează prezența în formular pentru a configura întrebările.")
        peopleStretch()
        if (accepting) button("Aplică în formular") {
            if (hasEvent && event.id == workspaceId && requireAccess("rsvp.configure"))
                applyChoice(item.key, toggle.isChecked)
        }
        button("Anulează", false, back)
    }
    show(previous?.selected?.takeIf { it in questions.indices } ?: 0)
}
