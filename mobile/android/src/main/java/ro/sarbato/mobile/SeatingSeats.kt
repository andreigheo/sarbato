package ro.sarbato.mobile

import org.json.JSONArray
import org.json.JSONObject

private val seatStates = linkedMapOf("available" to "Disponibil", "reserved" to "Rezervat", "blocked" to "Blocat")

internal fun JSONObject.availableCapacity(): Int {
    val seats = peopleItems("seats")
    return if (seats.isEmpty()) getInt("capacity") else minOf(getInt("capacity"),
        seats.count { it.optString("status") == "available" })
}

internal fun WorkspaceFlow.tableSeats(plan: JSONObject, table: JSONObject) {
    val planId = plan.operationId
    val tableId = table.operationId
    val route = "/seating-plans/$planId"
    val assignments = plan.peopleItems("assignments").filter { it.planString("seatingTableId") == tableId }
    val guests = plan.peopleItems("guests").associateBy { it.operationId }
    val seats = table.peopleItems("seats").sortedBy { it.getInt("position") }
    val writable = peopleCan("seating.write") && !table.optBoolean("locked")
    val assignable = peopleCan("seating.assign") && !table.optBoolean("locked")
    fun reopen() = tableSeats(plan,table)
    fun guestName(row: JSONObject) = guests[row.getString("guestId")]?.personName()?.ifBlank { null } ?: "Participant"
    fun participant(row: JSONObject) {
        val name = guestName(row)
        sectionPage(name, { reopen() })
        text(table.operationName, true)
        val current = row.planString("seatingSeatId")
        val label = seats.firstOrNull { it.operationId == current }?.getString("label")
        text(label?.let { "Locul $it" } ?: "La masă, fără loc fix")
        if (!assignable || row.optBoolean("locked")) {
            if (row.optBoolean("locked")) text("Repartizare blocată.")
            return
        }
        fun move(seat: JSONObject?) {
            val destination = seat?.let { "Locul " + it.getString("label") } ?: "Fără loc fix"
            val item = body("guestId" to row.getString("guestId"), "tableId" to tableId,
                "seatId" to (seat?.operationId ?: JSONObject.NULL))
            confirm("Schimbi locul?", "$name · $destination", "Confirmă") {
                operationWrite("$route/assignments", body("assignments" to JSONArray().put(item)),
                    "PUT",plan.recordVersion) { tables(planId) }
            }
        }
        if (current != null) button("Păstrează la masă fără loc fix",false) { move(null) }
        val taken = assignments.mapNotNull { it.planString("seatingSeatId") }.toSet()
        seats.filter { it.operationId !in taken && it.optString("status") == "available" }.forEach { seat ->
            card("Locul " + seat.getString("label"), if (seat.optBoolean("accessible")) "Accesibil" else "Disponibil") { move(seat) }
        }
        button("Elimină de la masă",false) {
            confirm("Elimini repartizarea?", "$name rămâne pe lista participanților.", "Elimină") {
                operationWrite("$route/assignments", body("assignments" to JSONArray(),
                    "removeAssignmentIds" to JSONArray().put(row.operationId)), "PUT",plan.recordVersion) { tables(planId) }
            }
        }
    }
    fun editSeat(seat: JSONObject, occupied: Boolean) {
        sectionPage("Editează locul", { reopen() })
        val label = input("Eticheta locului",seat.getString("label"),limit=80)
        val accessible = check("Loc accesibil",seat.optBoolean("accessible"))
        val status = peopleChoice("Stare",seatStates.values.toList(),seatStates.keys.indexOf(seat.getString("status")))
        if (occupied) {
            text("Locul este ocupat. Mută persoana înainte să rezervi sau să blochezi locul.")
            status.isEnabled = false
        }
        button("Salvează locul") {
            if (!validFields(label)) return@button
            val state = seatStates.keys.elementAt(status.selectedItemPosition)
            if (state != "available" && seat.getString("status") == "available" && table.availableCapacity() <= assignments.size)
                return@button message("Mută întâi o persoană. Nu ar rămâne suficiente locuri la masă.")
            val update = body("label" to label.entryValue,"accessible" to accessible.isChecked,"status" to state)
            operationWrite("$route/tables/$tableId/seats/${seat.operationId}", update,"PATCH",seat.recordVersion) { tables(planId) }
        }
    }
    sectionPage("Locuri la masă", { tables(planId) })
    text(table.operationName,true)
    text("Persoane · ${assignments.size}   Locuri utilizabile · ${table.availableCapacity()}")
    val full = assignments.size >= table.availableCapacity()
    val unassigned = assignments.count { it.planString("seatingSeatId") == null }
    if (full && unassigned > 0) text("Masa este plină. Poți alege locuri fixe pentru persoanele deja așezate.")
    if (assignments.isNotEmpty()) text("Persoane așezate",true)
    assignments.forEach { row ->
        val seat = seats.firstOrNull { it.operationId == row.planString("seatingSeatId") }
        card(guestName(row),seat?.let { "Locul " + it.getString("label") } ?: "Fără loc fix") { participant(row) }
    }
    text("Locurile mesei",true)
    seats.forEach { seat ->
        val occupant = assignments.firstOrNull { it.planString("seatingSeatId") == seat.operationId }
        val status = seat.getString("status")
        val label = when {
            occupant != null -> guestName(occupant)
            full && unassigned > 0 && status == "available" -> "Fără alocare fixă"
            else -> seatStates[status]
        }
        val detail = listOfNotNull(label,
            if (seat.optBoolean("accessible")) "Accesibil" else null).joinToString(" · ")
        val title = "Locul " + seat.getString("label")
        if (writable) card(title,detail) { editSeat(seat,occupant != null) } else card(title,detail)
    }
}
