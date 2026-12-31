package ro.sarbato.mobile

import android.text.InputType
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate

private val JSONObject.arrival get() = LocalDate.parse(getString("checkInDate").take(10))
private val JSONObject.departure get() = LocalDate.parse(getString("checkOutDate").take(10))

private fun WorkspaceFlow.propertyForm(current: JSONObject? = null) {
    page("Proprietate", back = { accommodation() })
    val name = input("Nume", current?.operationName.orEmpty(), limit = 180)
    val types = listOf("hotel", "pension", "apartment", "house", "hostel", "other")
    val type = peopleChoice("Tip", listOf("Hotel", "Pensiune", "Apartament", "Casă", "Hostel", "Alt tip"),
        types.indexOf(current?.optString("type")?.lowercase()))
    val address = input("Adresă", current?.optString("address").orEmpty(), limit = 500)
    val city = input("Localitate", current?.optString("city").orEmpty(), limit = 120)
    val country = input("Țară", current?.optString("country") ?: "România", limit = 120)
    button("Salvează") {
        if (validFields(name, address, city, country)) {
            val payload = body("name" to name.entryValue, "type" to types[type.selectedItemPosition],
                "address" to address.entryValue, "city" to city.entryValue, "country" to country.entryValue)
            if (current == null) operationWrite("/accommodation-properties", payload) { propertyDetails(it.operationId) }
            else operationWrite("/accommodation-properties/" + current.operationId, payload, "PATCH", current.recordVersion) {
                propertyDetails(current.operationId)
            }
        }
    }
}

private fun WorkspaceFlow.propertyDetails(id: String) {
    request(call = { fetch(path("/accommodation-properties/$id")) as JSONObject }) { place ->
        page(place.operationName, back = { accommodation() }, subtitle = place.getString("address"))
        val editable = peopleCan("accommodation.write")
        val rooms = place.peopleItems("rooms")
        if (editable) {
            button("Adaugă cameră") { roomEditor(id) }
            if (rooms.isNotEmpty()) button("Adaugă sejur", false) { stayEditor(place) }
            button("Editează proprietatea", false) { propertyForm(place) }
        }
        for (room in rooms) {
            val detail = room.capacityLabel() + if (room.optBoolean("accessible")) " · Accesibilă" else ""
            if (editable) card(room.operationName, detail) { roomEditor(id, room) }
            else card(room.operationName, detail)
        }
    }
}

private fun JSONObject.capacityLabel() = "Adulți · " + getInt("capacityAdults") + "   Copii · " + getInt("capacityChildren")

private fun WorkspaceFlow.roomEditor(propertyId: String, current: JSONObject? = null,
    occupants: List<JSONObject>? = null, returnTo: () -> Unit = { propertyDetails(propertyId) }) {
    if (!peopleCan("accommodation.write")) return restricted()
    page("Cameră", back = returnTo)
    val name = input("Nume cameră", current?.operationName.orEmpty(), limit = 180)
    val floor = input("Etaj", current?.opt("floor") as? String ?: "", limit = 80)
    val adults = input("Locuri pentru adulți", current?.optString("capacityAdults") ?: "2", InputType.TYPE_CLASS_NUMBER, 4)
    val children = input("Locuri pentru copii", current?.optString("capacityChildren") ?: "0", InputType.TYPE_CLASS_NUMBER, 4)
    val accessible = check("Cameră accesibilă", current?.optBoolean("accessible") == true)
    button("Salvează") save@{
        if (!validFields(name, adults, children)) return@save
        val a = adults.entryValue.toIntOrNull() ?: -1
        val c = children.entryValue.toIntOrNull() ?: -1
        if (a < 0 || c < 0 || a + c == 0) {
            activity.editError(adults, "Camera trebuie să aibă cel puțin un loc.")
            return@save
        }
        if (occupants != null && (occupants.count { it.optBoolean("isChild") } > c ||
                occupants.count { !it.optBoolean("isChild") } > a)) {
            message("Mută persoanele care nu mai au loc înainte de a reduce capacitatea camerei.")
            return@save
        }
        val payload = body("name" to name.entryValue, "floor" to floor.entryValue,
            "capacityAdults" to a, "capacityChildren" to c, "accessible" to accessible.isChecked)
        val suffix = "/accommodation-properties/$propertyId/rooms"
        if (current == null) operationWrite(suffix, payload) { returnTo() }
        else operationWrite(suffix + "/" + current.operationId, payload, "PATCH", current.recordVersion) { returnTo() }
    }
}

