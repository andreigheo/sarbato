package ro.sarbato.mobile

import android.text.InputType
import android.widget.Button
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter

internal fun PlanSession.appointment(
    item: JSONObject?,
    day: LocalDate,
    back: () -> Unit,
    saved: (LocalDate) -> Unit,
    program: Boolean, draft: CalendarDraft? = null
): Unit = with(flow) {
    if (!requireAccess("calendar.read") || !requireAccess("calendar.write")) return@with
    val sourceZoneId = if (item == null) zone.id else item.planString("timezone").orEmpty()
    val sourceZone = try {
        ZoneId.of(sourceZoneId)
    } catch (_: java.time.DateTimeException) {
        message("Fusul orar al activității nu este disponibil. Verifică activitatea înainte de editare.")
        return@with
    }
    page(if (item == null) "Activitate nouă" else "Editează activitatea", back, event.title)
    val titleField = input("Titlu", item?.getString("title").orEmpty(), limit = 240)
    val location = input("Loc", item?.planString("location").orEmpty(), limit = 500)
    var start = if (draft != null) draft.start else item?.planAt("startAt")
    var end = if (draft != null) draft.end else item?.planAt("endAt")
    var fullDay = draft?.allDay ?: (item?.optBoolean("allDay") == true)
    if (draft != null && item == null && fullDay && draft.zoneId != zone.id) {
        // A date-only draft belongs to the selected civil day, even after a timezone change.
        val oldZone = ZoneId.of(draft.zoneId)
        start = start?.atZone(oldZone)?.toLocalDate()?.atStartOfDay(zone)?.toInstant()
        end = end?.atZone(oldZone)?.toLocalDate()?.atStartOfDay(zone)?.toInstant()
    }
    val zoneLabel = text("Fus orar · $zone")
    val sourceLabel = if (sourceZone != zone) text("Fusul activității · $sourceZone") else null
    fun Instant.sourceDay() = atZone(sourceZone).toLocalDate()
    fun selectDay(initial: LocalDate, apply: (Instant) -> Unit) {
        pickDate(initial) { selected ->
            val first = selected.atStartOfDay(sourceZone)
            if (first.toLocalDate() != selected) message("Ziua aleasă nu există în $sourceZone.")
            else apply(first.toInstant())
        }
    }
    lateinit var startControl: Button
    lateinit var endControl: Button
    lateinit var clearEnd: Button
    fun refreshDates() {
        zoneLabel.text = "Fus orar · ${if (fullDay) sourceZone else zone}"
        if (fullDay) {
            startControl.text = "Prima zi · ${start?.sourceDay()?.planDate() ?: "Alege data"}"
            endControl.text = "Ultima zi inclusă · ${end?.sourceDay()?.planDate() ?: "O singură zi"}"
            clearEnd.text = "Elimină ultima zi"
            sourceLabel?.text = "Calendarul evenimentului · $zone"
        } else {
            startControl.text = "Început · ${date(start)}"
            endControl.text = "Sfârșit · ${date(end)}"
            clearEnd.text = "Elimină ora de sfârșit"
            if (sourceLabel != null) {
                val format = DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm", planRo).withZone(sourceZone)
                val times = listOfNotNull(start, end).joinToString(" – ") { format.format(it) }
                sourceLabel.text = "Fusul activității · $sourceZone\n$times"
            }
        }
    }
    startControl = button("Început · ${date(start)}", false) {
        val update: (Instant) -> Unit = { start = it; refreshDates() }
        if (fullDay) selectDay(start?.sourceDay() ?: day, update)
        else pickInstant(start, day, update)
    }
    endControl = button("Sfârșit · ${date(end)}", false) {
        val update: (Instant) -> Unit = { end = it; refreshDates() }
        if (fullDay) selectDay((end ?: start)?.sourceDay() ?: day, update)
        else pickInstant(end ?: start?.plusSeconds(3600), day, update)
    }
    clearEnd = button("Elimină ora de sfârșit", false) { end = null; refreshDates() }
    val allDay = check("Toată ziua", fullDay)
    allDay.setOnCheckedChangeListener { _, checked ->
        fullDay = checked
        if (checked && start == null) start = day.atStartOfDay(sourceZone).toInstant()
        refreshDates()
    }
    refreshDates()
    val notes = input("Notițe", item?.planString("description").orEmpty(),
        InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE, 4000)
    val reminder = input("Memento în minute înainte de început, opțional",
        item?.opt("reminderMinutes")?.takeIf { it is Number }?.toString().orEmpty(), InputType.TYPE_CLASS_NUMBER, 6)
    val intent = PlanIntent(draft?.intent)
    if (draft != null) {
        titleField.setText(draft.title)
        location.setText(draft.location)
        notes.setText(draft.notes)
        reminder.setText(draft.minutes)
        if (draft.zoneId != zone.id) text("Fusul orar s-a schimbat. Verifică orele înainte de salvare.", true)
    }
    saveForm = {
        CalendarDraft(item?.planId("sourceId"), item?.planVersion(), zone.id, day, program,
            titleField.text.toString(), location.text.toString(), notes.text.toString(), start, end,
            allDay.isChecked, reminder.text.toString(), intent.snapshot())
    }
    button("Salvează activitatea") {
        val title = titleField.text.toString().trim()
        if (title.isBlank()) {
            titleField.error = "Completează titlul."
            titleField.requestFocus()
            return@button
        }
        val selected = start ?: return@button message(if (fullDay) "Alege prima zi." else "Alege data și ora de început.")
        val last = end
        // Nest exports DTEND as the day after the stored end date. Preserve the original
        // instant of an existing all-day entry when only its descriptive fields change.
        fun boundary(value: Instant, key: String): Instant =
            if (!fullDay || (item?.optBoolean("allDay") == true && item.planAt(key) == value)) value
            else value.sourceDay().atStartOfDay(sourceZone).toInstant()
        val from = boundary(selected, "startAt")
        if (fullDay && last != null && last.sourceDay() < selected.sourceDay()) {
            return@button message("Ultima zi nu poate fi înainte de prima zi.")
        }
        val until = last?.takeUnless { fullDay && it.sourceDay() == selected.sourceDay() }
            ?.let { boundary(it, "endAt") }
        if (until != null && until <= from) return@button message("Sfârșitul trebuie să fie după început.")
        val minutes = reminder.text.toString().toIntOrNull()
        if (reminder.text.isNotEmpty() && (minutes == null || minutes !in 0..100000)) {
            reminder.error = "Alege între 0 și 100 000 de minute."
            reminder.requestFocus()
            return@button
        }
        val data = body("title" to title, "description" to notes.text.toString().trim(),
            "location" to location.text.toString().trim(), "startAt" to from.toString(),
            "endAt" to (until?.toString() ?: JSONObject.NULL), "allDay" to allDay.isChecked,
            "reminderMinutes" to (minutes ?: JSONObject.NULL))
        if (item == null) data.put("timezone", zone.id)
        val key = intent.keyFor(data)
        checkpointEditor()
        load({ base ->
            val event = if (item == null) fetch("$base/calendar-events", "POST", data, key = key)
            else fetch("$base/calendar-events/${item.planId("sourceId")}", "PATCH", data, item.planVersion())
            val id = (event as JSONObject).planId("sourceId")
            check(item == null || item.planId("sourceId") == id)
            val actual = fetch("$base/calendar-events/$id") as JSONObject
            check(actual.planId("sourceId") == id && actual.planVersion() == event.planVersion() &&
                actual.getString("sourceType") == "native_event" && actual.getString("timezone") == sourceZoneId &&
                actual.getString("title") == title && actual.planAt("startAt") == from &&
                actual.planAt("endAt") == until && actual.getBoolean("allDay") == data.getBoolean("allDay") &&
                actual.planString("location").orEmpty() == data.getString("location") &&
                actual.planString("description").orEmpty() == data.getString("description") &&
                (actual.opt("reminderMinutes") as? Number)?.toInt() == minutes)
            if (data.getBoolean("allDay")) from.sourceDay() else from.atZone(zone).toLocalDate()
        }) { saved(it) }
    }
}
