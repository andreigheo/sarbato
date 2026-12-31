package ro.sarbato.mobile

import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant

private fun JSONObject.passengerRows() = peopleItems("assignments").filter {
    it.planString("routeId") == operationId && it.state() in setOf("ASSIGNED", "CONFIRMED")
}

private fun JSONObject.occupiedSeats() = passengerRows().sumOf { it.getInt("seatCount") }

private fun JSONObject.crosses(start: Instant, end: Instant) = state() != "CANCELLED" &&
    (planAt("departureAt") ?: Instant.MIN) < end && (planAt("arrivalAt") ?: Instant.MAX) > start

private class PassengerConflicts(val sameDirection: Set<String>, val simultaneous: Set<String>)

private fun JSONObject.passengerConflicts(routeId: String, direction: String, start: Instant, end: Instant): PassengerConflicts {
    val same = mutableSetOf<String>()
    val simultaneous = mutableSetOf<String>()
    for (other in peopleItems("routes")) {
        if (other.operationId == routeId) continue
        val targets = when {
            // Nest enforces one route per direction across the entire plan, even at different times.
            other.getString("direction").equals(direction,true) -> same
            other.crosses(start,end) -> simultaneous
            else -> continue
        }
        other.passengerRows().mapTo(targets) { it.planId("guestId") }
    }
    return PassengerConflicts(same, simultaneous - same)
}

private fun JSONObject.transportOpen() = state() in setOf("DRAFT","READY","PUBLISHED")

internal fun WorkspaceFlow.transportPlans(returnTo: () -> Unit = { logistics() }) {
    request(call = {
        val plans = (fetch(path("/transport-plans")) as JSONObject).peopleItems()
        val requests = (fetch(path("/transport-requests")) as JSONObject).peopleItems()
        plans to requests
    }) { (plans, requests) ->
        sectionPage("Transport", back = returnTo)
        text(event.title)
        requestList(requests,true)
        if (peopleCan("transport.write")) button("Plan nou") {
            planMoments({ transportPlans(returnTo) }) { moment ->
                page("Plan de transport", back = { transportPlans(returnTo) })
                val name = input("Nume plan", limit = 180)
                button("Creează planul") {
                    if (validFields(name)) operationWrite("/transport-plans", body("name" to name.entryValue, "weddingEventId" to moment)) {
                        transport(it.operationId)
                    }
                }
            }
        }
        for (plan in plans) card(plan.operationName) { transport(plan.operationId) }
    }
}

