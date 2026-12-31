package ro.sarbato.mobile

import org.json.JSONArray
import org.json.JSONObject

internal fun WorkspaceFlow.distribution(returnTo: () -> Unit = { studio() }) = planning { distributionHome(returnTo) }

internal fun PlanSession.distributionHome(returnTo: () -> Unit = { flow.studio() }): Unit = with(flow) {
    load({ base ->
        val site = if (can("invitation.read")) fetch("$base/invitation-site") as? JSONObject else null
        val form = if (can("rsvp.read")) fetch("$base/rsvp-form") as? JSONObject else null
        require(site == null || site.planId("workspaceId") == event.id)
        require(form == null || form.planId("workspaceId") == workspaceId)
        Triple(site, form, if (site == null) emptyList() else TemplateLibrary.load(activity.applicationContext))
    }) { (site, form, models) ->
        val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
        sectionPage("Distribuire", returnTo, titleSize = if (roomy) 62 else 32)
        text(event.title)
        val published = site?.takeIf { it.optString("status") == "published" }?.optJSONObject("published")
        if (can("invitation.read")) {
            val draft = site?.optJSONObject("draft")
            if (published == null) {
                card("Invitație nepublicată", if (draft == null) "Alege un model" else "Deschide editorul") { studio() }
            }
            if (site != null) {
                val viewer = Studio(flow,models,site)
                fun versionRow(snapshot: JSONObject, label: String, live: Boolean = false) {
                    val template = snapshot.getJSONObject("settings").planString("template")
                    val model = models.firstOrNull { it.id == template }
                    val row = android.widget.LinearLayout(activity).apply {
                        gravity = android.view.Gravity.CENTER_VERTICAL
                        minimumHeight = ui.minTouch
                        setPadding(0,0,0,ui.gap(if (roomy) 25 else 14))
                        isFocusable = true
                        setOnClickListener { viewer.preview(snapshot,{ distributionHome(returnTo) }) }
                    }
                    if (model != null) {
                        val width = if (roomy) ui.px(168) else ui.gap(156)
                        val height = if (roomy) ui.px(207) else ui.gap(192)
                        row.addView(viewer.illustration(model, false, tileRatio = height.toFloat() / width), width, height)
                    }
                    val info = android.widget.LinearLayout(activity).apply {
                        orientation = android.widget.LinearLayout.VERTICAL
                        setPadding(ui.px(16),ui.px(6),0,ui.px(6))
                        addView(ui.text(model?.name ?: "Invitația mea",if (roomy) 53 else 30,720,true).apply {
                            gravity = android.view.Gravity.START
                        })
                        val tint = if (!live) ui.directoryTint else if (ui.dark) 0xff24432e.toInt() else 0xffe6f0e2.toInt()
                        addView(ui.text(label,if (roomy) 28 else 20,590).apply {
                            if (live) setTextColor(if (ui.dark) 0xffc7efce.toInt() else 0xff214b2e.toInt())
                            if (roomy) {
                                setCompoundDrawablesRelative(ui.setupIcon(if (live) "tick" else "edit", 36, currentTextColor), null, null, null)
                                compoundDrawablePadding = ui.gap(9)
                            }
                            setPadding(ui.px(10),ui.px(7),ui.px(10),ui.px(7))
                            background = ui.box(tint,radius=18)
                        }, android.widget.LinearLayout.LayoutParams(-2,-2).apply { topMargin = ui.px(12) })
                    }
                    row.addView(info,android.widget.LinearLayout.LayoutParams(0,-2,1f))
                    add(row,if (roomy) 24 else 18)
                    directoryDivider()
                }
                if (published != null) versionRow(published,"Invitație publicată · v" + published.getInt("versionNumber"), live = true)
                if (draft != null && draft.planId() != published?.planId())
                    versionRow(draft,"Schiță · v" + draft.getInt("versionNumber"))
                if (published != null && draft != null && draft.planId() != published.planId())
                    button("Vezi modificările", false) {
                        viewer.publicationChanges(published, draft, can("invitation.publish")) { distributionHome(returnTo) }
                    }
                if (published != null || draft != null) linkRow(
                    if (can("invitation.write")) "Editează invitația" else "Deschide invitația",
                    R.drawable.workspace_edit) { studio() }
                if (published != null && can("invitation.manage_recipients"))
                    linkRow("Previzualizare pentru grup",R.drawable.workspace_people) { viewer.audience { distributionHome(returnTo) } }
            }
        }
        if (can("rsvp.read")) {
            val version = form?.optJSONObject("published")?.optInt("versionNumber")
            card("Confirmări RSVP", version?.let { "Formular publicat · v$it" }
                ?: "Formular nepublicat. Publică-l pentru a primi răspunsuri.") { configureForm(form) }
            form?.optJSONObject("published")?.getJSONObject("config")?.rsvpClosedReason()?.let { text(it) }
            button("Răspunsuri", false) { peopleReplies() }
        }
        if (can("invitation.manage_recipients")) {
            button("Destinatari și linkuri") { recipients(published?.planId()) }
        }
        if (can("campaign.read")) button("Campanii prin email", false) { campaigns(published?.planId()) }
        if (published != null && can("invitation.publish")) {
            button("Oprește accesul", false) {
                confirmAtBottom("Retragi invitația?", "Linkurile și codurile QR nu vor mai deschide invitația. Răspunsurile rămân salvate. Verifică separat campaniile programate.", "Oprește accesul") {
                    load({ base ->
                        val route = "$base/invitation-site"
                        val result = fetch("$route/unpublish", "POST", body(), requireNotNull(site).planVersion()) as JSONObject
                        val latest = fetch(route) as JSONObject
                        check(latest.planId("workspaceId") == event.id && latest.planId() == site.planId() &&
                            latest.planVersion() == result.planVersion() && latest.planString("status") == "unpublished")
                    }) {
                        distributionHome(returnTo)
                    }
                }
            }.apply {
                val warning = if (ui.dark) 0xffffb29e.toInt() else 0xffa02e13.toInt()
                setTextColor(warning)
                setCompoundDrawablesRelative(ui.setupIcon("hide", 40, warning), null, null, null)
                compoundDrawablePadding = ui.gap(12)
                if (roomy) minimumHeight = ui.controlHeight(100)
            }
        }
    }
}

