package ro.sarbato.mobile

import android.widget.EditText
import org.json.JSONObject
import java.time.format.DateTimeFormatter

// Keep identifiers out of invitation content. Only the two displayed strings may be copied.
private data class InvitationTransfer(
    val source: String, val item: String, val first: String, val second: String, val provisional: Boolean
) {
    val label get() = listOfNotNull(first, second, if (provisional) "Ciornă" else null).joinToString("\n")
}

private data class InvitationPlan(val id: String, val moment: String, val label: String)

private fun JSONObject.availableForInvitation(workspace: String) =
    planString("workspaceId") == workspace && isNull("deletedAt")

private fun PlanSession.invitationRoutes(plan: InvitationPlan, done: (List<InvitationTransfer>) -> Unit) {
    val format = DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm 'UTC'xxx", planRo).withZone(zone)
    load({ base ->
        val detail = fetch("$base/transport-plans/${plan.id}") as JSONObject
        if (!detail.availableForInvitation(workspaceId) || detail.planId() != plan.id ||
            detail.planString("weddingEventId") != plan.moment || detail.state() !in setOf("DRAFT","READY","PUBLISHED"))
            return@load emptyList<InvitationTransfer>()
        // Nest also sends passenger assignments, drivers and issues. Do not retain them in the picker.
        detail.planItems("routes").mapNotNull { route ->
            if (!route.availableForInvitation(workspaceId) || route.planString("transportPlanId") != plan.id ||
                route.state() !in setOf("DRAFT","CONFIRMED","PUBLISHED")) return@mapNotNull null
            val departure = route.planAt("departureAt") ?: return@mapNotNull null
            val arrival = route.planAt("arrivalAt")
            if (arrival != null && arrival <= departure) return@mapNotNull null
            val from = route.planString("originName") ?: return@mapNotNull null
            val to = route.planString("destinationName") ?: return@mapNotNull null
            val times = listOfNotNull("Plecare · ${format.format(departure)}",
                arrival?.let { "Sosire · ${format.format(it)}" },zone.id).joinToString("\n")
            InvitationTransfer(plan.id, route.planId(), "$from → $to", times,
                detail.state() == "DRAFT" || route.state() == "DRAFT")
        }
    }, done)
}

private fun PlanSession.invitationProperties(done: (List<InvitationTransfer>) -> Unit) {
    load({ base ->
        (fetch("$base/accommodation-properties") as JSONObject).planItems().mapNotNull { place ->
            if (!place.availableForInvitation(workspaceId) || place.state() !in setOf("DRAFT","ACTIVE"))
                return@mapNotNull null
            val name = place.planString("name") ?: return@mapNotNull null
            val city = place.planString("city") ?: return@mapNotNull null
            // A private home may be registered as a property. Never copy a residential address.
            val address = place.planString("address")?.takeIf {
                place.planString("type")?.uppercase() in setOf("HOTEL","HOSTEL","PENSION")
            }
            val detail = listOfNotNull(address, city, place.planString("country")).distinct().joinToString(", ")
            InvitationTransfer("accommodation", place.planId(), name, detail.takeIf { it.length <= 240 } ?: city,
                place.state() == "DRAFT")
        }
    }, done)
}

