package ro.sarbato.mobile

import android.net.Uri
import android.view.View
import android.view.ViewGroup
import android.view.Gravity
import android.view.inputmethod.EditorInfo
import android.widget.*
import android.text.SpannableString
import android.text.Spanned
import android.text.style.ImageSpan
import android.graphics.Color
import android.content.res.ColorStateList
import android.graphics.drawable.InsetDrawable
import android.graphics.drawable.RippleDrawable
import org.json.JSONArray
import org.json.JSONObject

internal fun JSONObject.peopleItems(key: String = "items"): List<JSONObject> {
    val items = getJSONArray(key)
    return List(items.length()) { items.getJSONObject(it) }
}

internal fun JSONObject.personName() = listOf(optString("firstName"), optString("lastName")).joinToString(" ").trim()

/** Keep Android's checked state, padding and touch target for both spinner presentations. */
internal fun EntryUi.choiceAdapter(labels: List<String>, wrapChoices: Boolean = false,
                                   decorateSelection: TextView.() -> Unit = {}) =
    object : ArrayAdapter<String>(activity, android.R.layout.simple_spinner_dropdown_item, labels) {
        private fun format(view: View) = (view as TextView).apply {
            setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, fontSp(23))
            if (wrapChoices) {
                isSingleLine = false
                ellipsize = null
                // Allow a long name and email to break at the space between them.
                breakStrategy = android.text.Layout.BREAK_STRATEGY_BALANCED
                minHeight = minTouch
                layoutParams?.height = ViewGroup.LayoutParams.WRAP_CONTENT
            }
        }

        override fun getView(position: Int, convertView: View?, parent: ViewGroup): View =
            format(super.getView(position, convertView, parent)).apply(decorateSelection)

        override fun getDropDownView(position: Int, convertView: View?, parent: ViewGroup): View =
            format(super.getDropDownView(position, convertView, parent)).apply {
                if (wrapChoices && dark) {
                    setTextColor(ink)
                    (this as? CheckedTextView)?.checkMarkTintList = ColorStateList.valueOf(brandColor)
                    background = android.graphics.drawable.StateListDrawable().apply {
                        for (state in intArrayOf(android.R.attr.state_checked, android.R.attr.state_pressed,
                            android.R.attr.state_focused, android.R.attr.state_selected)) {
                            addState(intArrayOf(state), box(directoryTint, radius = 0))
                        }
                        addState(intArrayOf(), box(paper, radius = 0))
                    }
                }
            }
    }

internal fun WorkspaceFlow.peopleChoice(title: String, labels: List<String>, index: Int = 0): Spinner {
    val caption = text(title, true)
    return Spinner(activity).apply {
        id = View.generateViewId()
        caption.labelFor = id
        adapter = ui.choiceAdapter(labels)
        setSelection(index.coerceAtLeast(0))
        minimumHeight = ui.minTouch
        background = ui.formOutline()
        add(this, 6)
    }
}

internal fun WorkspaceFlow.peopleCan(permission: String) = event.status == "active" && permission in event.capabilities

internal fun WorkspaceFlow.people() {
    if ("guest.read" !in event.capabilities) restricted() else peopleList()
}

private val filters = linkedMapOf("" to "Toate persoanele", "rsvpStatus=confirmed" to "Participă",
    "rsvpStatus=declined" to "Nu participă", "rsvpStatus=no_response" to "Fără răspuns",
    "rsvpStatus=unsure" to "Nehotărâți", "child=true" to "Copii",
    "transportRequired=true" to "Au nevoie de transport", "accommodationRequired=true" to "Au nevoie de cazare",
    "child=false" to "Adulți", "plusOne=true" to "Însoțitori", "menuStatus=complete" to "Cu meniu",
    "menuStatus=incomplete" to "Fără meniu", "sort=first_name" to "Sortează după prenume",
    "sort=created_at" to "Adăugați recent")

internal fun attendanceLabel(value: String) = when (value.lowercase()) {
    "confirmed" -> "Participă"
    "declined" -> "Nu participă"
    "unsure" -> "Nehotărât"
    "mixed" -> "Răspunsuri diferite"
    "incomplete" -> "Răspuns incomplet"
    else -> "Fără răspuns"
}