private fun WorkspaceFlow.stayEditor(place: JSONObject) {
    planning {
        page("Sejur nou", back = { propertyDetails(place.operationId) }, subtitle = place.operationName)
        val name = input("Nume sejur", limit = 180)
        var from = eventDate ?: today
        var to = from.plusDays(1)
        val start = button("Sosire · " + from.planDate(), false) {}
        val end = button("Plecare · " + to.planDate(), false) {}
        start.setOnClickListener {
            pickDate(from) { from = it; start.text = "Sosire · " + from.planDate() }
        }
        end.setOnClickListener {
            pickDate(to) { to = it; end.text = "Plecare · " + to.planDate() }
        }
        button("Adaugă sejur") {
            if (to <= from) message("Plecarea trebuie să fie după sosire.")
            else if (validFields(name)) {
                val payload = body("propertyId" to place.operationId, "name" to name.entryValue,
                    "checkInDate" to from.toString(), "checkOutDate" to to.toString())
                operationWrite("/accommodation-stays", payload) { stay(it.operationId) }
            }
        }
    }
}

private data class AllocationEditor(
    val room: android.widget.Spinner,
    val start: () -> LocalDate,
    val end: () -> LocalDate,
    val existing: JSONObject?
)

private data class RoomReview(val guest: JSONObject, val room: JSONObject, val start: LocalDate, val end: LocalDate,
                              val existing: JSONObject?) {
    fun overlaps(begin: LocalDate, until: LocalDate) = start < until && end > begin
    fun summary() = guest.personName() + " · " + room.operationName + "\n" + start.planDate() + " – " + end.planDate()
    fun changed() = existing == null || existing.planId("roomId") != room.planId() ||
        existing.arrival != start || existing.departure != end
}

private fun JSONObject.activeLodgingRequest() = optBoolean("requested") &&
    optString("status") !in setOf("declined","cancelled")

private fun JSONObject.checkedStay(id: String, workspace: String): JSONObject {
    val property = planId("propertyId")
    check(planId() == id && planId("workspaceId") == workspace)
    check(getJSONObject("property").planId() == property &&
        getJSONObject("property").planId("workspaceId") == workspace)
    for (room in peopleItems("rooms")) {
        check(room.planId("workspaceId") == workspace && room.planId("propertyId") == property)
        check(room.peopleItems("allocations").all {
            it.planId("workspaceId") == workspace && it.planId("stayId") == id && it.planId("roomId") == room.planId()
        })
    }
    return this
}

private class AllocationCheck(val stale: Boolean = false, val conflicts: List<String> = emptyList())