internal fun JSONObject.rsvpClosedReason(): String? = when {
    !optBoolean("attendanceEnabled", true) -> "Confirmările sunt dezactivate."
    planAt("deadline")?.isAfter(java.time.Instant.now()) == false -> "Termenul de confirmare a trecut."
    else -> null
}

private val formOptions = linkedMapOf(
    "attendanceEnabled" to "Prezență",
    "perEventAttendance" to "Prezență la fiecare moment",
    "plusOneQuestion" to "Însoțitor, dacă este permis",
    "childrenConfirmation" to "Confirmarea copiilor",
    "menuSelection" to "Alegere meniu",
    "allergyCollection" to "Alergii",
    "accessibilityCollection" to "Nevoi de accesibilitate",
    "transportQuestion" to "Transport",
    "accommodationQuestion" to "Cazare",
    "guestMessage" to "Mesaj pentru organizator",
    "allowEdits" to "Permite modificarea răspunsurilor"
)

internal fun PlanSession.reviewRsvpForm(back: () -> Unit) {
    if (!requireAccess("rsvp.read")) return
    load({ base ->
        (fetch("$base/rsvp-form") as? JSONObject)?.also { check(it.planId("workspaceId") == workspaceId) }
    }) { configureForm(it, back = back) }
}

// Keep only organizer settings in memory. Preview answers, including allergies,
// never enter the retained form or the API.
internal data class RsvpSettingsDraft(val id: String?, val version: Int?, val zoneId: String,
                                     val values: String, val languageText: String,
                                     val original: String?, val originalDay: String?,
                                     val choices: Map<String, Boolean> = emptyMap(),
                                     val question: RsvpQuestionState? = null) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || flow.event.status != "active" ||
            !flow.event.capabilities.containsAll(listOf("rsvp.read", "rsvp.configure"))) return false
        flow.page("Formular RSVP", { flow.home() }, flow.event.title)
        flow.retainDuringRestore(this)
        flow.saveForm = { this }
        flow.button("Reîncarcă formularul", false) { restore(flow) }
        flow.planning {
            if (!can("rsvp.read") || !can("rsvp.configure")) {
                flow.restricted()
                return@planning
            }
            load({ base ->
                (fetch("$base/rsvp-form") as? JSONObject)?.also { check(it.planId("workspaceId") == workspaceId) }
            }) { latest ->
                val local = this@RsvpSettingsDraft
                fun resume(settings: RsvpSettingsDraft) {
                    if (latest?.planId() != id || latest?.planVersion() != version || zone.id != zoneId ||
                        eventDate?.toString() != originalDay) {
                        compareRsvpSettings(latest, settings)
                    } else configureForm(latest, JSONObject(settings.values), settings.languageText)
                }
                if (question == null) resume(local)
                else {
                    val prior = local.copy(question = null)
                    val data = JSONObject(values)
                    rsvpQuestion(data, local, { resume(prior) }) { key, enabled ->
                        check(key in formOptions)
                        resume(prior.copy(values = data.put(key,enabled).toString()))
                    }
                }
            }
        }
        return true
    }
}