private fun WorkspaceFlow.peopleList(query: String = "", filter: String = "", cursor: String? = null,
                                     selected: MutableMap<String, SelectedGuest>? = null) {
    val params = listOfNotNull(query.takeIf(String::isNotEmpty)?.let { "search=" + Uri.encode(it) },
        filter.takeIf(String::isNotEmpty), cursor?.let { "cursor=" + Uri.encode(it) })
    val endpoint = path("/guests") + if (params.isEmpty()) "" else "?" + params.joinToString("&")
    request(call = { fetch(endpoint) as JSONObject }) { result ->
        val summary = result.getJSONObject("summary")
        val count = summary.getInt("totalGuests")
        if (count == 0) {
            val title = if (peopleFamily) "Invitați" else "Participanți"
            directoryHeader(title, peopleFamily, empty = true)
            val compact = ui.height < ui.px(940) || activity.resources.configuration.fontScale > 1.15f
            val wide = !compact && ui.height >= ui.px(1020)
            // Share only surplus space. Keep the first action in view at large font sizes.
            if (!compact) peopleStretch(if (wide) .10f else 1f)
            if (!compact || ui.height >= ui.px(770)) {
                // Include the artwork's own margins when aligning it with the list.
                val artWidth = if (wide) ui.px(474) else ui.gap(464)
                val artHeight = if (wide) artWidth * 240 / 464 else ui.gap(if (compact) 126 else 232)
                ui.add(ui.art(R.drawable.people_empty), artWidth, artHeight, ui.px(if (wide) 2 else 10))
            }
            // Keep the prompt near the illustration. Leave spare height after
            // the actions when a member cannot import a second list.
            if (!compact && !wide) peopleStretch()
            add(ui.text(if (peopleFamily) "Pe cine inviți?" else "Cine participă?", 44, 760, true), 10)
            val prompt = when {
                peopleCan("guest.write") -> if (peopleFamily) "Adaugă o persoană sau o familie." else "Adaugă o persoană sau un grup."
                peopleCan("guest.import") -> "Poți importa persoanele dintr-un fișier."
                else -> "Lista este goală. Ai acces doar la vizualizare."
            }
            add(ui.text(prompt, 22), 6)
            if (!compact) peopleStretch(if (wide) 1.18f else 1f)
            if (peopleCan("guest.write")) button(if (peopleFamily) "Adaugă primul invitat" else "Adaugă primul participant") { newGroup() }
            if (peopleCan("guest.import")) importActions()
            if (summary.optInt("totalHouseholds") > 0 && peopleFamily && "invitation.read" in event.capabilities)
                button("Grupuri", false) { groups() }
            if (!compact) peopleStretch(if (wide) 1.8f else 1f)
            directoryNavigation(title)
        } else directory(result, count, query, filter, cursor, selected)
    }
}

internal fun WorkspaceFlow.groups(query: String = "", cursor: String? = null, move: List<SelectedGuest>? = null,
                                  returnTo: (() -> Unit)? = null) {
    val origin = move?.map { it.household }?.distinct()?.singleOrNull()
    val endpoint = path("/households?search=" + Uri.encode(query)) + (cursor?.let { "&cursor=" + Uri.encode(it) } ?: "")
    request(call = { fetch(endpoint) as JSONObject }) { result ->
        sectionPage(if (move == null) "Grupuri" else "Mută în grup", returnTo ?: { people() })
        if (move != null) text("Persoane selectate · ${move.size}", true)
        val search = input("Caută un grup", query)
        fun find() = groups(search.clean(), move = move, returnTo = returnTo)
        search.isSingleLine = true
        search.imeOptions = EditorInfo.IME_ACTION_SEARCH
        search.setOnEditorActionListener { _, action, _ ->
            if (action == EditorInfo.IME_ACTION_SEARCH) { find(); true } else false
        }
        button("Caută", false) { find() }
        val items = result.peopleItems()
        if (items.isEmpty()) text("Niciun grup găsit.")
        val choices = RadioGroup(activity)
        val destinations = mutableMapOf<Int, JSONObject>()
        for (row in items) {
            val name = row.getString("name")
            val id = row.getString("id")
            if (move == null) peopleRow(name, "Persoane · " + row.getInt("guestsCount"), true) { household(id) }
            else {
                val option = RadioButton(activity).apply {
                    this.id = View.generateViewId()
                    ui.style(this, 24, 510, false, INK)
                    isEnabled = row.planId() != origin
                    text = if (isEnabled) name else "$name · Grup actual"
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    minHeight = ui.controlHeight(78)
                    buttonTintList = ColorStateList.valueOf(ui.brandColor)
                    setPaddingRelative(ui.gap(16), 0, 0, 0)
                }
                destinations[option.id] = row
                choices.addView(option, -1, -2)
            }
        }
        if (move != null) add(choices, 6)
        result.planString("nextCursor")?.let { next ->
            button("Pagina următoare", false) { groups(query, next, move, returnTo) }
        }
        if (peopleCan("guest.write")) button("Grup nou", move == null) { newGroup(move) }
        if (move != null && items.any { it.planId() != origin }) {
            peopleStretch()
            button("Mută") {
                val target = destinations[choices.checkedRadioButtonId] ?: return@button message("Alege grupul de destinație.")
                moveGuests(move, target)
            }
        }
    }
}

private fun WorkspaceFlow.moveGuests(selected: List<SelectedGuest>, target: JSONObject) {
    val id = target.planId()
    val name = target.getString("name")
    confirm("Mută în grup", "Persoane selectate · " + selected.size + "\nDestinație · " + name +
        "\nLinkurile de acces individuale existente pot fi revocate.", "Mută") {
        val intent = EventEntryIntent(activity, access.identity.userId, path("/guest-bulk-commands"), selected.moveCommand(id))
        request(call = {
            transferParticipants(event.id, selected, target, intent.pending(), intent::key)
        }, failure = { error ->
            when {
                error is ApiError && error.status == 403 -> restricted()
                error is SelectionChanged || error is ApiError && error.status in listOf(404, 409, 412) -> selectionChanged()
                error is ApiError -> message(error.explanation)
                else -> message("Nu am putut confirma mutarea. Verifică grupul înainte de a încerca din nou.")
            }
        }) {
            intent.complete()
            household(id)
        }
    }
}

internal fun String.directoryInitials() = trim().split(Regex("\\s+")).filter { it.isNotBlank() }.let { names ->
    if (names.isEmpty()) "?" else listOfNotNull(names.first(), names.last().takeIf { names.size > 1 })
        .joinToString("") { it.substring(0, it.offsetByCodePoints(0, 1)) }.uppercase(planRo)
}

