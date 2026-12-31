package ro.sarbato.mobile

import android.text.Editable
import android.text.InputType
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.Space
import android.widget.TextView
import org.json.JSONObject
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale
import java.util.UUID

internal val entryDateFormat: DateTimeFormatter =
    DateTimeFormatter.ofPattern("d MMMM uuuu", Locale.forLanguageTag("ro-RO"))

private fun entryIcon(kind: String) = when (kind) {
    "wedding" -> R.drawable.event_entry_rings
    "baptism" -> R.drawable.event_entry_baptism
    "birthday", "anniversary" -> R.drawable.event_entry_cake
    "conference" -> R.drawable.event_entry_conference
    "corporate" -> R.drawable.event_entry_company
    "fundraiser" -> R.drawable.role_team
    "private_party" -> R.drawable.role_service
    "festival" -> R.drawable.event_entry_sunrise
    else -> R.drawable.event_entry_star
}

private fun WorkspaceFlow.lineArtFilter(): android.graphics.ColorMatrixColorFilter {
    val ink = ui.ink
    // Recolor only the line work, clearing the light matte on the source icons.
    return android.graphics.ColorMatrixColorFilter(floatArrayOf(
        0f,0f,0f,0f,android.graphics.Color.red(ink).toFloat(),
        0f,0f,0f,0f,android.graphics.Color.green(ink).toFloat(),
        0f,0f,0f,0f,android.graphics.Color.blue(ink).toFloat(),
        0f,-1.34f,0f,1.14f,0f
    ))
}

private fun WorkspaceFlow.decorate(control: TextView, icon: Int, size: Int) {
    val image = activity.getDrawable(icon)?.mutate() ?: return
    image.colorFilter = lineArtFilter()
    image.setBounds(0, 0, ui.iconPx(size), ui.iconPx(size))
    control.setCompoundDrawablesRelative(image, null, null, null)
    control.compoundDrawablePadding = ui.gap(12)
}

private fun WorkspaceFlow.choiceIcon(kind: String, selected: Boolean, wide: Boolean): android.graphics.drawable.Drawable {
    val ring = android.graphics.drawable.GradientDrawable().apply {
        shape = android.graphics.drawable.GradientDrawable.OVAL
        setStroke(ui.gap(3), if (selected || ui.dark) ui.brandColor else 0xff62485d.toInt())
    }
    val dot = android.graphics.drawable.GradientDrawable().apply {
        shape = android.graphics.drawable.GradientDrawable.OVAL
        setColor(if (selected) ui.brandColor else android.graphics.Color.TRANSPARENT)
    }
    val icon = requireNotNull(activity.getDrawable(entryIcon(kind))).mutate()
    icon.colorFilter = lineArtFilter()
    return android.graphics.drawable.LayerDrawable(arrayOf(ring, dot, icon)).apply {
        val width = if (wide) ui.px(124) else ui.gap(124)
        val height = ui.gap(64)
        val diameter = if (wide) ui.gap(38) else ui.gap(32)
        val top = (height - diameter) / 2
        val inset = ui.gap(7)
        val start = if (wide) ui.px(3) else 0
        val end = width - start - diameter
        setLayerInset(0, start, top, end, height - top - diameter)
        setLayerInset(1, start + inset, top + inset, end + inset, height - top - diameter + inset)
        setLayerInset(2, if (wide) ui.px(60) else ui.gap(60), 0, 0, 0)
        val edge = minOf(height, ui.iconPx(if (wide) 76 else 64))
        setLayerSize(2, edge, edge)
        setLayerGravity(2, Gravity.CENTER)
        setBounds(0, 0, width, height)
    }
}

private fun WorkspaceFlow.choiceFill(selected: Boolean) = when {
    !selected -> ui.paper
    ui.dark -> 0xff442a40.toInt()
    else -> 0xffefdfea.toInt()
}

