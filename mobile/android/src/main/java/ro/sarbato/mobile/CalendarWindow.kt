package ro.sarbato.mobile

import org.json.JSONObject
import java.time.LocalDate
import java.time.ZoneId

internal data class CalendarWindow(
    val rows: Map<LocalDate, List<JSONObject>>, val limited: Boolean
)

private val programSources = setOf("native_event", "wedding_event", "booking")

private fun List<JSONObject>.atCalendarLimit(): Boolean {
    if (size >= 2000) return true
    val counts = groupingBy { it.getString("sourceType") }.eachCount()
    if (counts.any { (source, n) -> n >= when (source) {
        "native_event", "task_start", "task_due" -> 1000
        "wedding_event" -> 200
        else -> 500
    } }) return true
    return (counts["task_start"] ?: 0) + (counts["task_due"] ?: 0) >= 1000 &&
        filter { it.getString("sourceType") in setOf("task_start", "task_due") }
            .distinctBy { it.getString("sourceId") }.size >= 1000
}

internal fun JSONObject.activityZone(fallback: ZoneId): ZoneId =
    planString("timezone")?.let { ZoneId.of(it) } ?: fallback

private fun JSONObject.includesDay(day: LocalDate, zone: ZoneId): Boolean {
    val start = requireNotNull(planAt("startAt"))
    val end = planAt("endAt")
    if (getBoolean("allDay")) {
        val local = activityZone(zone)
        return day >= start.atZone(local).toLocalDate() && day <= (end ?: start).atZone(local).toLocalDate()
    }
    val midnight = day.atStartOfDay(zone).toInstant()
    return start < day.plusDays(1).atStartOfDay(zone).toInstant() &&
        (start >= midnight || end != null && end > midnight)
}

// Nest filters starts, not overlaps. Include the preceding month for multi-day activities
// and the following two days for all-day dates entered in a different time zone.
internal fun SarbatoApi.calendarWindow(session: PlanSession, base: String, first: LocalDate, days: Int,
                                       program: Boolean): CalendarWindow {
    var limited = false
    val items = linkedMapOf<String, JSONObject>()
    fun read(day: LocalDate, length: Int) {
        val batch = (fetch(base + session.range(day, length.toLong())) as JSONObject).planItems()
        if (batch.atCalendarLimit()) {
            if (length > 1) {
                val half = length / 2
                read(day, half)
                read(day.plusDays(half.toLong()), length - half)
                return
            }
            limited = true
        }
        for (row in batch) {
            if (!session.calendarEntryPermitted(row) || program && row.getString("sourceType") !in programSources) continue
            items[row.getString("id")] = row
        }
    }
    read(first.minusDays(35), days + 37)
    val sorted = items.values.sortedBy { it.planAt("startAt") }
    val rows = (0 until days).associate { offset ->
        val day = first.plusDays(offset.toLong())
        day to sorted.filter { it.includesDay(day, session.zone) }
    }
    return CalendarWindow(rows.filterValues { it.isNotEmpty() }, limited)
}
