package ro.sarbato.mobile

import android.net.Uri
import android.text.InputType
import android.view.Gravity
import android.widget.*
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

private val kinds = linkedMapOf("hero" to "Copertă", "story" to "Poveste", "countdown" to "Numărătoare",
    "schedule" to "Program", "locations" to "Locații", "rsvp" to "Confirmare", "dress_code" to "Ținută",
    "gallery" to "Galerie", "transport" to "Transport", "accommodation" to "Cazare",
    "faq" to "Întrebări frecvente", "contact" to "Contact", "registry" to "Cadouri",
    "custom" to "Text", "media_text" to "Imagine și text", "artwork" to "Ilustrație", "divider" to "Separator",
    "video" to "Video")
internal val studioFields = mapOf("title" to "Titlu", "body" to "Text", "names" to "Numele de pe copertă",
    "date" to "Dată", "venue" to "Loc", "hour" to "Ora", "eyebrow" to "Supratitlu", "subtitle" to "Subtitlu",
    "buttonLabel" to "Textul butonului", "url" to "Adresă HTTPS", "quote" to "Citat", "deadline" to "Termen",
    "details" to "Detalii", "name" to "Nume", "phone" to "Telefon", "time" to "Ora", "detail" to "Detaliu",
    "address" to "Adresă", "question" to "Întrebare", "answer" to "Răspuns", "alt" to "Descriere accesibilă",
    "caption" to "Legendă", "ornament" to "Ornament", "label" to "Etichetă", "coverImage" to "Imagine de copertă")
private val itemFields = mapOf("schedule" to "time title detail", "locations" to "name address url",
    "faq" to "question answer", "accommodation" to "name detail url", "gallery" to "url alt caption")

private fun keys(type: String) = when (type) {
    "hero" -> "eyebrow names date hour venue title subtitle buttonLabel coverImage"
    "countdown" -> "title"
    "story" -> "title body quote"
    "rsvp" -> "title body buttonLabel deadline"
    "transport" -> "title body details"
    "contact" -> "title body name phone"
    "registry", "custom" -> "title body buttonLabel url"
    "divider" -> "ornament label"
    "artwork", "video" -> "title url alt caption"
    "media_text" -> "title body url alt"
    else -> "title body"
}.split(" ")

internal fun JSONObject.studioKind(): String {
    val content = getJSONObject("content")
    return content.planString("editorType") ?: content.planString("blockKind") ?: getString("type")
}

// Reserve the original text layout slot. Only the symbol inside it follows the icon scale.
internal fun EntryUi.studioControlIcon(drawable: android.graphics.drawable.Drawable, size: Int): android.graphics.drawable.Drawable {
    val slot = px(size)
    val gap = slot - iconPx(size)
    val half = gap / 2
    return android.graphics.drawable.InsetDrawable(drawable, half, half, gap - half, gap - half).apply {
        setBounds(0, 0, slot, slot)
    }
}

