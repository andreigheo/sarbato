package ro.sarbato.mobile

import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.provider.CalendarContract
import android.widget.ImageView
import android.widget.LinearLayout
import android.view.Gravity
import android.view.View
import android.widget.Toast
import org.json.JSONObject
import java.time.ZoneId
import java.time.format.DateTimeFormatter

internal fun InviteActivity.guideError(error: Throwable) {
    if (error is ApiError && error.status in setOf(401, 403, 410)) expired()
    else showDialog(AlertDialog.Builder(this).setTitle("Acțiune indisponibilă")
        .setMessage(if (error is ApiError) error.explanation else "Verifică internetul și încearcă din nou.")
        .setPositiveButton("Înapoi", null))
}

private fun InviteActivity.guideChanged() {
    rsvpPage("Ghidul s-a schimbat", ::companionGuide)
    label("Verifică din nou programul și alocările grupului înainte de a continua.")
    action("Actualizează") { companionGuide() }
}

// The access grant and the itinerary may change while a dialog is open.
private fun InviteActivity.withCurrentGuide(matches: (JSONObject) -> Boolean, proceed: () -> Unit) {
    val generation = accessGeneration
    request({ target -> publicLink("/guest/bootstrap?token=" + Uri.encode(target.token)) as JSONObject }) { latest ->
        if (generation == accessGeneration && matches(latest)) proceed() else guideChanged()
    }
}

private fun InviteActivity.route(destination: String, caption: String = "Traseu spre $destination",
                                 current: (JSONObject) -> Boolean) {
    val button = action(caption, caption == "Deschide harta") {
        showDialog(AlertDialog.Builder(this).setTitle("Deschizi harta?")
            .setMessage("Aplicația de hărți va primi destinația $destination.")
            .setNegativeButton("Renunță", null)
            .setPositiveButton("Deschide") { _, _ -> withCurrentGuide(current) {
                try {
                    startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=" + Uri.encode(destination))))
                } catch (_: ActivityNotFoundException) {
                    Toast.makeText(this, "Nu există o aplicație de hărți instalată.", Toast.LENGTH_SHORT).show()
                } catch (_: SecurityException) {
                    Toast.makeText(this, "Nu se poate deschide harta pe acest telefon.", Toast.LENGTH_SHORT).show()
                }
            } })
    }
    if (caption == "Deschide harta") invitationButton(button, 456, map = true)
}

private fun JSONObject.destination(): String? {
    // The guest contract embeds coordinates only in the search query. Never
    // forward a guest URL or a server-supplied intent to another application.
    val query = optJSONObject("directions")?.planString("googleMaps")?.let { Uri.parse(it) }
        ?.takeIf { it.scheme == "https" && it.host == "www.google.com" && it.path == "/maps/search/" }
        ?.getQueryParameter("query")
    val coordinates = query?.split(',')?.takeIf { it.size == 2 }
    return if (coordinates != null && coordinates[0].toDoubleOrNull()?.let { it in -90.0..90.0 } == true &&
        coordinates[1].toDoubleOrNull()?.let { it in -180.0..180.0 } == true) query
    else planString("locationAddress") ?: planString("locationName")
}

private fun JSONObject.sameGuideEvent(expected: JSONObject): Boolean {
    val current = planItems("events").singleOrNull { it.planId() == expected.planId() } ?: return false
    return current.destination() == expected.destination() &&
        listOf("title","startAt","endAt","timezone","locationName","locationAddress").all {
            current.planString(it) == expected.planString(it)
        }
}

