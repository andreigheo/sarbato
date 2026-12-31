package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.Spinner
import org.json.JSONObject
import java.time.ZoneId
import java.time.format.DateTimeFormatter

internal fun WorkspaceFlow.chooseOption(label: String, choices: Map<String,String>): () -> String {
    val caption = text(label, true)
    val ids = choices.keys.toList()
    val field = Spinner(activity).apply {
        id = android.view.View.generateViewId()
        caption.labelFor = id
        minimumHeight = ui.minTouch
        adapter = ui.choiceAdapter(choices.values.toList())
    }
    add(field)
    return { ids[field.selectedItemPosition] }
}

internal val betaStates = mapOf("NEW" to "Nou", "TRIAGED" to "Analizat",
    "NEEDS_INFORMATION" to "Mai sunt necesare detalii", "PLANNED" to "Planificat",
    "IN_PROGRESS" to "În lucru", "RESOLVED" to "Rezolvat", "DECLINED" to "Respins", "DUPLICATE" to "Duplicat")

internal fun WorkspaceFlow.betaReports() {
    request(call = {
        val status = fetch("/beta/status") as JSONObject
        val participant = status.optJSONObject("participant")
        val enabled = status.optBoolean("betaAccess") && participant != null &&
            participant.optString("status") in setOf("ONBOARDING", "ACTIVE", "COMPLETED")
        val rows = if (!enabled) emptyList() else (fetch("/beta/feedback") as JSONObject).peopleItems().filter {
            it.planString("participantId") == participant.planString("id")
        }
        Triple(status, if (enabled) participant else null, rows)
    }, failure = ::betaFailure) { (status, participant, rows) ->
        if (participant == null) return@request betaInvite(status)
        val id = participant.planId()
        sectionPage("Sarbato Beta", { accountSettings() })
        text("Acces activ", true)
        status.planString("releaseVersion")?.let { text("Versiunea $it") }
        if (status.optBoolean("sandbox")) text("Plățile și integrările sunt în mediul de test.")
        linkRow("Pași de început", R.drawable.workspace_plan) { betaChecklist(participant) }
        linkRow("Probleme cunoscute", R.drawable.workspace_bell) { betaIssues(status, id) }
        button("Raportează o problemă") { betaForm(id) }
        text("Rapoartele mele", true)
        if (rows.isEmpty()) text("Încă nu ai trimis rapoarte.")
        for (row in rows) {
            val state = betaStates[row.optString("status")] ?: "În verificare"
            card(row.getString("description"), state + " · " + row.betaTime()) { betaReport(row.planId(), id) }
        }
        button("Actualizează", false) { betaReports() }
    }
}

private fun JSONObject.betaTime(): String {
    val stamp = planAt("createdAt") ?: return "Dată nespecificată"
    return DateTimeFormatter.ofPattern("d MMMM yyyy · HH:mm", planRo).withZone(ZoneId.systemDefault()).format(stamp)
}

private fun WorkspaceFlow.betaChecklist(row: JSONObject) {
    sectionPage("Pași de început", { betaReports() })
    val fields = mapOf("profileReviewed" to "Am verificat datele profilului.",
        "sandboxAcknowledged" to "Am înțeles cum funcționează mediul de test.",
        "supportPathReviewed" to "Știu cum contactez echipa.",
        "feedbackPathReviewed" to "Știu unde pot trimite rapoarte.").mapValues {
            check(it.value, row.optJSONObject("onboardingChecklist")?.optBoolean(it.key) == true)
        }
    button("Salvează") {
        val version = row.getInt("version")
        val data = body("version" to version, "checklist" to JSONObject(fields.mapValues { it.value.isChecked }))
        request(call = {
            betaParticipant(row.planId())
            fetch("/beta/onboarding", "PATCH", data, version)
        }, failure = ::betaFailure) { betaReports() }
    }
}

internal fun WorkspaceFlow.betaForm(participantId: String) {
    page("Raportează o problemă", { betaReports() }, "Nu include parole, linkuri de acces sau datele invitaților.")
    val type = chooseOption("Categorie", mapOf("BUG" to "Eroare", "CONFUSION" to "Pas neclar",
        "MISSING_FEATURE" to "Funcție lipsă", "PERFORMANCE" to "Performanță", "DESIGN" to "Aspect",
        "COPY" to "Text", "DATA_PROBLEM" to "Date incorecte", "SECURITY_CONCERN" to "Securitate", "OTHER" to "Altceva"))
    val severity = chooseOption("Impact", mapOf("MEDIUM" to "Mediu", "LOW" to "Mic", "HIGH" to "Mare", "CRITICAL" to "Critic"))
    val screen = input("Ecranul afectat", limit = 100)
    val description = input("Cum se reproduce?", limit = 4000)
    val expected = input("Ce te așteptai să se întâmple?", limit = 4000)
    val actual = input("Ce s-a întâmplat?", limit = 4000)
    text("Rapoartele din aplicație conțin doar text. Nu trimite coduri sau linkuri private.")
    button("Trimite raportul") {
        val where = screen.text.trim().toString()
        if (!where.matches(Regex("[\\p{L}0-9 _-]+")) || description.text.trim().length < 8 ||
            expected.text.trim().length < 3 || actual.text.trim().length < 3)
            return@button message("Scrie numele ecranului fără link, cel puțin 8 caractere pentru descriere și 3 pentru fiecare rezultat.")
        val data = body("type" to type(), "severity" to severity(), "description" to description.text.trim().toString(),
            "expectedBehavior" to expected.text.trim().toString(), "actualBehavior" to actual.text.trim().toString(),
            "currentRoute" to "/android/$where", "browserMetadata" to JSONObject())
        val intent = EventEntryIntent(activity, access.identity.userId, "/beta/feedback/$participantId", data)
        confirm("Trimiți raportul?", "Verifică dacă ai eliminat toate datele private.", "Trimite") {
            request(call = {
                betaParticipant(participantId)
                val report = fetch("/beta/feedback","POST", data, key = intent.key()) as JSONObject
                require(report.planString("participantId") == participantId)
                report.planId()
            }, failure = ::betaFailure) {
                intent.complete()
                betaReport(it, participantId)
            }
        }
    }
}