internal fun WorkspaceFlow.transport(id: String) {
    val suffix = "/transport-plans/$id"
    planning {
        val session = this
        if (!requireAccess("transport.read")) return@planning
        load({ root -> (fetch(root + suffix) as JSONObject).also {
            check(it.planId() == id && it.planId("workspaceId") == workspaceId)
        } }) { plan ->
            lodgingHeader(plan.operationName, { transportPlans() })
            add(ui.text(zone.id, 19, 500, explicitColor = ui.directoryMuted).apply { gravity = Gravity.START }, 7)
            logisticsIssues(plan)
            val editable = can("transport.write") && plan.transportOpen()
            var ready = plan.transportOpen()
            val vehicles = plan.peopleItems("vehicles")
            for (route in plan.peopleItems("routes")) {
                val vehicle = vehicles.find { it.operationId == route.optString("vehicleId") }
                val occupied = route.occupiedSeats()
                val physical = vehicle?.takeIf { it.state() == "ACTIVE" }?.getInt("capacity") ?: 0
                val limit = route.optInt("capacityOverride", physical)
                val capacity = minOf(physical, limit)
                val active = route.state() in setOf("DRAFT","CONFIRMED","PUBLISHED")
                val start = route.planAt("departureAt")
                val end = route.planAt("arrivalAt")
                val busy = active && start != null && vehicle != null && plan.peopleItems("routes").any {
                    it.operationId != route.operationId && it.planString("vehicleId") == vehicle.operationId &&
                        it.crosses(start,end ?: Instant.MAX)
                }
                val conflicts = if (active && start != null && occupied > 0) plan.passengerConflicts(
                    route.operationId,route.getString("direction"),start,end ?: Instant.MAX) else null
                val assignedIds = route.passengerRows().map { it.planId("guestId") }
                val problem = when {
                    !active -> "Traseul nu mai este activ."
                    physical <= 0 -> "Alege un vehicul activ."
                    limit > physical -> "Limita depășește capacitatea vehiculului."
                    occupied > capacity -> "Capacitate depășită cu ${occupied - capacity} locuri."
                    start == null || (end != null && end <= start) -> "Verifică intervalul traseului."
                    busy -> "Vehiculul este folosit pe alt traseu în acest interval."
                    conflicts != null && assignedIds.any { it in conflicts.sameDirection } ->
                        "Un pasager este deja repartizat pe alt traseu în același sens."
                    conflicts != null && assignedIds.any { it in conflicts.simultaneous } ->
                        "Un pasager are alt traseu în acest interval."
                    else -> null
                }
                if (active && problem != null) ready = false
                routeSummary(route.operationName, occupied, capacity)
                fun stop(label: String, time: Instant?, place: String) {
                    add(ui.text("$label · ${date(time)} · $place", 21, 520).apply {
                        gravity = Gravity.START
                    }, 12)
                }
                stop("Plecare", start, route.getString("originName"))
                stop("Sosire", end, route.getString("destinationName"))
                vehicle?.let {
                    add(ui.text(it.operationName, 20, 540, explicitColor = ui.directoryMuted).apply {
                        gravity = Gravity.START or Gravity.CENTER_VERTICAL
                        setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.guide_bus, 34).apply {
                            setTint(ui.ink)
                        }, null, null, null)
                        compoundDrawablePadding = ui.gap(12)
                    }, 10)
                }
                problem?.let { text(it, true) }
                if (plan.transportOpen() && active && can("transport.assign")) button("Repartizează pasageri") {
                    passengers(plan, route, capacity, problem)
                }.contentDescription = "Repartizează pasageri · " + route.operationName
                if (editable && active) button("Editează traseul", false) {
                    routeEditor(session, plan, route)
                }.contentDescription = "Editează traseul · " + route.operationName
            }
            if (editable && vehicles.isEmpty()) button("Adaugă vehicul") { vehicle(plan) }
            for (vehicle in vehicles) {
                val detail = "Locuri · " + vehicle.getInt("capacity")
                if (editable) card(vehicle.operationName, detail) { vehicle(plan, vehicle) }
                else card(vehicle.operationName, detail)
            }
            if (editable && vehicles.isNotEmpty()) pairedActions("Adaugă vehicul", { vehicle(plan) },
                "Adaugă traseu", { routeEditor(session, plan) })
            if (ready) publishLogistics(plan, suffix, "transport") { transport(id) }
            else if (!plan.transportOpen()) text("Planul de transport este închis.")
            else text("Rezolvă problemele traseelor înainte de publicare.")
        }
    }
}

private fun WorkspaceFlow.routeSummary(name: String, occupied: Int, capacity: Int) {
    val title = ui.text(name, 37, 750, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }
    val places = ui.text("$occupied din $capacity locuri ocupate", 20, 520, explicitColor = ui.directoryMuted)
    val inline = title.paint.measureText(name) + places.paint.measureText(places.text.toString()) + ui.gap(16) <= ui.px(444)
    add(LinearLayout(activity).apply {
        if (!inline) orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_VERTICAL
        addView(title, if (inline) LinearLayout.LayoutParams(0,-2,1f) else LinearLayout.LayoutParams(-1,-2))
        addView(places, LinearLayout.LayoutParams(-2,-2).apply { if (!inline) topMargin = ui.gap(5) })
    }, 17)
    val fraction = if (capacity > 0) (occupied.toFloat() / capacity).coerceIn(0f,1f) else 0f
    val track = LinearLayout(activity).apply {
        background = ui.box(ui.directoryTint, radius = 12)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        if (fraction > 0f) {
            weightSum = 1f
            addView(View(activity).apply { background = ui.box(ui.brandColor, radius = 12) },
                LinearLayout.LayoutParams(0, ui.gap(15), fraction))
        }
    }
    ui.add(track, ui.px(444), ui.gap(15), ui.gap(12))
}