internal fun InviteActivity.eventActions(event: JSONObject) {
    event.destination()?.let { destination -> route(destination) { it.sameGuideEvent(event) } }
    val start = event.planAt("startAt") ?: return
    val title = event.getString("title")
    val place = listOfNotNull(event.planString("locationName"), event.planString("locationAddress")).joinToString(", ")
    action("Adaugă în calendar", false) {
        showDialog(AlertDialog.Builder(this).setTitle("Deschizi calendarul?")
            .setMessage("Aplicația de calendar va primi titlul „$title”, ora și locul evenimentului. Poți verifica datele înainte de salvare.")
            .setNegativeButton("Renunță", null)
            .setPositiveButton("Deschide") { _, _ -> withCurrentGuide({ it.sameGuideEvent(event) }) {
                val insert = Intent(Intent.ACTION_INSERT, CalendarContract.Events.CONTENT_URI).apply {
                    putExtra(CalendarContract.Events.TITLE, title)
                    putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, start.toEpochMilli())
                    event.planAt("endAt")?.takeIf { it > start }?.let {
                        putExtra(CalendarContract.EXTRA_EVENT_END_TIME, it.toEpochMilli())
                    }
                    if (place.isNotBlank()) putExtra(CalendarContract.Events.EVENT_LOCATION, place)
                    event.planString("timezone")?.let { putExtra(CalendarContract.Events.EVENT_TIMEZONE, it) }
                }
                try {
                    startActivity(insert)
                } catch (_: ActivityNotFoundException) {
                    Toast.makeText(this, "Nu există o aplicație de calendar instalată.", Toast.LENGTH_SHORT).show()
                } catch (_: SecurityException) {
                    Toast.makeText(this, "Nu se poate deschide calendarul pe acest telefon.", Toast.LENGTH_SHORT).show()
                }
            } })
    }
}

private fun JSONObject.travelTime(row: JSONObject, pattern: String, key: String = "departureAt"): String? {
    // The guest operations SQL serializes Prisma's UTC TIMESTAMP(3) without
    // a suffix. Honor explicit offsets too, without using the phone's zone.
    val raw = row.planString(key) ?: return null
    val departure = try {
        val parsed = DateTimeFormatter.ISO_DATE_TIME.parse(raw)
        val offset = parsed.query(java.time.temporal.TemporalQueries.offset()) ?: java.time.ZoneOffset.UTC
        java.time.LocalDateTime.from(parsed).toInstant(offset)
    } catch (_: java.time.format.DateTimeParseException) {
        return null
    }
    val eventId = row.planString("eventId") ?: row.planString("weddingEventId")
    val zones = planItems("events").filter { eventId == null || it.planString("id") == eventId }.mapNotNull { event ->
        event.planString("timezone")?.let { runCatching { ZoneId.of(it) }.getOrNull() }
    }.distinct()
    val zone = zones.singleOrNull()
    val value = departure.atZone(zone ?: ZoneId.systemDefault()).format(DateTimeFormatter.ofPattern(pattern, planRo))
    return if (zone != null) value else "$value · ora telefonului"
}

private fun JSONObject.allocations(key: String): List<JSONObject> {
    val ops = optJSONObject("operations") ?: return emptyList()
    if (ops.optJSONArray(key) == null) return emptyList()
    val household = getJSONObject("household")
    val guests = household.planItems("members").map { it.planId() }.toSet()
    val visible = planItems("events").map { it.planId() }.toSet()
    return ops.planItems(key).filter {
        val event = it.planString("eventId") ?: it.planString("weddingEventId")
        it.planString("guestId") in guests && (it.isNull("householdId") || it.planString("householdId") == household.planId()) &&
            (event == null || event in visible) && when (key) {
            "seating" -> it.planString("status") == "active" && event in visible && it.planString("planId") != null
            "transport" -> it.planString("status") == "assigned" && it.planString("planId") != null &&
                it.planString("routeId") != null
            "accommodation" -> it.planString("status") == "assigned" && it.planString("stayId") != null
            else -> false
        }
    }
}

private data class GuideScope(val household: String, val site: String)

private fun JSONObject.guideScope() =
    GuideScope(getJSONObject("household").planId(), getJSONObject("invitation").planId("siteId"))

private fun JSONObject.stillAssigned(original: JSONObject, guest: String, key: String, row: JSONObject): Boolean =
    guideScope() == original.guideScope() && allocations(key).any {
        it.planString("guestId") == guest && sameStudioValue(it, row)
    }