private fun SarbatoApi.reviewRooms(workspace: String, stay: JSONObject, choices: List<RoomReview>,
                                    requests: Map<String,JSONObject>): AllocationCheck {
    val access = accountAccess(workspace).workspaces.singleOrNull { it.id == workspace }
    if (access == null || access.status != "active" ||
        !access.capabilities.containsAll(listOf("guest.read","accommodation.read","accommodation.assign")))
        throw ApiError("",403)
    val base = "/workspaces/$workspace"
    val id = stay.planId()
    val current = (fetch("$base/accommodation-stays/$id") as JSONObject).checkedStay(id,workspace)
    if (current.recordVersion != stay.recordVersion) return AllocationCheck(stale = true)
    val rooms = current.peopleItems("rooms").associateBy { it.planId() }
    val fresh = (fetch("$base/accommodation-requests") as JSONObject).peopleItems()
        .filter { it.planId("workspaceId") == workspace && it.activeLodgingRequest() }.associateBy { it.planId("guestId") }
    for (choice in choices) {
        val key = choice.guest.planId()
        val before = requests[key]
        val now = fresh[key]
        if (before?.operationId != now?.operationId || before?.recordVersion != now?.recordVersion ||
            rooms[choice.room.operationId]?.recordVersion != choice.room.recordVersion) return AllocationCheck(stale = true)
    }
    val byGuest = choices.associateBy { it.guest.planId() }
    val overlaps = mutableListOf<String>()
    val stays = (fetch("$base/accommodation-stays") as JSONObject).peopleItems()
    for (other in stays) {
        check(other.planId("workspaceId") == workspace)
        if (other.planId() == id || choices.none { it.overlaps(other.arrival, other.departure) }) continue
        val detail = (fetch("$base/accommodation-stays/${other.planId()}") as JSONObject)
            .checkedStay(other.planId(),workspace)
        for (room in detail.peopleItems("rooms")) for (row in room.peopleItems("allocations")) {
            val choice = byGuest[row.planId("guestId")] ?: continue
            if (row.optString("status") in setOf("assigned","confirmed","checked_in") &&
                choice.overlaps(row.arrival,row.departure)) {
                overlaps += choice.guest.personName() + " · " + detail.operationName + "\n" + row.stayDates()
            }
        }
    }
    return AllocationCheck(conflicts = overlaps)
}

