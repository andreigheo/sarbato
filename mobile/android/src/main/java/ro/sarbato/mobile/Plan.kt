package ro.sarbato.mobile

import android.app.AlertDialog
import android.app.DatePickerDialog
import android.app.TimePickerDialog
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.drawable.InsetDrawable
import android.graphics.drawable.RippleDrawable
import android.net.Uri
import android.widget.Button
import android.widget.LinearLayout
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale
import java.util.UUID

internal fun WorkspaceFlow.plan() = planning { phases() }
internal fun WorkspaceFlow.tasks() = planning { taskList() }
internal fun WorkspaceFlow.task(id: String) = planning { detail(id) { flow.home() } }
internal fun WorkspaceFlow.newTask() = planning { editTask(back = { flow.home() }) }
internal fun WorkspaceFlow.calendar() = planning { agenda(today, false) }
internal fun WorkspaceFlow.timeline() = planning { agenda(eventDate ?: today, true) }

// Keep the full native target. Only the outline and selected surface are inset.
internal fun WorkspaceFlow.segmentSelector(labels: List<String>, selected: Int = 0, prominent: Boolean = false,
                                           clicked: (Int) -> Unit) {
    fun labelSize(label: String) = if (label.length > 10) 19 else 22
    val widths = ui.segmentWidths(labels, size = ::labelSize)
    val stacked = widths == null
    val inset = if (stacked) 0 else (ui.minTouch - ui.gap(if (prominent) 74 else 65)).coerceIn(0, ui.minTouch / 4)
    val insetTop = inset / 2
    val insetBottom = inset - insetTop
    val row = LinearLayout(activity).apply {
        orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
        val outline = ui.box(if (prominent) ui.directoryTint else ui.paper, radius = 14).apply {
            if (!prominent) setStroke(ui.gap(1).coerceAtLeast(1), ui.directoryRule)
        }
        background = InsetDrawable(outline, 0, insetTop, 0, insetBottom)
        setPadding(0, 0, 0, 0)
    }
    labels.forEachIndexed { index, label ->
        val tab = formButton(label, false) { clicked(index) }.apply {
            isSelected = index == selected
            isEnabled = !isSelected
            ui.style(this, labelSize(label), if (isSelected) 750 else 490,
                false, if (isSelected && prominent) PAPER else if (isSelected) PLUM else INK)
            val surface = if (isSelected) ui.box(if (prominent) PLUM else ui.directoryTint, radius = 14)
                else RippleDrawable(ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper, radius = 14))
            background = InsetDrawable(surface, 0, insetTop, 0, insetBottom)
            minWidth = 0
            minimumWidth = 0
            minHeight = ui.minTouch
            minimumHeight = ui.minTouch
            isSingleLine = false
            setPadding(ui.gap(4), insetTop + ui.gap(4), ui.gap(4), insetBottom + ui.gap(4))
        }
        row.addView(tab, if (widths == null) LinearLayout.LayoutParams(-1, -2)
            else LinearLayout.LayoutParams(widths[index], -2, 1f))
    }
    add(row, if (prominent && ui.height >= ui.width * 2) 39 else if (prominent) 29 else 10)
}

internal fun WorkspaceFlow.planAction(label: String, primary: Boolean = true, click: () -> Unit): Button =
    formButton(label, primary, click).apply {
        val inset = ((ui.minTouch - ui.gap(70)) / 2).coerceIn(0, ui.minTouch / 8)
        background = InsetDrawable(background, 0, inset, 0, inset)
        minHeight = ui.minTouch
        minimumHeight = ui.minTouch
        isSingleLine = false
        val vertical = inset + ui.gap(7)
        setPadding(ui.gap(14), vertical, ui.gap(14), vertical)
    }

internal fun WorkspaceFlow.planButton(label: String, primary: Boolean = true, click: () -> Unit) =
    planAction(label, primary, click).also { add(it, 5) }

internal fun WorkspaceFlow.planning(open: PlanSession.() -> Unit) {
    val selected = event.id
    val endpoint = path("/bootstrap")
    request(call = {
        val bootstrap = fetch(endpoint) as JSONObject
        val workspace = bootstrap.getJSONObject("workspace")
        check(workspace.getString("id") == selected)
        val grants = bootstrap.getJSONObject("membership").getJSONArray("capabilities")
        PlanSession(this@planning, selected, ZoneId.of(workspace.getString("timezone")),
            workspace.planString("eventDate")?.let(LocalDate::parse),
            List(grants.length(), grants::getString).toSet(), workspace.getString("status") == "active",
            workspace.planString("currency"))
    }) { session ->
        if (event.id == selected) session.open()
    }
}

internal fun JSONObject.planString(key: String) = (opt(key) as? String)?.takeIf(String::isNotBlank)
internal fun JSONObject.planItems(key: String = "items"): List<JSONObject> =
    getJSONArray(key).let { array -> List(array.length(), array::getJSONObject) }
internal fun JSONObject.planId(key: String = "id") = UUID.fromString(getString(key)).toString()
internal fun JSONObject.planVersion() = getInt("version").also { check(it > 0) }
internal fun JSONObject.planAt(key: String) = planString(key)?.let(Instant::parse)
internal val planRo = Locale.forLanguageTag("ro-RO")
internal fun LocalDate.planDate(pattern: String = "d MMMM yyyy"): String =
    format(DateTimeFormatter.ofPattern(pattern, planRo)).replaceFirstChar { it.titlecase(planRo) }

