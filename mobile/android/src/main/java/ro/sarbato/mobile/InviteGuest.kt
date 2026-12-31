package ro.sarbato.mobile

import android.app.AlertDialog
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private val attendanceOptions = linkedMapOf("CONFIRMED" to "Particip", "DECLINED" to "Nu particip",
    "UNSURE" to "Nu știu încă")

private fun InviteActivity.option(card: LinearLayout?, label: String, choices: Map<String, String>, initial: String?): () -> String? {
    var value: String? = null
    value = remembered(label, initial.orEmpty()) { value.orEmpty() }.takeIf { it in choices }
    fun caption() = "$label · " + (choices[value] ?: "Alege")
    val keys = choices.keys.toList()
    lateinit var control: Button
    control = ui.action(caption(), false) {
        showDialog(AlertDialog.Builder(this).setTitle(label)
            .setItems(choices.values.toTypedArray()) { _, index ->
                value = keys[index]
                control.text = caption()
            }.setNegativeButton("Renunță", null))
    }
    ui.style(control, 22, 530, false, INK)
    control.background = ui.box(PAPER, border, 13)
    if (card != null && label == "Meniu") {
        control.gravity = Gravity.START or Gravity.CENTER_VERTICAL
        control.setPaddingRelative(ui.gap(14), ui.gap(6), ui.gap(14), ui.gap(6))
        control.compoundDrawablePadding = ui.gap(12)
        control.setCompoundDrawablesRelative(
            ui.inlineIcon(R.drawable.people_directory_meal, 39).apply { setTint(ui.ink) }, null,
            ui.inlineIcon(R.drawable.chevron, 30).apply { setTint(ui.ink) }, null)
    }
    if (card == null) ui.add(control, ui.px(442), top = ui.px(14)) else card.row(control, 10)
    return { value }
}

private fun InviteActivity.checkOption(label: String, selected: Boolean, card: LinearLayout? = null): CheckBox =
    CheckBox(this).apply {
        ui.style(this, 22, 530, false, INK)
        text = label
        isChecked = remembered(label, selected.toString()) { isChecked.toString() }.toBoolean()
        isSaveEnabled = false
        minHeight = ui.minTouch
        if (card == null) ui.add(this, ui.px(442), top = ui.px(14)) else card.row(this, 8)
    }

private fun InviteActivity.menu(data: JSONObject, guest: JSONObject?, card: LinearLayout? = null): () -> String? {
    if (!data.getJSONObject("rsvpConfig").getBoolean("menuSelection")) return { null }
    val audience = if (guest?.optBoolean("isChild") == true) "child" else "adult"
    val menus = data.planItems("menus").filter { it.getString("audience") in listOf("all", audience) }
    if (menus.isEmpty()) return { null }
    val choices = linkedMapOf("" to "Fără selecție")
    for (menu in menus) choices[menu.planId()] = menu.getString("name")
    val current = data.getJSONObject("rsvp").planItems("selections")
        .firstOrNull { it.planString("guestId") == guest?.planString("id") }?.planString("menuId")
    val selected = option(card, "Meniu", choices, current ?: "")
    return { selected()?.takeIf(String::isNotBlank) }
}

private class RsvpMember(
    val id: String,
    val name: String,
    val choices: Map<String, () -> String?>,
    val menu: () -> String?,
    val transport: CheckBox?,
    val accommodation: CheckBox?,
    val allergies: EditText?,
    val initialAllergies: JSONArray?,
    val accessibility: EditText?
) {
    fun answer(): JSONObject? {
        val events = JSONArray()
        var attends = false
        for ((event, getValue) in choices) {
            val value = getValue() ?: return null
            if (value == "CONFIRMED") attends = true
            events.put(body("eventId" to event, "attendance" to value))
        }
        val fields = body("guestId" to id, "events" to events)
        if (attends) {
            menu()?.let { fields.put("menuId", it) }
            transport?.let { fields.put("needsTransport", it.isChecked) }
            accommodation?.let { fields.put("needsAccommodation", it.isChecked) }
            accessibility?.text?.toString()?.trim()?.takeIf(String::isNotBlank)?.let { fields.put("accessibilityNotes", it) }
        }
        allergies?.let { editor ->
            if (!attends) {
                // PUT replaces all allergy labels, including those of absent guests.
                // Keep saved labels but never send edits hidden after a change of mind.
                initialAllergies?.let { fields.put("allergies", it) }
                return fields
            }
            val values = editor.text.lines().map(String::trim).filter(String::isNotEmpty).distinct()
            if (values.size > 20 || values.any { it.length > 120 }) {
                editor.error = "Cel mult 20 de alergii, fiecare cu maximum 120 de caractere."
                editor.requestFocus()
                return null
            }
            fields.put("allergies", JSONArray(values))
        }
        return fields
    }
}

