package ro.sarbato.mobile

import android.app.TimePickerDialog
import android.widget.EditText
import android.widget.ImageButton
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.ResolverStyle

private val hourFormat = DateTimeFormatter.ofPattern("HH:mm", planRo).withResolverStyle(ResolverStyle.STRICT)
private val coverDates = listOf("uuuu-MM-dd", "d.M.uuuu", "d/M/uuuu", "d MMMM uuuu").map {
    DateTimeFormatter.ofPattern(it, planRo).withResolverStyle(ResolverStyle.STRICT)
}

private fun calendarDate(raw: String): LocalDate? = coverDates.firstNotNullOfOrNull {
    runCatching { LocalDate.parse(raw.trim().lowercase(planRo), it) }.getOrNull()?.takeIf { d -> d.year in 1000..9999 }
}

private fun clock(raw: String) = runCatching { LocalTime.parse(raw.trim(), hourFormat) }.getOrNull()

// Imported UTC fields hold the wall-clock time in onboarding. Match invitationDisplayTime.
internal fun studioMomentTime(value: String): String {
    val raw = value.trim()
    return if (raw.endsWith("Z", true) && runCatching { OffsetDateTime.parse(raw) }.isSuccess)
        raw.substring(11, 16) else raw
}

private fun countdownInstant(raw: String, zone: ZoneId?): Instant? =
    runCatching { OffsetDateTime.parse(raw).toInstant() }.getOrNull() ?: runCatching {
        val local = LocalDateTime.parse(raw)
        local.toInstant(requireNotNull(zone).rules.getValidOffsets(local).single())
    }.getOrNull()

internal fun studioCountdown(value: String, now: Instant = Instant.now(),
                             zone: ZoneId? = null): List<Pair<String, String>> {
    val target = countdownInstant(value.trim(), zone)
    val seconds = target?.let { Duration.between(now, it).seconds.coerceAtLeast(0L) }
    val units = seconds?.let { listOf(it / 86400, it / 3600 % 24, it / 60 % 60, it % 60) }
    val singular = listOf("zi", "oră", "minut", "secundă")
    return listOf("zile", "ore", "minute", "secunde").mapIndexed { i, label ->
        val amount = units?.get(i)
        (amount?.toString()?.padStart(2, '0') ?: "N/A") to if (amount == 1L) singular[i] else label
    }
}

// Older drafts contain a local timestamp. Resolve it only with an event zone,
// never the phone clock zone. This copy is for display, not an edit to the draft.
private fun JSONObject.localTimers() = getJSONObject("document").planItems("sections").filter {
    it.optBoolean("visible", true) && it.studioKind() == "countdown"
}.map { it.getJSONObject("content") }.filter {
    it.planString("timezone") == null && it.planString("date")?.let { raw ->
        runCatching { LocalDateTime.parse(raw) }.isSuccess
    } == true
}

internal fun JSONObject.needsCountdownZone() = localTimers().isNotEmpty()

internal fun JSONObject.withCountdownZone(zone: ZoneId?): JSONObject {
    if (zone == null || !needsCountdownZone()) return this
    return studioCopy().also { copy -> copy.localTimers().forEach { it.put("timezone", zone.id) } }
}

internal fun JSONObject.timerZone(): ZoneId? =
    planString("timezone")?.let { runCatching { ZoneId.of(it) }.getOrNull() }

private fun EditText.invalid(reason: String): Boolean {
    requestFocus()
    error = reason
    return false
}

internal fun validateCoverClock(content: JSONObject, inputs: Map<String, EditText>): Boolean {
    val day = inputs.getValue("date")
    val time = inputs.getValue("hour")
    if (day.clean().isNotEmpty() && day.clean() != content.planString("date") && calendarDate(day.clean()) == null)
        return day.invalid("Introdu o dată reală în format ZZ.LL.AAAA, AAAA-LL-ZZ sau cu luna în litere.")
    if (time.clean().isNotEmpty() && time.clean() != content.planString("hour") && clock(time.clean()) == null)
        return time.invalid("Scrie ora în format HH:mm, de la 00:00 la 23:59.")
    return true
}

