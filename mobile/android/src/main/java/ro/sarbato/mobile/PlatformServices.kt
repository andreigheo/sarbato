package ro.sarbato.mobile

import org.json.JSONObject

internal fun PlatformDesk.platformServices() {
    authorized("dashboard.read", {
        val result = fetch("/platform/system-status") as JSONObject
        val env = result.getString("environment")
        for (field in listOf("latestBackup","latestRestore")) {
            val row = result.optJSONObject(field)
            if (!allows("release.read") || row == null || row.planString("environment") != env)
                result.remove(field)
            else row.trimOperation(if (field == "latestBackup") "backups" else "restores")
        }
        result
    }) { result ->
        with(flow) {
            platformPage("Integrări și servicii", { platformSummary() })
            val env = result.getString("environment")
            val title = when (env) {
                "test" -> "Mediu de test"
                "production" -> "Producție"
                "development" -> "Dezvoltare"
                "staging" -> "Preproducție"
                else -> "Servicii"
            }
            operationsHeading(title,result.optString("status").platformStatus())
            text("Mediu · $env",true)
            val names = mapOf("api" to "API", "database" to "Bază de date", "worker" to "Procesare",
                "outbox" to "Mesaje", "jobs" to "Operațiuni", "email" to "Email", "payment" to "Plăți",
                "signature" to "Semnare", "subscription" to "Abonamente", "payout" to "Decontări")
            val icons = mapOf("email" to R.drawable.mail,"payment" to R.drawable.vendor_plan,
                "worker" to R.drawable.reset_clock,"database" to R.drawable.studio_layers)
            val providers = result.getJSONObject("providers")
            text("Furnizori configurați",true).isAccessibilityHeading = true
            for (key in providers.keys()) {
                val type = providers.planString(key)
                val label = when (type?.lowercase()) {
                    "fake","mock","sandbox" -> "Simulare"
                    "console" -> "Consolă locală"
                    "disabled","none" -> "Dezactivat"
                    null -> "Necunoscut"
                    else -> type.orEmpty().maskedText()
                }
                platformFact(names[key] ?: key,label,icons[key] ?: R.drawable.document_folder,service = true)
            }
            text("Starea serviciilor",true).isAccessibilityHeading = true
            val services = result.getJSONObject("services")
            for (key in services.keys()) {
                val service = services.optJSONObject(key) ?: continue
                val lines = listOfNotNull(service.planString("status")?.platformStatus(),
                    service.platformDate("lastHeartbeat")?.let { "Ultimul semnal · $it" },
                    (service.opt("pending") as? Number)?.let { "În așteptare · $it" },
                    (service.opt("failedOrDeadLetter") as? Number)?.let { "Cu erori · $it" })
                platformFact(names[key] ?: key,lines.joinToString("\n"),icons[key] ?: R.drawable.studio_layers,service = true)
            }
            result.optJSONObject("maintenance")?.let {
                card("Mentenanță activă",it.planString("message")?.maskedText().orEmpty())
            }
            if (allows("release.read")) {
                result.optJSONObject("latestBackup")?.let { row ->
                    linkRow("Ultima copie",R.drawable.document_folder,row.platformDetailLine()) {
                        openRecord("backups",row) { platformServices() }
                    }
                }
                result.optJSONObject("latestRestore")?.let { row ->
                    linkRow("Ultima restaurare",R.drawable.reset_clock,row.platformDetailLine()) {
                        openRecord("restores",row) { platformServices() }
                    }
                }
            }
            button("Reîmprospătează") { platformServices() }
        }
    }
}

internal fun PlatformDesk.backupSchedules(back: () -> Unit) {
    authorized("release.read", { (fetch("/platform/backup-schedules") as JSONObject).platformRows() }) { schedules ->
        with(flow) {
            platformPage("Program automat",back)
            if (schedules.isEmpty()) text("Nu există programări pentru acest mediu.")
            schedules.forEach { row ->
                val state = if (row.optBoolean("enabled")) "Activ" else "Oprit"
                val cron = row.getString("cronExpression").trim().split(Regex("\\s+"))
                val minutes = cron.firstOrNull()?.toIntOrNull()?.takeIf { it in 0..59 }
                val hours = cron.getOrNull(1)?.toIntOrNull()?.takeIf { it in 0..23 }
                val daily = minutes != null && hours != null && cron.drop(2) == listOf("*","*","*")
                val schedule = if (daily) "Zilnic la %02d:%02d".format(planRo,hours,minutes) else row.getString("cronExpression")
                card(row.getString("key"),listOfNotNull(state,row.planString("environment")?.let { "Mediu · $it" },
                    schedule,row.planString("timezone"),
                    row.platformDate("nextRunAt")?.takeIf { row.optBoolean("enabled") }?.let { "Următoarea rulare · $it" },
                    row.platformDate("lastSuccessfulAt")?.let { "Ultima reușită · $it" },
                    "Retenție · ${row.getInt("retentionDays")} zile",
                    "Minimum de copii verificate · ${row.getInt("minimumVerified")}").joinToString("\n"))
            }
            button("Reîmprospătează") { backupSchedules(back) }
        }
    }
}