private fun InviteActivity.plusOne(data: JSONObject, members: List<JSONObject>): (() -> JSONObject?)? {
    if (!data.getJSONObject("rsvpConfig").getBoolean("plusOneQuestion")) return null
    // PUT accepts just one plusOne and has no field to identify the primary guest.
    val eligible = members.filter { it.optBoolean("plusOneAllowed") }
    if (eligible.isEmpty()) return null
    val primary = eligible.singleOrNull()?.takeUnless { it.optBoolean("isPlusOne") }
    val companions = members.filter { it.optBoolean("isPlusOne") && it.planString("primaryGuestId") == primary?.planId() }
    if (primary == null || companions.size > 1) {
        label("Nu putem identifica sigur însoțitorul. Poți trimite răspunsurile grupului fără să modifici însoțitorii.")
        return null
    }
    val guest = companions.singleOrNull()
    memberKey = "plusOne"
    val attending = checkOption("Vine un însoțitor cu ${primary.getString("displayName")}", guest != null)
    label("Însoțitorul va avea aceleași răspunsuri de participare.")
    val first = field("Prenumele însoțitorului", guest?.planString("firstName").orEmpty(), 100)
    val last = field("Numele însoțitorului", guest?.planString("lastName").orEmpty(), 100)
    val menu = menu(data, guest)
    val start = ui.content.indexOfChild(attending) + 1
    val fields = (start until ui.content.childCount).map { ui.content.getChildAt(it) }
    fun showFields(enabled: Boolean) {
        for (field in fields) {
            if (!enabled && field.hasFocus()) field.clearFocus()
            field.visibility = if (enabled) View.VISIBLE else View.GONE
        }
    }
    attending.setOnCheckedChangeListener { _,yes -> showFields(yes) }
    showFields(attending.isChecked)
    return {
        val name = first.text.toString().trim()
        when {
            !attending.isChecked -> body("attending" to false)
            name.isBlank() -> {
                first.error = "Completează prenumele."
                first.requestFocus()
                null
            }
            else -> body("attending" to true, "firstName" to name, "lastName" to last.text.toString().trim())
                .apply { menu()?.let { put("menuId", it) } }
        }
    }
}

// The guest API exposes a submission version, but a newly published form can
// reuse version 1. Include the authorized answers and questions in the in-memory
// rotation key so the previous form's fields cannot populate a different form.
private fun JSONObject.rsvpRevision(): String {
    val digest = java.security.MessageDigest.getInstance("SHA-256")
    for (field in listOf("household","rsvp","rsvpConfig","events","menus","allowEdits","deadline")) {
        digest.update(opt(field).toString().toByteArray())
        digest.update(0.toByte())
    }
    return android.util.Base64.encodeToString(digest.digest(),android.util.Base64.NO_WRAP or android.util.Base64.URL_SAFE)
}

internal fun JSONObject.rsvpOpen() = getBoolean("allowEdits") && getJSONObject("rsvpConfig").getBoolean("attendanceEnabled")

private fun JSONArray.labels() = List(length()) { getString(it) }.toSet()

private fun JSONObject.confirmsCompanion(before: JSONObject, input: JSONObject): Boolean {
    val old = before.getJSONObject("household").planItems("members")
    val current = getJSONObject("household").planItems("members")
    val oldExtras = old.filter { it.getBoolean("isPlusOne") }.associateBy { it.planId() }
    val extras = current.filter { it.getBoolean("isPlusOne") }.associateBy { it.planId() }
    val requested = input.optJSONObject("plusOne")
    val primary = if (requested == null) null else {
        old.singleOrNull { it.getBoolean("plusOneAllowed") }?.planId() ?: return false
    }
    fun unrelated(row: JSONObject) = primary == null || row.planString("primaryGuestId") != primary
    val unchanged = oldExtras.filterValues(::unrelated)
    if (extras.filterValues(::unrelated).keys != unchanged.keys) return false
    for ((id, previous) in unchanged) {
        val saved = extras[id] ?: return false
        if (listOf("primaryGuestId", "firstName", "lastName").any { saved.planString(it) != previous.planString(it) } ||
            answers(id) != before.answers(id) || menuId(id) != before.menuId(id)) return false
    }
    if (requested == null) return true
    if (!getJSONObject("rsvpConfig").getBoolean("plusOneQuestion") ||
        current.singleOrNull { it.getBoolean("plusOneAllowed") }?.planId() != primary) return false
    val previous = oldExtras.filterValues { !unrelated(it) }
    if (previous.size > 1) return false
    val previousId = previous.keys.singleOrNull()
    val matching = extras.filterValues { !unrelated(it) }
    val rsvp = getJSONObject("rsvp")
    if (!requested.getBoolean("attending")) {
        if (matching.isNotEmpty()) return false
        if (previousId == null) return true
        // Nest archives the guest, but can retain declined rows for this submission.
        return current.none { it.planId() == previousId } && menuId(previousId) == null &&
            rsvp.planItems("responses").filter { it.planString("guestId") == previousId }
                .all { it.getString("attendance").equals("declined", true) }
    }
    val guest = matching.values.singleOrNull() ?: return false
    val id = guest.planId()
    if ((previousId != null && id != previousId) || guest.getString("firstName") != requested.getString("firstName") ||
        guest.planString("lastName") != requested.planString("lastName")) return false
    val events = input.planItems("members").singleOrNull { it.planString("guestId") == primary }
        ?.planItems("events") ?: return false
    val saved = answers(id)
    if (events.isEmpty() || events.any { saved[it.planId("eventId")] != it.getString("attendance") }) return false
    val menu = requested.planString("menuId")?.takeIf { events.any { it.getString("attendance") == "CONFIRMED" } }
    val selections = rsvp.planItems("selections").filter { it.planString("guestId") == id }
    return selections.map { it.planId("menuId") } == listOfNotNull(menu)
}

