package ro.sarbato.mobile

import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private fun WorkspaceFlow.accountAvatar(initials: String, diameter: Int, size: Int, tint: Int) =
    ui.text(initials, size, 760, true).apply {
        background = ui.box(tint, radius = 98)
        importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
        maxLines = 1
        val scale = minOf(1f, diameter * .76f / paint.measureText(initials).coerceAtLeast(1f),
            diameter * .76f / lineHeight.coerceAtLeast(1))
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, textSize * scale)
    }

internal fun WorkspaceFlow.accountSettings() {
    sectionPage("Setări și cont", { if (hasEvent) more() else events() })
    val roomy = ui.height >= ui.px(960) && activity.resources.configuration.fontScale <= 1.15f
    fun setting(label: String, icon: Int, detail: String? = null, open: () -> Unit) {
        val row = linkRow(label, icon, detail, open)
        if (roomy) row.minimumHeight = ui.controlHeight(110)
    }
    val name = access.identity.name.ifBlank { access.identity.email }
    val initials = name.split(" ").filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1) }.uppercase(planRo)
    val profile = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        setOnClickListener { profile() }
        isFocusable = true
    }
    val diameter = ui.gap(118)
    val tint = if (ui.dark) 0xff45273c.toInt() else 0xffead9e6.toInt()
    profile.addView(accountAvatar(initials, diameter, 47, tint), diameter, diameter)
    profile.addView(LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(ui.gap(19),0,0,0)
        addView(ui.text(name, 37, 760, true).apply { gravity = Gravity.START })
        addView(ui.text("Profil", 22, 560).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            compoundDrawablePadding = ui.gap(10)
            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.workspace_edit, 36).apply {
                setTint(ui.brandColor)
            }, null, null, null)
        })
    }, LinearLayout.LayoutParams(0,-2,1f))
    add(profile, if (roomy) 38 else 22)
    fun heading(value: String) = add(ui.text(value, 18, 670).apply {
        gravity = Gravity.START
        letterSpacing = 0.11f
        isAccessibilityHeading = true
    }, if (roomy) 48 else 28)
    if (hasEvent) {
        heading("EVENIMENT")
        val info = listOfNotNull(event.eventDate?.let { java.time.LocalDate.parse(it).planDate() }, event.location).joinToString(" · ")
        setting(event.title, R.drawable.calendar, info.ifEmpty { event.roleLabel }) { home() }
        if ("workspace.billing.read" in event.capabilities) setting("Abonament", R.drawable.workspace_budget) {
            accountBilling { accountSettings() }
        }
    }
    heading("CONT")
    setting("Notificări și ore de liniște", R.drawable.workspace_bell) { notificationOptions() }
    setting("Preferințe", R.drawable.workspace_edit, "Aspect și fus orar") { preferences() }
    setting("Date personale", R.drawable.plan_task_assignee) { privacy() }
    setting("Sesiuni active", R.drawable.reset_clock) { sessions() }
    // The launch API intentionally omits /beta/* (apps/api/test/openapi.spec.ts).
    // Neither an event role nor a privacy consent grants program access.
    accountFormFooter()
    button("Deconectare", false) { logout() }
}

private fun WorkspaceFlow.accountFormFooter() {
    ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(1, 0, 1f))
}

private fun WorkspaceFlow.accountInfoLine(title: String, detail: String, image: Int) {
    val line = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        val inset = ui.gap(14)
        setPadding(0, inset, 0, inset)
    }
    val width = ui.gap(68)
    line.addView(ui.art(image).apply {
        setColorFilter(ui.ink)
        ui.fitIcon(this, 40, width)
        importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, width, width)
    line.addView(LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPaddingRelative(ui.gap(14), 0, 0, 0)
        addView(ui.text(title, 24, 670).apply { gravity = Gravity.START }, -1, -2)
        addView(ui.text(detail, 21, 470).apply {
            gravity = Gravity.START
            setPadding(0, ui.gap(5), 0, 0)
        }, -1, -2)
    }, LinearLayout.LayoutParams(0, -2, 1f))
    add(line, 0)
    directoryDivider()
}