internal fun Studio.addSection(): Unit = with(flow) {
    if (!canWrite || sections.length() >= 50) return@with
    fun choose(type: String, name: String) {
        val advanced = type in setOf("artwork", "video", "divider", "media_text")
        val content = JSONObject()
        if (advanced) content.put("blockKind", type)
        if (type == "gallery") content.put("editorType", type)
        if (type in itemFields) content.put("items", JSONArray())
        val stored = if (advanced || type == "gallery") "custom" else type
        val candidate = body("id" to UUID.randomUUID().toString(), "type" to stored, "title" to name,
            "visible" to true, "content" to content)
        sectionEditor(sections.length(), candidate)
    }
    fun newBlock() {
        sectionPage("Bloc nou", { addSection() })
        for (type in listOf("media_text", "artwork", "video", "divider")) {
            val name = kinds.getValue(type)
            studioBlockChoice(type, name, settings) { choose(type, name) }
        }
    }
    sectionPage("Adaugă o secțiune", { editor() }, create = "Bloc nou" to { newBlock() })
    val query = input("Caută o secțiune", limit = 80)
    val grid = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    ui.add(grid, ui.px(462), top = ui.gap(14))
    button("Bloc nou", false) { newBlock() }
    fun normalized(text: String) = java.text.Normalizer.normalize(text.lowercase(planRo),
        java.text.Normalizer.Form.NFD).filter { it.isLetterOrDigit() }
    fun show(filter: String) {
        grid.removeAllViews()
        val needle = normalized(filter)
        val results = kinds.entries.filter { normalized(it.value).contains(needle) }
        if (results.isEmpty()) grid.addView(ui.text("Nu am găsit secțiuni. Încearcă alt cuvânt.", 22))
        for (pair in results.chunked(if (activity.resources.configuration.fontScale > 1.3f) 1 else 2)) {
            val row = LinearLayout(activity)
            for ((type, name) in pair) {
                val option = ui.action(name, false) { choose(type, name) }
                val icon = requireNotNull(activity.getDrawable(sectionIcon(type))).mutate()
                icon.setTint(ui.brandColor)
                option.setCompoundDrawables(null, ui.studioControlIcon(icon, 54), null, null)
                option.compoundDrawablePadding = ui.gap(6)
                ui.style(option, 22, 700, true, ui.brandColor)
                option.background = ui.box(ui.paper, ui.directoryRule, radius = 16)
                option.setPadding(ui.gap(8), ui.gap(9), ui.gap(8), ui.gap(10))
                row.addView(option, LinearLayout.LayoutParams(0, -2, 1f).apply {
                    val space = ui.gap(7)
                    setMargins(space, space, space, space)
                })
            }
            grid.addView(row, -1, -2)
        }
    }
    query.addTextChangedListener(object : android.text.TextWatcher {
        override fun onTextChanged(s: CharSequence, start: Int, before: Int, count: Int) = show(s.toString())
        override fun beforeTextChanged(s: CharSequence, start: Int, count: Int, after: Int) {}
        override fun afterTextChanged(s: android.text.Editable) {}
    })
    show("")
}

internal fun sectionIcon(type: String) = when (type) {
    "hero" -> R.drawable.studio_mail
    "story" -> R.drawable.rsvp_flower
    "countdown" -> R.drawable.reset_clock
    "schedule" -> R.drawable.plan_task_day
    "locations", "accommodation" -> R.drawable.workspace_home
    "rsvp" -> R.drawable.plan_task_tick
    "gallery", "media_text" -> R.drawable.studio_photo
    "artwork", "dress_code" -> R.drawable.studio_palette
    "contact" -> R.drawable.plan_task_assignee
    "registry" -> R.drawable.catalog_bookmark
    "transport" -> R.drawable.people_directory_next
    "video" -> R.drawable.studio_play
    "divider" -> R.drawable.studio_layers
    else -> R.drawable.studio_text
}

private fun WorkspaceFlow.sectionInputs(content: JSONObject, names: List<String>, location: Boolean = false) = names.associateWith { key ->
    val prose = key in setOf("body", "details", "answer", "subtitle")
    val value = content.planString(key).orEmpty()
    val limit = if (prose) 4000 else if (key in setOf("url", "coverImage")) 2048 else 240
    input(studioFields[key] ?: key, value, InputType.TYPE_CLASS_TEXT or
        if (prose) InputType.TYPE_TEXT_FLAG_MULTI_LINE else 0,
        if (location) maxOf(limit, value.length) else limit)
}

private fun collectFields(target: JSONObject, editors: Map<String, EditText>, photoUrl: Boolean = false): Boolean {
    for ((key, editor) in editors) {
        val value = editor.text.toString().trim()
        if (key in setOf("url", "coverImage") && value.isNotBlank() && value != target.planString(key)) {
            val uri = Uri.parse(value)
            if (uri.scheme != "https" || uri.host.isNullOrEmpty() || uri.userInfo != null) {
                editor.error = "Introdu o adresă HTTPS validă."
                editor.requestFocus()
                return false
            }
            if (key == "coverImage" || key == "url" && photoUrl) {
                target.remove("mediaId")
                target.remove("mediaName")
                target.remove("fileName")
            }
        }
        if (target.has(key) || value.isNotBlank()) target.put(key, value)
    }
    return true
}