private fun JSONObject.confirmsFamily(before: JSONObject, input: JSONObject): Boolean {
    val members = getJSONObject("household").planItems("members").associateBy { it.planId() }
    val responses = getJSONObject("rsvp")
    if (input.has("message") && responses.planString("message") != input.planString("message")) return false
    if (!confirmsCompanion(before, input)) return false
    return input.planItems("members").all { person ->
        val id = person.planId("guestId")
        val member = members[id] ?: return@all false
        val saved = answers(id)
        val requested = person.planItems("events")
        val attends = requested.any { it.getString("attendance") == "CONFIRMED" }
        requested.all { saved[it.planId("eventId")] == it.getString("attendance") } &&
            (if (attends) person.planString("menuId") else null) == menuId(id) &&
            listOf("needsTransport","needsAccommodation").all { key ->
                !person.has(key) || member.opt(key) == (attends && person.getBoolean(key))
            } && (!person.has("allergies") ||
                member.optJSONArray("allergies")?.labels() == person.getJSONArray("allergies").labels())
    }
}

private fun InviteActivity.submitRsvp(data: JSONObject, displayed: JSONObject) {
    val current = link ?: return expired()
    if (current.submitting) return
    current.submitting = true
    val household = displayed.getJSONObject("household").planId()
    request({ target ->
        try {
            val url = "/guest/rsvp/bootstrap?token=${target.token}"
            val latest = publicLink(url) as JSONObject
            if (latest.getJSONObject("household").planId() != household) throw ApiError("",403)
            if (!latest.rsvpOpen()) throw ApiError("FEATURE_DISABLED",423)
            if (latest.rsvpRevision() != displayed.rsvpRevision()) throw ApiError("VERSION_CONFLICT",412)
            target.uncertain = true
            val response = try {
                publicLink("/guest/rsvp", "PUT", data.put("token", target.token)) as JSONObject
            } finally { data.remove("token") }
            val read = publicLink(url) as JSONObject
            val rsvp = read.getJSONObject("rsvp")
            check(read.getJSONObject("household").planId() == household &&
                rsvp.planId("submissionId") == response.planId() && rsvp.planVersion() == response.planVersion())
            check(read.confirmsFamily(latest, data))
            target.uncertain = false
            read
        } finally {
            target.submitting = false
        }
    }, failed = { error ->
        val status = (error as? ApiError)?.status
        if (status in setOf(401, 403, 404, 410)) expired()
        else {
            val reason = when (status) {
                409, 412 -> "Răspunsurile au fost modificate între timp."
                423 -> "Organizatorul a închis formularul."
                400, 422 -> "Verifică informațiile completate și momentele disponibile."
                429 -> "Ai trimis prea multe cereri. Încearcă mai târziu."
                else -> "Nu am putut confirma rezultatul. Verifică răspunsurile înregistrate."
            }
            val dialog = AlertDialog.Builder(this).setMessage(reason)
            if (status in setOf(409,412,423)) {
                current.uncertain = false
                dialog.setCancelable(false).setNegativeButton("Înapoi la invitație") { _, _ -> cover() }
            } else dialog.setNegativeButton("Păstrează formularul", null)
            showDialog(dialog.setPositiveButton("Recitește răspunsurile") { _, _ -> showRsvp("") })
        }
    }) { confirmed ->
        renderRsvp(confirmed, "")
    }
}

private val border = 0xffd9cfd2.toInt()