internal val EntryUi.directoryTint get() = if (dark) 0xff4b334a.toInt() else 0xffe6d5e4.toInt()
internal val EntryUi.directoryMuted get() = if (dark) 0xffcbbdcd.toInt() else 0xff615163.toInt()
internal val EntryUi.directoryRule get() = if (dark) 0xff493d4a.toInt() else 0xffded8db.toInt()

private fun WorkspaceFlow.directoryRow() = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
private fun LinearLayout.flex(child: View, weight: Float = 1f) =
    addView(child, LinearLayout.LayoutParams(0, -2, weight))

private fun WorkspaceFlow.directoryIcon(icon: Int, size: Int, tint: Int = ui.ink) =
    requireNotNull(activity.getDrawable(icon)).mutate().apply {
        setTint(tint)
        setBounds(0, 0, ui.iconPx(size), ui.iconPx(size))
    }

private fun WorkspaceFlow.directoryAction(label: String, onClick: () -> Unit) =
    ui.action(label, false, click = onClick).apply {
        minWidth = 0
        minimumWidth = 0
        minHeight = ui.minTouch
        minimumHeight = minHeight
        background = RippleDrawable(ColorStateList.valueOf(0x22481138), null, ui.box(Color.WHITE))
        setTextColor(ui.ink)
    }

private fun WorkspaceFlow.directoryIconButton(label: String, icon: Int, size: Int, onClick: () -> Unit) =
    ImageButton(activity).apply {
        setImageResource(icon)
        setColorFilter(ui.ink)
        contentDescription = label
        minimumHeight = ui.minTouch
        minimumWidth = ui.minTouch
        background = RippleDrawable(ColorStateList.valueOf(0x22481138), null, ui.box(Color.WHITE))
        ui.fitIcon(this, size)
        setOnClickListener { onClick() }
    }

// Only the decorative initials shrink. The name and the whole row remain accessible.
internal fun TextView.fitInitials(diameter: Int) {
    maxLines = 1
    val width = paint.measureText(text.toString()).coerceAtLeast(1f)
    val scale = minOf(1f, diameter * .74f / width, diameter * .74f / lineHeight.coerceAtLeast(1))
    setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, textSize * scale)
}

internal fun WorkspaceFlow.directoryAvatar(name: String, size: Int = 62, green: Boolean = false): TextView =
    personAvatar(name, size, green).apply {
        val diameter = ui.gap(size)
        fitInitials(diameter)
        layoutParams = LinearLayout.LayoutParams(diameter, diameter)
    }

private class DirectoryHeader(val heading: View, val logistics: View?)