internal fun WorkspaceFlow.countdownFields(plan: PlanSession, content: JSONObject, cover: JSONObject?,
    design: JSONObject, title: EditText, preview: LinearLayout, done: () -> Unit): () -> Boolean {
    val original = content.planString("date").orEmpty()
    val current = countdownInstant(original, content.timerZone() ?: plan.zone)?.atZone(plan.zone)
    val initialDate = current?.toLocalDate() ?: calendarDate(original.substringBefore("T"))
        ?: plan.eventDate.takeIf { original.isEmpty() }
    val initialTime = current?.toLocalTime() ?: clock(original.substringAfter("T", "").take(5))
    fun withPicker(field: EditText, action: String, icon: Int, choose: () -> Unit) {
        val row = LinearLayout(activity).apply { gravity = android.view.Gravity.CENTER_VERTICAL }
        if (activity.resources.configuration.fontScale <= 1.15f) {
            val caption = requireNotNull(ui.content.getChildAt(ui.content.indexOfChild(field) - 1))
            ui.content.removeView(caption)
            row.addView(caption,ui.px(102),-2)
        }
        ui.content.removeView(field)
        row.addView(field, LinearLayout.LayoutParams(0, -2, 1f))
        row.addView(ImageButton(activity).apply {
            contentDescription = action
            setImageResource(icon)
            setColorFilter(ui.brandColor)
            background = android.graphics.drawable.InsetDrawable(ui.box(ui.directoryTint, radius = 12), ui.gap(6))
            ui.fitIcon(this, 32)
            setOnClickListener { choose() }
        }, LinearLayout.LayoutParams(ui.minTouch, ui.minTouch).apply { marginStart = ui.px(10) })
        add(row, 6)
    }
    val date = input("Data", initialDate?.toString().orEmpty(), limit = 32)
    withPicker(date, "Alege data", R.drawable.calendar) {
        plan.pickDate(calendarDate(date.clean()) ?: plan.today) { date.setText(it.toString()) }
    }
    val hour = input("Ora", initialTime?.format(hourFormat).orEmpty(), limit = 8)
    var selected = current?.toInstant()
    withPicker(hour, "Alege ora", R.drawable.reset_clock) {
        val day = calendarDate(date.clean())
        if (day == null) date.invalid("Alege mai întâi o dată.")
        else plan.pickTime(day, clock(hour.clean()) ?: LocalTime.NOON) {
            selected = it
            hour.setText(it.atZone(plan.zone).format(hourFormat))
        }
    }
    val show = check("Arată orele", content.optBoolean("showHours", true))
    text("Ora evenimentului · ${plan.zone.id}")
    button("Gata", click = done)
    val coverDate = calendarDate(cover?.planString("date").orEmpty())
    val coverHour = clock(cover?.planString("hour").orEmpty())
    if (coverDate != null) {
        button(if (coverHour == null) "Preia data de pe copertă" else "Preia data și ora de pe copertă", false) {
            selected = null
            date.setText(coverDate.toString())
            coverHour?.let { hour.setText(it.format(hourFormat)) }
        }
    }
    text("Pe Android poți afișa doar zilele. Pe web sunt vizibile toate unitățile.")
    val heading = ui.paperHeading(design, content)
    preview.addView(heading, -1, -2)
    val counter = ui.text("", 23, 640)
    ui.applyStudioText(counter, design, content, "date", false)
    counter.gravity = android.view.Gravity.CENTER
    counter.background = ui.box(android.graphics.Color.TRANSPARENT, ui.brandColor, 6)
    counter.setPadding(ui.px(8),ui.px(12),ui.px(8),ui.px(12))
    preview.addView(counter, android.widget.LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.px(14) })
    if (design.optString("template") == "bujor") {
        preview.addView(ui.embroideredBand(content, top = false, blossom = true),
            android.widget.LinearLayout.LayoutParams(-1, ui.px(160)).apply { topMargin = ui.px(22) })
    }
    fun target(report: Boolean): Instant? {
        val day = calendarDate(date.clean())
        val time = clock(hour.clean())
        if (day == null || time == null) {
            if (report) {
                if (day == null) date.invalid("Alege o dată validă sau scrie AAAA-LL-ZZ.")
                else hour.invalid("Scrie ora în format HH:mm.")
            }
            return null
        }
        val local = day.atTime(time)
        selected?.let { instant ->
            val previous = instant.atZone(plan.zone)
            if (previous.toLocalDate() == day && previous.toLocalTime().format(hourFormat) == hour.clean()) return instant
        }
        val offsets = plan.zone.rules.getValidOffsets(local)
        if (offsets.size != 1) {
            if (report) hour.invalid(if (offsets.isEmpty()) "Ora nu există în această zi. Alege altă oră."
                else "Ora se repetă. Folosește „Alege ora” pentru a preciza fusul.")
            return null
        }
        return local.toInstant(offsets.single())
    }
    var largeType: Boolean? = null
    fun display() {
        val instant = target(false)
        val label = title.clean().ifBlank { "Timp rămas" }
        if (heading.text.toString() != label) heading.text = label
        val large = !show.isChecked && instant != null && instant.isAfter(Instant.now())
        if (largeType != large) {
            largeType = large
            if (!content.textFormat("date", "mobile").has("fontSize")) {
                counter.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,
                    ui.px(if (large) 64 else 23) * activity.resources.configuration.fontScale)
            }
            counter.typeface = if (large) android.graphics.Typeface.create(ui.studioTitleFace(design.studioFont()),
                android.graphics.Typeface.ITALIC) else activity.resources.getFont(R.font.inter)
        }
        val displayText = when {
            instant == null -> "Alege data și ora."
            !instant.isAfter(Instant.now()) -> "Momentul a trecut."
            else -> studioCountdown(instant.toString()).take(if (show.isChecked) 4 else 1)
                .joinToString(" · ") { (amount, label) -> "$amount $label" }
        }
        if (counter.text.toString() != displayText) counter.text = displayText
    }
    show.setOnCheckedChangeListener { _, _ -> display() }
    val watcher = object : android.text.TextWatcher {
        override fun beforeTextChanged(s: CharSequence, start: Int, count: Int, after: Int) = Unit
        override fun onTextChanged(s: CharSequence, start: Int, before: Int, count: Int) = display()
        override fun afterTextChanged(s: android.text.Editable) = Unit
    }
    date.addTextChangedListener(watcher)
    hour.addTextChangedListener(watcher)
    title.addTextChangedListener(watcher)
    display()
    val tick = object : Runnable {
        override fun run() {
            if (!counter.isAttachedToWindow) return
            if (counter.isShown) display()
            counter.postDelayed(this, 1000)
        }
    }
    counter.addOnAttachStateChangeListener(object : android.view.View.OnAttachStateChangeListener {
        override fun onViewAttachedToWindow(view: android.view.View) { view.post(tick) }
        override fun onViewDetachedFromWindow(view: android.view.View) { view.removeCallbacks(tick) }
    })
    if (counter.isAttachedToWindow) counter.postDelayed(tick, 1000)
    return save@{
        val value = target(true) ?: return@save false
        if (value != current?.toInstant() || runCatching { OffsetDateTime.parse(original) }.isFailure ||
            content.timerZone() != plan.zone) {
            content.put("date", value.atZone(plan.zone).toOffsetDateTime().format(DateTimeFormatter.ISO_OFFSET_DATE_TIME))
            content.put("timezone", plan.zone.id)
        }
        if (content.has("showHours") || !show.isChecked) content.put("showHours", show.isChecked)
        true
    }
}