internal fun Studio.sectionEditor(index: Int, candidate: JSONObject? = null): Unit =
    sectionForm(index, candidate, candidate ?: sections.getJSONObject(index).studioCopy(), null)

private fun Studio.storyPreview(content: JSONObject, entries: Map<String, EditText>, position: Int) {
    val ui = flow.ui
    val paper = StudioDetailPaper(ui, "story", settings, content, null, this)
    val hasBackground = content.has("backgroundMediaId") || settings.optString("template") == "bujor"
    // Keep the summary out of the accessibility traversal. The full editable text follows.
    paper.frame.importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
    for (key in listOf("title", "body", "quote")) {
        if (content.textFormat(key, "mobile").optBoolean("hidden")) continue
        val editor = entries.getValue(key)
        val heading = key == "title"
        val line = if (heading) ui.paperHeading(settings, content) else ui.text("", 22, 470).apply {
            ui.applyStudioText(this, settings, content, key, false)
        }
        line.setTextColor(if (heading) paper.accent else paper.ink)
        line.setPadding(ui.gap(12), ui.gap(7), ui.gap(12), ui.gap(7))
        line.maxLines = if (key == "body") 5 else 2
        line.ellipsize = android.text.TextUtils.TruncateAt.END
        paper.stack.addView(line, -1, -2)
        fun update() {
            line.text = editor.text.toString()
            line.visibility = if (line.text.isBlank()) android.view.View.GONE else android.view.View.VISIBLE
            paper.frame.visibility = if (hasBackground || entries.any { (field, input) ->
                    input.text.isNotBlank() && !content.textFormat(field, "mobile").optBoolean("hidden")
                }) android.view.View.VISIBLE else android.view.View.GONE
        }
        update()
        editor.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: android.text.Editable?) { update() }
        })
    }
    paper.finish()
    paper.frame.minimumHeight = ui.gap(if (content.has("backgroundMediaId")) 374 else 190)
    paper.frame.addOnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
        if (bottom - top != oldBottom - oldTop && entries.values.any { it.hasFocus() }) ui.revealEditor()
    }
    ui.content.addView(paper.frame, position, LinearLayout.LayoutParams(ui.px(444), -2).apply {
        topMargin = ui.gap(12)
    })
}