private fun WorkspaceFlow.directoryHeader(title: String, family: Boolean, empty: Boolean = false,
                                          replies: Boolean = false): DirectoryHeader? {
    beginPage(title) { if (replies) people() else home() }
    val top = directoryRow()
    top.addView(ui.art(R.drawable.sarbato_wordmark, "Sarbato").apply {
        isFocusable = true
        contentDescription = "Acasă · ${event.title}"
        setOnClickListener { home() }
    }, ui.gap(144), ui.controlHeight(68))
    // ScrollView.fillViewport remeasures short pages with a bounded height. A plain View
    // using WRAP_CONTENT would then stretch the toolbar to the full screen.
    top.addView(View(activity), LinearLayout.LayoutParams(0, 1, 1f))
    top.addView(directoryIconButton("Notificări", R.drawable.workspace_bell, 36) { notifications(origin = InboxOrigin.PEOPLE) }.apply {
        setColorFilter(ui.brandColor)
    }, ui.minTouch, ui.minTouch)
    val profile = directoryAction(access.identity.name.ifBlank { access.identity.email }.directoryInitials()) { accountSettings() }.apply {
        contentDescription = "Setări și cont · ${access.identity.name}"
        val diameter = ui.iconPx(70)
        background = InsetDrawable(ui.box(ui.directoryTint, radius = 48), (ui.minTouch - diameter) / 2)
        setPadding(0, 0, 0, 0)
        setTextColor(ui.brandColor)
        fitInitials(diameter)
    }
    val avatarSize = ui.minTouch
    top.addView(profile, avatarSize, avatarSize)
    add(top, 12)

    val roomy = empty && ui.height >= ui.px(1000) && activity.resources.configuration.fontScale <= 1.15f
    val tallList = roomy && !replies && ui.height >= ui.px(1020)
    if (empty) {
        if (roomy && !replies) peopleStretch(if (tallList) .6f else 1f)
        add(ui.text(event.title, 49, 770, true).apply { gravity = Gravity.START }, if (roomy) 54 else 24)
        eventMetadata("Data nu e stabilită")
        if (tallList) peopleStretch(.4f)
        // Move part of the gap above the envelopes into the event header.
        val beforeRule = when {
            tallList -> ui.px(42)
            roomy -> ui.gap(34)
            else -> ui.gap(6)
        }
        ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) }, ui.px(440),
            maxOf(1, ui.px(1)), beforeRule)
    }
    val heading = directoryRow()
    heading.flex(ui.text(title, if (empty) 51 else 59, 785, true).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        if (!empty) minHeight = ui.gap(76)
        isAccessibilityHeading = true
    })
    if (peopleCan("guest.write")) {
        val label = "Adaugă persoană sau grup"
        val outlined = empty && !replies
        val plus = directoryIcon(R.drawable.people_directory_plus, if (outlined) 26 else 32,
            if (outlined) ui.brandColor else ui.paper)
        val side = ui.gap(when {
            outlined -> 43
            replies -> 50
            else -> 61
        }).coerceAtMost(ui.minTouch)
        val addButton = ui.action(label) { newGroup() }.apply {
            // Keep the native button label for assistive technology while drawing the compact plus.
            text = SpannableString(label).apply {
                setSpan(ImageSpan(plus, android.text.style.DynamicDrawableSpan.ALIGN_CENTER), 0, length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            }
            contentDescription = label
            minWidth = 0
            minimumWidth = 0
            minHeight = ui.minTouch
            minimumHeight = minHeight
            val surface = if (outlined) ui.box(ui.paper, ui.brandColor, radius = 48)
                else ui.box(PLUM, radius = 12)
            // Align the artwork with the populated list while keeping the full touch target.
            val inset = (ui.minTouch - side) / 2
            val shift = if (empty || replies) 0 else inset
            background = InsetDrawable(RippleDrawable(ColorStateList.valueOf(0x337f627b), surface, null),
                inset + shift, inset, inset - shift, inset)
            setPadding(2 * shift, 0, 0, 0)
        }
        heading.addView(addButton, ui.minTouch, ui.minTouch)
    }
    // Keep the compact spacing even when the plus needs a taller touch target.
    val extra = if (peopleCan("guest.write")) (ui.minTouch - ui.gap(76)).coerceAtLeast(0) else 0
    ui.add(heading, ui.px(444), top = if (empty) ui.gap(17) else (ui.gap(24) - extra / 2).coerceAtLeast(0))
    val tabs = directoryRow()
    val inviteTab = family && "invitation.read" in event.capabilities
    val labels = buildList {
        add("Persoane")
        add(if (inviteTab) "Invitație" else "Grupuri")
        if ("rsvp.read" in event.capabilities) add("Confirmări")
    }
    val gutter = if (empty && !replies) ui.gap(4) else 0
    // Keep the list and the replies on one line when both fit at the
    // standard segment size. Preserve system text scaling in either layout.
    val regular = if (empty) null else ui.segmentWidths(labels) { 24 }
    val labelSize = if (regular != null) 24 else 21
    val widths = regular ?: ui.segmentWidths(labels, gutter) { labelSize }
    val stacked = widths == null
    if (stacked) tabs.orientation = LinearLayout.VERTICAL
    val sharedOutline = replies && !stacked
    val segmentInset = if (sharedOutline)
        (ui.minTouch - maxOf(ui.gap(48), ui.text("", 21, 700).lineHeight + ui.gap(8))).coerceAtLeast(0) / 2
        else 0
    if (sharedOutline) {
        tabs.background = InsetDrawable(ui.box(ui.paper, ui.directoryRule, 12), 0, segmentInset, 0, segmentInset)
        tabs.setPadding(0, 0, 0, 0)
    }
    fun tab(index: Int, current: Boolean = false, go: () -> Unit) {
        val block = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        block.addView(directoryAction(labels[index], go).apply {
            if (empty) {
                if (replies) ui.style(this, 21, if (current) 700 else 500, false, ui.ink)
                else ui.style(this, 21, 570, false, if (current) PAPER else INK)
                val surface = when {
                    sharedOutline -> ui.box(if (current) ui.directoryTint else Color.TRANSPARENT, radius = 12)
                    replies -> ui.box(if (current) ui.directoryTint else ui.paper, ui.directoryRule, 12)
                    else -> ui.box(if (current) PLUM else ui.directoryTint, radius = 16)
                }
                val inset = when {
                    sharedOutline -> segmentInset
                    stacked -> 0
                    else -> (ui.minTouch - maxOf(ui.gap(48), lineHeight + ui.gap(8))).coerceAtLeast(0) / 2
                }
                val edge = if (sharedOutline && current) ui.gap(3) else 0
                background = InsetDrawable(RippleDrawable(ColorStateList.valueOf(0x22481138), surface,
                    ui.box(Color.WHITE, radius = 12)), edge, inset + edge, edge, inset + edge)
                setPadding(0, 0, 0, 0)
                minHeight = ui.minTouch
                minimumHeight = ui.minTouch
            } else {
                ui.style(this, labelSize, if (current) 710 else 520, false, if (current) ui.ink else ui.directoryMuted)
                setPadding(0, paddingTop, 0, paddingBottom)
            }
            isSingleLine = false
            isSelected = current
        }, -1, -2)
        if (empty) block.setPadding(gutter, 0, gutter, if (stacked) gutter else 0)
        else block.addView(View(activity).apply {
            if (current) background = InsetDrawable(ui.box(0xffef6455.toInt(), radius = 4),
                ui.gap(6), 0, ui.gap(6), 0)
        }, -1, ui.gap(5))
        if (widths == null) tabs.addView(block, -1, -2)
        else tabs.addView(block, LinearLayout.LayoutParams(widths[index], -2, 1f))
    }
    tab(0, !replies) { people() }
    tab(1) { if (inviteTab) distribution() else groups() }
    if (labels.size == 3) tab(2, replies) { peopleReplies() }
    add(tabs, if (tallList) 17 else 5)
    if (empty) return null
    directoryDivider()
    val options = listOf("seating.read" to "Mese", "menu.read" to "meniuri", "transport.read" to "transport")
        .filter { it.first in event.capabilities }.map { it.second }
    val logisticsRow = if (options.isNotEmpty()) {
        val text = (if (options.size == 3) "Mese, meniuri și transport" else options.joinToString(" și "))
            .replaceFirstChar { it.uppercase() }
        val action = directoryAction(text) { logistics() }.apply {
            ui.style(this, 22, 510, false, ui.ink)
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            minHeight = ui.controlHeight(78)
            isSingleLine = false
            compoundDrawablePadding = ui.gap(25)
            setPadding(ui.gap(10), 0, 0, 0)
            setCompoundDrawablesRelative(directoryIcon(R.drawable.people_directory_chair, 34), null,
                directoryIcon(R.drawable.people_directory_next, 22), null)
        }
        add(action, 0)
        directoryDivider()
        action
    } else null
    return DirectoryHeader(heading, logisticsRow)
}