private fun WorkspaceFlow.profile() {
    request(call = { (fetch("/me") as JSONObject).getJSONObject("user") }) { user ->
        sectionPage("Profil", { accountSettings() })
        val initials = listOf("firstName","lastName").joinToString("") { user.getString(it).trim().take(1) }.uppercase(planRo)
        val diameter = ui.gap(175)
        ui.add(accountAvatar(initials, diameter, 64, ui.directoryTint), diameter, diameter, ui.gap(25))
        accountInfoLine("Email", user.getString("email"), R.drawable.mail)
        val first = input("Prenume", user.getString("firstName"), limit = 80)
        val last = input("Nume", user.getString("lastName"), limit = 80)
        accountFormFooter()
        button("Salvează profilul") {
            val a = first.text.toString().trim()
            val b = last.text.toString().trim()
            if (a.isBlank() || b.isBlank()) return@button message("Completează numele și prenumele.")
            request(call = {
                fetch("/me", "PATCH", body("firstName" to a, "lastName" to b))
                val saved = (fetch("/me") as JSONObject).getJSONObject("user")
                require(saved.getString("firstName") == a && saved.getString("lastName") == b)
            }) { refreshEvents() }
        }
    }
}

private fun WorkspaceFlow.preferences() {
    val endpoint = "/me/preferences"
    request(call = { fetch(endpoint) as JSONObject }) { original ->
        sectionPage("Preferințe", { accountSettings() })
        val themes = listOf("light", "dark", "system")
        val selected = peopleChoice("Tema contului", listOf("Deschisă", "Închisă", "După sistem"),
            themes.indexOf(original.getString("theme")))
        themeExamples(selected)
        val zone = input("Fus orar", original.getString("timezone"), limit = 80)
        button("Folosește fusul telefonului", false) { zone.setText(ZoneId.systemDefault().id) }
        accountFormFooter()
        button("Salvează") {
            val tz = zone.text.toString().trim()
            if (tz !in ZoneId.getAvailableZoneIds()) {
                zone.error = "Alege un fus orar valid, de exemplu Europe/Bucharest."
                return@button
            }
            val theme = themes[selected.selectedItemPosition]
            val patch = body("timezone" to tz, "theme" to theme)
            request(call = {
                fetch(endpoint, "PATCH", patch)
                val saved = fetch(endpoint) as JSONObject
                require(saved.getString("theme") == theme && saved.getString("timezone") == tz)
            }) { ui.applyTheme(theme); accountSettings() }
        }
    }
}

