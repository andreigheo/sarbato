package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.text.Editable
import android.text.TextWatcher
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate

private fun WorkspaceFlow.archiveBanner(title: String, subtitle: String, art: Int, participants: String?) {
    val compact = ui.height < ui.px(930) || activity.resources.configuration.fontScale > 1.15f
    val bannerHeight = if (compact) ui.gap(300) else
        ui.gap(409) + (ui.height - ui.minTouch * 15).coerceIn(0, ui.px(124))
    val photo = ui.art(art).apply {
        scaleType = ImageView.ScaleType.CENTER_CROP
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    val panel = object : FrameLayout(activity) {
        override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
            // Inside a ScrollView the image's intrinsic size must not set the header height.
            // Let the overlay grow for large text, then crop the photo to its exact bounds.
            super.onMeasure(widthMeasureSpec, heightMeasureSpec)
            photo.measure(MeasureSpec.makeMeasureSpec(measuredWidth, MeasureSpec.EXACTLY),
                MeasureSpec.makeMeasureSpec(measuredHeight, MeasureSpec.EXACTLY))
        }
    }.apply {
        minimumHeight = bannerHeight
        addView(photo, -1, 0)
        val copy = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(0x930e060d.toInt())
            minimumHeight = bannerHeight
            val edge = ui.iconPx(39)
            setPadding(edge,ui.px(36),edge,ui.px(36))
            addView(ui.text(title,48,760,true,Color.WHITE).apply { gravity = Gravity.START },-1,-2)
            fun detail(label: String?, icon: Int) {
                if (label.isNullOrBlank()) return
                addView(ui.text(label,26,550,false,Color.WHITE).apply {
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    setPadding(0,ui.px(16),0,0)
                    val symbol = ui.inlineIcon(icon, 30).apply { setTint(Color.WHITE) }
                    setCompoundDrawablesRelative(symbol,null,null,null)
                    compoundDrawablePadding = ui.px(13)
                },-1,-2)
            }
            detail(subtitle,R.drawable.calendar)
            detail(participants,R.drawable.workspace_people)
        }
        addView(copy,-1,-2)
    }
    ui.add(panel, ui.px(500), top = ui.px(if (compact) 16 else 25))
}

internal fun WorkspaceFlow.thanksCard(message: String) {
    val panel = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        background = ui.box(if (ui.dark) ui.directoryTint else 0xfffcf0df.toInt(),ui.directoryRule,22)
        setPadding(ui.px(22),ui.gap(24),ui.px(22),ui.gap(26))
        addView(ui.art(R.drawable.rsvp_flower),ui.gap(186),ui.gap(60))
        addView(ui.text("Mulțumiri",38,730,true),-1,-2)
        addView(ui.text(message,24,500).apply { setPadding(0,ui.px(17),0,0) },-1,-2)
    }
    add(panel,20)
}

private fun WorkspaceFlow.farewellPaper() {
    if (activity.resources.configuration.fontScale > 1.15f) {
        ui.add(ui.art(R.drawable.rsvp_flower),ui.gap(196),ui.gap(66))
        return
    }
    val paper = FrameLayout(activity).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        clipChildren = false
        addView(ui.art(R.drawable.onboarding_garden).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            rotation = 7f
            elevation = ui.px(3).toFloat()
            setBackgroundColor(0xfffff4e3.toInt())
            val border = ui.px(10)
            setPadding(border,border,border,border)
            cropToPadding = true
        },FrameLayout.LayoutParams(ui.gap(280),ui.gap(311),Gravity.END or Gravity.CENTER_VERTICAL).apply {
            marginEnd = ui.px(20)
        })
        addView(LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            rotation = -4f
            elevation = ui.px(6).toFloat()
            background = ui.box(0xfffff3e5.toInt(),0xffdfcebd.toInt(),4)
            addView(ui.art(R.drawable.rsvp_flower),ui.gap(186),ui.gap(56))
            addView(ui.text("Vă mulțumim!",34,670,true,0xff3d1626.toInt()).apply {
                typeface = Typeface.create("cursive",Typeface.NORMAL)
            },-1,-2)
            addView(object : View(activity) {
                private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
                override fun onDraw(canvas: Canvas) {
                    canvas.translate(width/2f,height/2f)
                    canvas.scale(width/68f,height/68f)
                    paint.color = 0xff781923.toInt()
                    canvas.drawCircle(0f,0f,28f,paint)
                    paint.style = Paint.Style.STROKE
                    paint.strokeWidth = 1.7f
                    paint.color = 0xffdb8967.toInt()
                    canvas.drawCircle(0f,0f,24f,paint)
                    repeat(8) {
                        canvas.drawOval(-3f,-16f,3f,-4f,paint)
                        canvas.rotate(45f)
                    }
                    paint.style = Paint.Style.FILL
                }
            },ui.gap(68),ui.gap(68))
        },FrameLayout.LayoutParams(ui.gap(293),ui.gap(240),Gravity.START or Gravity.CENTER_VERTICAL).apply {
            marginStart = ui.px(8)
        })
    }
    ui.add(paper,ui.gap(448),ui.gap(370))
}