private fun Studio.sectionForm(index: Int, candidate: JSONObject?, value: JSONObject, plan: PlanSession?): Unit = with(flow) {
    if (candidate == null) activeSection = index
    val content = value.getJSONObject("content")
    val type = value.studioKind()
    if (type in setOf("schedule", "countdown") && plan == null) {
        planning {
            if (requireAccess("invitation.write")) sectionForm(index, candidate, value, this)
        }
        return@with
    }
    val name = kinds[type] ?: "Secțiune"
    sectionPage(name, { if (candidate == null) editor() else addSection() })
    val timerPreview = if (type == "countdown") ui.studioPaperPanel(settings, content, timer = true).also { add(it) } else null
    val timerTitle = if (type == "countdown") sectionInputs(content, keys(type)).also {
        detailFields(it, inline = false)
    } else null
    var timerDone: (() -> Unit)? = null
    val countdown = if (type == "countdown") {
        val cover = (0 until sections.length()).map(sections::getJSONObject)
            .singleOrNull { it.studioKind() == "hero" }?.getJSONObject("content")
        countdownFields(requireNotNull(plan), content, cover, settings, requireNotNull(timerTitle).getValue("title"),
            requireNotNull(timerPreview)) { timerDone?.invoke() }
    } else null
    val controlsStart = ui.content.childCount
    val label = input("Numele secțiunii", value.planString("title") ?: name, limit = 240)
    val visible = check("Vizibilă în invitație", value.optBoolean("visible", true))
    val detailSection = type == "story" || type in setOf("rsvp", "dress_code", "transport", "accommodation", "faq", "contact", "registry")
    val sectionSettings = if (detailSection) {
        (controlsStart until ui.content.childCount).map { ui.content.getChildAt(it) }
            .also { ui.content.removeViews(controlsStart, it.size) }
    } else emptyList()
    val galleryTools = if (type == "gallery") button("Fotografii",false) {} else null
    val pictureTools = if (type == "media_text" || type == "artwork") button("Schimbă imaginea", false) {} else null
    val entries = timerTitle ?: sectionInputs(content, keys(type))
    if (type == "story") storyPreview(content, entries, controlsStart)
    val video = if (type == "video") videoFields(content, entries, controlsStart) else null
    val style = content.optJSONObject("sectionStyle") ?: JSONObject()
    val layoutStart = ui.content.childCount
    val alignments = listOf("left", "center", "right")
    val align = peopleChoice("Aliniere", listOf("Stânga", "Centru", "Dreapta"),
        alignments.indexOf(style.optString("align", "center")))
    val gap = input("Spațiu interior", style.optInt("padding", if (type == "divider") 28 else 48).toString(), InputType.TYPE_CLASS_NUMBER, 3)
    val secondaryLayout = if (detailSection) {
        (layoutStart until ui.content.childCount).map { ui.content.getChildAt(it) }
            .also { ui.content.removeViews(layoutStart, it.size) }
    } else emptyList()
    val block = when (type) {
        "media_text", "artwork" -> pictureFields(type, content, entries)
        "divider" -> separatorFields(content, entries, style, gap)
        else -> null
    }
    val items = content.optJSONArray("items") ?: JSONArray()
    val itemKeys = itemFields[type]?.takeUnless { type == "schedule" }?.split(" ")
    val rows = mutableListOf<Pair<Int, Map<String, EditText>>>()
    val removed = mutableSetOf<Int>()
    var redrawDetails: (() -> Unit)? = null
    if (itemKeys != null) {
        for (i in 0 until items.length()) {
            val item = items.optJSONObject(i) ?: continue
            text("Elementul ${i+1}", true)
            rows.add(i to sectionInputs(item, itemKeys, location = type == "locations"))
            if (type == "locations" && !item.planString("url").isNullOrBlank()) {
                text("Linkul se editează separat. Verifică destinația pe hartă dacă schimbi adresa.")
            }
            check("Elimină elementul ${i+1}").setOnCheckedChangeListener { _, yes ->
                if (yes) removed.add(i) else removed.remove(i)
                redrawDetails?.invoke()
            }
        }
    }
    val cover = (0 until sections.length()).map(sections::getJSONObject).firstOrNull {
        it.studioKind() == "hero" && it.optBoolean("visible", true)
    }?.optJSONObject("content")
    redrawDetails = studioDetailPreview(type, settings, content, entries, rows, removed, cover, this@sectionForm)
    if (type == "contact" || type == "registry") detailFields(entries, inline = type == "contact")
    if (type in setOf("rsvp", "dress_code", "transport", "accommodation", "faq")) {
        detailFields(entries, inline = false)
        rows.forEach { (_, fields) -> detailFields(fields, inline = type == "accommodation") }
    }
    if (type == "transport" || type == "accommodation") invitationLogistics(type, entries, rows, removed)
    if (type == "rsvp" && "rsvp.read" in event.capabilities) {
        button("Verifică termenul formularului", false) {
            planning {
                if (!requireAccess("rsvp.read")) return@planning
                load({ base ->
                    (fetch("$base/rsvp-form") as? JSONObject)?.also { check(it.planId("workspaceId") == workspaceId) }
                        ?.optJSONObject("published")?.optJSONObject("config")
                }) { config ->
                    if (config == null) message("Evenimentul nu are un formular publicat.")
                    else {
                        val due = config.planAt("deadline")
                        if (due == null) message("Formularul publicat nu are un termen limită.")
                        else confirm("Preiei data din formular?", "Răspunsurile se închid la ${date(due)} · $zone. Se schimbă numai data afișată în invitație.", "Preia data") {
                            entries.getValue("deadline").setText(due.atZone(zone).toLocalDate().toString())
                        }
                    }
                }
            }
        }
    }
    if (type == "dress_code") dressColors(content) { redrawDetails?.invoke() }
    // Keep the editable content next to the preview. Move each secondary caption with its field.
    val secondaryText = when (type) {
        "story" -> listOf("quote")
        "rsvp" -> listOf("title", "body")
        "transport", "dress_code" -> listOf("title")
        "faq", "accommodation" -> if (rows.isEmpty()) emptyList() else listOf("title", "body")
        else -> emptyList()
    }.flatMap { key ->
        val field = entries.getValue(key)
        val caption = requireNotNull(ui.content.getChildAt(ui.content.indexOfChild(field) - 1))
        ui.content.removeView(caption)
        ui.content.removeView(field)
        listOf(caption, field)
    }
    fun collectSection(): Boolean {
        val padding = gap.text.toString().toIntOrNull()
        if (padding == null || padding !in 0..180) { gap.error = "Alege între 0 și 180."; return false }
        if (type == "hero" && !validateCoverClock(content, entries)) return false
        if (countdown != null && !countdown()) return false
        if (block != null && !block()) return false
        if (video != null && !video.validate()) return false
        if (!collectFields(content, entries, type in setOf("media_text","artwork"))) return false
        content.put("sectionStyle", style.put("align", alignments[align.selectedItemPosition]).put("padding", padding))
        value.put("title", label.text.toString().trim().ifBlank { name }).put("visible", visible.isChecked)
        return true
    }
    val movedControls = if (type == "schedule" && items.length() > 0) {
        (controlsStart until ui.content.childCount).map { requireNotNull(ui.content.getChildAt(it)) }
            .also { ui.content.removeViews(controlsStart, it.size) }
    } else emptyList()
    if (type == "schedule" || type == "locations") {
        content.put("items", items)
        fun reopen() = sectionForm(index, candidate, value, plan)
        if (type == "schedule") {
            scheduleFields(requireNotNull(plan), items, ::reopen, ::collectSection, settings, content, cover, entries.getValue("title"))
        } else {
            locationFields(items, settings, content, cover, ::reopen) {
                if (removed.isNotEmpty()) {
                    message("Aplică sau anulează eliminările înainte de a deschide harta.")
                    false
                } else collectSection() && rows.all { (i, fields) -> collectFields(items.getJSONObject(i), fields) }
            }
        }
    }
    fun applyChanges(addItem: Boolean = false): Boolean {
        if (!collectSection()) return false
        if (type == "schedule" && !validStudioMoments(items)) {
            message("Adaugă cel puțin un moment și verifică titlul, ora și locația fiecărui rând.")
            return false
        }
        for ((i, row) in rows) if (i !in removed && !collectFields(items.getJSONObject(i), row, type == "gallery")) return false
        for (i in removed.sortedDescending()) {
            when (type) {
                "gallery" -> content.removeGalleryPhoto(i)
                "locations" -> content.removeProgramItem(items,i)
                else -> items.remove(i)
            }
        }
        if (addItem) items.put(JSONObject())
        if (itemKeys != null) content.put("items", items)
        edit { sections.put(index, if (video == null) value else value.studioCopy()) }
        activeSection = index
        return true
    }
    if (video != null) video.connect(index) { applyChanges() }
    if (type == "locations") for ((i, fields) in rows) {
        button("Verifică destinația ${i+1} pe hartă", false) {
            if (i in removed) return@button message("Locația este marcată pentru eliminare.")
            previewDestination(fields.getValue("address"), fields.getValue("url")) {
                if (!applyChanges()) return@previewDestination false
                editor()
                saveStudioInput = { true }
                true
            }
        }
    }
    galleryTools?.setOnClickListener { if (applyChanges()) media(index) }
    pictureTools?.setOnClickListener { if (applyChanges()) media(index) }
    if (itemKeys != null) button("Adaugă un element", false) {
        if (applyChanges(true)) sectionEditor(index)
    }
    if (countdown != null) timerDone = {
        if (applyChanges()) editor()
    } else if (video == null) button(if (type == "schedule") "Gata" else "Aplică modificările") {
        if (applyChanges()) editor()
    }
    if (type == "schedule") {
        text("Momentele apar în invitație în ordinea afișată. Modificările nu schimbă planul evenimentului.")
        movedControls.forEach { ui.content.addView(it) }
    }
    if (secondaryLayout.isNotEmpty()) {
        directoryDivider()
        secondaryText.forEach { ui.content.addView(it) }
        sectionSettings.forEach { ui.content.addView(it) }
        secondaryLayout.forEach { ui.content.addView(it) }
    }
    button("Tipografie și poziție", false) { if (applyChanges()) typography(index) }
    button("Fotografii și fundal", false) { if (applyChanges()) media(index) }
    button("Ornamente și straturi", false) { if (applyChanges()) layers(index) }
    if (candidate != null) return@with
    fun move(other: Int) {
        if (applyChanges()) {
            edit { sections.put(index, sections.get(other)); sections.put(other, value) }
            activeSection = other
            editor()
        }
    }
    if (index > 0) button("Mută mai sus", false) { move(index - 1) }
    if (index < sections.length()-1) button("Mută mai jos", false) { move(index + 1) }
    if (sections.length() < 50) button("Duplică secțiunea", false) {
        if (applyChanges()) {
            edit { sections.put(value.studioCopy().put("id", UUID.randomUUID().toString())) }
            editor()
        }
    }
    if (sections.length() > 1) button("Șterge secțiunea", false) {
        confirm("Elimini secțiunea?", name, "Elimină") { edit { sections.remove(index) }; editor() }
    }
}