internal fun WorkspaceFlow.directoryDivider() {
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) }, ui.px(440), maxOf(1, ui.px(1)))
}

internal data class DirectorySearch(val row: LinearLayout, val field: EditText, val inset: Int)

internal fun WorkspaceFlow.directorySearch(prompt: String, query: String, limit: Int = 160, fieldHeight: Int = 56,
                                           find: (String) -> Unit): DirectorySearch {
    val submit = guardedSearch(find)
    val field = EditText(activity).apply {
        ui.style(this, 22, 460, false, ui.ink)
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        hint = prompt
        setHintTextColor(ui.directoryMuted)
        isSingleLine = true
        isSaveEnabled = false
        this.filters = arrayOf(android.text.InputFilter.LengthFilter(limit))
        setText(query)
        setSelection(length())
        minHeight = ui.controlHeight(56)
        background = null
        imeOptions = EditorInfo.IME_ACTION_SEARCH
        setOnEditorActionListener { _, action, _ ->
            if (action == EditorInfo.IME_ACTION_SEARCH) {
                submit(text.toString().trim())
                true
            } else false
        }
    }
    val inset = (ui.minTouch - maxOf(ui.gap(fieldHeight), field.lineHeight + ui.gap(6))).coerceAtLeast(0) / 2
    val search = directoryRow().apply {
        val surface = ui.box(if (ui.dark) 0xff241d25.toInt() else 0xfff0edea.toInt(), radius = 12)
        surface.setStroke(maxOf(1, ui.px(1)), ui.directoryRule)
        background = InsetDrawable(surface, 0, inset, 0, inset)
        setPadding(0, 0, 0, 0)
        addView(directoryIconButton("Caută", R.drawable.people_directory_search, 29) {
            submit(field.clean())
        }, ui.minTouch, ui.minTouch)
        flex(field)
    }
    return DirectorySearch(search, field, inset)
}

private fun WorkspaceFlow.directory(result: JSONObject, count: Int, query: String, filter: String, cursor: String?,
                                    selected: MutableMap<String, SelectedGuest>?) {
    val family = event.eventType in setOf("wedding", "baptism")
    val title = if (family) "Invitați" else "Participanți"
    val header = if (selected == null) directoryHeader(title, family) else null
    val updateSelection = selected?.let { selection ->
        sectionPage(title, { peopleList(query, filter, cursor) })
        selectionActions(selection) { peopleList(query, filter, cursor) }
    }
    val muted = ui.directoryMuted
    val bar = directoryRow()
    val (search, field, inset) = directorySearch("Caută în listă", query, 180) {
        peopleList(it, filter, selected = selected)
    }
    bar.flex(search)
    bar.addView(View(activity), ui.gap(8), 1)
    val trigger = directoryIconButton("Filtrează și gestionează lista", R.drawable.people_directory_filter, 29) {}
    val shift = if (selected == null) inset else 0
    trigger.background = InsetDrawable(ui.box(if (filter.isNotEmpty()) ui.brandColor else ui.directoryTint,
        radius = 12), inset + shift, inset, inset - shift, inset)
    ui.fitIcon(trigger, 29)
    trigger.setPadding(trigger.paddingLeft + shift, trigger.paddingTop, trigger.paddingRight - shift, trigger.paddingBottom)
    if (filter.isNotEmpty()) trigger.setColorFilter(ui.paper)
    trigger.setOnClickListener {
        PopupMenu(activity, trigger).apply {
            val allowed = filters.filterKeys { key ->
                when {
                    key.startsWith("rsvpStatus") -> "rsvp.read" in event.capabilities
                    key.startsWith("menuStatus") -> "menu.read" in event.capabilities
                    key.startsWith("transportRequired") -> "transport.read" in event.capabilities
                    key.startsWith("accommodationRequired") -> "accommodation.read" in event.capabilities
                    else -> true
                }
            }
            for ((key, label) in allowed) menu.add(1, View.generateViewId(), 0, label).apply {
                isCheckable = true
                isChecked = key == filter
                setOnMenuItemClickListener { peopleList(field.clean(), key, selected = selected); true }
            }
            menu.add("Filtrează după etichetă").setOnMenuItemClickListener {
                peopleTagFilter({ peopleList(query, filter, cursor, selected) }) { tag ->
                    peopleList(field.clean(), "tag=" + Uri.encode(tag), selected = selected)
                }
                true
            }
            if (selected == null) {
                menu.add("Rezumatul listei").setOnMenuItemClickListener {
                    peopleSummary(result.getJSONObject("summary")) { peopleList(query, filter, cursor) }
                    true
                }
                menu.add("Grupuri").setOnMenuItemClickListener { groups(); true }
                if ("seating.read" in event.capabilities) menu.add("Mese").setOnMenuItemClickListener { peopleTables(); true }
                if (peopleCan("guest.export")) menu.add("Exportă lista completă").setOnMenuItemClickListener {
                    exportPeople(null) { peopleList(query, filter, cursor) }
                    true
                }
                if (peopleCan("guest.write") || peopleCan("guest.export")) menu.add("Selectează persoane").setOnMenuItemClickListener {
                    peopleList(query, filter, cursor, linkedMapOf())
                    true
                }
                if (peopleCan("guest.import")) menu.add("Importă lista").setOnMenuItemClickListener {
                    importPage()
                    true
                }
            }
            show()
        }
    }
    bar.addView(trigger, ui.minTouch, ui.minTouch)
    add(bar, 23)
    val number = when {
        count == 1 -> "O persoană"
        count % 100 in 1..19 -> "$count persoane"
        else -> "$count de persoane"
    }
    val summary = if (filter.isEmpty() && query.isEmpty()) number else
        listOfNotNull("$number în total", (filters[filter] ?: "Etichetă selectată").takeIf { filter.isNotEmpty() }).joinToString(" · ")
    val countLabel = ui.text(summary, 22, 520).apply { gravity = Gravity.START; setTextColor(muted) }
    add(countLabel, 19)
    val guests = result.peopleItems()
    if (guests.isEmpty()) {
        text("Nu am găsit persoane pentru această căutare.")
        button("Șterge filtrele", false) { peopleList(selected = selected) }
    }
    for ((index, guest) in guests.withIndex()) {
        if (index > 0) {
            val indent = ui.gap(20)
            ui.add(View(activity).apply {
                setBackgroundColor(ui.directoryRule)
                translationX = indent / 2f
            }, ui.px(440) - indent, maxOf(1, ui.px(1)))
        }
        directoryGuest(guest, index == 0, selected, updateSelection)
    }
    result.planString("nextCursor")?.let { next ->
        button("Pagina următoare", false) { peopleList(query, filter, next, selected) }
    }
    if (cursor != null) button("Prima pagină", false) { peopleList(query, filter, selected = selected) }
    if (header != null) {
        directoryNavigation(title)
        if (guests.isNotEmpty() && navigation != null) fitDirectoryHeader(header, bar, countLabel, guests.size)
    }
}