private fun LinearLayout.row(item: View, top: Int = 0) {
    val ui = (context as InviteActivity).ui
    addView(item, LinearLayout.LayoutParams(-1, -2).apply { topMargin = ui.gap(top) })
}

private fun InviteActivity.card(name: String, edit: (() -> Unit)? = null, groupForm: Boolean = false): LinearLayout {
    val card = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        background = ui.box(PAPER, border, 20)
        setPadding(ui.px(18), ui.gap(6), ui.px(18), ui.gap(18))
    }
    val heading = ui.text(name, if (groupForm) 50 else 33, 740, true).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        isAccessibilityHeading = true
        minHeight = if (edit == null) ui.gap(55) else ui.minTouch
        setPadding(ui.px(6), 0, ui.px(6), 0)
        compoundDrawablePadding = ui.gap(14)
        val person = ui.inlineIcon(R.drawable.plan_task_assignee, if (groupForm) 49 else 35).apply {
            if (groupForm) setTint(ui.ink)
        }
        val pencil = if (edit != null) getDrawable(R.drawable.workspace_edit)?.apply {
            setBounds(0, 0, ui.iconPx(26), ui.iconPx(26))
        } else null
        setCompoundDrawablesRelative(person, null, pencil, null)
        if (edit != null) {
            contentDescription = "Modifică pentru $name"
            setOnClickListener { edit() }
        }
    }
    card.row(heading)
    ui.add(card, ui.px(460), top = ui.gap(20))
    return card
}

private fun InviteActivity.success(message: String, wide: Boolean = false) {
    val badgeWidth = ui.px(if (wide) 456 else 356)
    val mark = ui.text(message, if (wide) 25 else 33, 740, true, 0xff135c1b.toInt()).apply {
        background = ui.box(0xffdeefd9.toInt(), radius = 23)
        minHeight = ui.gap(62)
        val icon = ui.inlineIcon(R.drawable.rsvp_checked, 38)
        compoundDrawablePadding = ui.gap(18)
        val group = icon.bounds.width() + compoundDrawablePadding + kotlin.math.ceil(paint.measureText(message)).toInt()
        val side = maxOf(ui.gap(12), (badgeWidth - group) / 2 - ui.gap(3))
        setPaddingRelative(side, ui.gap(9), side, ui.gap(9))
        setCompoundDrawablesRelative(icon, null, null, null)
    }
    ui.add(mark, badgeWidth, top = ui.gap(if (wide) 28 else 17))
}

// Guest-facing actions keep the arrow beside the caption, including on wide screens.
// Prefer the complete caption when accessibility text leaves no room for decoration.
internal fun InviteActivity.invitationButton(button: Button, width: Int, map: Boolean = false) {
    val available = ui.px(width)
    button.layoutParams.width = available
    button.minHeight = ui.controlHeight(76)
    ui.style(button, 27, 700, false, PAPER)
    val gap = ui.gap(19)
    val arrow = ui.inlineIcon(R.drawable.rsvp_next, 32).apply { setTint(ui.paper) }
    val pin = if (map) ui.inlineIcon(R.drawable.event_entry_pin, 34).apply { setTint(ui.paper) } else null
    val symbols = arrow.bounds.width() + gap + (pin?.let { it.bounds.width() + gap } ?: 0)
    val inset = (available - kotlin.math.ceil(button.paint.measureText(button.text.toString())).toInt() - symbols) / 2
    val decorate = inset >= ui.gap(14)
    if (decorate) {
        button.compoundDrawablePadding = gap
        button.setCompoundDrawablesRelative(pin, null, arrow, null)
    }
    val side = if (decorate) inset - ui.gap(4) else ui.gap(12)
    button.setPaddingRelative(side, ui.gap(9), side, ui.gap(9))
}

private fun InviteActivity.primary(label: String, run: () -> Unit) {
    invitationButton(action(label, true, run), 460)
}