private fun WorkspaceFlow.assignRoom(stay: JSONObject, group: List<JSONObject>, guests: Map<String, JSONObject>,
                                      requests: Map<String, JSONObject>, preferred: String? = null,
                                      returnTo: () -> Unit) {
    val workspace = event.id
    if (!peopleCan("accommodation.assign") || "guest.read" !in event.capabilities ||
        "accommodation.read" !in event.capabilities || stay.planId("workspaceId") != workspace ||
        group.any { it.planId("workspaceId") != workspace }) return restricted()
    val id = stay.operationId
    val allRooms = stay.peopleItems("rooms")
    val rooms = allRooms.filter { it.optString("status") != "unavailable" }
    lodgingHeader("Repartizare cameră",returnTo)
    val focus = rooms.singleOrNull { it.operationId == preferred } ?: rooms.singleOrNull()
    lodgingTitle(focus?.operationName ?: stay.operationName,stay.stayDates())
    focus?.let { text(it.capacityLabel()) }
    if (rooms.isEmpty() || group.isEmpty() || stay.arrival >= stay.departure) {
        text("Nicio cameră disponibilă.")
        return
    }
    group.first().planString("householdName")?.let { text(it,true) }
    directoryDivider()
    val options = group.associateWith { guest ->
        val oldRoom = allRooms.firstOrNull { room ->
            room.peopleItems("allocations").any { it.planId("guestId") == guest.operationId }
        }
        val existing = oldRoom?.peopleItems("allocations")?.single { it.planId("guestId") == guest.operationId }
        val initial = rooms.indexOfFirst { it.operationId == (preferred ?: oldRoom?.operationId) }
        val request = requests[guest.operationId]
        val from = request?.planString("arrivalDate")?.take(10)?.let(LocalDate::parse)
        val until = request?.planString("departureDate")?.take(10)?.let(LocalDate::parse)
        val name = guest.personName()
        lodgingGuest(name,guest.optBoolean("isChild"),oldRoom?.operationName)
        val room = peopleChoice("Cameră pentru $name",rooms.map { it.operationName + " · " + it.capacityLabel() },initial)
        val start = lodgingPeriod("Sosire",name,from ?: existing?.arrival ?: stay.arrival,stay.arrival,
            stay.departure.minusDays(1),from != null)
        val end = lodgingPeriod("Plecare",name,until ?: existing?.departure ?: stay.departure,stay.arrival.plusDays(1),
            stay.departure,until != null)
        if (from != null || until != null) text("Datele solicitate se modifică din cererea de cazare.")
        directoryDivider()
        AllocationEditor(room,start,end,existing)
    }
    val reason = input("Motiv pentru separarea grupului sau lipsa cererii", limit = 1000)
    button("Salvează repartizarea") save@ {
        if (workspace != event.id || !peopleCan("accommodation.assign")) return@save restricted()
        val selected = options.map { (guest, editor) ->
            RoomReview(guest,rooms[editor.room.selectedItemPosition],editor.start(),editor.end(),editor.existing)
        }
        val changed = selected.filter { it.changed() }
        if (changed.isEmpty()) return@save message("Repartizarea nu s-a schimbat.")
        if (changed.size > 500) return@save message("Poți repartiza cel mult 500 de persoane odată.")
        val split = selected.distinctBy { it.room.operationId }.size > 1
        val manual = changed.any { it.guest.operationId !in requests }
        if ((split || manual) && reason.entryValue.length < 3) {
            activity.editError(reason, "Precizează motivul.")
            return@save
        }
        val ids = group.map { it.operationId }.toSet()
        for (room in selected.map { it.room }.distinctBy { it.operationId }) {
            val occupants = room.peopleItems("allocations").map { it.planId("guestId") }.filterNot { it in ids }
            val combined = occupants.mapNotNull { guests[it] } + selected.filter { it.room.operationId == room.operationId }.map { it.guest }
            if (occupants.any { it !in guests } || combined.count { it.optBoolean("isChild") } > room.getInt("capacityChildren") ||
                combined.count { !it.optBoolean("isChild") } > room.getInt("capacityAdults")) {
                message("Nu sunt suficiente locuri în " + room.operationName + ". Verifică numărul de adulți și copii.")
                return@save
            }
        }
        val assignments = JSONArray()
        for (choice in changed) {
            val guest = choice.guest
            if (choice.start < stay.arrival || choice.end > stay.departure || choice.end <= choice.start) {
                message("Intervalul pentru " + guest.personName() + " nu se încadrează în sejur.")
                return@save
            }
            val entry = body("roomId" to choice.room.operationId, "guestId" to guest.operationId,
                "householdId" to guest.planId("householdId"), "checkInDate" to choice.start.toString(),
                "checkOutDate" to choice.end.toString())
            val request = requests[guest.operationId]
            if (request != null) entry.put("requestId", request.operationId) else entry.put("overrideReason", reason.entryValue)
            assignments.put(entry)
        }
        // Remove moves in the same atomic batch, leaving unchanged confirmations intact.
        val moving = changed.mapNotNull { entry ->
            entry.existing?.takeIf { it.planId("roomId") != entry.room.operationId }?.operationId
        }
        val payload = body("allocations" to assignments, "confirmHouseholdSplit" to split,
            "removeAllocationIds" to JSONArray(moving))
        if (split) payload.put("reason", reason.entryValue)
        request(call = { reviewRooms(workspace,stay,changed,requests) }) { review ->
            if (event.id != workspace || !peopleCan("accommodation.assign")) return@request restricted()
            when {
                review.stale -> confirm("Datele cazării s-au schimbat",
                    "Recitește camerele și cererile înainte de a repartiza grupul.", "Reîncarcă",returnTo)
                review.conflicts.isNotEmpty() -> confirm("Cazare suprapusă",
                    review.conflicts.joinToString("\n\n") + "\n\nAjustează intervalul. Plecarea poate coincide cu sosirea în alt sejur.",
                    "Am înțeles") {}
                else -> confirm(if (split) "Separi grupul în camere diferite?" else "Repartizezi grupul?",
                    selected.joinToString("\n\n") { it.summary() }, "Confirmă") {
                    operationWrite("/accommodation-stays/$id/allocations",payload,"PUT",stay.recordVersion,plan = stay) { returnTo() }
                }
            }
        }
    }
}

private fun JSONObject.stayDates(): String {
    val first = arrival
    val last = departure
    val pattern = when {
        first.year != last.year -> "d MMMM yyyy"
        first.month != last.month -> "d MMMM"
        else -> "d"
    }
    return first.planDate(pattern) + " – " + last.planDate()
}

private data class LodgingPage(val stayId: String? = null, val people: Boolean = false, val roomId: String? = null,
                               val returnTo: (() -> Unit)? = null)