private fun WorkspaceFlow.vehicle(plan: JSONObject, current: JSONObject? = null) {
    val id = plan.operationId
    page("Vehicul", back = { transport(id) })
    val name = input("Nume", current?.operationName.orEmpty(), limit = 180)
    val kinds = listOf("bus", "minibus", "van", "car", "shuttle", "other")
    val kind = peopleChoice("Tip", listOf("Autocar", "Microbuz", "Furgonetă", "Mașină", "Navetă", "Alt tip"),
        kinds.indexOf(current?.optString("vehicleType")?.lowercase()))
    val capacity = input("Locuri", current?.optString("capacity").orEmpty(), InputType.TYPE_CLASS_NUMBER, 4)
    val accessible = input("Locuri accesibile", current?.optString("accessibleCapacity") ?: "0", InputType.TYPE_CLASS_NUMBER, 4)
    button("Salvează") save@{
        if (!validFields(name, capacity, accessible)) return@save
        val seats = capacity.entryValue.toIntOrNull() ?: 0
        val accessibleSeats = accessible.entryValue.toIntOrNull() ?: -1
        val used = plan.peopleItems("routes").filter { current != null && it.optString("vehicleId") == current.operationId }
        if (seats < 1 || used.any { route ->
            route.occupiedSeats() > seats || route.optInt("capacityOverride") > seats
        }) {
            activity.editError(capacity, "Păstrează suficiente locuri pentru fiecare traseu.")
            return@save
        }
        if (accessibleSeats !in 0..seats) {
            activity.editError(accessible, "Verifică numărul de locuri accesibile.")
            return@save
        }
        val payload = body("name" to name.entryValue, "vehicleType" to kinds[kind.selectedItemPosition],
            "capacity" to seats, "accessibleCapacity" to accessibleSeats)
        val suffix = "/transport-plans/$id/vehicles"
        if (current == null) operationWrite(suffix, payload, plan = plan) { transport(id) }
        else operationWrite(suffix + "/" + current.operationId, payload, "PATCH", current.recordVersion, plan = plan) { transport(id) }
    }
}