internal fun WorkspaceFlow.notificationOptions(back: () -> Unit = { accountSettings() }) {
    val endpoint = "/me/notification-preferences"
    request(call = { fetch(endpoint) as JSONObject }) { original ->
        sectionPage("Notificări", back)
        add(ui.text("Cum te anunțăm", 40, 750, true).apply { gravity = Gravity.START }, 24)
        fun option(key: String, label: String) = notificationSwitch(label, original.getBoolean(key)).apply {
            val resource = when (key) {
                "productPush" -> R.drawable.workspace_bell
                "securityEmail" -> R.drawable.plan_task_assignee
                "tasksEmail" -> R.drawable.people_directory_plan
                "paymentsEmail" -> R.drawable.workspace_budget
                "rsvpEmail" -> R.drawable.plan_task_tick
                "vendorsEmail" -> R.drawable.workspace_people
                "digestEmail" -> R.drawable.calendar
                else -> R.drawable.mail
            }
            compoundDrawablePadding = ui.gap(22)
            setCompoundDrawablesRelative(ui.inlineIcon(resource, 40).apply { setTint(ui.brandColor) }, null, null, null)
        }
        val push = option("productPush", "Pe telefon")
        text("Preferința se salvează în cont. Această versiune Android nu trimite notificări push.")
        add(ui.text("Prin email", 36, 740, true).apply { gravity = Gravity.START }, 20)
        val fields = mapOf("securityEmail" to "Securitate", "tasksEmail" to "Sarcini", "paymentsEmail" to "Plăți",
            "rsvpEmail" to "Răspunsuri", "vendorsEmail" to "Furnizori", "digestEmail" to "Rezumat",
            "marketingEmail" to "Noutăți și oferte").mapValues { (key, label) -> option(key, label) }
        val start = input("Liniște de la", original.planString("quietHoursStart").orEmpty(), limit = 5)
        val end = input("Până la", original.planString("quietHoursEnd").orEmpty(), limit = 5)
        text("Folosește formatul 22:00. Lasă ambele câmpuri goale pentru a dezactiva intervalul.")
        button("Salvează preferințele") {
            val pair = listOf(start, end).map { it.text.toString().trim() }
            if (!pair.all { it.isEmpty() } && !pair.all { it.matches(Regex("([01][0-9]|2[0-3]):[0-5][0-9]")) })
                return@button message("Verifică ambele ore.")
            val patch = body("productPush" to push.isChecked)
            fields.forEach { (key, control) -> patch.put(key, control.isChecked) }
            patch.put("quietHoursStart", pair[0].ifEmpty { null } ?: JSONObject.NULL)
                .put("quietHoursEnd", pair[1].ifEmpty { null } ?: JSONObject.NULL)
            request(call = {
                fetch(endpoint, "PATCH", patch)
                val saved = fetch(endpoint) as JSONObject
                require(patch.keys().asSequence().all { key -> patch.get(key) == saved.get(key) })
            }) { notificationOptions(back) }
        }
    }
}

private fun WorkspaceFlow.sessions() {
    request(call = { fetch("/me/sessions") as JSONArray }) { list ->
        sectionPage("Sesiuni active", { accountSettings() })
        val others = mutableListOf<String>()
        linkRow("Schimbă parola", R.drawable.mail, "Primești un link prin email") {
            confirm("Trimiți un link pentru schimbarea parolei?",access.identity.email,"Trimite") {
                request(call = {
                    check(postAuth("password-reset-requests",body("email" to access.identity.email)).getBoolean("accepted"))
                }) { message("Verifică emailul și deschide linkul pentru schimbarea parolei.") }
            }
        }
        add(ui.text("SESIUNI ACTIVE", 20, 700, explicitColor = ui.directoryMuted).apply {
            letterSpacing = .09f
            gravity = Gravity.START
            isAccessibilityHeading = true
        }, 22)
        for (i in 0 until list.length()) {
            val session = list.getJSONObject(i)
            val here = session.getBoolean("current")
            if (!here) others.add(session.planId())
            val title = if (here) "Acest dispozitiv" else session.planString("userAgent") ?: "Alt dispozitiv"
            val format = DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm", planRo).withZone(ZoneId.systemDefault())
            accountInfoLine(title, "Ultima activitate · " + format.format(session.planAt("lastSeenAt")) +
                "\nExpiră · " + format.format(session.planAt("expiresAt")),
                if (here) R.drawable.plan_task_assignee else R.drawable.reset_clock)
            if (!here) button("Închide sesiunea", false) {
                confirm("Închizi sesiunea?", title, "Închide") {
                    request(call = { fetch("/me/sessions/${session.planId()}", "DELETE") }) { sessions() }
                }
            }
        }
        if (others.size > 1) accountFormFooter()
        if (others.size > 1) button("Închide celelalte sesiuni") {
            confirm("Închizi celelalte sesiuni?", "Vei deconecta celelalte dispozitive afișate. Acest telefon rămâne conectat.", "Închide") {
                request(call = {
                    val current = fetch("/me/sessions") as JSONArray
                    val rows = List(current.length(),current::getJSONObject)
                    require(rows.count { it.getBoolean("current") } == 1)
                    for (row in rows) {
                        if (!row.getBoolean("current") && row.planId() in others)
                            fetch("/me/sessions/${row.planId()}","DELETE")
                    }
                },failure = {
                    confirm("Verifică sesiunile", "Este posibil ca unele dispozitive să fie deja deconectate.", "Actualizează") { sessions() }
                }) { sessions() }
            }
        }
    }
}