private fun WorkspaceFlow.fitDirectoryHeader(header: DirectoryHeader, search: View, count: View, rows: Int) {
    val root = ui.scroll.parent as ViewGroup
    val viewport = root.height - root.paddingTop - root.paddingBottom -
        (ui.scroll.layoutParams as ViewGroup.MarginLayoutParams).bottomMargin
    if (rows * ui.controlHeight(88) >= viewport) return
    // Measure wrapped names, pagination and bottom padding before spending any spare space.
    ui.content.measure(View.MeasureSpec.makeMeasureSpec(ui.width, View.MeasureSpec.EXACTLY),
        View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED))
    var remaining = viewport - ui.content.measuredHeight
    fun space(view: View, above: Int, below: Int = 0) {
        val extra = minOf(above + below, remaining)
        if (extra <= 0) return
        val params = view.layoutParams as LinearLayout.LayoutParams
        val top = minOf(above, extra)
        params.topMargin += top
        params.bottomMargin += extra - top
        view.layoutParams = params
        remaining -= extra
    }
    if (ui.height >= ui.px(1020) && activity.resources.configuration.fontScale <= 1.15f) {
        // Keep the search close to its divider and the first person clear of the total.
        space(header.heading, ui.px(40), ui.px(10))
        header.logistics?.let { space(it, ui.px(10), ui.px(10)) }
        space(search, ui.px(6))
        space(count, ui.px(9), ui.px(21))
    } else space(header.heading, minOf(ui.px(24), ui.gap(34)))
}

private fun WorkspaceFlow.directoryGuest(guest: JSONObject, first: Boolean, selected: MutableMap<String, SelectedGuest>?, update: (() -> Unit)?) {
    val name = guest.personName()
    val container = directoryRow().apply {
        minimumHeight = ui.controlHeight(88)
        isFocusable = true
        foreground = RippleDrawable(ColorStateList.valueOf(0x22481138), null, ui.box(Color.WHITE))
        setOnClickListener { participant(guest.getString("id")) }
    }
    val status = guest.planString("rsvpStatus")?.takeIf { "rsvp.read" in event.capabilities }
    val confirmed = status.equals("confirmed", ignoreCase = true)
    val color = if (ui.dark) 0xff9edb9a.toInt() else 0xff166512.toInt()
    if (selected != null) {
        val key = guest.planId()
        val toggle = activity.check("").apply {
            isChecked = key in selected
            contentDescription = name
            setOnCheckedChangeListener { field, checked ->
                if (checked && selected.size >= 500) {
                    field.isChecked = false
                    message("Poți selecta cel mult 500 de persoane.")
                } else if (checked) selected[key] = guest.selectedGuest() else selected.remove(key)
                update?.invoke()
            }
        }
        container.addView(toggle, ui.minTouch, ui.minTouch)
        container.setOnClickListener { toggle.performClick() }
    }
    container.addView(directoryAvatar(name, green = confirmed))
    container.addView(View(activity), ui.gap(24), 1)
    val info = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(0, ui.gap(10), 0, ui.gap(10))
    }
    info.addView(ui.text(name, 25, 690).apply { gravity = Gravity.START })
    val detail = listOfNotNull(guest.planString("householdName")?.takeUnless { it.equals(name, true) },
        guest.planString("menuName")?.takeIf { "menu.read" in event.capabilities },
        guest.peopleItems("tags").joinToString(", ") { it.getString("name") }.takeIf { it.isNotBlank() })
    val attendance = if (confirmed) "Confirmat ✓" else if ("rsvp.read" in event.capabilities)
        attendanceLabel(status.orEmpty()) else ""
    val details = (detail + attendance).filter { it.isNotEmpty() }.joinToString(" · ")
    if (details.isNotEmpty()) info.addView(ui.text(details, 20, 480).apply {
        gravity = Gravity.START
        setPadding(0, ui.gap(4), 0, 0)
        setTextColor(ui.directoryMuted)
        if (confirmed) text = SpannableString(details).apply {
            setSpan(android.text.style.ForegroundColorSpan(color), length - attendance.length, length,
                Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        }
    })
    container.flex(info)
    if (selected == null) container.addView(ImageView(activity).apply {
        setImageResource(R.drawable.people_directory_next)
        setColorFilter(ui.ink)
        ui.fitIcon(this, 22, ui.px(22))
    }, ui.px(22), ui.px(22))
    add(container, if (first) 10 else 0)
}