private fun WorkspaceFlow.routeEditor(session: PlanSession, plan: JSONObject, current: JSONObject? = null) {
    val id = plan.operationId
    lodgingHeader(if (current == null) "Traseu nou" else "Editează traseul", { transport(id) })
    if (current != null) {
        add(ui.text(current.operationName,40,740,true).apply {
            gravity = android.view.Gravity.START
            isAccessibilityHeading = true
        })
        val saved = listOf("departureAt" to "originName", "arrivalAt" to "destinationName")
        for ((time, place) in saved) {
            val stop = session.date(current.planAt(time), "d MMM · HH:mm") + "  ·  " + current.getString(place)
            add(ui.text(stop,24,630).apply {
                gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
                compoundDrawablePadding = ui.gap(12)
                setCompoundDrawablesRelative(ui.setupIcon("venue",28,ui.brandColor),null,null,null)
            })
        }
        text("Traseul salvat · " + session.zone.id)
        if (session.can("guest.read") && session.can("transport.read")) button("Vezi pasagerii",false) {
            session.load({ base ->
                val latest = fetch("$base/transport-plans/$id") as JSONObject
                check(latest.planId("workspaceId") == session.workspaceId && latest.operationId == id)
                val route = latest.peopleItems("routes").singleOrNull { it.operationId == current.operationId }
                    ?: throw ApiError("VERSION_CONFLICT",412)
                val rows = route.passengerRows()
                if (rows.isEmpty()) return@load "Nu sunt pasageri repartizați pe acest traseu."
                val guests = activeParticipants("$base/guests").filter {
                    it.planString("workspaceId") == session.workspaceId && it.state() == "ACTIVE"
                }.associateBy { it.operationId }
                rows.joinToString("\n") { row ->
                    val passenger = guests[row.planId("guestId")]?.personName() ?: "Pasager"
                    passenger + " · Locuri ocupate · " + row.getInt("seatCount")
                }
            }) { message(it) }
        }
        directoryDivider()
    } else text("Ora evenimentului · " + session.zone.id)
    val vehicles = plan.peopleItems("vehicles").filter { it.optString("status") == "active" }
    if (vehicles.isEmpty()) {
        text("Adaugă mai întâi un vehicul activ.")
        return
    }
    val name = input("Nume traseu", current?.operationName.orEmpty(), limit = 180)
    val selectedIndex = vehicles.indexOfFirst { it.operationId == current?.optString("vehicleId") }
    val missingVehicle = current != null && selectedIndex < 0
    val choices = (if (missingVehicle) listOf("Alege un vehicul activ") else emptyList()) + vehicles.map { it.operationName }
    val vehicle = peopleChoice("Vehicul", choices, selectedIndex.coerceAtLeast(0))
    val directions = listOf("to_event", "from_event", "round_trip", "custom")
    val direction = peopleChoice("Sens", listOf("Spre eveniment", "De la eveniment", "Dus și întors", "Alt traseu"),
        directions.indexOf(current?.optString("direction")?.lowercase()))
    val origin = input("Plecare din", current?.optString("originName").orEmpty(), limit = 240)
    val destination = input("Destinație", current?.optString("destinationName").orEmpty(), limit = 240)
    var departure = current?.planAt("departureAt")
    var arrival = current?.planAt("arrivalAt")
    fun time(label: String, get: () -> Instant?, set: (Instant) -> Unit) {
        val control = button(label + " · " + session.date(get()), false) {}
        control.setOnClickListener {
            session.pickInstant(get(), departure?.atZone(session.zone)?.toLocalDate() ?: session.eventDate ?: session.today) {
                set(it)
                control.text = label + " · " + session.date(it)
            }
        }
    }
    time("Plecare", { departure }) { departure = it }
    time("Sosire", { arrival }) { arrival = it }
    val seats = input("Limită de locuri, opțional", current?.opt("capacityOverride")?.takeUnless { it == JSONObject.NULL }?.toString().orEmpty(),
        InputType.TYPE_CLASS_NUMBER, 4)
    button("Salvează traseul") save@{
        if (!validFields(name, origin, destination)) return@save
        val start = departure
        val end = arrival
        if (start == null || end == null || end <= start) {
            message("Alege o plecare și o sosire ulterioară.")
            return@save
        }
        val selected = vehicles.getOrNull(vehicle.selectedItemPosition - if (missingVehicle) 1 else 0)
        if (selected == null) {
            message("Alege un vehicul activ.")
            return@save
        }
        val overlapping = plan.peopleItems("routes").any { other ->
            other.operationId != current?.operationId && other.optString("vehicleId") == selected.operationId &&
                other.crosses(start,end)
        }
        if (overlapping) {
            message("Vehiculul este folosit pe alt traseu în acest interval.")
            return@save
        }
        val capacity = selected.getInt("capacity")
        val count = current?.occupiedSeats() ?: 0
        if (current != null && count > 0) {
            val conflicts = plan.passengerConflicts(current.operationId,directions[direction.selectedItemPosition],start,end)
            val passengers = current.passengerRows().map { it.planId("guestId") }
            if (passengers.any { it in conflicts.sameDirection }) {
                message("Un pasager este deja repartizat pe alt traseu în același sens.")
                return@save
            }
            if (passengers.any { it in conflicts.simultaneous }) {
                message("Un pasager are alt traseu în acest interval.")
                return@save
            }
        }
        val limit = if (seats.entryValue.isEmpty()) capacity else seats.entryValue.toIntOrNull() ?: 0
        if (limit !in maxOf(1, count)..capacity) {
            activity.editError(seats, "Verifică locurile ocupate și capacitatea vehiculului.")
            return@save
        }
        val payload = body("name" to name.entryValue, "vehicleId" to selected.operationId, "originName" to origin.entryValue,
            "destinationName" to destination.entryValue, "direction" to directions[direction.selectedItemPosition],
            "departureAt" to start.toString(), "arrivalAt" to end.toString(),
            "capacityOverride" to (if (seats.entryValue.isEmpty()) JSONObject.NULL else limit))
        val suffix = "/transport-plans/$id/routes"
        if (current == null) operationWrite(suffix, payload, plan = plan) { transport(id) }
        else operationWrite(suffix + "/" + current.operationId, payload, "PATCH", current.recordVersion, plan = plan) { transport(id) }
    }
}

