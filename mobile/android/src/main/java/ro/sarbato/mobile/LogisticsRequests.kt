package ro.sarbato.mobile

import android.app.DatePickerDialog
import android.widget.Button
import java.time.LocalDate
import org.json.JSONObject

private val requestStates = linkedMapOf("requested" to "Solicitată", "confirmed" to "Confirmată",
    "declined" to "Refuzată", "cancelled" to "Anulată")

internal fun WorkspaceFlow.requestList(rows: List<JSONObject>, transport: Boolean) {
    val active = rows.filter { it.optBoolean("requested") }
    text("Cereri · " + active.size,true)
    fun back() = if (transport) transportPlans() else accommodation()
    fun rowCard(row: JSONObject, close: () -> Unit) {
        val summary = listOfNotNull(row.planString("eventTitle"),row.planString("householdName"),
            row.planString("arrivalDate")?.take(10),row.planString("departureDate")?.take(10),
            requestStates[row.optString("status")]).joinToString(" · ")
        card(row.getString("guestName"),summary) { travelRequest(row,transport,close) }
    }
    fun list(all: Boolean, offset: Int) {
        sectionPage(if (transport) "Cereri de transport" else "Cereri de cazare", ::back)
        val items = if (all) rows else active
        button(if (all) "Doar solicitări active" else "Toate cererile", false) { list(!all,0) }
        if (items.isEmpty()) text("Nu există cereri în această listă.")
        items.drop(offset).take(25).forEach { rowCard(it) { list(all,offset) } }
        if (offset > 0) button("Anterioarele",false) { list(all,offset-25) }
        if (items.size > offset+25) button("Următoarele",false) { list(all,offset+25) }
    }
    active.take(3).forEach { rowCard(it,::back) }
    if (rows.size > active.take(3).size) button("Vezi toate cererile",false) { list(true,0) }
}

private fun WorkspaceFlow.travelRequest(row: JSONObject, transport: Boolean, back: () -> Unit) {
    val domain = if (transport) "transport" else "accommodation"
    if (row.planString("workspaceId") != event.id || "$domain.read" !in event.capabilities) return restricted()
    sectionPage(if (transport) "Cerere de transport" else "Cerere de cazare",back)
    text(row.getString("guestName"),true)
    row.planString("eventTitle")?.let { text(it) }
    val status = row.getString("status")
    val placeKey = if (transport) "pickupArea" else "roomPreference"
    val placeLabel = if (transport) "Zonă de preluare" else "Preferințe pentru cameră"
    val previous = row.planString(placeKey).orEmpty()
    val from = row.planString("arrivalDate")?.take(10)?.let(LocalDate::parse)
    val until = row.planString("departureDate")?.take(10)?.let(LocalDate::parse)
    if (!peopleCan("$domain.write") || status !in requestStates) {
        text(requestStates[status] ?: "Verifică starea cererii")
        if (previous.isNotBlank()) card(placeLabel,previous)
        from?.let { text("Sosire · " + it.planDate()) }
        until?.let { text("Plecare · " + it.planDate()) }
        return
    }
    val choice = peopleChoice("Stare",requestStates.values.toList(),requestStates.keys.indexOf(status))
    val area = input(placeLabel,previous,limit=if (transport) 180 else 500)
    var arrival = from
    var departure = until
    fun date(label: String, get: () -> LocalDate?, set: (LocalDate?) -> Unit) {
        fun caption() = label + " · " + (get()?.planDate() ?: "Fără dată")
        lateinit var control: Button
        control = button(caption(),false) {
            val initial = get() ?: arrival ?: LocalDate.now()
            val picker = DatePickerDialog(activity,{ _,y,m,d ->
                set(LocalDate.of(y,m+1,d))
                control.text = caption()
            },initial.year,initial.monthValue-1,initial.dayOfMonth)
            picker.setButton(DatePickerDialog.BUTTON_NEUTRAL,"Fără dată") { _,_ -> set(null); control.text = caption() }
            picker.show()
        }
    }
    if (!transport) {
        date("Sosire",{ arrival }) { arrival = it }
        date("Plecare",{ departure }) { departure = it }
    }
    text("Modificarea manuală are prioritate față de răspunsul participantului. Repartizările se verifică separat.")
    val reason = input("Motivul modificării",limit=1000)
    button("Verifică modificările") {
        val state = requestStates.keys.elementAt(choice.selectedItemPosition)
        val data = JSONObject()
        if (state != status) data.put("status",state).put("requested",state in setOf("requested","confirmed"))
        if (area.entryValue != previous) data.put(placeKey,area.entryValue.ifBlank { null } ?: JSONObject.NULL)
        if (arrival != from) data.put("arrivalDate",arrival?.toString() ?: JSONObject.NULL)
        if (departure != until) data.put("departureDate",departure?.toString() ?: JSONObject.NULL)
        if (data.length() == 0) return@button message("Cererea nu s-a schimbat.")
        if (departure?.let { arrival?.isBefore(it) } == false) return@button message("Plecarea trebuie să fie după sosire.")
        if (reason.entryValue.length < 3) {
            activity.editError(reason,"Scrie un motiv de cel puțin trei caractere.")
            return@button
        }
        data.put("overrideReason",reason.entryValue)
        val detail = listOfNotNull(row.getString("guestName"),requestStates[state],area.entryValue,
            arrival?.planDate(),departure?.planDate(),reason.entryValue).filter { it.isNotBlank() }.joinToString("\n")
        confirm("Actualizezi cererea?",detail,"Salvează") {
            operationWrite("/$domain-requests/${row.operationId}",data,"PATCH",row.recordVersion) {
                if (transport) transportPlans() else accommodation()
            }
        }
    }
}