private fun InviteActivity.choices(
    card: LinearLayout, name: String, occasion: String, initial: String?, single: Boolean, summary: Boolean,
    edit: (() -> Unit)? = null, changed: () -> Unit = {}
): () -> String? {
    var value: String? = initial
    if (!summary) value = remembered("attendance", initial.orEmpty()) { value.orEmpty() }.takeIf { it in attendanceOptions }
    if (single) {
        card.addView(View(this).apply { setBackgroundColor(border) }, LinearLayout.LayoutParams(-1, ui.px(2).coerceAtLeast(1)).apply { topMargin = ui.gap(12) })
        card.row(ui.text("Vii la eveniment?", 31, 710, true, INK).apply { gravity = Gravity.START }, 16)
    }
    if (occasion.isNotBlank()) card.row(ui.text(occasion, 19, 520).apply { gravity = Gravity.START }, 4)
    val pair = LinearLayout(this)
    card.row(pair, 11)
    val buttons = linkedMapOf<String, RadioButton>()
    fun sync() {
        for ((key, button) in buttons) {
            val checked = value == key
            button.isChecked = checked
            button.setTextColor(if (checked) ui.paper else ui.ink)
            button.background = ui.box(if (checked) PLUM else PAPER, if (checked) PLUM else border, 14)
            val size = ui.iconPx(25)
            val icon = if (checked) requireNotNull(getDrawable(R.drawable.plan_task_tick))
                else GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    setStroke(ui.px(2).coerceAtLeast(1), ui.brandColor)
                }
            icon.setBounds(0, 0, size, size)
            button.setCompoundDrawablesRelative(icon, null, null, null)
        }
    }
    for ((key, caption) in attendanceOptions) {
        if (summary && key == "UNSURE" && value != key) continue
        val button = RadioButton(this).apply {
            buttonDrawable = null
            isSaveEnabled = false
            isAllCaps = false
            ui.style(this, if (key == "UNSURE") 19 else 21, 570, false, INK)
            text = caption
            contentDescription = listOf(name, occasion, caption).filter { it.isNotBlank() }.joinToString(" · ")
            minHeight = ui.minTouch
            val compact = single || summary
            compoundDrawablePadding = if (compact) ui.gap(14) else ui.px(5)
            val span = if (key == "UNSURE") ui.px(460) - card.paddingLeft - card.paddingRight
                else (ui.px(460) - card.paddingLeft - card.paddingRight - ui.px(8)) / 2
            val side = if (compact) maxOf(ui.gap(9),
                (span - ui.iconPx(25) - compoundDrawablePadding - kotlin.math.ceil(paint.measureText(caption)).toInt()) / 2 - ui.gap(3))
                else ui.px(12)
            setPaddingRelative(side, ui.gap(7), side, ui.gap(7))
            if (summary && edit == null) isClickable = false else setOnClickListener {
                if (summary) {
                    sync()
                    edit?.invoke()
                } else {
                    value = key
                    sync()
                    changed()
                }
            }
        }
        buttons[key] = button
    }
    sync()
    // Keep every answer available. Share one line only when every caption,
    // its marker and the full touch area fit at the current font size.
    val gutter = ui.px(8)
    val slot = (ui.px(460) - card.paddingLeft - card.paddingRight - 2 * gutter) / 3
    val inline = !single && !summary && buttons.size == 3 && buttons.values.all { button ->
        slot >= ui.minTouch && slot >= button.compoundPaddingLeft + button.compoundPaddingRight +
            kotlin.math.ceil(button.paint.measureText(button.text.toString())).toInt() + ui.px(2)
    }
    for ((key, button) in buttons) {
        if (key == "UNSURE" && !inline) card.row(button, 8)
        else pair.addView(button, LinearLayout.LayoutParams(0, -2, 1f).apply {
            if (pair.childCount > 0) marginStart = gutter
        })
    }
    return { value }
}

private fun JSONObject.answers(id: String) = getJSONObject("rsvp").planItems("responses")
    .filter { it.getString("guestId") == id }
    .associate { it.getString("eventId") to it.getString("attendance").uppercase() }

private fun JSONObject.menuId(id: String) = getJSONObject("rsvp").planItems("selections")
    .firstOrNull { it.planString("guestId") == id }?.planString("menuId")

private fun InviteActivity.member(
    data: JSONObject, guest: JSONObject, events: List<JSONObject>, single: Boolean
): RsvpMember {
    val config = data.getJSONObject("rsvpConfig")
    val id = guest.planId()
    val name = guest.getString("displayName")
    val card = card(name, groupForm = !single)
    val existing = data.answers(id)
    var refreshOptions: () -> Unit = {}
    memberKey = id
    val answers = if (config.getBoolean("perEventAttendance")) {
        events.associate { event ->
            val eventId = event.planId()
            memberKey = "$id/$eventId"
            eventId to choices(card, name, event.getString("title"), existing[eventId], single && events.size == 1, false,
                changed = { refreshOptions() })
        }
    } else {
        val selected = choices(card, name, "", existing.values.distinct().singleOrNull(), single, false,
            changed = { refreshOptions() })
        events.associate { it.planId() to selected }
    }
    memberKey = id
    val optionStart = card.childCount
    val transport = if (config.getBoolean("transportQuestion"))
        checkOption("Am nevoie de transport", guest.optBoolean("needsTransport"), card) else null
    val accommodation = if (config.getBoolean("accommodationQuestion"))
        checkOption("Am nevoie de cazare", guest.optBoolean("needsAccommodation"), card) else null
    val menu = menu(data, guest, card)
    val allergies = if (config.getBoolean("allergyCollection")) {
        val values = guest.optJSONArray("allergies") ?: JSONArray()
        field("Alergii, câte una pe rând", List(values.length(), values::getString).joinToString("\n"), 2420, true, card)
    } else null
    val notes = if (config.getBoolean("accessibilityCollection"))
        field("Cerințe de accesibilitate, opțional", "", 2000, true, card) else null
    val options = (optionStart until card.childCount).map { card.getChildAt(it) }
    refreshOptions = {
        val visible = answers.values.any { it() == "CONFIRMED" }
        for (view in options) {
            if (!visible && view.hasFocus()) view.clearFocus()
            view.visibility = if (visible) View.VISIBLE else View.GONE
        }
    }
    refreshOptions()
    return RsvpMember(id, name, answers, menu, transport, accommodation, allergies, guest.optJSONArray("allergies"), notes)
}