internal fun PlatformDesk.support(item: JSONObject, reload: () -> Unit) {
    val endpoint = "/platform/support-cases/${item.planId()}"
    with(flow) {
        item.planString("description")?.let { card("Descriere",it.maskedText()) }
        val assigned = item.planString("assignedUserId")
        text(when (assigned) {
            null -> "Neatribuit"
            access.identity.userId -> "Atribuit ție"
            else -> "Preluat de alt operator"
        })
        val notes = item.platformRows("notes")
        text("Note · ${notes.size}",true)
        notes.forEach { note ->
            val kind = if (note.optBoolean("private")) "Notă internă" else "Notă"
            card(listOfNotNull(kind, note.platformDate("createdAt")).joinToString(" · "),note.optString("body").maskedText())
        }
        item.platformDate("resolvedAt")?.let { text("Rezolvat · $it") }
        item.platformDate("closedAt")?.let { text("Închis · $it") }
        button("Reîmprospătează",false,reload)
        if (item.state() == "CLOSED") return@with
        val write = allows("support.write")
        val owner = access.identity.userId
        val choices = linkedMapOf<String,String>()
        if (write) {
            if (assigned == null) choices["TAKE"] = "Preia cazul"
            choices.putAll(mapOf("TRIAGED" to "Evaluat", "IN_PROGRESS" to "În lucru", "WAITING_USER" to "Așteaptă utilizatorul",
                "WAITING_PROVIDER" to "Așteaptă furnizorul", "RESOLVED" to "Rezolvat"))
            button("Adaugă o notă internă", false) {
                platformPage("Notă internă", reload)
                text(item.platformLabel("support-cases"),true)
                val note = supportInput("Notă",4000)
                text("Evită parolele, codurile și datele personale inutile.")
                val existing = notes.map { it.planId() }.toSet()
                button("Verifică nota") verify@ {
                    val value = note.requiredText(1) ?: return@verify
                    confirm("Adaugi nota internă?","Nota va fi vizibilă echipei de suport. Nu se trimite solicitantului.","Salvează") {
                        authorized("support.write", {
                            val latest = fetch(endpoint) as JSONObject
                            if (latest.planId() != item.planId() || latest.planVersion() != item.planVersion() ||
                                latest.state() == "CLOSED") throw ApiError("",412)
                            // Notes have no idempotency key and do not increment the case version.
                            // Compare the notes with the server before retrying a lost response.
                            val fresh = latest.platformRows("notes")
                            require(fresh.all { it.planId("caseId") == item.planId() })
                            val recorded = fresh.any { it.planId() !in existing && it.optBoolean("private") &&
                                it.planString("authorUserId") == owner && it.planString("body") == value }
                            if (!recorded) {
                                val saved = fetch("$endpoint/notes","POST",body("body" to value,"private" to true)) as JSONObject
                                require(saved.planId("caseId") == item.planId() && saved.optBoolean("private") &&
                                    saved.planId("authorUserId") == owner)
                            }
                            Unit
                        }) { reload() }
                    }
                }
                button("Renunță",false,reload)
            }
        }
        if (allows("support.close")) choices["CLOSED"] = "Închide cazul"
        choices.remove(item.state())
        if (choices.isEmpty()) return@with
        val transitions = choices.filterKeys { it != "TAKE" }
        val reason = supportInput("Motiv",2000)
        fun review(code: String) {
            val value = reason.requiredText(3) ?: return
            val status = if (code == "TAKE") "IN_PROGRESS" else code
            val payload = body("status" to status,"reason" to value,"version" to item.planVersion())
            if (code == "TAKE") payload.put("assignedUserId",owner)
            val impact = when (code) {
                "TAKE" -> "Cazul îți va fi atribuit și va trece în lucru."
                "CLOSED" -> "După închidere nu mai poți schimba starea sau adăuga note."
                "RESOLVED" -> "Cazul va fi marcat ca rezolvat. Va putea fi închis separat."
                else -> "Se schimbă starea cazului. Responsabilul rămâne același."
            }
            confirm(choices.getValue(code),"$impact Motivul introdus se înregistrează în istoric.","Confirmă") {
                authorized(if (code == "CLOSED") "support.close" else "support.write", {
                    val updated = fetch("$endpoint/transitions","POST",payload) as JSONObject
                    require(updated.planId() == item.planId() && updated.planVersion() > item.planVersion() &&
                        updated.state() == status && (code != "TAKE" || updated.planString("assignedUserId") == owner))
                }) { reload() }
            }
        }
        if ("TAKE" in choices) button("Preia cazul") { review("TAKE") }
        if (transitions.isNotEmpty()) {
            val selected = chooseOption("Acțiune",transitions)
            button("Verifică acțiunea", "TAKE" !in choices) { review(selected()) }
        }
    }
}