internal fun WorkspaceFlow.directoryNavigation(title: String) {
    if (eventTabs(title)) return
    ui.content.addView(View(activity), LinearLayout.LayoutParams(1, 0, 1f))
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) }, ui.width, maxOf(1, ui.px(1)), ui.px(4))
    // At large font sizes the destinations scroll with the directory. Give
    // longer labels their measured width and wrap between buttons, not letters.
    val destinations = mutableListOf<android.widget.Button>()
    fun destination(label: String, icon: Int, active: Boolean = false, go: () -> Unit) {
        val tab = directoryAction(label, go).apply {
            val tint = if (active) ui.brandColor else ui.ink
            ui.style(this, if (label.length > 10) 16 else 18, if (active) 710 else 510, false, tint)
            setPadding(ui.gap(4), ui.gap(12), ui.gap(4), ui.gap(10))
            isSelected = active
            isSingleLine = false
            setCompoundDrawablesRelative(null, directoryIcon(icon, 40, tint), null, null)
            compoundDrawablePadding = ui.gap(6)
            minWidth = ui.minTouch
            minimumWidth = ui.minTouch
        }
        destinations.add(tab)
    }
    destination("Acasă", R.drawable.people_directory_home) { home() }
    if ("timeline.read" in event.capabilities) destination("Plan", R.drawable.nav_plan) { plan() }
    else if ("task.read" in event.capabilities) destination("Sarcini", R.drawable.people_directory_plan) { tasks() }
    destination(title, R.drawable.people_directory_guests, true) { people() }
    if ("budget.read" in event.capabilities) destination("Buget", R.drawable.people_directory_budget) { budget() }
    destination("Mai mult", R.drawable.nav_more) { more() }
    val width = ui.px(480)
    val widths = destinations.associateWith { tab ->
        maxOf(ui.minTouch, kotlin.math.ceil(tab.paint.measureText(tab.text.toString())).toInt() +
            tab.paddingLeft + tab.paddingRight)
    }
    val columns = (destinations.size downTo 1).first { count ->
        count == 1 || destinations.chunked(count).all { row -> row.sumOf { widths.getValue(it) } <= width }
    }
    for (group in destinations.chunked(columns)) {
        val bar = directoryRow()
        group.forEach { tab -> bar.addView(tab, LinearLayout.LayoutParams(
            minOf(width, widths.getValue(tab)), -2, 1f)) }
        ui.add(bar, width)
    }
}

private fun WorkspaceFlow.selectionActions(selected: MutableMap<String, SelectedGuest>, cancel: () -> Unit): () -> Unit {
    val toolbar = directoryRow()
    val count = ui.text("", 23, 670).apply { gravity = Gravity.START }
    toolbar.flex(count)
    toolbar.addView(directoryAction("Anulează", cancel))
    add(toolbar)
    val actions = directoryRow()
    fun selectedIds(run: (List<String>) -> Unit) {
        if (selected.isEmpty()) message("Selectează cel puțin o persoană.")
        else run(selected.keys.toList())
    }
    val move = ui.action("Mută în grup") {
        selectedIds { groups(move = selected.values.toList(), returnTo = { peopleList(selected = selected) }) }
    }
    val writable = peopleCan("guest.write")
    if (writable) actions.flex(move, 1.25f)
    val options = directoryAction("Acțiuni") {}
    options.setOnClickListener {
        selectedIds { ids ->
            PopupMenu(activity, options).apply {
                if (peopleCan("guest.export")) menu.add("Exportă selecția").setOnMenuItemClickListener {
                    exportPeople(ids) { peopleList(selected = selected) }
                    true
                }
                if (writable) menu.add("Etichete").setOnMenuItemClickListener { peopleTags(ids) { peopleList(selected = selected) }; true }
                if (writable && peopleCan("invitation.manage_recipients")) menu.add("Pregătește destinatarii").setOnMenuItemClickListener {
                    prepareGuestAction(ids, "CREATE_INVITATION_RECIPIENTS")
                    true
                }
                if (writable && peopleCan("campaign.write") && "campaign.read" in event.capabilities) {
                    menu.add("Adaugă în campanie").setOnMenuItemClickListener {
                        guestCampaigns(ids) { peopleList(selected = selected) }
                        true
                    }
                    if (peopleCan("campaign.send")) menu.add("Pregătește reamintirea RSVP").setOnMenuItemClickListener {
                        prepareGuestAction(ids, "SEND_RSVP_REMINDER")
                        true
                    }
                }
                if (writable && peopleCan("guest.archive")) menu.add("Arhivează selecția").setOnMenuItemClickListener {
                    confirm("Arhivezi selecția?", "Persoane scoase din lista activă · ${ids.size}", "Arhivează") {
                        val route = path("/guest-bulk-commands")
                        val data = body("command" to "ARCHIVE", "guestIds" to JSONArray(ids))
                        val intent = EventEntryIntent(activity, access.identity.userId, route, data)
                        request(call = {
                            val result = fetch(route, "POST", data, key = intent.key()) as JSONObject
                            require(result.getInt("affected") == ids.size)
                            intent.complete()
                        }) { people() }
                    }
                    true
                }
                show()
            }
        }
    }
    actions.flex(options)
    add(actions, 6)
    fun update() {
        count.text = if (selected.size == 1) "O persoană selectată" else "${selected.size} persoane selectate"
        for (control in listOf(move, options)) {
            control.isEnabled = selected.isNotEmpty()
            control.alpha = if (control.isEnabled) 1f else .55f
        }
    }
    update()
    return ::update
}

