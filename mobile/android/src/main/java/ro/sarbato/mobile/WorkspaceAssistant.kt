package ro.sarbato.mobile

import android.text.InputType
import org.json.JSONObject
import java.util.UUID

internal fun WorkspaceFlow.conversations(cursor: String? = null) {
    if ("copilot.read" !in event.capabilities) return restricted()
    val endpoint = path("/copilot/conversations")
    request(call = { fetch(endpoint.distributionCursor(cursor)) as JSONObject }) { result ->
        val items = result.planItems()
        sectionPage("Asistent", { if (cursor != null) conversations() else more() })
        text(event.title)
        if (peopleCan("copilot.use")) {
            val title = input("Subiectul conversației", limit = 180)
            button("Începe o conversație") {
                val name = title.clean()
                if (name.isBlank()) title.error = "Scrie un subiect."
                else sendAssistant(endpoint, body("title" to name), { conversations() }) { conversation(it.planId()) }
            }
        }
        if (items.isEmpty()) text("Nu ai încă nicio conversație.")
        button("Propunerile evenimentului", false) { assistantProposals() }
        button("Setările asistentului", false) { assistantSettings() }
        result.planString("nextCursor")?.let { next ->
            button("Conversații mai vechi", false) { conversations(next) }
        }
        for (item in items) {
            card(item.getString("title"), item.planAt("updatedAt")?.officeDate().orEmpty()) {
                conversation(item.planId())
            }
        }
    }
}

private fun WorkspaceFlow.sendAssistant(endpoint: String, data: JSONObject, reload: () -> Unit,
                                        done: (JSONObject) -> Unit) {
    val intent = EventEntryIntent(activity, access.identity.userId, endpoint, data)
    request(call = {
        val result = fetch(endpoint, "POST", data, key = intent.key()) as JSONObject
        if (endpoint.endsWith("/messages")) {
            val conversationId = endpoint.substringBeforeLast('/').substringAfterLast('/')
            check(result.getJSONObject("message").planId("conversationId") == conversationId &&
                result.getJSONObject("run").planId("conversationId") == conversationId)
            result.getJSONObject("run").planId()
        } else result.planId()
        intent.complete()
        result
    }, failure = { assistantError(it, reload) }, done = done)
}

// Retain only identifiers for the latest run while the process is alive. Never keep message bodies here.
private val recentRuns = object : LinkedHashMap<String, String>() {
    override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, String>?) = size > 32
}

// Match explicitWebResearchRequested in packages/jobs. Ordinary planning messages
// do not need a web search, even if research is available for this workspace.
private val webRequest = Regex(
    """caută|cauta|verifică|verifica|documentează|documenteaza|research|internet|online|web|surse|știri|stiri|prețuri\s+actuale|preturi\s+actuale""",
    RegexOption.IGNORE_CASE)

private class AssistantMessageDraft(val conversationId: String, val content: String, val rules: Boolean,
                                    val lastMessage: String?) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.event.capabilities.containsAll(listOf("copilot.read", "copilot.use"))) return false
        flow.page("Reluarea conversației", { flow.home() }, flow.event.title)
        flow.retainDuringRestore(this)
        flow.saveForm = { this }
        flow.button("Reîncarcă formularul", false) { restore(flow) }
        flow.openConversation(conversationId, this)
        return true
    }
}

internal fun WorkspaceFlow.conversation(id: String) = openConversation(id, null)