// Decorative illustration only. Seat numbers and guest-specific assignments
// come from the individual guide, never from the chairs in the artwork.
private fun InviteActivity.guideTable(caption: String) {
    val title = ui.text(caption, 62, 770, true).apply { isAccessibilityHeading = true }
    val table = ui.gap(240)
    val dividerInset = ui.gap(34)
    val compact = resources.configuration.fontScale > 1.15f ||
        title.paint.measureText(caption) > ui.px(440) - table - dividerInset - ui.gap(12)
    val rule = ui.px(1).coerceAtLeast(1)
    val space = ui.gap(if (compact) 18 else 35)
    ui.add(View(this).apply { setBackgroundColor(ui.directoryRule) }, ui.px(440), rule, space)
    val row = LinearLayout(this).apply {
        gravity = Gravity.CENTER
        orientation = if (compact) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
    }
    val size = if (compact) ui.gap(150) else table
    row.addView(ui.art(R.drawable.guide_table), size, size * 244 / 240)
    if (!compact) row.addView(View(this).apply { setBackgroundColor(ui.directoryRule) },
        LinearLayout.LayoutParams(rule, ui.gap(184)).apply { marginStart = dividerInset })
    val captionBlock = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        addView(title, -1, -2)
        addView(View(this@guideTable).apply { setBackgroundColor(0xffbf4940.toInt()) },
            LinearLayout.LayoutParams(ui.gap(86), ui.px(2).coerceAtLeast(1)).apply { topMargin = ui.gap(14) })
    }
    row.addView(captionBlock, if (compact) LinearLayout.LayoutParams(-1, -2) else LinearLayout.LayoutParams(0, -2, 1f))
    ui.add(row, ui.px(440), top = space)
    ui.add(View(this).apply { setBackgroundColor(ui.directoryRule) }, ui.px(440), rule, space)
}

private fun InviteActivity.guideRow(icon: Int, title: String, detail: String, go: () -> Unit) {
    val row = LinearLayout(this).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(96)
        isFocusable = true
        contentDescription = "$title · $detail"
        val ripple = android.util.TypedValue()
        theme.resolveAttribute(android.R.attr.selectableItemBackground, ripple, true)
        setBackgroundResource(ripple.resourceId)
        setOnClickListener { go() }
        setPadding(0, ui.gap(9), 0, ui.gap(9))
    }
    val side = minOf(ui.iconPx(52), ui.px(32))
    val next = minOf(ui.iconPx(32), ui.px(20))
    row.addView(ui.art(icon).apply { setColorFilter(ui.ink) }, side, side)
    val name = ui.text(title, 28, 720).apply { gravity = Gravity.START }
    val value = ui.text(detail, 24, 500)
    // Reserve only the measured label width, so short labels leave the room
    // number alongside its hotel. Long values get their own line.
    val titleWidth = kotlin.math.ceil(name.paint.measureText(title)).toInt() + ui.gap(16)
    val inset = ui.gap(30)
    val end = ui.gap(12)
    val large = resources.configuration.fontScale > 1.15f ||
        value.paint.measureText(detail) > ui.px(440) - side - next - titleWidth - inset - end
    val labels = LinearLayout(this).apply { if (large) orientation = LinearLayout.VERTICAL }
    labels.addView(name, if (large) -1 else titleWidth, -2)
    value.gravity = if (large) Gravity.START else Gravity.END
    labels.addView(value, if (large) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2, 1f))
    row.addView(labels, LinearLayout.LayoutParams(0,-2,1f).apply {
        marginStart = inset
        marginEnd = end
    })
    row.addView(ui.art(R.drawable.chevron).apply { rotation = -90f; setColorFilter(ui.ink) }, next, next)
    ui.add(row, ui.px(440))
    ui.add(View(this).apply { setBackgroundColor(ui.directoryRule) }, ui.px(440), ui.px(1).coerceAtLeast(1))
}

