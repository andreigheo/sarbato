package ro.sarbato.mobile

import android.text.InputType
import org.json.JSONObject
import java.time.Instant
import java.time.temporal.ChronoUnit
import java.util.UUID

private val betaRoles = mapOf("COUPLE" to "Cuplu", "WEDDING_PLANNER" to "Organizator",
    "VENDOR" to "Furnizor", "INTERNAL_OPERATOR" to "Operator intern", "TEST_GUEST" to "Invitat de test")

internal fun PlatformDesk.betaRecord(area: String, item: JSONObject, reload: () -> Unit) {
    with(flow) {
        item.planString("releaseVersion")?.let { text("Versiune · $it") }
        item.planString("participantType")?.let { text("Rol · ${betaRoles[it] ?: it.platformStatus()}") }
        item.platformDate("startsAt")?.let { text("Început · $it") }
        item.platformDate("endsAt")?.let { text("Sfârșit · $it") }
        item.platformDate("expiresAt")?.let { text("Expirare · $it") }
        item.platformDate("acceptedAt")?.let { text("Acceptată · $it") }
        when (area) {
            "beta/programs" -> {
                if (allows("beta.manage") && item.state() != "CLOSED") button("Grup nou") { createGroup(item,reload) }
                button("Grupurile programului", false) {
                    authorized("beta.read", {
                        (fetch("/platform/beta/cohorts") as JSONObject).platformRows().filter { it.planString("programId") == item.planId() }
                    }) { groups ->
                        platformPage("Grupurile programului",reload)
                        text(item.getString("name"),true)
                        if (groups.isEmpty()) text("Acest program nu are încă grupuri.")
                        groups.forEach { group ->
                            card(group.getString("name"),group.platformDetailLine()) { openRecord("beta/cohorts",group,reload) }
                        }
                    }
                }
                button("Participanți beta",false) { platformList("beta/participants") }
                button("Triere",false) { platformList("beta/feedback") }
            }
            "beta/cohorts" -> {
                item.planString("description")?.let { text(it.maskedText()) }
                item.optJSONObject("targetCounts")?.let { counts ->
                    card("Participanți vizați", listOf("couples" to "Cupluri","planners" to "Organizatori",
                        "vendors" to "Furnizori","testGuests" to "Invitați de test").joinToString("\n") { (key,label) ->
                        "$label · ${counts.optInt(key)}"
                    })
                }
                if (allows("beta.invite")) button("Invită un participant") { inviteParticipant(item,reload) }
            }
            "beta/feedback" -> triage(item)
            "beta/invitations", "beta/participants" -> button("Verifică grupul",false) {
                authorized("beta.read", {
                    (fetch("/platform/beta/cohorts") as JSONObject).platformRows().singleOrNull {
                        it.planString("programId") == item.planString("programId") && it.planString("id") == item.planString("cohortId")
                    }
                }) { group ->
                    if (group == null) message("Grupul nu mai este disponibil în acest mediu.")
                    else openRecord("beta/cohorts",group,reload)
                }
            }
        }
    }
}

private fun PlatformDesk.createGroup(program: JSONObject, back: () -> Unit) {
    with(flow) {
        platformPage("Grup nou",back)
        text(program.getString("name"), true)
        val name = input("Nume",limit = 160)
        val code = input("Cod cu litere mici, cifre și cratime",limit = 80)
        val description = input("Descriere",limit = 1000)
        val targets = mapOf("couples" to "Cupluri", "planners" to "Organizatori", "vendors" to "Furnizori",
            "testGuests" to "Invitați de test").mapValues { input(it.value, "0", InputType.TYPE_CLASS_NUMBER, 3) }
        val intents = mutableMapOf<String,String>()
        button("Verifică grupul") {
            val label = name.requiredText(3) ?: return@button
            val key = code.requiredText(3) ?: return@button
            if (!key.matches(Regex("[a-z][a-z0-9-]{2,79}"))) {
                code.error = "Începe cu o literă mică și folosește doar litere latine mici, cifre și cratime."
                return@button
            }
            val counts = JSONObject()
            for ((role,field) in targets) {
                val count = field.clean().toIntOrNull()
                val limit = if (role == "testGuests") 500 else 100
                if (count == null || count !in 0..limit) {
                    field.error = "Introdu între 0 și $limit."
                    return@button
                }
                counts.put(role,count)
            }
            val data = body("programId" to program.planId(), "name" to label, "key" to key,
                "description" to (description.requiredText(8) ?: return@button), "targetCounts" to counts)
            val operation = intents.getOrPut(data.toString()) { UUID.randomUUID().toString() }
            confirm("Creezi grupul?", "$label · ${program.getString("name")}\nNu se trimit invitații.", "Creează") {
                authorized("beta.manage", {
                    val saved = fetch("/platform/beta/cohorts","POST",data,key = operation) as JSONObject
                    (fetch("/platform/beta/cohorts") as JSONObject).platformRows().single {
                        it.planId() == saved.planId() && it.planString("programId") == program.planId()
                    }
                }) { openRecord("beta/cohorts",it,back) }
            }
        }
    }
}