private fun WorkspaceFlow.detailFields(entries: Map<String, EditText>, inline: Boolean) {
    val stack = ui.content
    val labelWidth = ui.px(175)
    val pairs = entries.values.map { field ->
        val index = stack.indexOfChild(field)
        val caption = stack.getChildAt(index - 1) as TextView
        caption to field
    }
    val horizontal = inline && ui.px(444) - labelWidth >= 3 * ui.minTouch &&
        activity.resources.configuration.fontScale <= 1.3f &&
        pairs.all { (label, _) -> label.paint.measureText(label.text.toString()) + ui.gap(12) <= labelWidth }
    for ((caption, field) in pairs) {
        val inset = (ui.minTouch - ui.gap(65)).coerceAtLeast(0) / 2
        val side = field.paddingStart
        field.background = android.graphics.drawable.InsetDrawable(field.background, 0, inset, 0, inset)
        field.setPaddingRelative(side, inset + ui.gap(7), side, inset + ui.gap(7))
        if (horizontal) {
            val index = stack.indexOfChild(caption)
            stack.removeView(caption)
            stack.removeView(field)
            val line = LinearLayout(activity).apply {
                gravity = Gravity.CENTER_VERTICAL
                addView(caption, labelWidth, -2)
                addView(field, LinearLayout.LayoutParams(0,-2,1f))
            }
            stack.addView(line, index, LinearLayout.LayoutParams(ui.px(444), -2).apply { topMargin = ui.gap(5) })
        } else {
            (caption.layoutParams as LinearLayout.LayoutParams).topMargin = ui.gap(6)
            (field.layoutParams as LinearLayout.LayoutParams).topMargin = 0
        }
    }
}

internal fun Studio.appearance() {
    if (canWrite) StudioOpening(this).show() else flow.restricted()
}