private data class FarewellDraft(
    val plan: String, val group: String, val id: String?, val version: Int?, val message: String
) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        val required = listOf("guest.read","wedding_day.read","announcement.read","announcement.write")
        if (!flow.hasEvent || flow.event.status != "active" || !flow.event.capabilities.containsAll(required)) return false
        flow.page("Mulțumiri", { flow.home() }, flow.event.title)
        flow.retainDuringRestore(this)
        flow.saveForm = { this }
        flow.button("Reîncarcă formularul", false) { restore(flow) }
        flow.planning {
            if (!required.all { can(it) }) return@planning flow.restricted()
            val savedId = id
            if (savedId == null) {
                thanksEditor(plan, group, retained = message) { thanksHistory(plan) }
            } else readOperation("$DAY_PLANS/$plan/announcements") { response ->
                val current = response.planItems().singleOrNull {
                    it.planString("workspaceId") == workspaceId && it.planString("planId") == plan &&
                        it.planId() == savedId && it.thanksRecipient() == group
                }
                if (current == null || current.state() != "DRAFT" || current.planVersion() != version) {
                    flow.sectionPage("Mulțumiri", { thanksHistory(plan) })
                    flow.saveForm = { this@FarewellDraft }
                    flow.text("Ciorna s-a schimbat sau nu mai este disponibilă. Textul local nu a fost trimis.")
                    flow.text(message).setTextIsSelectable(true)
                    flow.button("Istoricul mesajelor") { thanksHistory(plan) }
                } else thanksEditor(plan, group, current, message) { thanksDetail(plan,savedId) }
            }
        }
        return true
    }
}