private class LodgingData(
    val places: List<JSONObject>, val stays: List<JSONObject>, val requests: List<JSONObject>,
    val record: JSONObject?, val participants: List<JSONObject>
) {
    val guests = participants.associateBy { it.operationId }
    val requested = requests.filter { it.activeLodgingRequest() }.associateBy { it.planId("guestId") }
    val groups = participants.groupBy { it.planId("householdId") }
    val rooms = record?.peopleItems("rooms").orEmpty()
    val byGuest = rooms.flatMap { room -> room.peopleItems("allocations").map { it.planId("guestId") to room } }.toMap()
    fun name(id: String) = guests[id]?.personName() ?: requested[id]?.planString("guestName") ?: "Participant"
    fun groupName(id: String) = guests[id]?.planString("householdName") ?: requested[id]?.planString("householdName") ?: name(id)
}

internal fun WorkspaceFlow.accommodation(returnTo: (() -> Unit)? = null) = lodging(LodgingPage(returnTo = returnTo))
internal fun WorkspaceFlow.stay(id: String) = lodging(LodgingPage(stayId = id))

private fun WorkspaceFlow.lodging(page: LodgingPage) {
    if ("accommodation.read" !in event.capabilities) return restricted()
    val workspace = event.id
    request(call = {
        fun list(endpoint: String) = (fetch(path(endpoint)) as JSONObject).peopleItems().also { rows ->
            check(rows.all { it.planId("workspaceId") == workspace })
        }
        val places = if (page.stayId == null) list("/accommodation-properties") else emptyList()
        val stays = if (page.stayId == null) list("/accommodation-stays") else emptyList()
        val requests = if ("guest.read" in event.capabilities) list("/accommodation-requests").onEach {
            it.remove("accessibilityRequirementsEncrypted")
            it.remove("organizerOverrideReason")
            if ("accommodation.read_sensitive" !in event.capabilities) it.remove("roomPreference")
        } else emptyList()
        val id = page.stayId ?: stays.singleOrNull()?.operationId
        val record = id?.let { (fetch(path("/accommodation-stays/$it")) as JSONObject).checkedStay(it,workspace) }
        val guests = if (record != null && "guest.read" in event.capabilities)
            activeParticipants(path("/guests")).also { rows -> check(rows.all { it.planId("workspaceId") == workspace }) }
        else emptyList()
        LodgingData(places,stays,requests,record,guests)
    }) { data ->
        val room = data.rooms.find { it.operationId == page.roomId }
        if (room != null) roomDetails(page,data,room)
        else lodgingList(page.copy(roomId = null),data)
    }
}