private fun WorkspaceFlow.privacy(notice: String? = null) {
    request(call = { fetch("/me/privacy") as JSONObject }) { data ->
        sectionPage("Date personale", { accountSettings() })
        notice?.let { text(it, true) }
        text(data.getString("retentionNotice"))
        linkRow("Consimțăminte", R.drawable.plan_task_assignee) { accountConsents(data) { privacy() } }
        val user = access.identity.userId
        fun submit(endpoint: String, payload: JSONObject) {
            val deletion = endpoint == "/me/deletion-requests"
            val intent = EventEntryIntent(activity, user, endpoint, payload)
            request(call = submitRequest@ {
                val latest = fetch("/me/privacy") as JSONObject
                if (latest.pendingPersonalRequest(user, deletion)) return@submitRequest false
                val row = fetch(endpoint, "POST", payload, key = intent.key()) as JSONObject
                require(row.planString("requesterUserId") == user)
                require(if (deletion) row.planString("targetType") == "USER_ACCOUNT" && row.planString("targetId") == user
                    else row.exportFor("USER", user))
                true
            }) { submitted ->
                intent.complete()
                privacy(when {
                    !submitted -> "Există deja o cerere în curs. Verifică starea ei mai jos."
                    deletion -> "Cererea de ștergere a fost înregistrată pentru verificare."
                    else -> "Cererea de export a fost înregistrată."
                })
            }
        }
        fun export() {
            confirm("Ceri o copie a datelor?", access.identity.email +
                "\nCopia poate conține date despre toate evenimentele tale. Descărcarea ei nu este disponibilă în aplicație.",
                "Solicită") { submit("/me/data-exports", JSONObject()) }
        }
        val exporting = data.pendingPersonalRequest(user, false)
        if (exporting) text("Ai deja o cerere de export pentru cont în curs.")
        else linkRow("Solicită exportul datelor", R.drawable.document_download) { export() }
        linkRow("Verifică starea cererilor", R.drawable.plan_task_state) { privacy() }
        val records = data.planItems("requests").map { it to "Cerere de date" } +
            data.planItems("deletions").map { it to "Cerere de ștergere" }
        if (records.isEmpty()) text("Nu ai cereri înregistrate.")
        for ((record, name) in records.sortedByDescending { it.first.planString("createdAt") }) accountRequest(record, name)
        accountFormFooter()
        if (data.pendingPersonalRequest(user, true)) text("Ai deja o cerere de ștergere a contului în curs.")
        else button("Solicită ștergerea contului", false) {
            sectionPage("Cerere de ștergere", { privacy() })
            add(ui.text("Ceri ștergerea contului?", 43, 760, true).apply {
                gravity = Gravity.START
                isAccessibilityHeading = true
            }, 22)
            text("Cererea va fi verificată înainte de ștergere. Datele partajate cu alte persoane vor fi analizate separat.")
            text(data.getString("retentionNotice"))
            if (exporting) text("Ai deja o cerere de export pentru cont în curs.")
            else linkRow("Solicită exportul datelor", R.drawable.document_download) { export() }
            val reason = input("Motiv", limit = 1000)
            val acknowledgement = check("Am înțeles efectele asupra contului meu.")
            directoryDivider()
            accountFormFooter()
            button("Trimite cererea", false) {
                val detail = reason.text.toString().trim()
                if (!acknowledgement.isChecked || detail.length < 8)
                    return@button message("Scrie motivul în cel puțin opt caractere și confirmă că ai citit explicația.")
                confirm("Ceri ștergerea contului?", access.identity.email, "Solicită ștergerea") {
                    submit("/me/deletion-requests", body("targetType" to "USER_ACCOUNT",
                        "targetId" to access.identity.userId, "reason" to detail))
                }
            }
            button("Renunță") { privacy() }
        }.apply {
            val warning = if (ui.dark) 0xffffb4ae.toInt() else 0xffae281d.toInt()
            setTextColor(warning)
            background = ui.box(ui.paper, warning, 16)
        }
    }
}