private fun WorkspaceFlow.openConversation(id: String, draft: AssistantMessageDraft?): Unit {
    if ("copilot.read" !in event.capabilities) return restricted()
    val endpoint = path("/copilot/conversations/${UUID.fromString(id)}")
    val scope = "${access.identity.userId}/${event.id}/$id"
    request(call = { (fetch(endpoint) as JSONObject).also { row ->
        require(row.planId() == id && row.planItems("messages").all { it.planId("conversationId") == id })
    } }) { data ->
        val active = peopleCan("copilot.use") && data.getString("status") == "active"
        val refresh = { conversation(id) }
        sectionPage(data.getString("title"), { conversations() })
        text(event.title)
        val messages = data.planItems("messages")
        val proposals = data.planItems("proposals")
        if (messages.size == 200) text("Sunt afișate primele 200 de mesaje. Pentru cereri noi, începe o conversație separată.")
        for (item in messages) {
            val role = when (item.optString("role")) {
                "user" -> "Tu"
                "assistant" -> "Asistent"
                else -> "Sarbato"
            }
            card(role, item.getString("content"))
            if (item.optString("role") == "assistant")
                button("Detalii și feedback", false) { assistantAnswer(item, refresh) }
        }
        if (proposals.isNotEmpty()) text("Propuneri", true)
        proposals.groupBy { it.planId("runId") }.values.forEach { group ->
            group.sortedBy { it.optInt("stepPosition", 0) }.forEach { proposalCard(it, refresh) }
        }
        recentRuns[scope]?.let { run ->
            button("Verifică ultima cerere", false) { watchRun(id, run, 0, true) }
        }
        if (active && messages.size < 200) {
            val field = input("Mesaj", type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE,
                limit = 8000)
            val byRules = check("Folosește regulile de planificare")
            val research = check("Permite căutarea pe internet")
            byRules.setOnCheckedChangeListener { _, checked ->
                if (checked) research.isChecked = false
                research.isEnabled = !checked
            }
            val lastMessage = messages.lastOrNull()?.planId()
            if (draft != null) {
                val alreadySent = lastMessage != draft.lastMessage && messages
                    .dropWhile { draft.lastMessage != null && it.planId() != draft.lastMessage }
                    .drop(if (draft.lastMessage == null) 0 else 1)
                    .any { it.planString("role") == "user" && it.planString("content") == draft.content.trim() }
                if (alreadySent) {
                    text("Mesajul apare deja în conversație. Verifică răspunsul înainte de o nouă cerere.")
                } else {
                    field.setText(draft.content)
                    field.setSelection(field.length())
                    byRules.isChecked = draft.rules
                    if (lastMessage != draft.lastMessage)
                        text("Conversația s-a schimbat. Verifică ultimele mesaje înainte de trimitere.", true)
                }
            }
            // Web research needs a fresh opt-in after leaving the conversation.
            saveForm = {
                AssistantMessageDraft(id, field.text.toString(), byRules.isChecked, lastMessage)
            }
            button("Trimite mesajul") {
                val content = field.clean()
                if (content.isEmpty()) {
                    field.error = "Scrie un mesaj."
                    return@button
                }
                val deterministic = byRules.isChecked
                val accepted = research.isChecked && !deterministic
                checkpointEditor()
                request(call = { readAssistantSettings(event.id) }) { settings ->
                    if (deterministic && (settings.getBoolean("memoryEnabled") || settings.getBoolean("webResearchEnabled"))) {
                        message("Pentru a folosi numai regulile, dezactivează memoria și căutarea pe internet din setările asistentului. Setările sunt comune evenimentului.")
                        return@request
                    }
                    val enabled = settings.getBoolean("webResearchEnabled")
                    // The worker uses the workspace setting and request text, not the per-message flag.
                    if (enabled && !accepted && webRequest.containsMatchIn(content)) {
                        message("Căutarea pe internet este activă pentru eveniment. Bifează permisiunea sau dezactivează căutarea în setările asistentului înainte de a trimite.")
                        return@request
                    }
                    if (!enabled && accepted) {
                        message("Căutarea pe internet nu este activă pentru eveniment. Verifică setările sau debifează opțiunea.")
                        return@request
                    }
                    val details = listOfNotNull(event.title, "Cererea folosește din limita asistentului.",
                        if (deterministic) "Răspunsul va folosi regulile de planificare."
                        else "Asistentul poate folosi un serviciu AI pentru mesaj și contextul autorizat.",
                        if (enabled && accepted) "Asistentul poate căuta pe internet pe baza mesajului." else null,
                        if (settings.getBoolean("memoryEnabled")) "Memoria asistentului este activă." else null)
                    confirm("Trimiți mesajul?", details.joinToString("\n"), "Trimite") {
                        if (content != field.clean() || deterministic != byRules.isChecked ||
                            accepted != (research.isChecked && !byRules.isChecked)) return@confirm
                        sendAssistant("$endpoint/messages", body("content" to content, "mode" to if (deterministic) "deterministic" else "auto",
                            "research" to accepted), refresh) { response ->
                            val run = response.getJSONObject("run").planId()
                            recentRuns[scope] = run
                            watchRun(id, run, 0)
                        }
                    }
                }
            }
        }
        button("Actualizează", false, refresh)
        if (active) {
            button("Redenumește conversația", false) {
                sectionPage("Redenumește conversația", refresh)
                val title = input("Subiect", data.getString("title"), limit = 180)
                button("Salvează") {
                    val value = title.clean()
                    if (value.isBlank()) title.error = "Scrie un subiect."
                    else request(call = {
                        val record = fetch(endpoint, "PATCH", body("title" to value), data.planVersion()) as JSONObject
                        check(record.planId() == id && record.getString("title") == value &&
                            record.planVersion() == data.planVersion() + 1)
                    }, failure = { assistantError(it, refresh) }) { refresh() }
                }
            }
            button("Arhivează conversația", false) {
                confirm("Arhivezi conversația?", "Nu va mai apărea în lista activă. Sarcinile create se păstrează.", "Arhivează") {
                    request(call = {
                        val record = fetch(endpoint, "DELETE", version = data.planVersion()) as JSONObject
                        require(record.planId() == id && record.getString("status") == "archived")
                    }, failure = { assistantError(it, refresh) }) {
                        recentRuns.remove(scope)
                        conversations()
                    }
                }
            }
        }
    }
}