private fun JSONObject.sameRsvpField(other: JSONObject, key: String) =
    if (key == "deadline") planAt(key) == other.planAt(key) else sameStudioValue(opt(key), other.opt(key))

private fun JSONObject.sameRsvpConfig(other: JSONObject) =
    keys().asSequence().all { sameRsvpField(other, it) }

private fun PlanSession.compareRsvpSettings(latest: JSONObject?, local: RsvpSettingsDraft): Unit = with(flow) {
    val server = (latest?.optJSONObject("draft") ?: latest?.optJSONObject("published"))?.optJSONObject("config")
    val baseline = local.original?.let { JSONObject(it) }
    val mine = JSONObject(local.values).put("languages", JSONArray(local.languageText.split(',').map(String::trim).distinct()))
    val fields = formOptions + mapOf("deadline" to "Termen", "closedMessage" to "Mesaj după închidere",
        "languages" to "Limbi")
    fun display(data: JSONObject?, key: String): String = when {
        data == null || !data.has(key) -> "—"
        key == "deadline" -> data.planAt(key)?.let { date(it) + " · $zone" } ?: "Fără termen"
        key == "languages" -> data.getJSONArray(key).join(", ").replace("\"", "")
        key == "closedMessage" -> data.getString(key).ifBlank { "Mesaj gol" }
        data.optBoolean(key) -> "Da"
        else -> "Nu"
    }
    fun discard() {
        confirm("Renunți la copia locală?", "Vei deschide ultima versiune salvată. Modificările de pe telefon se vor pierde.", "Renunță") {
            reviewRsvpForm { distributionHome() }
        }
    }
    sectionPage("Compară formularul", ::discard)
    text("Formularul sau data evenimentului s-a schimbat. Verifică diferențele înainte de a continua.")
    if (zone.id != local.zoneId || eventDate?.toString() != local.originalDay) {
        text("Data actuală · " + (eventDate?.planDate() ?: "Nestabilită") + " · $zone",true)
    }
    val choices = linkedMapOf<String, android.widget.CheckBox>()
    val conflicting = mutableListOf<String>()
    saveForm = { local.copy(choices = choices.mapValues { it.value.isChecked }) }
    for ((key,label) in fields) {
        if (server != null && mine.sameRsvpField(server,key)) continue
        val changedHere = baseline == null || !mine.sameRsvpField(baseline,key)
        val changedThere = baseline == null || server == null || !server.sameRsvpField(baseline,key)
        if (server != null && changedHere && changedThere) conflicting.add(key)
        text(label,true)
        text("Pe server · " + display(server,key) + "\nPe telefon · " + display(mine,key))
        val keep = check("Folosește valoarea de pe telefon pentru " + label.lowercase(planRo),
            server == null || (local.choices[key] ?: (changedHere && !changedThere)))
        if (server == null) keep.isEnabled = false
        choices[key] = keep
    }
    button("Continuă editarea") {
        fun merge() {
            val merged = server?.studioCopy() ?: JSONObject()
            choices.forEach { (key, control) -> if (control.isChecked) merged.put(key,mine.get(key)) }
            val languages = if (choices["languages"]?.isChecked != false) local.languageText else
                merged.getJSONArray("languages").let { codes -> List(codes.length(), codes::getString).joinToString(", ") }
            // Rebase on the server version the organizer actually compared. A further
            // update opens another comparison and never authorizes a write by itself.
            RsvpSettingsDraft(latest?.planId(), latest?.planVersion(), zone.id, merged.toString(),
                languages, server?.toString(), eventDate?.toString()).restore(flow)
        }
        val discarded = conflicting.filter { choices.getValue(it).isChecked.not() }
        if (discarded.isEmpty()) merge()
        else confirm("Păstrezi valorile de pe server?",
            "Aceste câmpuri s-au schimbat pe ambele versiuni. Vei pierde valorile locale pentru " +
                discarded.joinToString(", ") { fields.getValue(it).lowercase(planRo) } + ".",
            "Continuă editarea", ::merge)
    }
    button("Deschide versiunea de pe server",false) { discard() }
}

