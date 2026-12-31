package ro.sarbato.mobile

import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate

// Only held by the current account and event while the process remains alive.
internal class CalendarDraft(
    val id: String?, val version: Int?, val zoneId: String, val day: LocalDate, val program: Boolean,
    val title: String, val location: String, val notes: String, val start: Instant?, val end: Instant?,
    val allDay: Boolean, val minutes: String, val intent: PlanIntent.State?
) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || flow.event.status != "active" ||
            !flow.event.capabilities.containsAll(listOf("calendar.read", "calendar.write"))) return false
        flow.page("Reluarea activității", { flow.home() }, flow.event.title)
        flow.retainDuringRestore(this)
        flow.saveForm = { this }
        flow.button("Reîncarcă formularul", false) { restore(flow) }
        flow.planning {
            if (!can("calendar.write") || !can("calendar.read")) {
                flow.home()
                return@planning
            }
            val back: () -> Unit = { agenda(day, program) }
            val select: (LocalDate) -> Unit = { agenda(it, program) }
            if (id == null) {
                appointment(null, day, back, select, program, this@CalendarDraft)
            } else load({ base ->
                (fetch("$base/calendar-events/$id") as JSONObject).also {
                    check(it.planId("sourceId") == id && it.getString("sourceType") == "native_event")
                }
            }) { current ->
                if (!current.getBoolean("editable")) back()
                else if (current.planVersion() != version || zoneId != zone.id) {
                    flow.page("Activitatea s-a schimbat", back, flow.event.title)
                    flow.text("Modificările tale nu s-au salvat. Verifică activitatea înainte să o editezi din nou.")
                    flow.text("Titlul tău · $title").setTextIsSelectable(true)
                    flow.text("Titlul salvat · ${current.getString("title")}")
                    flow.text("Început ales · ${date(start)} · $zone")
                    flow.text("Sfârșit ales · ${date(end)} · $zone")
                    if (location.isNotBlank()) flow.text(location).setTextIsSelectable(true)
                    if (notes.isNotBlank()) flow.text(notes).setTextIsSelectable(true)
                    flow.button("Vezi activitatea salvată") {
                        val actual = requireNotNull(current.planAt("startAt")).atZone(zone).toLocalDate()
                        openSource(current, actual, { select(actual) }, program, select)
                    }
                } else appointment(current, day, back, select, program, this@CalendarDraft)
            }
        }
        return true
    }
}