private fun WorkspaceFlow.lodgingList(page: LodgingPage, data: LodgingData) {
    val overview = page.stayId == null
    val record = data.record
    val write = peopleCan("accommodation.write")
    val identify = "guest.read" in event.capabilities
    val assign = identify && peopleCan("accommodation.assign")
    fun refresh() = lodging(page)
    fun addRoom() = roomEditor(requireNotNull(record).planId("propertyId"), returnTo = ::refresh)
    fun openRoom(room: JSONObject) = lodging(page.copy(roomId = room.operationId))
    fun choose(group: List<JSONObject>) =
        assignRoom(requireNotNull(record),group,data.guests,data.requested,returnTo = ::refresh)
    val create: Pair<String, () -> Unit>? = when {
        !write -> null
        record != null -> "Adaugă o cameră" to ::addRoom
        else -> "Adaugă proprietate" to { propertyForm() }
    }
    lodgingHeader(if (overview) "Cazare" else requireNotNull(record).operationName,
        { if (overview) page.returnTo?.invoke() ?: logistics() else accommodation(page.returnTo) },create)
    if (record != null) {
        val place = record.getJSONObject("property")
        lodgingTitle(place.operationName, record.stayDates())
        if (identify) logisticsIssues(record)
        else text("Nu ai acces la datele participanților. Poți consulta camerele și gradul de ocupare.")
        if (identify) segmentSelector(listOf("Camere","Persoane"), if (page.people) 1 else 0, prominent = true) { index ->
            lodgingList(page.copy(people = index == 1), data)
        }
        if (identify && page.people) {
            val ids = (data.guests.keys + data.byGuest.keys + data.requested.keys).sortedBy { data.name(it) }
            if (ids.isEmpty()) text("Nu există persoane de afișat.")
            for (key in ids) {
                val room = data.byGuest[key]
                val group = data.guests[key]?.planString("householdId")?.let { data.groups[it] }
                val detail = room?.operationName ?: if (key in data.requested) "Cerere fără cameră" else "Fără cameră"
                val action: (() -> Unit)? = when {
                    room != null -> { { openRoom(room) } }
                    assign && group != null -> { { choose(group) } }
                    else -> null
                }
                peopleRow(data.name(key),detail,true,action)
            }
        } else {
            if (data.rooms.isEmpty()) text("Proprietatea nu are încă nicio cameră.")
            for (room in data.rooms) {
                val occupants = room.peopleItems("allocations")
                val detail = when {
                    room.optString("status") == "unavailable" -> "Indisponibilă"
                    occupants.isEmpty() -> "Liberă · " + room.capacityLabel()
                    !identify -> "Locuri ocupate · " + occupants.size
                    else -> occupants.map { data.groupName(it.planId("guestId")) }.distinct().joinToString(", ",limit = 3)
                }
                lodgingRoomRow(room.operationName,detail) { openRoom(room) }
                if (!overview && assign && occupants.isNotEmpty()) button("Eliberează " + room.operationName,false) {
                    confirm("Eliberează camera", "Se elimină repartizările tuturor persoanelor din această cameră.", "Eliberează") {
                        removeOccupants(record,occupants,::refresh)
                    }
                }
            }
            if (write) button("Adaugă o cameră",click = ::addRoom)
        }
        if (!overview) {
            if (assign && data.groups.isNotEmpty()) {
                text("Repartizează un grup",true)
                for (group in data.groups.values) peopleRow(data.groupName(group.first().operationId),
                    group.joinToString(", ") { it.personName() }) { choose(group) }
            }
            publishLogistics(record,"/accommodation-stays/" + record.operationId,"accommodation",::refresh)
        }
    }
    if (overview) {
        text("Sejururi",true)
        if (data.stays.isEmpty()) text("Alege o proprietate pentru a defini un sejur.")
        for (row in data.stays) peopleRow(row.operationName,row.stayDates()) {
            lodging(LodgingPage(stayId = row.operationId, returnTo = page.returnTo))
        }
        text("Proprietăți",true)
        for (place in data.places) peopleRow(place.operationName,place.optString("city")) { propertyDetails(place.operationId) }
        if (write) button("Adaugă proprietate", record == null) { propertyForm() }
        if (identify) requestList(data.requests,false)
    }
}

private fun WorkspaceFlow.removeOccupants(stay: JSONObject, selected: List<JSONObject>, refresh: () -> Unit) {
    if (!peopleCan("accommodation.assign") || "guest.read" !in event.capabilities ||
        "accommodation.read" !in event.capabilities || stay.planId("workspaceId") != event.id) return restricted()
    if (selected.isEmpty() || selected.size > 500) return message("Alege între una și 500 de persoane.")
    val payload = body("allocations" to JSONArray(), "removeAllocationIds" to JSONArray(selected.map { it.operationId }))
    operationWrite("/accommodation-stays/" + stay.operationId + "/allocations",payload,"PUT",stay.recordVersion,plan = stay) { refresh() }
}