internal fun WorkspaceFlow.createEvent(fromContexts: Boolean? = null) {
    creating(true)
    val draft = entryDraft.forUser(access.identity.userId)
    // Keep the entry point when reopening the draft or dismissing the type picker.
    if (fromContexts != null) draft.returnToContexts = fromContexts
    val data = draft.fresh
    if (data.pending != null || data.createdId != null || data.details) {
        identityForm(data)
        return
    }
    page("Ce organizezi?", back = {
        if (draft.returnToContexts) contexts() else events()
    }, headingSize = 58)
    // Keep the entire back target inside the header when moving it up.
    (ui.content.getChildAt(0) as? android.widget.FrameLayout)?.apply {
        translationY = -ui.px(9).toFloat()
        (getChildAt(1) as? android.widget.ImageView)?.apply {
            scaleX = .94f
            scaleY = .94f
            translationX = ui.px(5).toFloat()
            translationY = ui.px(5).toFloat()
        }
    }
    (ui.content.getChildAt(1) as? TextView)?.apply {
        fontVariationSettings = "'wght' 730"
        setPadding(ui.px(5), 0, 0, 0)
        val longest = paint.measureText(text.toString().substringAfter(' '))
        if (longest > ui.px(436)) {
            setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, textSize * ui.px(436) / longest)
        }
        translationY = -ui.px(2).toFloat()
    }
    val largeText = activity.resources.configuration.fontScale > 1.3f
    val wide = ui.height >= ui.px(1020) && activity.resources.configuration.fontScale <= 1.15f
    val types = WorkspaceSummary.eventTypes
    val primary = listOf("wedding", "baptism", "anniversary", "conference", "corporate")
    val extra = types.keys.filterNot { it in primary }
    val group = RadioGroup(activity).apply {
        orientation = RadioGroup.VERTICAL
        translationX = ui.px(2).toFloat()
    }
    val primaryIds = mutableMapOf<String, Int>()
    lateinit var showExtra: () -> Unit
    for (kind in primary + "other") {
        val other = kind == "other"
        val choice = RadioButton(activity).apply {
            id = View.generateViewId()
            ui.style(this, 26, 700, false, INK)
            setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(26))
            isSingleLine = false
            letterSpacing = if (largeText) 0f else -.019f
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            if (largeText) {
                // Retain Android's native radio indicator and give the words the icon's space.
                buttonTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
                setPadding(ui.px(12), ui.gap(12), ui.px(12), ui.gap(12))
            } else {
                buttonDrawable = null
                compoundDrawablePadding = if (wide) ui.px(26) else ui.gap(26)
                setPadding(ui.px(21), ui.gap(6), ui.px(9), ui.gap(10))
            }
            minHeight = ui.controlHeight(if (group.childCount == 0 || other) 91 else 94)
            minimumHeight = minHeight
            fun paintChoice(selected: Boolean) {
                val visible = if (other && selected) data.kind else kind
                text = if (visible == "corporate") "Eveniment corporate" else types.getValue(visible)
                val border = if (selected) android.graphics.Color.TRANSPARENT
                    else if (ui.dark) 0xff8a7488.toInt() else 0xffd7cbd4.toInt()
                val shape = ui.box(choiceFill(selected)).apply {
                    if (!selected) setStroke(maxOf(1, ui.px(1)), border)
                }
                background = android.graphics.drawable.RippleDrawable(
                    android.content.res.ColorStateList.valueOf(0x337f627b), shape, null)
                if (!largeText) setCompoundDrawablesRelative(choiceIcon(visible, selected, wide), null, null, null)
            }
            isChecked = kind == data.kind || other && data.kind in extra
            paintChoice(isChecked)
            setOnCheckedChangeListener { _, selected ->
                if (selected && !other) data.kind = kind
                paintChoice(selected && (!other || data.kind in extra))
            }
            if (other) {
                showExtra = {
                    // A RadioButton checks itself before onClick. Opening a dialog isn't a decision.
                    primaryIds[data.kind]?.let(group::check)
                    data.choosingExtra = true
                    selectEventType(extra.map { types.getValue(it) }, extra.indexOf(data.kind)) { index ->
                        data.choosingExtra = false
                        if (index != null) {
                            data.kind = extra[index]
                            group.check(id)
                            paintChoice(true)
                        }
                        post { requestRectangleOnScreen(android.graphics.Rect(0, 0, width, height)) }
                    }
                }
                setOnClickListener { showExtra() }
            } else primaryIds[kind] = id
        }
        if (group.childCount > 0) group.addView(Space(activity), RadioGroup.LayoutParams(1, 0, 1f))
        group.addView(choice, RadioGroup.LayoutParams(-1, -2).apply { topMargin = if (group.childCount == 0) 0 else ui.gap(16) })
    }
    // Keep the compact controls at their natural height. Only the surplus from fillViewport
    // moves the heading, first choice, five row gaps and footer towards the concept centres.
    ui.content.addView(Space(activity), 1, LinearLayout.LayoutParams(1, 0, 3f))
    ui.content.addView(Space(activity), LinearLayout.LayoutParams(1, 0, 3f))
    ui.content.addView(group, LinearLayout.LayoutParams(ui.px(454), -2, 10f).apply {
        topMargin = ui.gap(42)
    })
    val next = ui.action("Continuă", true) { identityForm(data) }.apply {
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(29))
        fontVariationSettings = "'wght' 630"
        isSingleLine = false
        translationX = ui.px(1).toFloat()
        setPadding(0,ui.gap(7),0,ui.gap(11))
        minHeight = ui.controlHeight(74)
        minimumHeight = minHeight
        if (!largeText) addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
            val arrow = compoundDrawablesRelative[2] ?: return@addOnLayoutChangeListener
            val gap = (width - paint.measureText(text.toString()).toInt() - arrow.bounds.width() -
                compoundDrawablePadding) / 2 - ui.px(3)
            val offset = ui.px(18)
            if (gap > offset && paddingStart != gap + offset) {
                setPaddingRelative(gap + offset, paddingTop, gap - offset, paddingBottom)
            }
        }
    }
    ui.content.addView(Space(activity), LinearLayout.LayoutParams(1, 0, 2f))
    ui.add(next, ui.px(454), top = ui.gap(60))
    if (data.choosingExtra) showExtra()
}

