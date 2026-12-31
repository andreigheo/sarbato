package ro.sarbato.mobile

import android.net.Uri
import android.widget.EditText
import org.json.JSONObject

internal fun WorkspaceFlow.logistics() {
    page("Logistică", back = { more() }, subtitle = event.title)
    val grants = event.capabilities
    if ("rsvp.read" in grants) card("Centralizare confirmări", "Participare și răspunsuri pe grupuri") { peopleReplies() }
    if ("seating.read" in grants) card("Planul meselor", "Locuri, grupuri și capacitate") { peopleTables() }
    if ("menu.read" in grants) card("Meniuri", "Opțiuni și selecții") { logisticsMenus() }
    if ("transport.read" in grants) card("Transport", "Vehicule, trasee și repartizare") { transportPlans() }
    if ("accommodation.read" in grants) card("Cazare", "Proprietăți, camere și sejururi") { accommodation() }
    if ("guest.read" in grants) card("Participanți") { people() }
    if (grants.none { it in setOf("rsvp.read", "seating.read", "menu.read", "transport.read", "accommodation.read", "guest.read") })
        text("Nu ai acces la organizarea logisticii pentru acest eveniment.")
}

internal val JSONObject.operationId: String get() = Uri.encode(getString("id"))
internal val JSONObject.recordVersion: Int get() = getInt("version")
internal val JSONObject.operationName: String get() = getString("name")
internal val EditText.entryValue: String get() = text.toString().trim()

internal fun WorkspaceFlow.validFields(vararg required: EditText): Boolean {
    val missing = required.firstOrNull { it.entryValue.isBlank() } ?: return true
    activity.editError(missing, "Completează acest câmp.")
    return false
}

internal fun WorkspaceFlow.operationWrite(suffix: String, data: JSONObject, method: String = "POST",
    version: Int? = null, replayable: Boolean = method == "POST" || method == "PUT",
    plan: JSONObject? = null,
    done: (JSONObject) -> Unit) {
    val endpoint = path(suffix)
    val workspace = event.id
    val transport = suffix.startsWith("/transport-plans/")
    val root = if (transport) "/transport-plans/" else "/accommodation-stays/"
    if (plan != null && (plan.planString("workspaceId") != workspace || !suffix.startsWith(root + plan.operationId + "/")))
        return restricted()
    fun submit() {
        if (event.id != workspace) return restricted()
        val intent = if (replayable) EventEntryIntent(activity, access.identity.userId, "$method:$endpoint:$version", data) else null
        request(call = {
            if (plan != null) {
                // Changes to a nested vehicle or room need not bump the parent version.
                val latest = fetch("/workspaces/$workspace" + root + plan.operationId) as JSONObject
                val keys = if (transport) listOf("routes","vehicles") else listOf("rooms","property")
                if (latest.planId() != plan.planId() || latest.planString("workspaceId") != workspace ||
                    latest.recordVersion != plan.recordVersion || latest.planString("status") != plan.planString("status") ||
                    keys.any { !sameStudioValue(latest.opt(it), plan.opt(it)) }) throw ApiError("VERSION_CONFLICT",412)
            }
            val result = fetch(endpoint, method, data, version, intent?.key())
            result as? JSONObject ?: JSONObject()
        }) {
            intent?.complete()
            done(it)
        }
    }
    if (plan?.planString("status") == "published" && !suffix.endsWith("/publish"))
        confirm("Modifici un plan publicat?", "Participanții repartizați pot vedea imediat modificările în ghidul lor.", "Salvează", ::submit)
    else submit()
}

internal fun WorkspaceFlow.publishLogistics(plan: JSONObject, suffix: String, domain: String, refresh: () -> Unit) {
    val publishing = plan.optString("status") != "published" || plan.optBoolean("hasUnpublishedChanges")
    if (!publishing && domain != "seating") {
        text("Plan publicat", true)
        text("Modificările repartizărilor sunt vizibile imediat în ghidul participanților.")
        return
    }
    if (!peopleCan("$domain.publish")) return
    val verb = if (publishing) "Publică" else "Retrage"
    button("$verb planul", false) {
        val detail = when {
            !publishing -> "Participanții nu vor mai vedea această repartizare."
            domain == "transport" -> "Grupurile repartizate vor vedea traseul, stațiile, orele și vehiculul în ghid. Verifică informațiile înainte de publicare."
            domain == "accommodation" -> "Grupurile repartizate vor vedea proprietatea, adresa, camera, perioada și instrucțiunile de cazare. Verifică instrucțiunile înainte de publicare."
            else -> "Participanții vor putea vedea repartizările lor."
        }
        confirm("$verb planul", detail, verb) {
            operationWrite(suffix + if (publishing) "/publish" else "/unpublish", JSONObject(),
                version = plan.recordVersion, replayable = publishing,
                plan = plan.takeUnless { domain == "seating" }) { refresh() }
        }
    }
}

internal fun WorkspaceFlow.planMoments(back: () -> Unit, select: (String) -> Unit) {
    if ("calendar.read" !in event.capabilities && "rsvp.read" !in event.capabilities) {
        message("Nu poți consulta momentele acestui eveniment.")
        return
    }
    request(call = {
        // A flexible date has no calendar slot, but the session is still eligible for seating.
        val sessions = linkedMapOf<String, String>()
        if ("rsvp.read" in event.capabilities) {
            (fetch(path("/rsvp-dashboard?limit=1")) as JSONObject).peopleItems("events").forEach {
                val id = it.planId()
                if (id != "00000000-0000-0000-0000-000000000000") sessions[id] = it.getString("title")
            }
        }
        if ("calendar.read" in event.capabilities) {
            (fetch(path("/calendar-events")) as JSONObject).peopleItems().filter {
                it.optString("sourceType") == "wedding_event"
            }.forEach { sessions.putIfAbsent(it.planId("sourceId"), it.getString("title")) }
        }
        sessions.toList()
    }) { moments ->
        page("Alege momentul", back)
        if (moments.isEmpty()) text("Nu există încă momente în programul acestui eveniment.")
        for ((id, title) in moments) card(title) { select(id) }
    }
}

internal fun WorkspaceFlow.logisticsIssues(plan: JSONObject) {
    val issues = plan.peopleItems("issues").filter { it.optString("status") in setOf("open","acknowledged") }
        .sortedByDescending { it.optString("severity") == "critical" }
    if (issues.isNotEmpty()) text("Probleme de verificat · " + issues.size, true)
    for (issue in issues.take(20)) {
        val prefix = if (issue.optString("severity") == "critical") "Conflict critic · " else ""
        text(prefix + (issue.planString("message") ?: issue.planString("title") ?: "Verifică repartizarea."))
    }
}

internal fun SarbatoApi.activeParticipants(url: String): List<JSONObject> {
    val guests = mutableListOf<JSONObject>()
    val seen = mutableSetOf<String>()
    var cursor: String? = null
    do {
        val result = fetch("$url?limit=100" + (cursor?.let { "&cursor=" + Uri.encode(it) } ?: "")) as JSONObject
        guests.addAll(result.peopleItems())
        cursor = result.opt("nextCursor") as? String
        check(cursor == null || seen.add(cursor))
    } while (cursor != null)
    return guests
}