private fun WorkspaceFlow.betaReport(id: String, participantId: String) {
    val path = "/beta/feedback/$id"
    request(call = {
        betaParticipant(participantId)
        (fetch(path) as JSONObject).also { require(it.planId() == id && it.planString("participantId") == participantId) }
    }, failure = ::betaFailure) { row ->
        sectionPage("Raportul meu", { betaReports() })
        row.planString("releaseVersion")?.let { text("Versiunea $it") }
        add(ui.text(row.getString("description"), 35, 740, true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        }, 18)
        val state = row.optString("status")
        val resolved = state == "RESOLVED"
        val badge = ui.text(betaStates[state] ?: "În verificare", 22, 660).apply {
            background = ui.box(if (!resolved) ui.directoryTint else if (ui.dark) 0xff24432e.toInt()
                else 0xffdcebd8.toInt(), radius = 30)
            if (resolved) setTextColor(if (ui.dark) 0xffc7efce.toInt() else 0xff214b2e.toInt())
            setPadding(ui.gap(18), ui.gap(8), ui.gap(18), ui.gap(8))
        }
        add(LinearLayout(activity).apply { addView(badge, -2, -2) })
        val history = row.planItems("history")
        fun step(title: String, date: String, last: Boolean, submitted: Boolean = false) {
            val line = LinearLayout(activity)
            val side = ui.gap(33)
            line.addView(LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER_HORIZONTAL
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
                addView(ui.text(if (submitted) "✓" else "", 20, 700, explicitColor = android.graphics.Color.WHITE).apply {
                    ui.glyph(this, 21)
                    background = if (submitted) ui.box(0xff427a36.toInt(), radius = 20)
                        else ui.box(ui.paper, ui.ink, 20)
                }, side, side)
                if (!last) addView(View(activity).apply { setBackgroundColor(ui.directoryMuted) },
                    LinearLayout.LayoutParams(maxOf(1, ui.gap(2)), 0, 1f).apply {
                        topMargin = ui.gap(5)
                        bottomMargin = ui.gap(5)
                    })
            }, ui.gap(48), -1)
            line.addView(LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                setPaddingRelative(ui.gap(22), 0, 0, ui.gap(24))
                addView(ui.text(title, 24, 680).apply { gravity = Gravity.START }, -1, -2)
                addView(ui.text(date, 21, explicitColor = ui.directoryMuted).apply {
                    gravity = Gravity.START
                    setPadding(0, ui.gap(6), 0, 0)
                }, -1, -2)
            }, LinearLayout.LayoutParams(0, -2, 1f))
            add(line, 0)
        }
        ui.add(android.widget.Space(activity), 1, ui.gap(30))
        step("Trimis", row.betaTime(), history.isEmpty(), submitted = true)
        history.forEachIndexed { index, item ->
            step(betaStates[item.optString("toStatus")] ?: "Actualizat", item.betaTime(), index == history.lastIndex)
        }
        directoryDivider()
        card("Rezultat așteptat", row.optString("expectedBehavior"))
        card("Rezultat obținut", row.optString("actualBehavior"))
        for (item in row.planItems("messages")) {
            val author = if (item.planString("authorUserId") == access.identity.userId) "Tu" else "Echipa beta"
            card(author + " · " + item.betaTime(), item.getString("body"))
        }
        val reply = input("Adaugă detalii", limit = 4000).apply {
            minimumHeight = ui.controlHeight(130)
            gravity = Gravity.START or Gravity.TOP
        }
        text("Trimite doar text, fără coduri, linkuri de acces sau datele invitaților.")
        ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(1, 0, 1f))
        button("Trimite completarea") {
            val content = reply.requiredText(1) ?: return@button
            val version = row.getInt("version")
            val payload = body("body" to content, "version" to version)
            request(call = {
                betaParticipant(participantId)
                fetch("$path/messages", "POST", payload, version)
            }, failure = { error ->
                if (error is ApiError && error.status in setOf(403, 404)) betaFailure(error)
                else confirm("Verifică raportul", "Recitește mesajele înainte de o nouă trimitere.", "Recitește") {
                    betaReport(id, participantId)
                }
            }) { betaReport(id, participantId) }
        }
        button("Actualizează", false) { betaReport(id, participantId) }
    }
}