internal fun validMomentHour(value: String) = clock(value) != null

internal fun validStudioMoments(items: JSONArray): Boolean = items.length() > 0 && (0 until items.length()).all {
    val item = items.optJSONObject(it)
    item != null && item.opt("title") is String && item.optString("title").isNotBlank() &&
        clock(studioMomentTime(item.optString("time"))) != null && (item.isNull("detail") || item.opt("detail") is String)
}

internal fun WorkspaceFlow.scheduleFields(plan: PlanSession, items: JSONArray, reopen: () -> Unit,
                                         collect: () -> Boolean, design: JSONObject, content: JSONObject,
                                         cover: JSONObject?, sectionTitle: EditText) {
    if (items.length() == 0) text("Adaugă primul moment din program.")
    fun editMoment(index: Int) {
        if (!collect()) return
        val original = items.optJSONObject(index)
        val updating = index < items.length()
        val zone = original?.planString("timezone") ?: plan.zone.id
        val oldTime = studioMomentTime(original?.planString("time").orEmpty())
        var dirty = false
        val editorLabel = if (updating) "Editează momentul" else "Adaugă moment"
        sectionPage("Invitația mea", {
            if (dirty) confirm("Renunți la modificări?", "Modificările acestui moment nu au fost aplicate.", "Renunță", reopen)
            else reopen()
        })
        val preview = schedulePaper(design,content,cover,items,selected=index)
        momentSheet(editorLabel)
        val oldTitle = original?.planString("title").orEmpty()
        val oldDetail = original?.planString("detail").orEmpty()
        val title = momentInput("Titlu", oldTitle, 240)
        val time = momentInput("Ora", oldTime, 8)
        val detail = momentInput("Locație", oldDetail, 1000)
        val originalValues = listOf(oldTitle,oldTime,oldDetail)
        val fields = listOf(title,time,detail)
        val reset = ui.action("Anulează modificările",false) {
            fields.zip(originalValues).forEach { (field,value) -> field.setText(value); field.error = null }
        }.apply { isEnabled = false; alpha = .5f }
        fun refresh() {
            dirty = fields.map { it.clean() } != originalValues
            reset.isEnabled = dirty
            reset.alpha = if (dirty) 1f else .5f
            preview?.first?.text = title.clean().ifBlank { "Moment nou" }
            preview?.second?.text = time.clean().ifBlank { "–:–" }
        }
        fields.forEach { it.typographyWatch(::refresh) }
        button("Gata") {
            val name = title.requiredText(1) ?: return@button
            val h = clock(time.clean())
            if (h == null) {
                time.invalid("Scrie ora în format HH:mm, de la 00:00 la 23:59.")
                return@button
            }
            val row = original?.studioCopy() ?: JSONObject().put("timezone", zone)
            if (oldTime != time.clean()) row.put("time", h.format(hourFormat))
            row.put("title", name).put("detail", detail.clean())
            items.put(index, row)
            reopen()
        }
        add(reset)
        text("Ora locală · $zone")
        fun chooseTime() {
            val current = clock(time.clean()) ?: LocalTime.NOON
            TimePickerDialog(activity, { _, h, m -> time.setText(LocalTime.of(h, m).format(hourFormat)) },
                current.hour, current.minute, true).show()
        }
        val timeRow = time.parent as? LinearLayout
        if (timeRow == null || timeRow === ui.content) button("Alege ora", false, ::chooseTime)
        else timeRow.addView(ImageButton(activity).apply {
            contentDescription = "Alege ora"
            setImageResource(R.drawable.reset_clock)
            setColorFilter(ui.brandColor)
            background = android.graphics.drawable.InsetDrawable(ui.box(ui.directoryTint, radius = 12), ui.gap(6))
            ui.fitIcon(this, 32)
            setOnClickListener { chooseTime() }
        }, LinearLayout.LayoutParams(ui.minTouch, ui.minTouch).apply { marginStart = ui.px(10) })
        text("Modifici doar programul din invitație. Planul evenimentului rămâne neschimbat.")
        if (updating) button("Elimină momentul", false) {
            confirm("Elimini momentul?", "Va dispărea numai din invitație.", "Elimină") {
                content.removeProgramItem(items,index)
                reopen()
            }
        }
    }
    fun move(index: Int, other: Int) {
        if (index == other || !collect()) return
        val name = items.optJSONObject(index)?.planString("title") ?: "Moment"
        content.insertMoment(items,index,other)
        reopen()
        ui.content.announceForAccessibility("$name · Poziția ${other + 1} din ${items.length()}")
    }
    schedulePaper(design,content,cover,items,sectionTitle,onEdit = ::editMoment)
    if (items.length() > 0) momentSheet("Program")
    momentRows(items,::editMoment,::move)
    button("Adaugă moment", false) { editMoment(items.length()) }.apply {
        val plus = requireNotNull(activity.getDrawable(R.drawable.people_directory_plus)).mutate()
        plus.setTint(ui.brandColor)
        plus.setBounds(0, 0, ui.iconPx(26), ui.iconPx(26))
        setCompoundDrawables(plus,null,null,null)
    }
}