internal fun WorkspaceFlow.replyOverview(summary: JSONObject, title: String) {
    directoryHeader(title, peopleFamily, empty = true, replies = true)
    val total = summary.getInt("totalGuests")
    val counts = listOf("confirmed", "noResponse", "declined", "unsure", "mixed", "incomplete")
        .map { summary.getInt(it) }
    val labels = listOf("Participă", "Fără răspuns", "Nu participă", "Nehotărâți",
        "Răspunsuri diferite", "Răspuns incomplet")
    val keys = listOf("confirmed", "no_response", "declined", "unsure", "mixed", "incomplete")
    val colors = listOf(if (ui.dark) 0xff9edb9a.toInt() else 0xff81ad6d.toInt(),
        ui.directoryRule, 0xffef6455.toInt(), ui.directoryMuted, ui.brandColor, ui.directoryTint)
    add(ui.text("${counts.first()} din $total", 47, 770, true).apply { gravity = Gravity.START }, 8)
    add(ui.text("participă", 23).apply { gravity = Gravity.START }, 0)
    if (total > 0 && counts.sum() == total && counts.all { it >= 0 }) {
        val strip = directoryRow().apply {
            background = ui.box(ui.directoryRule, radius = 20)
            clipToOutline = true
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        counts.forEachIndexed { index, count ->
            if (count > 0) strip.addView(View(activity).apply { setBackgroundColor(colors[index]) },
                LinearLayout.LayoutParams(0, ui.gap(26), count.toFloat()))
        }
        add(strip, 14)
    }
    fun row(label: String, value: String, color: Int, icon: Int, go: (() -> Unit)?) {
        val line = directoryRow().apply {
            minimumHeight = ui.controlHeight(54)
            val markerSize = ui.gap(33)
            val marker = if (icon > 0) ImageView(activity).apply {
                setImageDrawable(directoryIcon(icon, 33))
                ui.fitIcon(this, 33, markerSize)
            } else ui.text(listOf("✓", "?", "×", "…", "±", "!")[-icon], 22, 700).apply {
                ui.glyph(this, 22)
                background = ui.box(color, radius = 18)
                setTextColor(if (android.graphics.Color.luminance(color) > .18f) INK else PAPER)
            }
            marker.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            addView(marker, markerSize, markerSize)
            flex(ui.text(label, 23, 520).apply {
                gravity = Gravity.START
                setPaddingRelative(ui.gap(16), 0, ui.gap(8), 0)
            })
            if (value.isNotEmpty()) {
                addView(ui.text(value, 23, 680))
                if (go == null) addView(Space(activity), ui.gap(30), 1)
            }
            if (go != null) {
                addView(ImageView(activity).apply {
                    setImageDrawable(directoryIcon(R.drawable.people_directory_next, 19))
                    ui.fitIcon(this, 19, ui.gap(30), ui.gap(22))
                }, ui.gap(30), ui.gap(22))
                contentDescription = listOf(label, value).filter(String::isNotBlank).joinToString(" · ")
                isFocusable = true
                background = RippleDrawable(ColorStateList.valueOf(0x22481138), null, ui.box(Color.WHITE))
                setOnClickListener { go() }
            }
        }
        add(line, 0)
        directoryDivider()
    }
    counts.forEachIndexed { i, count ->
        if (i < 3 || count > 0) {
            row(labels[i], count.toString(), colors[i], -i,
                if (count > 0) ({ replyMembers(keys[i], labels[i]) }) else null)
        }
    }
    val grants = event.capabilities
    if (grants.any { it in setOf("seating.read", "menu.read", "transport.read", "accommodation.read") })
        add(ui.text("ORGANIZARE", 17, 660).apply { gravity = Gravity.START }, 12)
    if ("seating.read" in grants) row("Plan de mese", "", ui.brandColor, R.drawable.people_directory_table) { peopleTables() }
    if ("menu.read" in grants) {
        val missing = summary.getInt("menuIncomplete")
        row("Meniuri", if (missing > 0) "$missing de ales" else "", ui.brandColor, R.drawable.people_directory_meal) { logisticsMenus() }
    }
    when {
        "transport.read" in grants && "accommodation.read" in grants ->
            row("Transport și cazare", "", ui.brandColor, R.drawable.people_directory_ride) { logistics() }
        "transport.read" in grants -> row("Transport", "", ui.brandColor, R.drawable.people_directory_ride) { transportPlans() }
        "accommodation.read" in grants -> row("Cazare", "", ui.brandColor, R.drawable.people_directory_room) { accommodation() }
    }
    add(ui.text("Răspunsuri pe grupuri", 22, 680).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, 16)
}
