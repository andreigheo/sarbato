package ro.sarbato.mobile

import android.text.InputType
import org.json.JSONObject

internal fun SarbatoApi.readAssistantSettings(workspace: String): JSONObject =
    (fetch("/workspaces/$workspace/copilot/settings") as JSONObject).also {
        check(it.planId("workspaceId") == workspace)
    }

internal fun WorkspaceFlow.assistantSettings(saved: Boolean = false) {
    if ("copilot.read" !in event.capabilities) return restricted()
    val reload = { assistantSettings() }
    request(call = { readAssistantSettings(event.id) }) { row ->
        sectionPage("Setările asistentului", { conversations() })
        text(event.title)
        if (saved) text("Setările au fost salvate.", true)
        val writable = peopleCan("workspace.update")
        val web = row.getBoolean("webResearchAvailable")
        val memory = check("Memorie activă", row.getBoolean("memoryEnabled")).apply { isEnabled = writable }
        val research = check("Căutare pe internet", row.getBoolean("webResearchEnabled")).apply { isEnabled = writable && web }
        if (!web) text("Platforma nu permite căutări pe internet în acest moment.")
        val proactive = check("Sugestii proactive", row.getBoolean("proactiveSuggestions")).apply { isEnabled = writable }
        val days = input("Păstrarea memoriei în zile", row.getInt("memoryRetentionDays").toString(),
            InputType.TYPE_CLASS_NUMBER, 3).apply { isEnabled = writable }
        text("Setările se aplică întregului eveniment. Dezactivarea memoriei nu șterge informațiile deja salvate.")
        if (writable) button("Salvează setările") {
            val retention = days.clean().toIntOrNull()
            if (retention == null || retention !in 30..730) {
                days.error = "Alege între 30 și 730 de zile."
                return@button
            }
            val version = row.planVersion()
            val changes = body("memoryEnabled" to memory.isChecked, "webResearchEnabled" to research.isChecked,
                "proactiveSuggestions" to proactive.isChecked, "memoryRetentionDays" to retention)
            val keys = changes.keys().asSequence().toList()
            if (keys.all { row.get(it) == changes.get(it) }) return@button message("Setările nu s-au schimbat.")
            val info = if (research.isChecked) "Cererile de căutare pot folosi servicii externe pentru acest eveniment."
                else "Căutarea pe internet va fi dezactivată pentru acest eveniment."
            confirm("Actualizezi setările?", "${event.title}\n$info", "Salvează") {
                request(call = {
                    val result = fetch(path("/copilot/settings"), "PATCH", changes.put("version", version), version) as JSONObject
                    val current = readAssistantSettings(event.id)
                    check(result.planId() == current.planId() && result.planVersion() == current.planVersion()
                        && keys.all { changes.get(it) == current.get(it) })
                }, failure = { assistantError(it, reload) }) { assistantSettings(true) }
            }
        }
        button("Informații memorate", false) { assistantMemories() }
    }
}

private fun WorkspaceFlow.assistantMemories(cursor: String? = null) {
    val endpoint = path("/copilot/memories")
    request(call = {
        val response = fetch(endpoint.distributionCursor(cursor)) as JSONObject
        response.planItems().forEach {
            check(it.planId("workspaceId") == event.id && (it.optString("scope") == "WORKSPACE" ||
                it.optString("scope") == "USER" && it.planId("ownerUserId") == access.identity.userId))
        }
        response
    }) { response ->
        sectionPage("Informații memorate", { if (cursor == null) assistantSettings() else assistantMemories() })
        val rows = response.planItems()
        if (rows.isEmpty()) text("Nu există informații memorate aici.")
        for (row in rows) {
            val shared = row.getString("scope") == "WORKSPACE"
            val audience = if (shared) "Echipa evenimentului" else "Doar pentru tine"
            card(row.getString("title"), audience) {
                val back = { assistantMemories(cursor) }
                sectionPage("Informație memorată", back)
                text(audience)
                card(row.getString("title"), row.getString("content"))
                row.planAt("expiresAt")?.let { text("Expiră la ${it.officeDate()}") }
                if (peopleCan("copilot.use") && (!shared || peopleCan("workspace.update"))) {
                    button("Șterge din memorie", false) {
                        val detail = if (shared) "Informația va fi eliminată pentru întreaga echipă."
                            else "Informația va fi eliminată din memoria ta pentru acest eveniment."
                        confirm("Ștergi informația?", detail, "Șterge") {
                            request(call = {
                                val result = fetch("$endpoint/${row.planId()}", "DELETE", version = row.planVersion()) as JSONObject
                                check(result.planId() == row.planId() && result.planId("workspaceId") == event.id &&
                                    result.planVersion() > row.planVersion() && result.getString("status") == "DELETED")
                            }, failure = { assistantError(it, back) }) { assistantMemories() }
                        }
                    }
                }
            }
        }
        response.planString("nextCursor")?.let { next ->
            button("Informații mai vechi", false) { assistantMemories(next) }
        }
    }
}