private fun PlatformDesk.inviteParticipant(group: JSONObject, back: () -> Unit) {
    with(flow) {
        platformPage("Participant nou", back)
        text(group.getString("name"),true)
        group.platformDate("endsAt")?.let { text("Sfârșitul grupului · $it") }
        val email = input("Email",type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS, limit = 320)
        val role = chooseOption("Rol",betaRoles)
        val hours = input("Valabilitate în ore", "72", InputType.TYPE_CLASS_NUMBER,3)
        text("Codul se afișează o singură dată și trebuie comunicat separat, pe un canal sigur.")
        val keys = mutableMapOf<String,String>()
        button("Verifică invitația") {
            val address = email.clean()
            if (!isRegistrationEmail(address)) return@button message("Verifică adresa de email.")
            val duration = hours.clean().toIntOrNull()
            if (duration == null || duration !in 1..336) {
                hours.error = "Alege între 1 și 336 de ore."
                return@button
            }
            val deadline = Instant.now().plus(duration.toLong(),ChronoUnit.HOURS)
            if (group.planAt("endsAt")?.isBefore(deadline) == true)
                return@button message("Invitația ar expira după închiderea grupului. Verifică termenul ales.")
            val payload = body("programId" to group.planId("programId"),"cohortId" to group.planId(),
                "email" to address,"participantType" to role(),"expiresInHours" to duration)
            val key = keys.getOrPut(payload.toString()) { UUID.randomUUID().toString() }
            confirm("Invitație valabilă $duration ore", "$address\n${group.getString("name")} · ${betaRoles[role()]}", "Creează invitația") {
                authorized("beta.invite", {
                    val current = (fetch("/platform/beta/cohorts") as JSONObject).platformRows().singleOrNull {
                        it.planString("id") == group.planId() && it.planString("programId") == group.planId("programId")
                    } ?: throw ApiError("",412)
                    if (current.planString("name") != group.planString("name") ||
                        current.planAt("endsAt")?.isBefore(Instant.now().plus(duration.toLong(),ChronoUnit.HOURS)) == true)
                        throw ApiError("",412)
                    val response = fetch("/platform/beta/invitations","POST",payload,key = key) as JSONObject
                    val saved = response.getJSONObject("invitation")
                    require(saved.planString("cohortId") == group.planId() && saved.planString("programId") == group.planId("programId"))
                    saved to response.planString("acceptanceToken")
                }) { (saved, code) ->
                    platformPage("Invitație creată", { platformList("beta/invitations") })
                    saved.platformDate("expiresAt")?.let { text("Expiră · $it") }
                    if (code == null) text("Invitația a fost înregistrată anterior. Codul nu se poate afișa din nou.")
                    else {
                        text("Codul de acceptare este vizibil doar acum.")
                        text(code,true).apply {
                            isSaveEnabled = false
                            importantForAutofill = android.view.View.IMPORTANT_FOR_AUTOFILL_NO
                        }
                    }
                    button("Închide") { platformList("beta/invitations") }
                }
            }
        }
    }
}

private fun PlatformDesk.triage(row: JSONObject) {
    with(flow) {
        val category = mapOf("BUG" to "Eroare", "CONFUSION" to "Pas neclar", "MISSING_FEATURE" to "Funcție lipsă",
            "PERFORMANCE" to "Performanță", "DESIGN" to "Aspect", "COPY" to "Text", "DATA_PROBLEM" to "Date incorecte",
            "SECURITY_CONCERN" to "Securitate", "OTHER" to "Altele")
        text("Categorie · ${category[row.optString("type")] ?: "Altele"}",true)
        row.planString("expectedBehavior")?.let { card("Rezultat așteptat",it.maskedText()) }
        row.planString("actualBehavior")?.let { card("Rezultat obținut",it.maskedText()) }
        if (!allows("beta.triage")) return@with
        val priorities = listOf("LOW","MEDIUM","HIGH","CRITICAL").sortedByDescending { it == row.optString("severity") }
            .associateWith { it.platformStatus() }
        val priority = chooseOption("Impact",priorities)
        val choices = betaStates - "NEW"
        val status = chooseOption("Stare",choices)
        var duplicate: String? = null
        val select = button("Alege raportul original pentru un duplicat",false) {}
        select.setOnClickListener {
            authorized("beta.read", { (fetch("/platform/beta/feedback") as JSONObject).platformRows().filter {
                it.planId() != row.planId() && it.state() != "DUPLICATE"
            } }) { candidates ->
                if (candidates.isEmpty()) message("Nu există alt raport disponibil.")
                else android.app.AlertDialog.Builder(activity).setTitle("Raport original")
                    .setItems(candidates.map { it.platformLabel("beta/feedback") }.toTypedArray()) { _, index ->
                        val candidate = candidates[index]
                        duplicate = candidate.planId()
                        select.text = candidate.platformLabel("beta/feedback")
                    }.setNegativeButton("Renunță",null).show()
            }
        }
        val reason = input("Motivul deciziei",limit = 2000)
        button("Verifică decizia") {
            val why = reason.requiredText(8) ?: return@button
            val target = status()
            val severity = priority()
            val original = if (target == "DUPLICATE") duplicate ?: return@button message("Alege raportul original.") else null
            val data = body("version" to row.planVersion(), "reason" to why, "status" to target,
                "severity" to severity,"duplicateOfId" to (original ?: JSONObject.NULL))
            val warning = if (severity in setOf("HIGH","CRITICAL")) "\nServiciul creează și un caz urgent de suport." else ""
            confirm(choices.getValue(target),"${priorities[severity]}\n${why.maskedText()}$warning","Salvează") {
                authorized("beta.triage", {
                    val result = fetch("/platform/beta/feedback/${row.planId()}","PATCH",data,row.planVersion()) as JSONObject
                    require(result.planId() == row.planId() && result.state() == target && result.planString("severity") == severity)
                }) { platformList("beta/feedback") }
            }
        }
    }
}