private fun PlanSession.configureForm(form: JSONObject?, initial: JSONObject? = null,
                                      languageText: String? = null,
                                      back: () -> Unit = { distributionHome() }): Unit = with(flow) {
    val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
    sectionPage("Formular RSVP", back, titleSize = if (roomy) 62 else 32)
    val draft = form?.optJSONObject("draft")
    val live = form?.optJSONObject("published")
    val original = (draft ?: live)?.getJSONObject("config")
    val config = initial ?: original ?: JSONObject()
    val versions = ui.text("Schiță · " + (draft?.getInt("versionNumber") ?: "—") +
        "   Publicată · " + (live?.getInt("versionNumber") ?: "—"), if (roomy) 31 else 22, 630).apply {
        gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
        setTextColor(ui.brandColor)
        if (roomy) {
            setCompoundDrawablesRelative(ui.setupIcon("edit", 40), null, null, null)
            compoundDrawablePadding = ui.gap(12)
        }
        background = ui.box(ui.directoryTint, radius = 16)
        setPadding(ui.px(16), ui.px(8), ui.px(16), ui.px(8))
        maxWidth = ui.px(444)
    }
    add(android.widget.FrameLayout(activity).apply { addView(versions, -2, -2) }, 20)
    add(ui.text(event.title, if (roomy) 84 else 38, 740, true).apply {
        gravity = android.view.Gravity.START
        isAccessibilityHeading = true
    }, if (roomy) 23 else 14)
    listOfNotNull(eventDate?.planDate(),event.location).joinToString(" · ").takeIf { it.isNotBlank() }?.let { value ->
        text(value).apply {
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            if (roomy && eventDate != null) {
                setCompoundDrawablesRelative(ui.setupIcon("calendar", 36, ui.ink), null, null, null)
                compoundDrawablePadding = ui.gap(13)
            }
            setPadding(0,0,0,ui.gap(17))
        }
    }
    val edit = can("rsvp.configure")
    var deadline = config.planAt("deadline")
    directoryDivider()
    val display = text("").apply {
        accessibilityLiveRegion = android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE
        if (roomy) {
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            setCompoundDrawablesRelative(ui.setupIcon("calendar", 45, ui.ink), null, null, null)
            compoundDrawablePadding = ui.gap(16)
            setPadding(0, ui.gap(8), 0, ui.gap(8))
            setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(31))
        }
    }
    // Nest compares the exact timestamp against EventProfile.eventDate (SQL DATE at UTC midnight).
    val cutoff = eventDate?.atStartOfDay(java.time.ZoneOffset.UTC)?.toInstant()
    fun validDeadline() = cutoff == null || deadline?.isBefore(cutoff) != false
    var removeDeadline: android.widget.Button? = null
    fun showDeadline() {
        removeDeadline?.visibility = if (deadline == null) android.view.View.GONE else android.view.View.VISIBLE
        val whenDue = deadline
        display.text = if (whenDue == null) "Fără termen" else "Termen · " + date(whenDue) + " · $zone" + when {
            !validDeadline() -> "\nAlege un termen înainte de " + date(cutoff) + " · $zone."
            !whenDue.isAfter(java.time.Instant.now()) -> "\nTermen depășit. Formularul va fi închis la publicare."
            else -> ""
        }
    }
    if (edit) {
        button("Alege termenul", false) {
            pickInstant(deadline) { deadline = it; showDeadline() }
        }
        removeDeadline = button("Elimină termenul", false) { deadline = null; showDeadline() }
    }
    showDeadline()
    val options = linkedMapOf<String, android.widget.Switch>()
    fun option(key: String) {
        directoryDivider()
        options[key] = notificationSwitch(formOptions.getValue(key), config.optBoolean(key, true), ui.brandColor).apply {
            isEnabled = edit
            isSaveEnabled = false
            setTextColor(ui.ink)
            if (roomy) {
                val icon = when (key) {
                    "attendanceEnabled" -> R.drawable.plan_task_assignee
                    "menuSelection" -> R.drawable.people_directory_meal
                    "allergyCollection" -> R.drawable.payment_info
                    "transportQuestion" -> R.drawable.guide_bus
                    "accommodationQuestion" -> R.drawable.guide_bed
                    else -> null
                }
                if (icon != null) {
                    setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(36))
                    setCompoundDrawablesRelative(ui.inlineIcon(icon, 50).apply { setTint(ui.ink) }, null, null, null)
                    compoundDrawablePadding = ui.gap(25)
                    setPaddingRelative(ui.gap(10), 0, 0, 0)
                    minHeight = ui.controlHeight(101)
                }
            }
        }
    }
    listOf("attendanceEnabled", "menuSelection", "allergyCollection", "transportQuestion",
        "accommodationQuestion").forEach(::option)
    lateinit var question: () -> Unit
    lateinit var preview: () -> Unit
    directoryDivider()
    if (edit) button("Întrebare", false) { question() }.apply {
        if (roomy) {
            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.people_directory_plus, 40).apply { setTint(ui.brandColor) }, null, null, null)
            compoundDrawablePadding = ui.gap(12)
            (layoutParams as android.widget.LinearLayout.LayoutParams).topMargin = ui.gap(24)
        }
    }
    button("Testează formularul") { preview() }
    text("Participare și însoțitori", true)
    listOf("perEventAttendance", "plusOneQuestion", "childrenConfirmation", "accessibilityCollection").forEach(::option)
    text("Răspuns și modificări", true)
    option("guestMessage")
    option("allowEdits")
    check(options.keys == formOptions.keys)
    val attendance = options.getValue("attendanceEnabled")
    fun updateCollection() {
        options.values.filter { it !== attendance }.forEach { it.isEnabled = edit && attendance.isChecked }
    }
    updateCollection()
    attendance.setOnCheckedChangeListener { _, _ -> updateCollection() }
    directoryDivider()
    val closed = officeNote("Mesaj după închidere", config.optString("closedMessage", "RSVP închis"), limit = 1000)
    val languages = input("Limbi, separate prin virgulă", languageText ?: config.optJSONArray("languages")?.let { list ->
        List(list.length(), list::getString).joinToString(", ")
    } ?: "ro", limit = 178)
    closed.isEnabled = edit
    languages.isEnabled = edit
    fun snapshot() = body("deadline" to (deadline?.toString() ?: JSONObject.NULL),
        "closedMessage" to closed.text.toString()).apply {
        options.forEach { (key, control) -> put(key, control.isChecked) }
    }
    fun checkpoint() = RsvpSettingsDraft(form?.planId(), form?.planVersion(), zone.id,
        snapshot().toString(), languages.text.toString(), original?.toString(), eventDate?.toString())
    if (edit) saveForm = { checkpoint() }
    fun current(): JSONObject? {
        if (edit && !validDeadline()) {
            showDeadline()
            message("Termenul de confirmare trebuie să fie înainte de " + date(cutoff) + " · $zone.")
            return null
        }
        val codes = languages.text.toString().split(',').map(String::trim).distinct()
        if (codes.size !in 1..10 || codes.any { it.length !in 2..16 }) {
            languages.error = "Introdu între 1 și 10 coduri de limbă, de 2–16 caractere."
            languages.requestFocus()
            return null
        }
        return snapshot().put("languages", JSONArray(codes))
    }
    question = {
        val retained = checkpoint()
        val values = snapshot()
        fun resume() = configureForm(form, values, retained.languageText, back)
        rsvpQuestion(values, retained, ::resume) { key, enabled ->
            check(key in formOptions)
            values.put(key,enabled)
            resume()
        }
    }
    preview = test@{
        val values = current() ?: return@test
        val settings = if (edit) checkpoint() else null
        if (settings != null) retainDuringRestore(settings)
        val rawLanguages = languages.text.toString()
        testForm(values, { configureForm(form, values, rawLanguages, back) }, settings)
    }
    if (!edit) return@with
    fun <T> verifiedWrite(write: SarbatoApi.(String) -> T, done: (T) -> Unit) {
        val local = checkpoint()
        retainDuringRestore(local)
        val endpoint = path("")
        request(call = {
            val info = fetch("$endpoint/bootstrap") as JSONObject
            val space = info.getJSONObject("workspace")
            val permissions = info.getJSONObject("membership").getJSONArray("capabilities")
            if (space.planId() != workspaceId || space.state() != "ACTIVE" ||
                (0 until permissions.length()).none { permissions.getString(it) == "rsvp.configure" }) throw ApiError("",403)
            if (space.getString("timezone") != zone.id || space.planString("eventDate") != eventDate?.toString())
                throw ApiError("VERSION_CONFLICT",412)
            val actual = fetch("$endpoint/rsvp-form") as? JSONObject
            if (actual?.planId() != form?.planId() || actual?.planVersion() != form?.planVersion())
                throw ApiError("VERSION_CONFLICT",412)
            write(endpoint)
        }, failure = { error ->
            when {
                error is ApiError && error.status == 403 -> restricted()
                error is ApiError && error.status in listOf(409,412,428) -> local.restore(flow)
                else -> message((error as? ApiError)?.explanation ?: "Nu am putut confirma rezultatul. Verifică ultima versiune.")
            }
        }) { if (event.id == workspaceId) done(it) }
    }
    button("Salvează schița") {
        val proposed = current() ?: return@button
        val data = body("config" to proposed)
        val unchanged = original != null && proposed.sameRsvpConfig(original)
        verifiedWrite({ base ->
            if (unchanged) return@verifiedWrite requireNotNull(form)
            val written = fetch("$base/rsvp-form", "PUT", data, form?.planVersion()) as JSONObject
            val latest = fetch("$base/rsvp-form") as JSONObject
            if (latest.planId() == written.planId() && latest.planVersion() > written.planVersion())
                throw ApiError("VERSION_CONFLICT", 412)
            check(latest.planId("workspaceId") == workspaceId && latest.planVersion() == written.planVersion() &&
                latest.planId() == written.planId() && latest.optJSONObject("published")?.planId() == live?.planId() &&
                latest.getJSONObject("draft").planId() == written.getJSONObject("draft").planId() &&
                proposed.sameRsvpConfig(latest.getJSONObject("draft").getJSONObject("config")))
            latest
        }) { configureForm(it, back = back); message(if (unchanged) "Nu există modificări de salvat." else "Schița a fost salvată.") }
    }
    if (draft != null && draft.planId() != live?.planId()) {
        val intent = PlanIntent()
        button("Publică schița salvată", false) {
            val saved = draft.getJSONObject("config")
            val now = current() ?: return@button
            if (!now.sameRsvpConfig(saved)) {
                message("Salvează schimbările înainte de publicare.")
                return@button
            }
            val notice = mutableListOf("Destinatarii vor vedea versiunea " +
                draft.getInt("versionNumber") + " prin linkurile lor.")
            val reason = saved.rsvpClosedReason()
            if (reason != null) notice.add("$reason Nu se vor putea trimite răspunsuri.")
            else if (!saved.getBoolean("allowEdits")) notice.add("După trimitere, participanții nu își vor putea modifica răspunsul.")
            if (live != null) notice.add("Răspunsurile versiunii anterioare nu se transferă automat la noua versiune.")
            confirm("Publici formularul?", notice.joinToString("\n\n"), "Publică") {
                verifiedWrite({ base ->
                    val published = fetch("$base/rsvp-form/publish", "POST", body(), requireNotNull(form).planVersion(),
                        intent.keyFor(saved)) as JSONObject
                    val latest = fetch("$base/rsvp-form") as JSONObject
                    if (latest.planId() == published.planId() && latest.planVersion() > published.planVersion())
                        throw ApiError("VERSION_CONFLICT", 412)
                    check(latest.planId("workspaceId") == workspaceId && latest.planVersion() == published.planVersion() &&
                        latest.planId() == form.planId() && latest.getJSONObject("published").planId() == draft.planId() &&
                        latest.getJSONObject("published").getBoolean("immutable") &&
                        sameStudioValue(saved, latest.getJSONObject("published").getJSONObject("config")))
                }) { back() }
            }
        }
    }
}