private fun WorkspaceFlow.citations(data: JSONObject, field: String) {
    val list = data.optJSONArray(field) ?: return
    if (list.length() > 0) text("Surse de pe internet", true)
    for (i in 0 until list.length()) {
        val row = list.optJSONObject(i) ?: continue
        val url = row.planString("url") ?: continue
        val host = runCatching { java.net.URI(url) }.getOrNull()?.takeIf {
            it.scheme == "https" && it.userInfo == null
        }?.host ?: continue
        card(row.planString("title") ?: host, listOfNotNull(host, row.planString("excerpt")).joinToString("\n"))
    }
}

internal fun WorkspaceFlow.assistantAnswer(item: JSONObject, back: () -> Unit) {
    sectionPage("Detalii și feedback", back)
    val data = item.optJSONObject("metadata") ?: JSONObject()
    text(item.getString("content"))
    if (data.optBoolean("fallbackUsed")) text("Răspuns pregătit în modul de rezervă.")
    data.optJSONObject("plan")?.let { card(it.optString("title"), it.optString("summary")) }
    data.optJSONObject("confidence")?.planString("basis")?.let { card("Pe ce se bazează răspunsul", it) }
    for ((field, label) in listOf("assumptions" to "Ipoteze", "warnings" to "Atenționări",
        "followUpSuggestions" to "Întrebări sugerate")) {
        val values = data.optJSONArray(field) ?: continue
        if (values.length() > 0) text(label, true)
        for (i in 0 until values.length()) (values.opt(i) as? String)?.let { text(it) }
    }
    citations(data, "webCitations")
    if (!peopleCan("copilot.use")) return
    val reason = officeNote("Motiv, opțional", limit = 1000)
    for ((key, label) in listOf("HELPFUL" to "Mi-a fost util", "NOT_HELPFUL" to "Nu mi-a fost util")) {
        button(label, false) {
            val payload = body("rating" to key, "reason" to reason.clean())
            confirm("Trimiți evaluarea?", "$label\nÎnlocuiește evaluarea precedentă a acestui răspuns.", "Trimite") {
                request(call = {
                    val saved = fetch(path("/copilot/messages/${item.planId()}/feedback"), "POST", payload) as JSONObject
                    check(saved.getString("rating") == key && saved.planString("reason") == payload.planString("reason"))
                }) { message("Evaluarea a fost salvată.") }
            }
        }
    }
}

internal fun WorkspaceFlow.assistantRunDetails(result: JSONObject, back: () -> Unit) {
    sectionPage("Cerere finalizată", back)
    text(event.title)
    button("Vezi răspunsul în conversație", click = back)
    result.optJSONObject("plan")?.let { card(it.getString("title"), it.getString("summary")) }
    for (proposal in result.planItems("proposals")) proposalCard(proposal, back)
    val sources = result.planItems("sources")
    if (sources.isNotEmpty()) text("Surse din eveniment", true)
    for (source in sources) {
        val title = when (source.getString("resourceType").lowercase()) {
            "task" -> "Sarcină"
            "risk" -> "Risc"
            "calendarevent", "calendar_event" -> "Activitate"
            "budgetplan", "budget_plan" -> "Buget"
            else -> "Informație din eveniment"
        }
        card(title, source.planString("excerpt").orEmpty())
    }
    result.optJSONObject("webResearch")?.let { citations(it, "citations") }
}