internal fun PlanSession.thanksEditor(plan: String, groupId: String, draft: JSONObject? = null, retained: String? = null,
    back: () -> Unit) {
    if (!can("announcement.write") || !can("announcement.read") || !can("guest.read") || !can("wedding_day.read"))
        return flow.restricted()
    if (draft != null && (draft.planString("workspaceId") != workspaceId || draft.planString("planId") != plan ||
            draft.state() != "DRAFT" || draft.thanksRecipient() != groupId)) return flow.restricted()
    load({ base ->
        val group = fetch("$base/households/$groupId") as JSONObject
        check(group.planId() == groupId && group.planId("workspaceId") == workspaceId)
        val selected = (fetch(base + DAY_PLANS) as JSONObject).planItems()
            .single { it.planId() == plan && it.planString("workspaceId") == workspaceId }
        group to selected.planId("weddingEventId")
    }) { (group,eventId) ->
        with(flow) {
            val name = group.getString("name")
            fun snapshot(value: String) = FarewellDraft(plan,groupId,draft?.planId(),draft?.planVersion(),value)
            fun compose(value: String) {
                sectionPage(if (draft == null) "Mulțumiri" else "Editează ciorna",back)
                add(ui.text(name,54,760,true).apply { gravity = Gravity.START },25)
                if (!group.isNull("deletedAt") || group.optInt("guestsCount") < 1) {
                    text("Grupul nu mai are persoane active. Verifică lista participanților.")
                    if (retained != null) {
                        saveForm = { snapshot(value) }
                        text("Textul local nu a fost trimis.")
                        text(value).setTextIsSelectable(true)
                    }
                    return
                }
                farewellPaper()
                directoryDivider()
                val caption = ui.text(if (draft == null) "Mesajul tău" else "Mesaj", 31, 740, true)
                caption.gravity = Gravity.START
                add(caption, 24)
                val field = formInput(caption, value,
                    InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE,2000)
                add(field, 12)
                saveForm = { snapshot(field.text.toString()) }
                field.minLines = 4
                field.gravity = Gravity.TOP or Gravity.START
                field.hint = "Ne-am bucurat să vă avem alături."
                field.setHintTextColor(if (ui.dark) 0xffcbbccc.toInt() else 0xff685a65.toInt())
                field.setTextColor(ui.ink)
                val remaining = text("").apply { gravity = Gravity.END }
                fun countCharacters() {
                    val left = 2000 - field.length()
                    remaining.visibility = if (left <= 200) View.VISIBLE else View.GONE
                    if (left > 200) return
                    remaining.text = when (left) {
                        0 -> "Ai atins limita de 2000 de caractere."
                        1 -> "Mai poți scrie un caracter."
                        else -> "Mai poți scrie $left caractere."
                    }
                }
                field.addTextChangedListener(object : TextWatcher {
                    override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
                    override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
                    override fun afterTextChanged(s: Editable?) = countCharacters()
                })
                countCharacters()
                if (can("gallery.read")) {
                    directoryDivider()
                    linkRow("Verifică accesul la albume",R.drawable.document_folder) {
                        farewellAlbums(eventId,groupId,name,snapshot(field.text.toString())) { compose(it) }
                    }
                }
                text("Mesaj text în aplicația participanților. Fotografiile și albumele se gestionează separat.")
                peopleStretch()
                button("Vezi mesajul") {
                    val message = field.requiredText() ?: return@button
                    sectionPage("Previzualizare", { compose(message) })
                    saveForm = { snapshot(message) }
                    text(name,true)
                    thanksCard(message)
                    text("Mesajul este destinat grupului ales, dacă are acces valabil și participare confirmată. Salvarea ciornei nu publică mesajul.")
                    button("Salvează ciorna") {
                        confirm("Ciornă pentru $name",message,"Salvează") {
                            if (draft != null) {
                                val id = draft.planId()
                                saveOperation("/event-day/announcements/$id",body("body" to message),
                                    draft.planVersion(),false,"PATCH") { thanksDetail(plan,id) }
                            } else {
                                val payload = body("title" to "Mulțumiri","body" to message,
                                    "channels" to JSONArray().put("GUEST_COMPANION"),
                                    "audiences" to JSONArray().put(body("type" to "HOUSEHOLDS",
                                        "selector" to body("householdIds" to JSONArray().put(groupId)))))
                                saveOperation("$DAY_PLANS/$plan/announcements",payload) { thanksDetail(plan,it.planId()) }
                            }
                        }
                    }
                    button("Modifică mesajul",false) { compose(message) }
                }
            }
            compose(retained ?: draft?.getString("body").orEmpty())
        }
    }
}