internal fun Studio.invitationLogistics(
    type: String, entries: Map<String, EditText>, rows: List<Pair<Int, Map<String, EditText>>>, removed: Set<Int>
) {
    if (type !in setOf("transport","accommodation") || !canWrite) return
    val access = listOf("workspace.read","invitation.write","$type.read")
    if (!event.capabilities.containsAll(access)) return
    val transport = type == "transport"
    fun withAccess(action: PlanSession.() -> Unit) {
        if (!flow.hasEvent || flow.event.id != event.id) return
        flow.planning {
            if (workspaceId != event.id || !access.all { can(it) }) return@planning flow.restricted()
            action()
        }
    }

    fun transfer(choice: InvitationTransfer, plan: InvitationPlan?, row: Int?, fields: Map<String, EditText>) {
        val values = if (transport) mapOf("body" to choice.first, "details" to choice.second)
            else mapOf("name" to choice.first, "detail" to choice.second)
        if (!fields.keys.containsAll(values.keys) || row != null && row in removed) return
        val clearLink = !transport && !fields["url"]?.text.isNullOrBlank()
        val snapshot = fields.mapValues { it.value.text.toString() }
        val detail = buildString {
            if (choice.provisional) append("Datele din plan sunt în ciornă.\n\n")
            if (transport) append("Se înlocuiesc câmpurile Text și Detalii.")
            else append("Se înlocuiesc Nume și Detaliu la elementul ${requireNotNull(row) + 1}.")
            if (clearLink) append(" Linkul anterior va fi eliminat.")
            append("\n\n${choice.first}\n${choice.second}\n\n")
            append("Verifică dacă aceste informații sunt potrivite pentru toți cei care pot deschide invitația. ")
            append("Textul se copiază o singură dată. Modificările din plan nu se preiau automat.")
        }
        flow.confirm(if (transport) "Preiei traseul?" else "Preiei cazarea?", detail, "Preia") {
            withAccess {
                fun applyIfCurrent(fresh: List<InvitationTransfer>) {
                    if (choice !in fresh || row != null && row in removed ||
                        fields.any { (key,field) -> !field.isAttachedToWindow || field.text.toString() != snapshot[key] }) {
                        flow.message("Planul sau formularul s-a schimbat. Alege din nou datele de preluat.")
                        return
                    }
                    for ((key,value) in values) {
                        val field = fields.getValue(key)
                        field.setText(value)
                        field.setSelection(field.length())
                        field.error = null
                    }
                    if (clearLink) fields["url"]?.apply { setText(""); error = null }
                    flow.message("Verifică textul și apasă „Aplică modificările” pentru a-l păstra în schiță.")
                }
                if (plan != null) invitationRoutes(plan,::applyIfCurrent) else invitationProperties(::applyIfCurrent)
            }
        }
    }

    fun choosePlace(index: Int, fields: Map<String,EditText>) = withAccess {
        invitationProperties { places ->
            if (places.isEmpty()) flow.message("Nu există proprietăți disponibile în planul de cazare.")
            else flow.selectOption("Alege o cazare",places.map { it.label }) { transfer(places[it], null, index, fields) }
        }
    }
    if (!transport) {
        flow.button("Preia o cazare din plan",false) {
            val active = rows.filterNot { it.first in removed }
            when (active.size) {
                0 -> flow.message("Apasă „Adaugă un element” sau debifează eliminarea unui rând înainte de a prelua cazarea.")
                1 -> choosePlace(active.first().first, active.first().second)
                else -> flow.selectOption("Alege elementul de completat", active.map { (index,fields) ->
                    "Elementul ${index+1} · " + fields["name"]?.clean().orEmpty().ifBlank { "Fără nume" }
                }) { choosePlace(active[it].first,active[it].second) }
            }
        }
        return
    }
    flow.button("Preia un traseu din plan",false) {
        withAccess {
            load({ base ->
                (fetch("$base/transport-plans") as JSONObject).planItems().filter {
                    it.availableForInvitation(workspaceId) && it.state() in setOf("DRAFT","READY","PUBLISHED")
                }.map { InvitationPlan(it.planId(),it.planId("weddingEventId"),it.getString("name")) }
            }) { plans ->
                if (plans.isEmpty()) flow.message("Nu există planuri de transport disponibile.")
                else flow.selectOption("Alege planul de transport", plans.map { it.label }) { selected ->
                    val plan = plans[selected]
                    invitationRoutes(plan) { routes ->
                        if (routes.isEmpty()) flow.message("Nu există trasee disponibile în acest plan.")
                        else flow.selectOption("Alege traseul",routes.map { it.label }) { transfer(routes[it],plan,null,entries) }
                    }
                }
            }
        }
    }
}