internal fun InviteActivity.companionGuide() {
    refreshGuestOnReturn = ::companionGuide
    request({ target -> publicLink("/guest/bootstrap?token=" + target.token) as JSONObject }) { data ->
        rsvpPage("Ghidul zilei", ::cover)
        refreshGuestOnReturn = ::companionGuide
        val flower = minOf(ui.px(180), ui.gap(230))
        ui.add(ui.art(R.drawable.rsvp_flower), flower, flower * 58 / 192, ui.gap(5))
        val household = data.getJSONObject("household")
        val members = household.planItems("members")
        val ids = members.map { it.planId() }.toSet()
        val events = data.planItems("events")
        val responses = data.getJSONObject("rsvp").planItems("responses").filter { it.planString("guestId") in ids }
        val sections = data.getJSONObject("invitation").getJSONObject("document").planItems("sections")
        val hero = sections.firstOrNull { it.optBoolean("visible",true) && it.optString("type") == "hero" }
        hero?.optJSONObject("content")?.planString("names")?.let { names ->
            ui.add(ui.text(names,84,660,true).apply {
                typeface = android.graphics.Typeface.create(invitationTypeface(resources),android.graphics.Typeface.ITALIC)
            },ui.px(450),top=ui.gap(12))
        }
        val attendance = events.filter { it.optBoolean("rsvpEnabled") }
        val confirmed = members.count { member -> attendance.any { event ->
            responses.any { it.planString("guestId") == member.planId() && it.planString("eventId") == event.planId() &&
                it.planString("attendance")?.lowercase() == "confirmed" }
        } }
        if (attendance.isNotEmpty() && confirmed > 0) {
            val status = if (confirmed == ids.size && attendance.size == 1) "Prezență confirmată"
                else "Participă · $confirmed din ${ids.size}"
            ui.add(ui.text(status,36,680).apply {
                setTextColor(0xff20492a.toInt())
                background = ui.box(0xffdbeed4.toInt(),radius = 28)
                minimumHeight = ui.gap(72)
                val mark = ui.inlineIcon(R.drawable.rsvp_checked, 40)
                val space = ui.gap(13)
                val side = (ui.px(346) - paint.measureText(status).toInt() - mark.bounds.width() - space) / 2
                if (confirmed == ids.size && attendance.size == 1 && side >= ui.gap(14)) {
                    setCompoundDrawablesRelative(mark, null, null, null)
                    compoundDrawablePadding = space
                    setPaddingRelative(side - 2, ui.gap(6), side - 2, ui.gap(6))
                } else setPaddingRelative(space, ui.gap(6), space, ui.gap(6))
            },ui.px(346),top=ui.gap(14))
        }
        label(household.getString("name") + if (ids.size == 1) " · O persoană" else " · ${ids.size} persoane")
        fun groupRows(key: String) = data.allocations(key)
        val seats = groupRows("seating")
        val tables = seats.groupBy { row -> listOf(row.planString("eventId"), row.planString("planId"),
            row.planString("tableId"), row.planString("tableLabel"), row.planString("tableName")) }
        for (rows in tables.values) {
            val row = rows.first()
            val table = row.planString("tableLabel") ?: row.planString("tableName") ?: continue
            val caption = if (table.startsWith("Masa", true)) table else "Masa $table"
            val assigned = rows.mapNotNull { it.planString("guestId") }.toSet()
            val moment = events.find { it.planId() == row.planString("eventId") }?.planString("title")
            if (tables.size == 1 && assigned == ids) {
                if (events.size > 1 && moment != null) label(moment)
                guideTable(caption)
            } else {
                val people = members.filter { it.planId() in assigned }.map { it.getString("displayName") }
                label(listOfNotNull(moment, caption).joinToString(" · "), true)
                label(people.joinToString(", "))
            }
        }
        val scope = data.guideScope()
        val travel = groupRows("transport")
        val rooms = groupRows("accommodation")
        val hasLogistics = seats.isNotEmpty() || travel.isNotEmpty() || rooms.isNotEmpty()
        val program = ui.text("Programul zilei", 32, 740, true).apply {
            isAccessibilityHeading = true
            isFocusableInTouchMode = true
        }
        if (hasLogistics && events.isNotEmpty()) {
            val moment = events.first()
            val detail = if (events.size > 1) "${events.size} momente" else
                listOfNotNull(data.travelTime(moment, "HH:mm", "startAt"), moment.planString("title")).joinToString(" · ")
            guideRow(R.drawable.calendar, "Program", detail) {
                program.requestFocus()
                ui.scroll.smoothScrollTo(0, program.top)
                program.sendAccessibilityEvent(android.view.accessibility.AccessibilityEvent.TYPE_VIEW_FOCUSED)
            }
        }
        for (row in travel.distinctBy { it.planString("routeId") }) {
            val detail = listOfNotNull(row.planString("routeName"), data.travelTime(row, "HH:mm z"))
            guideRow(R.drawable.guide_bus, "Transport", detail.joinToString(" · ").ifBlank { "Vezi ruta" }) {
                personalGuide(true, scope, row.planString("guestId"))
            }
        }
        for (row in rooms.distinctBy { it.planString("stayId") to it.planString("roomName") }) {
            val detail = listOfNotNull(row.planString("propertyName"), row.planString("roomName"))
            guideRow(R.drawable.guide_bed, "Cazare", detail.joinToString(" · ").ifBlank { "Vezi cazarea" }) {
                personalGuide(false, scope, row.planString("guestId"))
            }
        }
        if (hasLogistics) events.singleOrNull()?.let { event ->
            event.destination()?.let { destination ->
                route(destination, "Deschide harta") { it.sameGuideEvent(event) }
            }
        }
        action("Anunțuri și acces", false) { liveDay() }
        action("Cum ajung", false) { personalGuide(true, scope) }
        action("Locul meu și transportul", false) { personalGuide(false, scope) }
        action("Fotografii", false) { guestPhotos(events) }
        val submitted = !data.getJSONObject("rsvp").isNull("submissionId")
        val eligible = attendance.isNotEmpty() && members.any { !it.optBoolean("isPlusOne") }
        val open = data.rsvpOpen()
        when {
            submitted -> {
                action("Răspunsul meu", false) { showRsvp() }
                label(if (open && eligible) "Poți modifica răspunsul." else "Doar vizualizare")
            }
            !open -> {
                label(data.planString("closedMessage") ?: "Confirmările sunt închise.")
                action("Contactează gazdele", false) { rsvpContacts(household.planId()) }
            }
            eligible -> action("Confirmă prezența", false) { showRsvp() }
        }
        if (hasLogistics && events.isNotEmpty()) ui.add(program, ui.px(440), top = ui.gap(24))
        for (event in events) {
            label(event.getString("title"), true)
            event.planAt("startAt")?.let { at ->
                val zone = runCatching { ZoneId.of(event.getString("timezone")) }.getOrDefault(ZoneId.systemDefault())
                label(at.atZone(zone).format(DateTimeFormatter.ofPattern("d MMMM yyyy · HH:mm z", planRo)))
            }
            listOf("description", "dressCode", "locationName", "locationAddress").forEach { key ->
                event.planString(key)?.let { label(it) }
            }
            for (person in household.planItems("members")) {
                val answer = responses.find { it.planString("guestId") == person.planId() && it.planString("eventId") == event.planId() }
                val status = when (answer?.planString("attendance")?.lowercase()) {
                    "confirmed" -> "Participă"
                    "declined" -> "Nu participă"
                    "unsure" -> "Nehotărât"
                    else -> continue
                }
                label(person.getString("displayName") + " · " + status)
            }
            eventActions(event)
        }
        if (events.isEmpty()) label("Nu sunt încă momente publicate.")
        action("Actualizează", false) { companionGuide() }
    }
}