// NestJS requires the full household on each PUT and replaces menu and allergy lists.
// Copy other members' authorized answers without building editable hidden controls.
private fun JSONObject.unchangedMember(person: JSONObject, events: List<JSONObject>): JSONObject? {
    val id = person.planId()
    val saved = answers(id)
    val replies = JSONArray()
    for (event in events) {
        val key = event.planId()
        val answer = saved[key]?.takeIf { it in attendanceOptions } ?: return null
        replies.put(body("eventId" to key, "attendance" to answer))
    }
    if (!getJSONObject("rsvpConfig").getBoolean("perEventAttendance") &&
        events.map { saved[it.planId()] }.distinct().size > 1) return null
    val selectedMenu = menuId(id)
    return body("guestId" to id, "events" to replies).apply {
        selectedMenu?.let { put("menuId", it) }
        person.optJSONArray("allergies")?.let { put("allergies", it) }
        for (field in listOf("needsTransport", "needsAccommodation"))
            if (!person.isNull(field)) put(field, person.getBoolean(field))
    }
}

internal fun InviteActivity.showRsvp(scope: String? = null) {
    request({ target -> publicLink("/guest/rsvp/bootstrap?token=" + target.token) as JSONObject }) { data ->
        renderRsvp(data, scope)
    }
}

private fun InviteActivity.rsvpSummary(
    data: JSONObject, members: List<JSONObject>, events: List<JSONObject>, editable: Boolean
) {
    val guests = members.filterNot { it.optBoolean("isPlusOne") }
    val complete = guests.all { data.unchangedMember(it, events) != null }
    for (person in members) {
        val name = person.getString("displayName")
        val id = person.planId()
        val edit: (() -> Unit)? = if (editable && complete && !person.optBoolean("isPlusOne"))
            ({ showRsvp(id) }) else null
        val card = card(name, edit)
        val replies = data.answers(id)
        for (event in events) {
            val answer = replies[event.planId()]
            if (answer == null) {
                card.row(ui.text(event.getString("title") + " · Fără răspuns", 20, 550), 10)
            } else if (!editable) {
                val status = when (answer) {
                    "CONFIRMED" -> "Participă"
                    "DECLINED" -> "Nu participă"
                    "UNSURE" -> "În așteptare"
                    else -> "Fără răspuns"
                }
                card.row(ui.text(event.getString("title") + " · " + status,22,590),10)
            } else choices(card, name, event.getString("title"), answer, false, true, edit)
        }
        val options = listOfNotNull(
            "Transport".takeIf { person.optBoolean("needsTransport") },
            "Cazare".takeIf { person.optBoolean("needsAccommodation") }
        )
        if (options.isNotEmpty()) card.row(ui.text(options.joinToString(" · "),21,550),9)
        val menu = data.menuId(id)
        data.planItems("menus").firstOrNull { it.planId() == menu }?.let {
            card.row(ui.text(it.getString("name"), 22, 530).apply {
                minHeight = ui.gap(48)
                background = ui.box(PAPER, border, 12)
            }, 12)
        }
    }
    data.getJSONObject("rsvp").planString("message")?.let { label(it) }
    if (editable) {
        if (!complete) label("Completează răspunsurile lipsă pentru grup.")
        primary("Modifică răspunsul") { showRsvp("*") }
    } else if (!data.rsvpOpen()) {
        label(data.planString("closedMessage") ?: "Confirmările sunt închise.")
        action("Contactează gazdele", false) { rsvpContacts(data.getJSONObject("household").planId()) }
        action("Recitește răspunsurile", false) { showRsvp("") }
    } else label("Nu există momente disponibile pentru confirmare.")

    val participating = data.getJSONObject("rsvp").planItems("responses")
        .filter { it.optString("attendance").equals("confirmed", true) }
        .map { it.planId("eventId") }.toSet()
    val dates = events.filter { event -> event.planAt("startAt") != null && event.planId() in participating }
    for (event in dates) {
        if (dates.size > 1) label(event.getString("title"))
        eventActions(event)
    }
    action("Înapoi la invitație", false, ::cover)
}