internal fun WorkspaceFlow.eventIdentity(draft: JSONObject) {
    if (draft.optString("workspaceId") != event.id || "workspace.update" !in event.capabilities) {
        restricted()
        return
    }
    val state = entryDraft.forUser(access.identity.userId)
    val data = state.edit?.takeIf { it.workspaceId == event.id && it.kind == event.eventType &&
        it.workspaceOrganizer == event.organizerName && it.workspaceTitle == event.title &&
        it.source != null && it.source.planId() == draft.planId() && it.source.planVersion() == draft.planVersion() }
        ?: EventEntryFields(draft, event).also { state.edit = it }
    identityForm(data)
}

private fun EditText.record(save: (String) -> Unit) {
    addTextChangedListener(object : TextWatcher {
        override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
        override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
        override fun afterTextChanged(s: Editable?) { save(s.toString()) }
    })
}

private class IdentityReturn(private val data: EventEntryFields) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (flow.entryDraft.edit !== data || flow.event.eventType != data.kind ||
            "workspace.update" !in flow.event.capabilities) return false
        flow.identityForm(data)
        return true
    }
}

private fun WorkspaceFlow.identityForm(data: EventEntryFields) {
    if (data.momentEdits != null) return momentsForm(data)
    val editing = data.source != null
    if (!editing) data.details = true
    val locked = data.pending != null
    val createdId = data.createdId
    fun leaveCreation() {
        val detail = if (createdId == null)
            "Nu am putut confirma crearea. Verifică dacă evenimentul există înainte să începi unul nou."
        else "Evenimentul rămâne în listă. Modificările nesalvate din acest formular se pierd."
        confirm("Verifici lista evenimentelor?",detail,"Vezi evenimentele") {
            if (createdId != null) EventEntryIntent.finishCreation(activity,access.identity.userId,createdId)
            entryDraft.fresh = EventEntryFields()
            refreshEvents()
        }
    }
    lateinit var saveAndClose: () -> Unit
    setupPage("Numele și data", WorkspaceSummary.eventTypes.getValue(data.kind), 1, back = {
        when {
            editing -> onboarding()
            locked || createdId != null -> leaveCreation()
            else -> { data.details = false; createEvent() }
        }
    }, save = { saveAndClose() })
    val creatingEvent = !editing && !locked && createdId == null
    val newWedding = data.wedding && creatingEvent
    fun TextView.weddingType(size: Int, weight: Int) {
        fontVariationSettings = "'wght' $weight"
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(size))
    }
    fun View.topGap(size: Int) {
        (layoutParams as? android.widget.LinearLayout.LayoutParams)?.topMargin = ui.gap(size)
    }
    if (newWedding) {
        // Keep setupPage's back and save handlers and its four-step progress indicator.
        val largeText = activity.resources.configuration.fontScale > 1.3f
        val header = ui.content.getChildAt(0) as? android.widget.LinearLayout
        (header?.getChildAt(1) as? TextView)?.apply {
            weddingType(31, 740)
            if (!largeText) (layoutParams as? android.widget.LinearLayout.LayoutParams)?.marginStart =
                (ui.px(128) - ui.minTouch).coerceAtLeast(0)
        }
        (header?.getChildAt(2) as? android.widget.Button)?.apply {
            weddingType(20, 630)
            isSingleLine = false
            if (largeText) layoutParams.width = ui.px(220)
            background = android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper))
        }
        ui.content.getChildAt(1)?.topGap(22)
        (ui.content.getChildAt(2) as? TextView)?.apply {
            weddingType(21, 550)
            topGap(14)
        }
        (ui.content.getChildAt(3) as? TextView)?.apply {
            weddingType(53, 750)
            topGap(10)
        }
    }
    // Only the fresh form shares unused viewport height. Leave the label beside its field,
    // and let every added gap collapse as the keyboard, text or moment summary grows.
    fun space(weight: Float, index: Int = -1) {
        if (creatingEvent) ui.content.addView(Space(activity), index, LinearLayout.LayoutParams(1, 0, weight))
    }
    // Work backwards through setupPage's heading, step and progress bar before their indices move.
    space(if (newWedding) 1.25f else 1f, 3)
    space(.5f, 2)
    space(.75f, 1)
    when {
        createdId != null && !locked -> text("Evenimentul există deja. Corectează datele pentru a continua configurarea lui.")
        createdId != null -> text("Evenimentul a fost creat. Continuă salvarea datelor fără a crea alt eveniment.")
        locked -> text("Crearea nu a fost confirmată. Poți relua aceeași cerere sau verifica lista evenimentelor.")
        data.alignment -> text("Tipul din configurare diferă de eveniment sau conține date care nu se potrivesc. Verifică înainte de salvare.")
    }
    fun caption(label: String) = text(label, bold = true).apply {
        if (newWedding) {
            topGap(18)
            letterSpacing = -.025f
            setTextColor(ui.brandColor)
        }
    }
    fun field(label: String, value: String, icon: Int, limit: Int, save: (String) -> Unit): EditText {
        val control = formInput(caption(label), value, InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_WORDS, limit)
        if (newWedding) {
            val rings = icon == R.drawable.event_entry_rings
            decorate(control, icon, if (rings) 46 else 44)
            control.weddingType(23, 510)
            control.compoundDrawablePadding = ui.gap(if (rings) 20 else 15)
            control.setPadding(ui.px(14), ui.gap(6), ui.px(14), ui.gap(6))
            control.minHeight = ui.controlHeight(60)
            control.minimumHeight = control.minHeight
        } else {
            decorate(control, icon, 40)
        }
        add(control, if (newWedding) 10 else 8)
        control.record(save)
        control.isEnabled = !locked
        return control
    }
    // Keep the shorter organizer form together. Share the extra space around the group instead.
    val fieldGap = if (newWedding) .75f else 1f
    space(2f)
    if (data.wedding) {
        field("Primul partener", data.first, R.drawable.event_entry_user, 100) { data.first = it }
        space(fieldGap)
        field("Al doilea partener", data.second, R.drawable.event_entry_user, 100) { data.second = it }
    } else {
        field("Organizator", data.organizer, R.drawable.event_entry_user, 160) { data.organizer = it }
    }
    space(fieldGap)
    val title = field(if (data.wedding) "Titlul nunții" else "Titlul evenimentului",
        data.title, entryIcon(data.kind), 160) { data.title = it }
    space(fieldGap)
    caption("Data")
    fun dateLabel() = if (data.unknown) "Data nu e stabilită"
        else data.date?.format(entryDateFormat) ?: "Alege data"
    val date = ui.action(dateLabel(), primary = false) {}.apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        setPadding(ui.px(14), ui.gap(6), ui.px(14), ui.gap(6))
        background = ui.formOutline()
        isEnabled = !locked && !data.unknown
        decorate(this, R.drawable.event_entry_day, if (newWedding) 44 else 42)
        if (newWedding) {
            weddingType(23, 510)
            setTextColor(ui.ink)
            isSingleLine = false
            compoundDrawablePadding = ui.gap(18)
            minHeight = ui.controlHeight(60)
            minimumHeight = minHeight
        }
    }
    add(date, if (newWedding) 10 else 6)
    fun openCalendar() = selectEntryDate(data) {
        date.text = dateLabel()
        date.error = null
    }
    date.setOnClickListener { openCalendar() }
    if (data.choosingDate != null && date.isEnabled) openCalendar()
    if (editing) saveForm = { IdentityReturn(data) }
    check("Încă nu știm data", data.unknown).apply {
        if (newWedding) {
            topGap(2)
            setPaddingRelative(ui.px(14), 0, 0, 0)
            isSingleLine = false
            minimumHeight = ui.minTouch
        }
        isEnabled = !locked
        setOnCheckedChangeListener { _, checked ->
            data.unknown = checked
            date.isEnabled = !checked
            date.error = null
            date.text = dateLabel()
        }
    }
    fun momentDivider(top: Int) {
        ui.add(View(activity).apply {
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            setBackgroundColor(ui.directoryRule)
        }, ui.px(446), maxOf(1, ui.px(1)), ui.gap(top))
    }
    space(if (newWedding) 1f else 2.25f)
    momentDivider(if (newWedding) 10 else 4)
    button("Momentele zilei", false) { momentsForm(data) }.apply {
        isEnabled = !locked
        topGap(0)
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        background = android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper))
        if (newWedding) {
            minHeight = ui.controlHeight(86)
            minimumHeight = minHeight
        }
        isSingleLine = false
        setPadding(0,ui.gap(6),0,ui.gap(6))
        decorate(this, R.drawable.event_entry_sunrise, if (newWedding) 64 else 48)
        val arrow = ui.inlineIcon(R.drawable.people_directory_next, 24).apply { setTint(ui.ink) }
        setCompoundDrawablesRelative(compoundDrawablesRelative[0],null,arrow,null)
        compoundDrawablePadding = ui.gap(16)
    }
    momentDivider(0)
    val chosen = data.choices.filterValues { it }.keys.filter { data.wedding || it in listOf("welcomeDinner", "brunch") }
    val summary = chosen.map { eventMomentLabels.getValue(it) } + data.custom
    if (summary.isNotEmpty()) text(summary.joinToString(" · ")).apply {
        if (newWedding) {
            topGap(10)
            weddingType(20, 450)
            setTextColor(ui.directoryMuted)
        }
    }
    fun submit(exit: Boolean) {
        when {
            data.title.isBlank() -> activity.editError(title, "Introdu titlul evenimentului.")
            data.date == null && !data.unknown -> {
                date.error = "Alege data sau bifează că nu o știi încă."
                date.requestFocusFromTouch()
            }
            data.alignment -> {
                val target = WorkspaceSummary.eventTypes.getValue(data.kind)
                val detail = "Configurarea va folosi tipul evenimentului din spațiu · $target." +
                    if (data.wedding) " Verifică partenerii și momentele zilei."
                    else " Numele și fotografiile partenerilor vor fi eliminate din configurare, iar cununiile și recepția vor fi dezactivate. Momentele personalizate se păstrează."
                confirm("Aliniezi tipul evenimentului?",detail,"Aliniază") { submitIdentity(data,exit) }
            }
            else -> submitIdentity(data, exit)
        }
    }
    space(if (newWedding) 1.25f else 3f)
    button(if (locked) "Reia salvarea" else "Continuă") { submit(false) }.apply {
        if (newWedding) {
            weddingType(26, 620)
            layoutParams.width = ui.px(450)
            topGap(if (summary.isEmpty()) 48 else 15)
            minHeight = ui.controlHeight(67)
            minimumHeight = minHeight
            isSingleLine = false
        }
    }
    space(if (newWedding) 1.75f else 1.5f)
    saveAndClose = { submit(true) }
    if (locked || createdId != null) button("Verifică evenimentele", false) { leaveCreation() }
    ui.keepEditorVisible()
}