private fun InviteActivity.personalGuide(travel: Boolean, scope: GuideScope, guest: String? = null) {
    request({ target -> publicLink("/guest/bootstrap?token=" + Uri.encode(target.token)) as JSONObject }) { data ->
        if (scope != data.guideScope()) return@request guideChanged()
        val members = data.getJSONObject("household").planItems("members")
        val selected = if (guest == null) members.firstOrNull() else members.find { it.planId() == guest }
        rsvpPage(if (travel) "Cum ajung" else "Locul meu", ::companionGuide)
        if (selected == null) {
            label("Persoana nu mai apare în grupul acestei invitații.")
            action("Înapoi la ghid") { companionGuide() }
            return@request
        }
        val id = selected.planId()
        refreshGuestOnReturn = { personalGuide(travel, scope, id) }
        val name = selected.getString("displayName")
        if (travel) journeyHeading(data)
        if (members.size == 1) label(name, true)
        else action(name, false) {
            showDialog(AlertDialog.Builder(this).setTitle("Pentru cine?")
                .setItems(members.map { it.getString("displayName") }.toTypedArray()) { _, index ->
                    personalGuide(travel, scope, members[index].planId())
                }.setNegativeButton("Renunță", null))
        }.apply {
            contentDescription = "$name · Alege persoana din grup"
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            compoundDrawablePadding = ui.gap(18)
            setCompoundDrawablesRelative(
                ui.inlineIcon(R.drawable.plan_task_assignee, 39).apply { setTint(ui.brandColor) },
                null, ui.inlineIcon(R.drawable.chevron, 28).apply { setTint(ui.brandColor) }, null)
            setPaddingRelative(ui.gap(12), ui.gap(8), ui.gap(12), ui.gap(8))
            isSingleLine = false
        }
        if (travel) itinerary(data, id) else assignments(data, id, name)
        action("Vezi programul") { companionGuide() }
        action(if (travel) "Locul meu" else "Cum ajung", false) { personalGuide(!travel, scope, id) }
        val refresh = action("Actualizează", false) { personalGuide(travel, scope, id) }
        // A map or the Home key may leave an old seat visible on return. Dialogs
        // alone also change focus, so require a real Activity pause as well.
        var generation = accessGeneration
        val listener = android.view.ViewTreeObserver.OnWindowFocusChangeListener { focused ->
            if (focused && generation != accessGeneration && refresh.isAttachedToWindow && !isFinishing && !isDestroyed) {
                generation = accessGeneration
                personalGuide(travel, scope, id)
            }
        }
        refresh.viewTreeObserver.addOnWindowFocusChangeListener(listener)
        refresh.addOnAttachStateChangeListener(object : android.view.View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(view: android.view.View) = Unit
            override fun onViewDetachedFromWindow(view: android.view.View) {
                view.viewTreeObserver.takeIf { it.isAlive }?.removeOnWindowFocusChangeListener(listener)
            }
        })
    }
}