internal fun InviteActivity.rsvpContacts(household: String) {
    request({ target ->
        val published = invitation(target.token)
        if (published.getJSONObject("household").planId() != household) throw ApiError("",403)
        published.getJSONObject("invitation").getJSONObject("document")
    }) { document ->
        rsvpPage("Contactează gazdele") { showRsvp("") }
        refreshGuestOnReturn = { rsvpContacts(household) }
        val contacts = document.planItems("sections").filter {
            it.optBoolean("visible",true) && it.studioKind() == "contact"
        }.map { it.getJSONObject("content") }.filter {
            it.planString("phone")?.replace(Regex("[ ()-]"),"")?.matches(Regex("[+]?\\d{3,15}")) == true
        }
        if (contacts.isEmpty()) label("Nu este publicat un număr de telefon. Răspunde mesajului prin care ai primit invitația.")
        for (person in contacts) {
            person.planString("name")?.let { label(it,true) }
            label(person.getString("phone"))
            sectionAction(ui.content,"contact",person)
        }
        action("Înapoi la formular",false) { showRsvp("") }
    }
}

private fun InviteActivity.closedRsvp(data: JSONObject) {
    ui.add(ui.art(R.drawable.rsvp_flower),ui.gap(192),ui.gap(58),ui.gap(10))
    val heading = ui.text("Confirmările\ns-au închis",57,770,true).apply {
        isAccessibilityHeading = true
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    }
    ui.add(heading,ui.px(456),top = ui.gap(54))
    ui.add(View(this).apply { setBackgroundColor(0xffbf4940.toInt()) },ui.gap(177),ui.px(2).coerceAtLeast(1),ui.gap(39))
    data.planAt("deadline")?.let {
        val date = it.atZone(ZoneId.systemDefault()).format(DateTimeFormatter.ofPattern("d MMMM yyyy · HH:mm z",planRo))
        val deadline = ui.text("Termen · $date",25,620).apply {
            val icon = requireNotNull(getDrawable(R.drawable.calendar)).mutate()
            icon.setBounds(0, 0, ui.iconPx(36), ui.iconPx(36))
            icon.setTint(ui.brandColor)
            setCompoundDrawablesRelative(icon,null,null,null)
            compoundDrawablePadding = ui.gap(14)
            val group = icon.bounds.width() + compoundDrawablePadding + kotlin.math.ceil(paint.measureText(text.toString())).toInt()
            val side = ((ui.px(440) - group) / 2 - ui.gap(3)).coerceAtLeast(0)
            setPaddingRelative(side, 0, side, 0)
        }
        ui.add(deadline,ui.px(440),top = ui.gap(39))
    }
    ui.add(View(this).apply { setBackgroundColor(0xffbf4940.toInt()) },ui.gap(84),ui.px(2).coerceAtLeast(1),ui.gap(38))
    label(data.planString("closedMessage") ?: "Confirmările sunt închise.")
    label("Pentru modificări, scrie gazdelor.")
    ui.content.addView(View(this),LinearLayout.LayoutParams(1,0,1f))
    primary("Contactează gazdele") { rsvpContacts(data.getJSONObject("household").planId()) }
    action("Înapoi la invitație",false,::cover)
    action("Recitește răspunsurile",false) { showRsvp("") }
}