private fun WorkspaceFlow.momentsForm(data: EventEntryFields) {
    val edits = data.momentEdits ?: EventEntryFields.MomentEdits(
        data.choices.toMutableMap(), data.custom.joinToString("\n")
    ).also { data.momentEdits = it }
    page("Momentele zilei", back = { data.momentEdits = null; identityForm(data) })
    if (data.source != null) saveForm = { IdentityReturn(data) }
    for ((key, label) in eventMomentLabels) {
        if (!data.wedding && key !in listOf("welcomeDinner", "brunch")) continue
        check(label, edits.choices.getValue(key)).setOnCheckedChangeListener { _, checked ->
            edits.choices[key] = checked
        }
    }
    val extras = input("Alte momente, câte unul pe rând", edits.text,
        InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE, 2020)
    extras.record { edits.text = it }
    extras.setSingleLine(false)
    extras.minLines = 3
    extras.maxLines = 8
    button("Păstrează momentele") {
        val values = extras.text.lines().map { it.trim() }.filter { it.isNotEmpty() }
        when {
            values.size > 20 -> activity.editError(extras, "Adaugă cel mult 20 de momente.")
            values.any { it.length > 100 } -> activity.editError(extras, "Folosește cel mult 100 de caractere pe rând.")
            else -> {
                data.choices.putAll(edits.choices)
                data.momentEdits = null
                data.custom = values
                identityForm(data)
            }
        }
    }
}