private fun InviteActivity.itinerary(data: JSONObject, guest: String) {
    val routes = data.allocations("transport")
    val mine = routes.filter { it.planString("guestId") == guest }
    if (mine.isEmpty()) label("Nu ai încă transport alocat. Poți consulta locațiile publicate mai jos.")
    mine.forEach { row ->
        val routeId = row.planId("routeId")
        fun groupSize(snapshot: JSONObject) = snapshot.allocations("transport").filter {
            it.planString("routeId") == routeId && it.planString("planId") == row.planString("planId")
        }.map { it.planId("guestId") }.distinct().size
        val count = groupSize(data)
        fun current(snapshot: JSONObject) = snapshot.stillAssigned(data, guest, "transport", row) && groupSize(snapshot) == count
        val origin = row.planString("originName")
        val destination = row.planString("destinationName")
        val pickup = row.planString("pickupStop") ?: origin
        val dropoff = row.planString("dropoffStop") ?: destination
        // The schedule is for the entire route. Do not assign departure times to intermediate stops.
        val start = listOfNotNull("Plecare", origin?.takeIf { it != pickup },
            data.travelTime(row, "d MMMM · HH:mm z")).joinToString(" · ")
        val end = listOfNotNull("Sosire", destination?.takeIf { it != dropoff },
            data.travelTime(row, "d MMMM · HH:mm z", "arrivalAt")).joinToString(" · ")
        stopDiagram(pickup, dropoff, start, end)
        val routeName = row.getString("routeName")
        val direction = when (row.planString("direction")) {
            "to_event" -> "Spre eveniment"
            "from_event" -> "De la eveniment"
            "round_trip" -> "Dus și întors"
            else -> null
        }
        val vehicle = row.planString("vehicleName")?.let { "Vehicul · $it" }
        val allocation = if (count == 1) "Un loc pentru grupul tău" else "$count locuri pentru grupul tău"
        action(routeName, false) {
            val details = listOfNotNull(direction, row.planString("planName"), vehicle,
                listOfNotNull(origin, destination).joinToString(" → ").takeIf { it.isNotBlank() }, allocation,
                pickup?.let { "Îmbarcare · $it" }, dropoff?.let { "Coborâre · $it" })
            withCurrentGuide(::current) {
                showDialog(AlertDialog.Builder(this).setTitle(routeName).setMessage(details.joinToString("\n"))
                    .setPositiveButton("Am înțeles", null))
            }
        }
        label(allocation)
        vehicle?.let { label(it) }
        if (pickup != null) route(pickup, "Deschide harta", ::current)
        if (dropoff != null && dropoff != pickup) route(dropoff, current = ::current)
    }
    val places = data.planItems("events").filter { it.destination() != null }
    if (places.isNotEmpty()) label("Locațiile evenimentului", true)
    else if (mine.isEmpty()) label("Organizatorii nu au publicat încă locațiile.")
    places.forEach { event ->
        label(event.getString("title"), true)
        event.planAt("startAt")?.let { at ->
            val zone = runCatching { ZoneId.of(event.getString("timezone")) }.getOrNull()
            if (zone != null) label(at.atZone(zone).format(DateTimeFormatter.ofPattern("d MMMM · HH:mm z", planRo)))
        }
        label(listOfNotNull(event.planString("locationName"), event.planString("locationAddress")).distinct().joinToString(" · "))
        route(requireNotNull(event.destination()), "Deschide harta") {
            it.guideScope() == data.guideScope() && it.sameGuideEvent(event)
        }
    }
}