internal class PlanSession(
    val flow: WorkspaceFlow,
    val workspaceId: String,
    val zone: ZoneId,
    val eventDate: LocalDate?,
    private val grants: Set<String>,
    private val active: Boolean,
    val workspaceCurrency: String? = null
) {
    // Keep the entry point when a detail page reloads its parent within this session.
    var directFromMore = false
    var attendanceReturn: (() -> Unit)? = null
    val today: LocalDate get() = LocalDate.now(zone)
    fun restrictSearchAccess() = flow.restrictSearchAccess(workspaceId, grants)
    fun can(capability: String) = capability in grants && (active || capability.endsWith(".read"))
    fun requireAccess(capability: String): Boolean {
        if (can(capability)) return true
        flow.message("Nu ai acces la această acțiune în evenimentul selectat.")
        return false
    }

    // Bind requests and subsequent callbacks to the same selection, even after a dialog.
    fun <T> load(call: SarbatoApi.(String) -> T, done: (T) -> Unit) {
        if (flow.event.id != workspaceId) return
        val base = flow.path("")
        flow.request(call = { call(base) }) { result ->
            if (flow.event.id == workspaceId) done(result)
        }
    }

    fun date(at: Instant?, pattern: String = "d MMM yyyy · HH:mm"): String =
        at?.atZone(zone)?.format(DateTimeFormatter.ofPattern(pattern, planRo)) ?: "Fără dată"

    fun pickDate(day: LocalDate, chosen: (LocalDate) -> Unit) {
        DatePickerDialog(flow.activity, { _, year, month, dayOfMonth ->
            chosen(LocalDate.of(year, month + 1, dayOfMonth))
        }, day.year, day.monthValue - 1, day.dayOfMonth).show()
    }

    fun pickTime(day: LocalDate, time: LocalTime, chosen: (Instant) -> Unit) {
        TimePickerDialog(flow.activity, { _, hour, minute ->
            val local = LocalDateTime.of(day, LocalTime.of(hour, minute))
            val offsets = zone.rules.getValidOffsets(local)
            when (offsets.size) {
                0 -> flow.message("Ora aleasă nu există în $zone din cauza schimbării orei. Alege altă oră.")
                1 -> chosen(local.toInstant(offsets.single()))
                else -> choose("Ora apare de două ori", offsets.map { "UTC$it" }) {
                    chosen(local.toInstant(offsets[it]))
                }
            }
        }, time.hour, time.minute, true).show()
    }

    fun pickInstant(current: Instant?, default: LocalDate = today, chosen: (Instant) -> Unit) {
        val local = current?.atZone(zone)
        pickDate(local?.toLocalDate() ?: default) {
            pickTime(it, local?.toLocalTime() ?: LocalTime.of(10, 0), chosen)
        }
    }

    fun choose(title: String, options: List<String>, chosen: (Int) -> Unit) {
        AlertDialog.Builder(flow.activity).setTitle(title).setItems(options.toTypedArray()) { _, index ->
            if (flow.event.id == workspaceId) chosen(index)
        }.setNegativeButton("Renunță", null).show()
    }

    fun tabs(labels: List<String>, selected: Int, clicked: (Int) -> Unit) {
        val row = LinearLayout(flow.activity)
        if (flow.activity.resources.configuration.fontScale > 1.25f) row.orientation = LinearLayout.VERTICAL
        val ui = flow.ui
        row.background = ui.box(if (ui.dark) 0xff29202b.toInt() else 0xfff0eeec.toInt(),radius = 14)
        row.setPadding(4,4,4,4)
        labels.forEachIndexed { index, label ->
            val control = flow.ui.action(label, primary = selected == index) { clicked(index) }
            control.isSelected = selected == index
            control.isEnabled = !control.isSelected
            ui.style(control, if (label.length > 10) 19 else 23, if (control.isSelected) 700 else 490, false, INK)
            control.background = if (!control.isSelected) null else
                ui.box(if (ui.dark) 0xff50334d.toInt() else 0xffe6d5e4.toInt(),radius = 14)
            control.minHeight = ui.minTouch
            control.minimumHeight = ui.minTouch
            control.minimumWidth = 0
            control.isSingleLine = false
            control.setPadding(ui.px(3),ui.px(6),ui.px(3),ui.px(6))
            val param = if (row.orientation == LinearLayout.VERTICAL) LinearLayout.LayoutParams(-1, -2)
            else LinearLayout.LayoutParams(0, -2, 1f)
            if (index > 0) {
                if (row.orientation == LinearLayout.VERTICAL) param.topMargin = flow.ui.px(6)
                else param.marginStart = flow.ui.px(6)
            }
            row.addView(control, param)
        }
        flow.add(row)
    }

    fun share(title: String, content: String) {
        flow.confirm(title, content, "Alege aplicația") {
            chooseShareApp(title, content)
        }
    }

    internal fun chooseShareApp(title: String, content: String) {
        if (flow.event.id != workspaceId) return
        val send = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_TEXT, content)
        }
        flow.activity.startActivity(Intent.createChooser(send, title))
    }

    fun range(day: LocalDate, days: Long): String {
        val from = day.atStartOfDay(zone).toInstant()
        val to = day.plusDays(days).atStartOfDay(zone).toInstant().minusMillis(1)
        return "/calendar-events?from=" + Uri.encode(from.toString()) + "&to=" + Uri.encode(to.toString())
    }
}

/** A form keeps its key for an identical submit, including after a lost response. */
internal class PlanIntent(private var last: State? = null) {
    class State(val payload: String, val key: String)
    fun snapshot(): State? = last
    fun keyFor(data: JSONObject): String {
        val encoded = data.toString()
        last?.let { if (it.payload == encoded) return it.key }
        val state = State(encoded, UUID.randomUUID().toString())
        last = state
        return state.key
    }
}