private fun InviteActivity.renderRsvp(data: JSONObject, requested: String?) {
    val target = link ?: return expired()
    val config = data.getJSONObject("rsvpConfig")
    val rsvp = data.getJSONObject("rsvp")
    val household = data.getJSONObject("household")
    val all = household.planItems("members")
    val guests = all.filterNot { it.getBoolean("isPlusOne") }
    val events = data.planItems("events").filter { it.getBoolean("rsvpEnabled") }
    val version = rsvp.planVersion()
    val identity = "${household.planId()}/$version/${data.rsvpRevision()}"
    val submitted = !rsvp.isNull("submissionId")
    val editable = data.rsvpOpen()
    val mode = requested ?: rsvpScope(identity).orEmpty()
    val person = guests.find { it.planId() == mode && submitted && editable }
    val single = person != null
    val summary = submitted && (!editable || (!single && mode != "*"))
    val title = if (single) "Modifică răspunsul" else "Cine vine?"
    rsvpPage(title) { if (submitted && !summary) showRsvp("") else cover() }
    beginDraft("$identity/" + if (summary || !editable) "" else mode)
    // open() waits for any ongoing submission, then reads the server before
    // restoring controls. A different form revision discards the old values.
    refreshGuestOnReturn = ::open
    if (!editable && !submitted) {
        target.uncertain = false
        closedRsvp(data)
        return
    }
    fun flower() = ui.add(ui.art(R.drawable.rsvp_flower), ui.gap(192), ui.gap(58), ui.gap(10))
    if (summary || single) flower()
    if (!single) {
        ui.add(ui.text(household.getString("name"), if (summary) 54 else 78, 770, true),
            ui.px(460), top = ui.gap(if (summary) 10 else 48))
        if (summary) success("Răspuns trimis") else {
            val span = minOf(ui.px(184), ui.gap(252))
            ui.add(ui.art(R.drawable.rsvp_flower), span, span * 58 / 192, ui.gap(14))
            ui.add(android.widget.Space(this), 1, ui.gap(10))
            ui.content.setPadding(0, 0, 0, ui.gap(45))
        }
    }
    if (target.uncertain) {
        label("Verifică răspunsurile înregistrate înainte de a trimite din nou.")
        target.uncertain = false
    }
    data.planAt("deadline")?.let {
        label("Termen · " + it.atZone(ZoneId.systemDefault()).format(DateTimeFormatter.ofPattern("d MMMM yyyy · HH:mm z", planRo)))
    }
    if (summary) {
        rsvpSummary(data, all, events, editable && events.isNotEmpty() && guests.isNotEmpty())
        return
    }
    if (events.isEmpty() || guests.isEmpty()) {
        label("Nu există momente disponibile pentru confirmare.")
        action("Înapoi la invitație", false, ::cover)
        return
    }
    val preserved = JSONArray()
    val others = if (person == null) emptyList() else guests.filterNot { it.planId() == person.planId() }
    for (other in others) {
        val answer = data.unchangedMember(other, events)
        if (answer == null) {
            label("Este necesar un răspuns pentru fiecare membru al grupului.")
            action("Completează pentru grup") { renderRsvp(data, "*") }
            return
        }
        preserved.put(answer)
    }
    val answers = (if (person == null) guests else listOf(person)).map { member(data, it, events, single) }
    val extra = if (person == null || person.optBoolean("plusOneAllowed")) plusOne(data, all) else null
    memberKey = "household"
    val note = if (config.getBoolean("guestMessage")) {
        field("Mesaj pentru gazde", rsvp.planString("message").orEmpty(), 2000, true).apply {
            hint = "Scrie un mesaj (opțional)"
            minHeight = ui.controlHeight(114)
            gravity = Gravity.TOP or Gravity.START
        }
    } else null
    ui.content.addView(View(this), LinearLayout.LayoutParams(1, 0, 1f))
    if (others.isNotEmpty()) {
        val other = others.singleOrNull()
        val text = if (other != null) {
            val name = other.planString("firstName") ?: other.getString("displayName")
            val answersForOther = data.answers(other.planId())
            if (events.all { answersForOther[it.planId()] == "CONFIRMED" }) "$name participă în continuare."
            else "Răspunsul pentru $name se păstrează."
        } else "Răspunsurile celorlalți se păstrează."
        success(text, true)
    }
    val intent = responseIntent()
    primary(if (single) "Salvează schimbarea" else "Trimite răspunsul") {
        val entries = JSONArray(preserved.toString())
        for (member in answers) {
            val entry = member.answer()
            if (entry == null) {
                Toast.makeText(this, "Verifică răspunsurile pentru ${member.name}.", Toast.LENGTH_LONG).show()
                return@primary
            }
            entries.put(entry)
        }
        val input = body("version" to version, "members" to entries)
        if (extra != null) input.put("plusOne", extra() ?: return@primary)
        note?.let {
            val message = it.text.toString()
            input.put("message", if (message == rsvp.planString("message")) message else message.trim())
        }
        input.put("idempotencyKey", intent.keyFor(input))
        val removal = if (input.optJSONObject("plusOne")?.getBoolean("attending") == false) {
            val primaryId = all.single { it.getBoolean("plusOneAllowed") }.planId()
            all.singleOrNull { it.getBoolean("isPlusOne") && it.planString("primaryGuestId") == primaryId }
        } else null
        val detail = if (person == null) "Organizatorii vor primi răspunsurile completate pentru acest grup."
            else "Organizatorii vor primi modificarea pentru " + person.getString("displayName") + "."
        showDialog(AlertDialog.Builder(this).setTitle("Trimiți răspunsul?")
            .setMessage(if (removal == null) detail else detail +
                "\nÎnsoțitorul ${removal.getString("displayName")} va fi retras din grup. Dacă are un link individual, acesta va fi revocat.")
            .setNegativeButton("Înapoi", null).setPositiveButton("Trimite") { _, _ ->
                submitRsvp(input, data)
            })
    }
}