private fun JSONObject.guideMenus(guest: String): List<JSONObject> {
    val member = getJSONObject("household").planItems("members").singleOrNull { it.planId() == guest }
        ?: return emptyList()
    if (!getJSONObject("rsvpConfig").optBoolean("menuSelection", true)) return emptyList()
    val audience = if (member.optBoolean("isChild")) "child" else "adult"
    val selected = getJSONObject("rsvp").planItems("selections").filter { it.planString("guestId") == guest }
        .mapNotNull { it.planString("menuId") }.distinct().singleOrNull() ?: return emptyList()
    return planItems("menus").filter { it.planId() == selected && it.planString("status") == "active" &&
        it.planString("audience") in setOf("all", audience) }
}

private fun InviteActivity.assignments(data: JSONObject, guest: String, name: String) {
    val visible = data.planItems("events").associateBy { it.planId() }
    val seats = data.allocations("seating").filter { it.planString("guestId") == guest }
        .distinctBy { listOf(it.planString("eventId"),it.planString("planId"),it.planString("tableLabel"),
            it.planString("tableName"),it.planString("seatLabel")) }
    if (seats.isEmpty()) label("Nu ai încă un loc publicat la masă.")
    seats.forEach { row ->
        visible[row.planString("eventId")]?.planString("title")?.let { label(it) }
        val table = row.planString("tableLabel") ?: row.planString("tableName")
        val seat = row.planString("seatLabel")
        if (table != null) placeCard(if (table.startsWith("Masa",true)) table else "Masa $table", seat, name)
        else seat?.let { label(if (it.startsWith("Loc", true)) it else "Locul $it", true) }
        row.planString("tableName")?.takeIf { it != table }?.let { label(it) }
        row.planString("planName")?.let { label(it) }
    }
    data.guideMenus(guest).forEach { menu ->
        val title = "Meniu · " + menu.getString("name")
        val notes = menu.planString("description")
        if (notes == null) label(title, true)
        else action(title, false) {
            withCurrentGuide({ latest ->
                latest.guideScope() == data.guideScope() && latest.guideMenus(guest).any { sameStudioValue(it, menu) }
            }) {
                showDialog(AlertDialog.Builder(this).setTitle(title).setMessage(notes)
                    .setPositiveButton("Am înțeles", null))
            }
        }
    }
    val rooms = data.allocations("accommodation").filter { it.planString("guestId") == guest }
    label("Cazare", true)
    if (rooms.isEmpty()) label("Nu ai încă o cameră alocată.")
    rooms.forEach { row ->
        label(listOfNotNull(row.planString("propertyName"), row.planString("roomName")).joinToString(" · "), true)
        val address = listOfNotNull(row.planString("propertyAddress"), row.planString("propertyCity")).joinToString(", ")
        if (address.isNotBlank()) label(address)
        for ((key, title) in listOf("checkIn" to "Sosire", "checkOut" to "Plecare")) {
            val date = row.planString(key + "Date")?.take(10)?.let {
                runCatching { java.time.LocalDate.parse(it).planDate() }.getOrDefault(it)
            }
            val time = row.planString(key + "Time")
            if (date != null || time != null) label(listOfNotNull(title, date, time).joinToString(" · "))
        }
        row.planString("instructions")?.let { label(it) }
        if (address.isNotEmpty()) route(address) { it.stillAssigned(data, guest, "accommodation", row) }
    }
    val recommendations = data.planItems("accommodationRecommendations")
        .filter { it.planString("weddingEventId") in visible }
    if (recommendations.isNotEmpty()) label("Cazări recomandate", true)
    recommendations.forEach { item ->
        label(listOfNotNull(item.planString("name"), item.planString("city"),
            item.optJSONObject("provenance")?.planString("attribution")).joinToString(" · "))
        visible[item.planString("weddingEventId")]?.planString("title")?.let { label(it) }
        item.planString("organizerNote")?.let { label(it) }
        item.planString("groupCode")?.let { label("Codul grupului · $it") }
        data.travelTime(item, "d MMMM yyyy · HH:mm z", "deadline")?.let { label("Termen · $it") }
        val address = listOfNotNull(item.planString("address"), item.planString("city"),
            item.planString("country")).joinToString(", ")
        val latitude = item.optDouble("latitude")
        val longitude = item.optDouble("longitude")
        val destination = if (latitude in -90.0..90.0 && longitude in -180.0..180.0) "$latitude,$longitude"
            else address.takeIf { item.planString("address") != null }
        if (destination != null) route(destination) { latest ->
            latest.guideScope() == data.guideScope() &&
                latest.planItems("events").any { it.planString("id") == item.planString("weddingEventId") } &&
                latest.planItems("accommodationRecommendations").any { sameStudioValue(it, item) }
        }
    }
}

private fun InviteActivity.liveDay() {
    request({ target -> publicLink("/guest/event-day/live?token=" + target.token) as JSONObject }, ::guideError) { data ->
        page("Anunțuri și acces", ::companionGuide)
        refreshGuestOnReturn = ::liveDay
        label("Persoane înregistrate la intrare · " + data.planItems("checkIns").count { it.optString("status") == "CHECKED_IN" })
        action("Codul meu de acces") { entryQr() }
        val items = data.planItems("announcements")
        if (items.isEmpty()) label("Nu sunt anunțuri disponibile.")
        items.forEach { row ->
            label(row.getString("title"), true)
            label(row.getString("body"))
        }
        action("Actualizează", false) { liveDay() }
    }
}

internal fun InviteActivity.guestImage(bitmap: Bitmap, description: String) {
    ui.add(ImageView(this).apply {
        adjustViewBounds = true
        contentDescription = description
        setImageBitmap(bitmap)
    }, ui.px(440), top = ui.gap(24))
}