private fun WorkspaceFlow.passengers(plan: JSONObject, route: JSONObject, capacity: Int, problem: String?) {
    val id = plan.operationId
    request(call = {
        val requests = (fetch(path("/transport-requests")) as JSONObject).peopleItems()
            .filter { it.planString("workspaceId") == event.id && it.optString("weddingEventId") == plan.optString("weddingEventId") &&
                it.optBoolean("requested") && it.state() in setOf("REQUESTED","CONFIRMED","ASSIGNED") }
            .associateBy { it.getString("guestId") }
        val names = if ("guest.read" in event.capabilities) activeParticipants(path("/guests"))
            .filter { it.planString("workspaceId") == event.id && it.state() == "ACTIVE" }
            .associate { it.operationId to it.personName() }
            else requests.mapValues { it.value.getString("guestName") }
        requests to names
    }) { (requests, names) ->
        page("Repartizează pasageri", back = { transport(id) }, subtitle = route.operationName)
        val assigned = route.passengerRows()
        val occupied = assigned.sumOf { it.getInt("seatCount") }
        text("Locuri ocupate · $occupied/$capacity", true)
        val suffix = "/transport-plans/$id/assignments"
        for (row in assigned) {
            val label = names[row.getString("guestId")] ?: "Pasager"
            card(label, "Locuri · " + row.getInt("seatCount")) {
                confirm("Elimină repartizarea", label, "Elimină") {
                    operationWrite(suffix, body("assignments" to JSONArray(), "removeAssignmentIds" to JSONArray(listOf(row.operationId))),
                        "PUT", plan.recordVersion, plan = plan) { transport(id) }
                }
            }
        }
        if (problem != null) {
            text(problem)
            return@request
        }
        if (occupied >= capacity) return@request
        val conflicts = plan.passengerConflicts(route.operationId, route.getString("direction"),
            requireNotNull(route.planAt("departureAt")), route.planAt("arrivalAt") ?: Instant.MAX)
        val candidates = names.keys - assigned.map { it.planId("guestId") }.toSet()
        val same = candidates.intersect(conflicts.sameDirection)
        val blocked = candidates.intersect(conflicts.simultaneous)
        if (same.isNotEmpty()) text("Persoane deja repartizate pe același sens · " + same.size)
        if (blocked.isNotEmpty()) text("Persoane cu trasee suprapuse · " + blocked.size)
        val available = names.filterKeys { it in candidates && it !in same && it !in blocked }.entries.toList()
        if (available.isEmpty()) {
            text("Nu mai există pasageri disponibili.")
            return@request
        }
        val guest = peopleChoice("Persoană", available.map { it.value + if (it.key in requests) " · Cerere" else "" })
        val seats = input("Locuri", "1", InputType.TYPE_CLASS_NUMBER, 4)
        val reason = input("Motiv dacă nu există o cerere", limit = 1000)
        button("Adaugă pasagerul") save@{
            val passenger = available[guest.selectedItemPosition].key
            val count = seats.entryValue.toIntOrNull() ?: 0
            if (count !in 1..capacity - occupied) {
                activity.editError(seats, "Verifică locurile disponibile.")
                return@save
            }
            val item = body("routeId" to route.operationId, "guestId" to passenger, "seatCount" to count)
            val source = requests[passenger]
            if (source != null) item.put("requestId", source.operationId)
            else if (reason.entryValue.length < 3) {
                activity.editError(reason, "Precizează motivul.")
                return@save
            } else item.put("overrideReason", reason.entryValue)
            fun submit() = operationWrite(suffix, body("assignments" to JSONArray().put(item)),
                "PUT", plan.recordVersion, plan = plan) { transport(id) }
            if (source == null) submit()
            else request(call = {
                (fetch(path("/transport-requests")) as JSONObject).peopleItems().any {
                    it.operationId == source.operationId && it.planString("workspaceId") == event.id &&
                        it.planString("guestId") == passenger && it.planString("weddingEventId") == plan.planString("weddingEventId") &&
                        it.recordVersion == source.recordVersion && it.optBoolean("requested") &&
                        it.state() in setOf("REQUESTED","CONFIRMED","ASSIGNED")
                }
            }) { current ->
                if (current) submit()
                else confirm("Cererea s-a schimbat", "Verifică cererea de transport înainte de a repartiza persoana.",
                    "Reîncarcă planul") { transport(id) }
            }
        }
    }
}