private fun WorkspaceFlow.roomDetails(page: LodgingPage, data: LodgingData, room: JSONObject) {
    val record = requireNotNull(data.record)
    val property = record.getJSONObject("property")
    val rows = room.peopleItems("allocations")
    val members = rows.mapNotNull { data.guests[it.planId("guestId")] }
    val capacity = room.getInt("capacityAdults") + room.getInt("capacityChildren")
    val identify = "guest.read" in event.capabilities
    val assign = identify && peopleCan("accommodation.assign")
    val removed = linkedSetOf<String>()
    fun refresh() = lodging(page)
    fun leave(action: () -> Unit) {
        if (removed.isEmpty()) action()
        else confirm("Renunți la modificări?", "Repartizările rămân neschimbate.", "Renunță", action)
    }
    fun edit() = leave {
        roomEditor(property.operationId,room,members,::refresh)
    }
    lodgingHeader(room.operationName, { leave { lodging(page.copy(roomId = null)) } },
        edit = if (peopleCan("accommodation.write")) ::edit else null)
    lodgingTitle(property.operationName,record.stayDates())
    val details = listOfNotNull(room.planString("floor")?.let { "Etaj · $it" },
        if (room.optBoolean("accessible")) "Accesibilă" else null,
        when (room.optString("status")) {
            "held" -> "Rezervată"
            "occupied" -> "Ocupată"
            "unavailable" -> "Indisponibilă"
            else -> null
        })
    val capacityLabel = ui.text(room.capacityLabel(), 20, 510).apply { gravity = android.view.Gravity.START }
    if (details.isEmpty()) add(capacityLabel, 10)
    else {
        val floor = ui.text(details.joinToString(" · "), 20, 510).apply { gravity = android.view.Gravity.START }
        val inline = floor.paint.measureText(floor.text.toString()) + capacityLabel.paint.measureText(
            capacityLabel.text.toString()) + ui.gap(18) <= ui.px(444)
        add(android.widget.LinearLayout(activity).apply {
            if (!inline) orientation = android.widget.LinearLayout.VERTICAL
            addView(floor, -2, -2)
            addView(capacityLabel, android.widget.LinearLayout.LayoutParams(-2,-2).apply {
                if (inline) marginStart = ui.gap(18) else topMargin = ui.gap(5)
            })
        }, 10)
    }
    val occupancy = text("",true)
    occupancy.accessibilityLiveRegion = android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE
    directoryDivider()
    var save: android.widget.Button? = null
    fun update() {
        val count = rows.size - removed.size
        val known = members.filterNot { guest -> rows.any {
            it.operationId in removed && it.planId("guestId") == guest.operationId
        } }
        val overflow = count > capacity || known.count { it.optBoolean("isChild") } > room.getInt("capacityChildren") ||
            known.count { !it.optBoolean("isChild") } > room.getInt("capacityAdults")
        val color = when {
            overflow -> if (ui.dark) 0xffffac9a.toInt() else 0xffb02818.toInt()
            count > 0 -> if (ui.dark) 0xffa4dcac.toInt() else 0xff275c38.toInt()
            else -> ui.ink
        }
        occupancy.setTextColor(color)
        occupancy.text = "$count din $capacity " + (if (capacity == 1) "loc" else "locuri") +
            when {
                overflow -> " · Capacitate depășită"
                removed.isNotEmpty() -> " · Nesalvat"
                else -> ""
            }
        occupancy.setCompoundDrawablesRelative(if (!overflow && count > 0) ui.setupIcon("tick",28,color) else null,
            null,null,null)
        occupancy.compoundDrawablePadding = ui.px(10)
        save?.isEnabled = removed.isNotEmpty()
        save?.alpha = if (removed.isEmpty()) .55f else 1f
    }
    if (!identify) {
        update()
        text("Nu ai acces la datele participanților.")
        return
    }
    if (rows.isEmpty()) text("Nu există persoane repartizate în această cameră.")
    for (row in rows) {
        val toggle: ((Boolean) -> Unit)? = if (!assign) null else { remove ->
            if (remove) removed.add(row.operationId) else removed.remove(row.operationId)
            update()
        }
        lodgingOccupant(data.name(row.planId("guestId")),row.stayDates(),toggle)
    }
    if (rows.isNotEmpty() && "transport.read" in event.capabilities) {
        val ids = rows.map { it.planId("guestId") }.toSet()
        roomTransport(ids, data, ::leave, ::refresh)
    }
    if (assign && rows.isNotEmpty()) {
        save = button("Salvează repartizarea") {
            val selected = rows.filter { it.operationId in removed }
            val names = selected.joinToString(", ") { data.name(it.planId("guestId")) }
            confirm("Elimini repartizările selectate?", room.operationName + "\n" + names, "Elimină") {
                removeOccupants(record,selected,::refresh)
            }
        }
    }
    update()
    if (assign && data.groups.isNotEmpty() && room.optString("status") != "unavailable") {
        button("Repartizează un grup", rows.isEmpty()) {
            leave {
                sectionPage("Alege grupul", ::refresh)
                text(room.operationName,true)
                for (group in data.groups.values) {
                    peopleRow(data.groupName(group.first().operationId),group.joinToString(", ") { it.personName() }) {
                        assignRoom(record,group,data.guests,data.requested,room.operationId,::refresh)
                    }
                }
            }
        }
    }
}