private fun PlanSession.farewellAlbums(eventId: String, groupId: String, name: String, draft: FarewellDraft, back: (String) -> Unit) {
    readOperation("/galleries") { result ->
        with(flow) {
            sectionPage("Acces la albume", { back(draft.message) })
            saveForm = { draft }
            text(name,true)
            text("Albume publicate pentru acest moment și acest grup. Participanții au nevoie de acces valabil. Mesajul nu schimbă permisiunile.")
            val visible = result.planItems().filter { album ->
                album.planString("workspaceId") == workspaceId && album.planString("weddingEventId") == eventId &&
                    album.state() == "PUBLISHED" && when (album.planString("visibility")) {
                        "GUESTS_WITH_ACCESS" -> true
                        "HOUSEHOLDS" -> album.optJSONArray("householdIds")?.let { ids ->
                            (0 until ids.length()).any { ids.optString(it) == groupId }
                        } == true
                        else -> false
                    }
            }
            if (visible.isEmpty()) text("Nu există albume publicate pentru acest grup.")
            else text("Poți menționa numele unui album în mesaj. Mențiunea nu atașează fotografii sau un link.")
            val rows = draft.message.lines()
            visible.forEach { album ->
                val title = album.getString("name").lines().joinToString(" ").trim()
                card(title,if (album.planString("visibility") == "HOUSEHOLDS")
                    "Grupuri selectate" else "Participanți cu acces")
                val line = "Puteți vedea albumul „$title” în aplicația participanților."
                val index = rows.indexOf(line)
                if (index >= 0) button("Elimină mențiunea „$title”",false) {
                    val edited = rows.toMutableList()
                    edited.removeAt(index)
                    if (index > 0 && edited[index - 1].isEmpty()) edited.removeAt(index - 1)
                    back(edited.joinToString("\n"))
                } else button("Menționează albumul „$title”",false) {
                    val updated = listOf(draft.message.trimEnd(),line).filter { it.isNotBlank() }.joinToString("\n\n")
                    if (updated.length > 2000) message("Scurtează mesajul pentru a include mențiunea în cele 2000 de caractere.")
                    else back(updated)
                }
            }
            button("Înapoi la mesaj") { back(draft.message) }
        }
    }
}

internal fun PlanSession.archiveStatus(back: () -> Unit) {
    load({ base ->
        val current = WorkspaceSummary.parseList(fetch("/workspaces") as JSONArray).singleOrNull { it.id == workspaceId }
            ?: throw ApiError("",403)
        val scope = if (current.status == "active") archiveSession(this@archiveStatus, base) else null
        val count = if (scope?.can("guest.read") == true)
            (fetch("$base/guests?limit=1") as JSONObject).getJSONObject("summary").getInt("totalGuests") else null
        Triple(current,count,scope)
    }) { (current,count,scope) ->
        with(flow) {
            sectionPage("Arhivare",back)
            val details = listOfNotNull(current.eventDate?.let { LocalDate.parse(it).planDate() },current.location)
                .joinToString(" · ")
            val participants = count?.let {
                when {
                    it == 1 -> "O persoană"
                    it >= 20 && it % 100 !in 1..19 -> "$it de persoane"
                    else -> "$it persoane"
                }
            }
            val art = if (current.eventType in setOf("conference","corporate")) R.drawable.setup_style_modern
                else R.drawable.setup_style_garden
            archiveBanner(current.title, details, art, participants)
            val status = when (current.status) {
                "archived" -> "Eveniment arhivat."
                "suspended" -> "Eveniment suspendat."
                "active" -> "Eveniment activ"
                else -> "Stare indisponibilă"
            }
            add(ui.text(status,45,740,true).apply {
                gravity = Gravity.START
                isAccessibilityHeading = true
                accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
            },34)
            if (scope != null) {
                text("Arhivarea evenimentului nu este disponibilă prin serviciul actual. Exportul păstrează evenimentul activ.")
                val reportsAllowed = scope.can("wedding_day.read")
                val downloadsAllowed = listOf("document.read","document.download").all(scope::can)
                if (reportsAllowed || downloadsAllowed) directoryDivider()
                if (downloadsAllowed) {
                    linkRow("Descarcă documentele",R.drawable.document_folder) {
                        load({
                            (fetch("/documents?workspaceId=$workspaceId") as JSONObject).planItems()
                        }) { docs ->
                            val available = docs.filter { it.planString("status") == "AVAILABLE" && it.planString("currentVersionId") != null }
                            when {
                                docs.size >= 100 -> documents()
                                available.isEmpty() -> message("Nu există documente disponibile pentru descărcare.")
                                else -> exportDocuments(available)
                            }
                        }
                    }
                }
                if (reportsAllowed) {
                    linkRow("Exportă programul și rapoartele", R.drawable.workspace_plan) { scope.reports() }
                }
            } else if (current.status == "archived") {
                text("Evenimentul este deja în arhivă. Modificările sunt blocate.")
            } else if (current.status == "suspended") {
                text("Accesul la datele evenimentului este suspendat. Contactează administratorul.")
            }
            peopleStretch()
            button("Verifică starea") { archiveStatus(back) }
            button("Înapoi la exporturi",false) { back() }
        }
    }
}