private fun WorkspaceFlow.watchRun(id: String, run: String, attempt: Int, details: Boolean = false) {
    val back = { conversation(id) }
    val retry = { watchRun(id, run, 0, details) }
    request(call = {
        (fetch(path("/copilot/runs/$run")) as JSONObject).also {
            check(it.planId() == run && it.planId("conversationId") == id)
        }
    }, failure = { error ->
        if (error is ApiError && error.status == 403) restricted()
        else {
            page("Stare indisponibilă", back, event.title)
            text("Nu am putut verifica cererea. Reîncearcă verificarea fără să trimiți din nou mesajul.")
            button("Verifică răspunsul", click = retry)
            button("Înapoi la conversație", false, back)
        }
    }) { result ->
        when (val status = result.getString("status").lowercase()) {
            "completed" -> if (details) assistantRunDetails(result, back) else back()
            "failed", "cancelled" -> {
                page("Răspuns indisponibil", back)
                text(when {
                    status == "cancelled" -> "Cererea a fost anulată."
                    result.optString("errorCode") == "RATE_LIMITED" -> "Limita de cereri a fost atinsă."
                    else -> "Pregătirea răspunsului a eșuat."
                })
                text("Mesajul a rămas în conversație. Nu a fost retrimis.")
                button("Înapoi la conversație", click = back)
            }
            "queued", "running" -> {
                page("Se pregătește răspunsul", back, event.title)
                text(if (status == "queued") "Cererea așteaptă să fie procesată." else "Se analizează mesajul.")
                if (attempt >= 10) text("Verificarea automată s-a oprit. Poți reveni la ultima cerere din conversație.")
                val control = button("Verifică răspunsul", click = retry)
                button("Înapoi la conversație", false, back)
                if (attempt < 10) control.postDelayed({
                    if (control.isAttachedToWindow) watchRun(id, run, attempt + 1, details)
                }, 2500)
            }
            else -> {
                page("Stare necunoscută", back)
                button("Verifică răspunsul", click = retry)
            }
        }
    }
}
