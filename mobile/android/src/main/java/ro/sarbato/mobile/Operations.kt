package ro.sarbato.mobile

import org.json.JSONObject

internal fun WorkspaceFlow.operations() = planning { operationsMenu() }

internal fun PlanSession.operationsMenu(): Unit = with(flow) {
    if (directFromMore) return@with more()
    page("Organizare", { more() }, event.title)
    if (can("invitation.read")) card("Inspirație și decor", "Panouri, paletă și concept") { inspiration() }
    card("Calculator", "Estimări fără salvare") { calculator() }
    if (can("automation.read")) card("Reguli automate", "Mementouri și istoricul execuțiilor") { rules() }
    if (can("risk.read")) card("Riscuri", "Evaluare și planuri de rezervă") { risks() }
    if (can("contingency.read")) card("Planuri de rezervă") { reserves() }
    if (can("wedding_day.read")) card("Coordonarea zilei", "Program și incidente") { coordination() }
    if (can("check_in.read")) card("Prezență", "Sosiri individuale și grupuri") { sessions() }
    if (can("guest_moment.read")) card("Fotografii", "Verifică vizibilitatea") { moments() }
    card("După eveniment", "Listă finală, recenzii și arhivă") { closing() }
}

internal fun PlanSession.readOperation(path: String, done: (JSONObject) -> Unit) =
    load({ fetch(it + path) as JSONObject }, done)

internal fun PlanSession.saveOperation(
    path: String, payload: JSONObject, version: Int? = null, keyed: Boolean = true,
    method: String = "POST", done: (JSONObject) -> Unit
) {
    val intent = if (keyed) EventEntryIntent(flow.activity, flow.access.identity.userId, flow.path(path), payload) else null
    load({
        val result = fetch(it + path, method, payload, version, intent?.key())
        intent?.complete()
        result as? JSONObject ?: JSONObject()
    }, done)
}

internal fun PlanSession.options(label: String, choices: Map<String, String>): () -> String {
    var selected = choices.keys.first()
    val control = flow.button("$label · ${choices[selected]}", false) {}
    control.setOnClickListener {
        choose(label, choices.values.toList()) {
            selected = choices.keys.elementAt(it)
            control.text = "$label · ${choices[selected]}"
        }
    }
    return { selected }
}

internal fun JSONObject.state() = optString("status").uppercase()
internal fun JSONObject.stateLabel() = when (state()) {
    "DRAFT" -> "Ciornă"
    "OPEN" -> "Deschis"
    "ACTIVE" -> "Activ"
    "PAUSED" -> "Oprit"
    "PUBLISHED" -> "Publicat"
    "CLOSED" -> "Închis"
    "FAILED" -> "Eșuat"
    "CANCELLED" -> "Anulat"
    "APPROVED" -> "Aprobat"
    "REJECTED" -> "Respins"
    "HIDDEN" -> "Ascuns"
    "READY" -> "Pregătit"
    "LIVE" -> "În desfășurare"
    "RESOLVED" -> "Rezolvat"
    "PENDING", "QUEUED" -> "În așteptare"
    "PENDING_APPROVAL", "AWAITING_APPROVAL" -> "Necesită aprobare"
    "IN_PROGRESS", "RUNNING" -> "În curs"
    "SUCCEEDED", "COMPLETED" -> "Finalizat"
    "ARCHIVED" -> "Arhivat"
    "DELAYED" -> "Întârziat"
    "PLANNED" -> "Planificat"
    "NOT_STARTED" -> "Neînceput"
    "MONITORING" -> "În monitorizare"
    "MITIGATING" -> "În curs de reducere"
    "INVESTIGATING" -> "În investigare"
    "ACKNOWLEDGED" -> "Preluat"
    "ACCEPTED" -> "Acceptat"
    "BLOCKED" -> "Blocat"
    "SKIPPED" -> "Omis"
    "WAITING_APPROVAL" -> "Necesită aprobare"
    "SUBMITTED" -> "Trimis"
    "WITHDRAWN" -> "Retras"
    "PENDING_REVIEW", "UNDER_REVIEW" -> "Așteaptă verificarea"
    "EXPIRED" -> "Expirat"
    "SCHEDULED" -> "Programat"
    "WAITING" -> "În așteptare"
    "RETRYING" -> "Se reîncearcă"
    "VERIFIED" -> "Verificat"
    "DENIED" -> "Refuzat"
    "PROCESSING", "UPLOADING" -> "În procesare"
    "DEAD_LETTER" -> "Procesare eșuată"
    else -> state().lowercase().replace('_', ' ')
}