private fun WorkspaceFlow.submitIdentity(data: EventEntryFields, exit: Boolean) {
    val creatingNew = data.workspaceId == null
    val user = access.identity.userId
    val payload = data.pending?.let { JSONObject(it) } ?: data.workspace()
    val changes = data.sections()
    if (creatingNew) {
        if (data.creation == null) data.creation = EventEntryIntent(activity,user,"/workspaces",payload)
        data.pending = payload.toString()
    }
    fun resetCreation(id: String?) {
        if (id != null) EventEntryIntent.finishCreation(activity,user,id)
        if (entryDraft.fresh === data || id != null && entryDraft.fresh.createdId == id)
            entryDraft.fresh = EventEntryFields()
    }
    request(call = {
        val id = data.workspaceId ?: data.createdId ?: run {
            val intent = requireNotNull(data.creation)
            val key = intent.key()
            val result = fetch("/workspaces", "POST", payload, key = key) as JSONObject
            val returned = result.getString("id")
            check(UUID.fromString(returned).toString() == returned)
            check(result.getString("eventType") == payload.getString("eventType"))
            intent.rememberCreation(user,returned,key)
            data.createdId = returned
            returned
        }
        // Never repeat creation after a confirmed POST, including after a validation error.
        saveEventIdentity(id, data.source, changes)
        id
    }, failure = { error ->
        val problem = error as? ApiError
        val status = problem?.status
        val id = data.workspaceId ?: data.createdId
        when {
            status == 403 || status == 404 -> {
                if (creatingNew) resetCreation(id)
                restricted()
            }
            status == 409 || status == 412 -> {
                if (creatingNew) identityForm(data)
                if (id == null && problem.code == "IDEMPOTENCY_CONFLICT") {
                    confirm("Verifici lista evenimentelor?",
                        "Serverul a asociat cererea cu alte date. Verifică lista înainte de a începe o nouă creare.",
                        "Vezi evenimentele") {
                        data.creation?.complete()
                        resetCreation(null)
                        refreshEvents()
                    }
                } else if (id == null) {
                    message("Cererea nu mai corespunde datelor inițiale. Verifică lista evenimentelor.")
                } else if (problem.code == "EVENT_TYPE_CHANGED") {
                    confirm("Tipul evenimentului s-a schimbat",
                        "Reîncarcă evenimentul pentru a verifica tipul și datele. Modificările locale nu au fost salvate.",
                        "Reîncarcă") {
                        resetCreation(id)
                        entryDraft.edit = null
                        created(id)
                    }
                } else request(call = {
                    (fetch("/workspaces/$id/onboarding") as JSONObject).also { check(it.planId("workspaceId") == id) }
                }) { latest ->
                    val name = latest.getJSONObject("couple").planString("title") ?: "Fără titlu"
                    val day = latest.getJSONObject("dateEvents").planString("date") ?: "Dată nestabilită"
                    confirm("Datele s-au schimbat", "Pe server\n$name · $day\n\nAi introdus\n" +
                        data.title + " · " + (changes.getJSONObject("dateEvents").optString("date")
                            .ifBlank { "Dată nestabilită" }) +
                        "\n\nDeschizi versiunea salvată? " + if (creatingNew)
                            "Anulează pentru a revedea datele introduse. Ele nu vor înlocui versiunea salvată."
                        else "Anulează pentru a păstra editarea.",
                        "Deschide") {
                        resetCreation(id)
                        entryDraft.edit = null
                        if (creatingNew) created(id)
                        else if (latest.planString("status") == "draft") eventIdentity(latest)
                        else onboarding()
                    }
                }
            }
            status == 400 || status == 422 -> {
                // A rejected PATCH leaves the workspace intact. Its original POST key
                // remains attached even if the user now changes title, date or organizer.
                data.pending = null
                if (creatingNew && id == null) {
                    data.creation?.complete()
                    data.creation = null
                }
                identityForm(data)
                message(requireNotNull(problem).explanation)
            }
            creatingNew -> {
                identityForm(data)
                message(if (status == 429) requireNotNull(problem).explanation
                    else "Nu am putut confirma salvarea. Reia salvarea pentru a verifica datele de pe server.")
            }
            else -> message(problem?.explanation ?: "Nu am putut confirma salvarea. La reluare verificăm mai întâi versiunea de pe server.")
        }
    }) { id ->
        resetCreation(id)
        if (!creatingNew) entryDraft.edit = null
        when {
            exit -> refreshEvents()
            creatingNew -> created(id)
            else -> onboarding()
        }
    }
}