private data class RoomTransfer(val route: String, val date: String, val passengers: String, val path: String)

private fun WorkspaceFlow.roomTransport(ids: Set<String>, data: LodgingData, leave: (() -> Unit) -> Unit, refresh: () -> Unit) {
    val workspace = event.id
    val summary = ui.text("Verificăm traseele…",20,470,explicitColor = ui.directoryMuted).apply {
        gravity = android.view.Gravity.START
    }
    var transfers = emptyList<RoomTransfer>()
    val row = card("Transport") {
        leave {
            if (transfers.isEmpty()) transportPlans()
            else {
                sectionPage("Transport", refresh)
                for (transfer in transfers) {
                    peopleRow(transfer.route,listOf(transfer.date,transfer.path,transfer.passengers).joinToString("\n"))
                }
                button("Vezi toate planurile",false) { transportPlans() }
            }
        }
    }
    // Keep the entire transfer row actionable, including the two decorative icons.
    val bus = ui.inlineIcon(R.drawable.guide_bus, 46).apply { setTint(ui.ink) }
    val next = ui.inlineIcon(R.drawable.people_directory_next, 22).apply { setTint(ui.ink) }
    row.background = android.graphics.drawable.LayerDrawable(arrayOf(bus, next)).apply {
        setLayerSize(0, ui.iconPx(46), ui.iconPx(46))
        setLayerGravity(0, android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL)
        setLayerSize(1, ui.iconPx(22), ui.iconPx(22))
        setLayerGravity(1, android.view.Gravity.END or android.view.Gravity.CENTER_VERTICAL)
    }
    row.setPaddingRelative(ui.gap(74), ui.gap(6), ui.gap(30), ui.gap(6))
    row.addView(summary)
    directoryDivider()
    request(call = {
        val zone = if ("workspace.read" in event.capabilities) {
            val space = (fetch(path("/bootstrap")) as JSONObject).getJSONObject("workspace")
            check(space.planId() == workspace)
            java.time.ZoneId.of(space.getString("timezone"))
        } else java.time.ZoneId.systemDefault()
        val format = java.time.format.DateTimeFormatter.ofPattern("d MMM · HH:mm z",planRo).withZone(zone)
        val results = mutableListOf<RoomTransfer>()
        val plans = (fetch(path("/transport-plans")) as JSONObject).peopleItems()
        for (plan in plans) {
            check(plan.planId("workspaceId") == workspace)
            val item = fetch(path("/transport-plans/" + plan.planId())) as JSONObject
            check(item.planId() == plan.planId() && item.planId("workspaceId") == workspace)
            for (route in item.peopleItems("routes")) {
                check(route.planId("workspaceId") == workspace && route.planId("transportPlanId") == item.planId())
                val passengers = route.peopleItems("assignments").filter {
                    it.planId("workspaceId") == workspace && it.planId("routeId") == route.planId() && it.planId("guestId") in ids
                }
                if (passengers.isNotEmpty()) results += RoomTransfer(route.operationName,
                    route.planAt("departureAt")?.let(format::format) ?: "Plecare fără oră",
                    passengers.joinToString(", ") { data.name(it.planId("guestId")) },
                    route.getString("originName") + " → " + route.getString("destinationName"))
            }
        }
        results
    }, failure = {
        summary.text = "Nu am putut verifica traseele. Deschide planurile de transport."
    }) { result ->
        transfers = result
        summary.text = result.joinToString("\n") { it.route + " · " + it.date }.ifEmpty { "Niciun traseu repartizat" }
    }
}
