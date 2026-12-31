package ro.sarbato.mobile

import android.content.ClipData
import android.text.InputType
import android.view.DragEvent
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONObject

private class StudioPlanBadge(ui: EntryUi) : android.text.style.ReplacementSpan() {
    private val pad = ui.px(8).toFloat()
    private val fill = if (ui.dark) 0xff24432e.toInt() else 0xffcfe4d2.toInt()
    private val ink = if (ui.dark) 0xffc7efce.toInt() else 0xff214b2e.toInt()

    override fun getSize(paint: android.graphics.Paint, text: CharSequence, start: Int, end: Int,
                         fm: android.graphics.Paint.FontMetricsInt?): Int {
        if (fm != null) paint.getFontMetricsInt(fm)
        return (paint.measureText(text,start,end) * .9f + 2 * pad).toInt()
    }

    override fun draw(canvas: android.graphics.Canvas, text: CharSequence, start: Int, end: Int,
                      x: Float, top: Int, y: Int, bottom: Int, paint: android.graphics.Paint) {
        val width = getSize(paint,text,start,end,null)
        val brush = android.graphics.Paint(paint)
        brush.color = fill
        val radius = (bottom-top)/2f
        canvas.drawRoundRect(x,top.toFloat(),x+width,bottom.toFloat(),radius,radius,brush)
        brush.color = ink
        brush.textSize *= .9f
        canvas.drawText(text,start,end,x+pad,y.toFloat(),brush)
    }
}

private fun WorkspaceFlow.tools(vararg actions: Pair<String, () -> Unit>, selected: String? = null,
                                toolbar: Boolean = false) {
    val row = LinearLayout(activity)
    val inspector = selected != null
    row.gravity = Gravity.CENTER_VERTICAL
    for ((name, run) in actions) {
        if ((inspector || toolbar) && row.childCount > 0) row.addView(View(activity).apply {
            setBackgroundColor(if (ui.dark) 0xff675366.toInt() else 0xffd5cdd3.toInt())
        }, maxOf(1,ui.px(1)),ui.px(47))
        val action = ui.action(name, false, click = run)
        ui.style(action, 19, 650, false, PLUM)
        val graphic = when (name) {
            "Text" -> R.drawable.studio_text
            "Stil", "Palete" -> R.drawable.studio_palette
            "Foto" -> R.drawable.studio_photo
            "Straturi", "Secțiuni" -> R.drawable.studio_layers
            "AI Pro" -> R.drawable.studio_spark
            "Plic" -> R.drawable.studio_mail
            else -> null
        }
        if (graphic != null) {
            val icon = requireNotNull(activity.getDrawable(graphic)).mutate()
            icon.setTint(ui.brandColor)
            icon.setBounds(0, 0, ui.iconPx(33), ui.iconPx(33))
            action.setCompoundDrawables(null,icon,null,null)
            action.compoundDrawablePadding = ui.gap(6)
            action.background = android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(0x33481138),null,ui.box(ui.paper,radius=16))
            action.minHeight = ui.controlHeight(80)
            if (inspector) action.compoundDrawablePadding = ui.px(5)
        }
        if (name == "AI Pro") {
            action.contentDescription = "AI Pro, atelier de invitații. Generarea grafică nu este disponibilă."
            action.text = android.text.SpannableString(name).apply {
                setSpan(StudioPlanBadge(ui),3,length,android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            }
        }
        if (selected == name) {
            action.isSelected = true
            action.background = ui.box(if (ui.dark) ui.directoryTint else 0xffefe3ed.toInt(),radius=16)
        }
        action.minWidth = 0
        action.minimumWidth = 0
        action.setPadding(0,if (inspector) ui.px(6) else 0,0,if (inspector) ui.px(3) else 0)
        val gap = if (inspector) ui.px(8) else 4
        row.addView(action, LinearLayout.LayoutParams(0,-2,1f).apply { setMargins(gap,0,gap,0) })
    }
    ui.add(row, ui.px(if (inspector || toolbar) 468 else 448),
        top = if (inspector) ui.px(22) else ui.gap(if (toolbar) 18 else 7))
}

internal fun Studio.canvas(index: Int) = with(flow) {
    val section = sections.getJSONObject(index)
    val content = section.getJSONObject("content")
    val width = ui.px(444)
    val frame = ui.invitationSection(section, settings, width, this@canvas, compactPaper = true) { key ->
        quickText(index, key)
    }
    // On these illustrated event cards leave enough of the screen for both
    // tool rows. This is a minimum only, so large lettering can extend the paper.
    if (event.eventType in setOf("baptism", "birthday", "conference") &&
        section.studioKind() == "hero" && ui.stationery(settings) != null &&
        content.planString("mediaId") == null && !content.has("sectionStyle") &&
        content.optJSONArray("decorations").let { it == null || it.length() == 0 }) {
        val target = minOf(width * 130 / 100, ui.height * 55 / 100)
        frame.minimumHeight = target.coerceAtLeast(width)
    }
    ui.renderDecorations(frame, content, settings.studioInk("accent", PLUM), this@canvas)
    ui.add(frame, width, top = ui.px(16))
    val hint = if (section.optBoolean("visible", true)) "Atinge un text ca să-l editezi." else "Secțiune ascunsă în invitație."
    ui.add(ui.text(hint, 22, 450).apply {
        gravity = Gravity.CENTER
        background = ui.box(ui.paper, ui.directoryRule, 16)
        setPadding(ui.px(14), ui.gap(10), ui.px(14), ui.gap(10))
        minimumHeight = ui.controlHeight(90)
    }, ui.px(470), top = ui.gap(26))
    tools("Text" to { sectionEditor(index) }, "Stil" to { typography(index) },
        "Plic" to { appearance() }, "AI Pro" to { creative() }, toolbar = true)
    tools("Secțiuni" to { orderSections() }, "Palete" to { palettes() },
        "Foto" to { media(index) }, "Straturi" to { layers(index) }, toolbar = true)
}

// Keep only plain data during a foreground transition. Never retain the view,
// the Studio instance or its authenticated flow in LoginState.
private class CanvasReturn(
    val version: Int?, val siteId: String?, val base: JSONObject, val section: JSONObject,
    val index: Int, val key: String, val selectionStart: Int, val selectionEnd: Int,
    val history: Studio.CanvasHistory, val fieldFocused: Boolean
) : WorkspaceDraft {
    override val retryAfterAccessFailure = true

    fun pendingDraft() = base.studioCopy().apply {
        getJSONObject("document").getJSONArray("sections").put(index, section.studioCopy())
    }

    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.peopleCan("invitation.write") || !flow.peopleCan("invitation.read")) return false
        val workspace = flow.event.id
        val checkpoint = StudioRecovery(flow)
        flow.request(call = {
            val result = fetch("/workspaces/$workspace/invitation-site")
            val current = if (result === JSONObject.NULL) null else result as JSONObject
            check(current == null || current.planId("workspaceId") == workspace)
            Triple(current, TemplateLibrary.load(flow.activity.applicationContext), checkpoint.read())
        }, failure = { error ->
            if (error is ApiError && error.status in setOf(401, 403, 404)) flow.restricted()
            else {
                flow.page("Verifică schița", { flow.home() })
                flow.text("Nu am putut verifica versiunea invitației.")
                if (error.temporaryAccessFailure()) {
                    flow.retainDuringRestore(this)
                    flow.saveForm = { this }
                    // Grants may have changed while the retry screen was visible.
                    flow.button("Încearcă din nou") { flow.retryPendingForm() }
                } else flow.button("Înapoi la evenimente") { flow.refreshEvents() }
            }
        }) { (current, models, local) ->
            val session = Studio(flow, models, current)
            val copy = local.getOrNull()?.optJSONObject("draft")
            if (current?.planVersion() != version || current?.planId() != siteId ||
                (copy != null && !sameStudioValue(copy, pendingDraft()))) {
                session.start(local)
            } else {
                session.resumeCanvas(base, index, history)
                session.quickText(index, key, section, selectionStart, selectionEnd, fieldFocused)
            }
        }
        return true
    }
}

private fun Studio.quickText(index: Int, key: String, pending: JSONObject? = null,
                             start: Int? = null, end: Int? = null, restoreFocus: Boolean = false): Unit = with(flow) {
    val copy = (pending ?: sections.getJSONObject(index)).studioCopy()
    val content = copy.getJSONObject("content")
    val field = key.substringAfterLast('.')
    val owner = if (key.startsWith("items.")) content.getJSONArray("items")
        .getJSONObject(key.split('.')[1].toInt()) else content
    val original = owner.getString(field)
    val heading = key == "title" || key == "names"
    val inherited = content.textFormat(key, "mobile")
    if (inherited.optBoolean("locked")) {
        message("Textul este blocat. Îl poți debloca din Stil, în formatul pentru telefon.")
        return@with
    }
    val style = content.studioObject("textStyles").studioObject(key).studioObject("mobile")
    val sectionStyle = content.optJSONObject("sectionStyle")
    val illustrated = copy.studioKind() == "hero" && ui.stationery(settings) != null &&
        content.planString("mediaId") == null && sectionStyle?.planString("backgroundColor") == null &&
        sectionStyle?.planString("backgroundMode") in listOf(null,"solid") &&
        sectionStyle?.planString("tone") in listOf(null,"plain")
    val width = ui.px(if (illustrated) 436 else 444)
    val cover = ui.invitationSection(copy, settings, width, this@quickText, editing = key)
    val compact = cover is IllustratedEditorFrame
    // Let long text grow naturally, but leave the controls above the keyboard on short covers.
    if (!compact && copy.studioKind() == "hero") cover.minimumHeight = minOf(cover.minimumHeight, width * 48 / 100)
    val label = cover.findViewWithTag<TextView>(key) ?: return@with editor()
    label.text = original
    val selectionColor = label.currentTextColor
    lateinit var input: android.widget.EditText
    fun editedSection(trim: Boolean = true): JSONObject {
        // Preview, checkpoints and tool changes may inspect the pending value more than once.
        // Leave the mutable style object attached to the live editor until the user finishes.
        owner.put(field, input.text.toString().let { if (trim) it.trim() else it })
        val result = copy.studioCopy()
        val contents = result.getJSONObject("content")
        val styles = contents.getJSONObject("textStyles")
        val scopes = styles.getJSONObject(key)
        if (style.length() == 0) scopes.remove("mobile")
        if (scopes.length() == 0) styles.remove(key)
        if (styles.length() == 0) contents.remove("textStyles")
        return result
    }
    fun retain(): CanvasReturn {
        val state = CanvasReturn(version, site?.planId(), draft.studioCopy(), editedSection(false),
            index, key, input.selectionStart, input.selectionEnd, canvasHistory(),
            input.isAttachedToWindow && input.hasFocus())
        if (canWrite) recovery.save(state.pendingDraft(), version)
        return state
    }
    fun abandon() {
        if (canWrite) checkpoint()
        editor()
    }
    fun switchTool(next: () -> Unit) {
        val edited = editedSection()
        if (sameStudioValue(edited, sections.getJSONObject(index))) {
            checkpoint()
            next()
        } else confirm("Păstrezi modificarea?", "Textul se va actualiza în schița din editor.", "Păstrează") {
            edit { sections.put(index,edited) }
            next()
        }
    }
    if (compact) {
        beginPage("Invitația mea", ::abandon)
        val bar = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        fun command(resource: Int, description: String, primary: Boolean = false, go: () -> Unit) {
            bar.addView(android.widget.ImageButton(activity).apply {
                contentDescription = description
                setImageResource(resource)
                setColorFilter(if (primary) ui.paper else ui.brandColor)
                background = if (primary) android.graphics.drawable.InsetDrawable(
                    ui.box(PLUM,radius=13), 0,ui.px(3),ui.px(6),ui.px(3)) else null
                val offset = ui.gap(if (resource == R.drawable.studio_undo) 22 else 6)
                ui.fitIcon(this, 36, ui.minTouch - offset, ui.minTouch)
                setPadding(paddingLeft, paddingTop, paddingRight + offset, paddingBottom)
                setOnClickListener { go() }
            },ui.minTouch,ui.minTouch)
        }
        command(R.drawable.back,"Înapoi fără aplicare", go = ::abandon)
        bar.addView(ui.text("Invitația mea",32,760,true).apply {
            isAccessibilityHeading = true
            setPadding(ui.px(30),0,0,ui.px(4))
            letterSpacing = -.013f
        },
            LinearLayout.LayoutParams(0,-2,1f))
        command(R.drawable.studio_undo,"Revino la textul din schiță") { checkpoint(); quickText(index,key) }
        command(R.drawable.studio_play,"Previzualizează",true) {
            val edited = editedSection()
            val local = draft.studioCopy()
            local.getJSONObject("document").getJSONArray("sections").put(index,edited)
            val raw = editedSection(false)
            val first = input.selectionStart
            val last = input.selectionEnd
            preview(local,{ quickText(index,key,raw,first,last) }, retainInput = ::retain)
        }
        ui.add(bar,ui.px(462),top=ui.gap(11))
    } else sectionPage(studioFields[field] ?: "Text", ::abandon)
    ui.renderDecorations(cover, content, settings.studioInk("accent", PLUM), this@quickText)
    ui.add(cover, width, top = ui.gap(if (compact) 18 else 12))
    fun fitSelectedName() {
        if (!compact || key != "names") return
        ui.editingTitle(label, settings, content)
        if (settings.optString("template") != "bujor") return
        // The bottom handle is inset into the label. Leave room for descenders
        // such as the comma below Ș, including when the type size changes.
        val ink = android.graphics.Rect()
        val name = label.text.toString()
        label.paint.getTextBounds(name, 0, name.length, ink)
        val bottom = maxOf(ui.px(5) + ui.px(3),
            ui.px(7) + ui.px(1) + ui.px(5) + ink.bottom - label.paint.fontMetricsInt.descent)
        label.setPadding(label.paddingLeft, label.paddingTop, label.paddingRight, bottom)
    }
    fitSelectedName()
    fun refresh() {
        ui.applyStudioText(label, settings, content, key, heading)
        label.setTextColor(selectionColor)
        fitSelectedName()
    }
    if (compact) {
        tools("Text" to { input.requestFocus()
            activity.getSystemService(android.view.inputmethod.InputMethodManager::class.java).showSoftInput(input,0) },
            "Stil" to { switchTool { typography(index) } },
            "Plic" to { switchTool { appearance() } },
            "AI Pro" to { switchTool { creative() } }, selected = "Text")
    }
    val prose = field in setOf("body","details","subtitle","answer","description","message","text")
    val panel = if (!compact) null else LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        background = ui.box(ui.paper, radius=27).apply {
            setStroke(maxOf(1,ui.px(1)), if (ui.dark) 0xff675366.toInt() else 0xffded8db.toInt())
        }
        setPadding(0,ui.gap(19),0,ui.gap(19))
    }
    fun LinearLayout.control(view: View, width: Int, gap: Int) {
        addView(view,LinearLayout.LayoutParams(width,-2).apply { topMargin = ui.gap(gap) })
    }
    val caption = if (compact && key == "names") "Nume" else studioFields[field] ?: "Text"
    val type = InputType.TYPE_CLASS_TEXT or if (prose) InputType.TYPE_TEXT_FLAG_MULTI_LINE else 0
    val limit = maxOf(original.length, if (prose) 4000 else 240)
    input = if (panel == null) flow.input(caption,original,type,limit) else {
        val title = ui.text(caption,22,700).apply { gravity = Gravity.START }
        panel.control(title,ui.px(422),0)
        formInput(title,original,type,limit).apply {
            background = android.graphics.drawable.InsetDrawable(ui.formOutline(),0,ui.px(5),0,ui.px(5))
            setPadding(ui.px(18),ui.gap(9),ui.px(18),ui.gap(9))
            panel.control(this,ui.px(426),4)
        }
    }
    input.addTextChangedListener(object : android.text.TextWatcher {
        override fun onTextChanged(s: CharSequence, start: Int, before: Int, count: Int) {
            label.text = s
            fitSelectedName()
        }
        override fun beforeTextChanged(s: CharSequence, start: Int, count: Int, after: Int) {}
        override fun afterTextChanged(s: android.text.Editable) {}
    })
    fun size(delta: Int) {
        val start = if (heading) 38 else 21
        val current = style.optInt("fontSize", inherited.optInt("fontSize", start))
        style.put("fontSize", if (delta == 0) start else (current + delta).coerceIn(8,160))
        refresh()
    }
    fun align(value: String) { style.put("align", value); refresh() }
    if (panel != null) {
        val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        fun control(name: String, action: () -> Unit) = ui.action(name,false,click=action).apply {
            minWidth = 0
            minimumWidth = 0
            minHeight = ui.minTouch
            minimumHeight = ui.minTouch
            background = null
            ui.style(this,18,640,false,PLUM)
            row.addView(this,LinearLayout.LayoutParams(0,-2,1f))
        }
        for ((name,delta) in listOf("Micșorează" to -2,"Standard" to 0,"Mărește" to 2)) {
            val command = control(name) { size(delta) }
            command.contentDescription = name
            command.text = when (delta) { -2 -> "A−"; 2 -> "A+"; else -> "A" }
            ui.style(command,25,480,false,PLUM)
            if (delta == 0) command.paintFlags = command.paintFlags or android.graphics.Paint.UNDERLINE_TEXT_FLAG
        }
        val minimum = 6 * ui.minTouch + ui.px(2)
        val split = minimum > ui.px(468) || activity.resources.configuration.fontScale > 1.3f
        val alignments = if (split) LinearLayout(activity) else row
        if (!split) row.addView(View(activity).apply {
            setBackgroundColor(if (ui.dark) 0xff675366.toInt() else 0xffdccfd6.toInt())
        },ui.px(2),ui.px(36))
        val choices = linkedMapOf<String,android.widget.ImageButton>()
        fun updateAlign(value: String) {
            for ((code,command) in choices) {
                command.isSelected = code == value
                command.background = if (code == value) android.graphics.drawable.InsetDrawable(
                    ui.box(if (ui.dark) ui.directoryTint else 0xffefe3ed.toInt(),radius=12),
                    ui.px(5),ui.px(6),ui.px(5),ui.px(6)) else null
                ui.fitIcon(command, 33)
            }
        }
        for ((name,value) in listOf("Stânga" to "left","Centru" to "center","Dreapta" to "right")) {
            val icon = android.widget.ImageButton(activity).apply {
                contentDescription = name
                setImageResource(when (value) {
                    "left" -> R.drawable.studio_align_left
                    "right" -> R.drawable.studio_align_right
                    else -> R.drawable.studio_align_center
                })
                setColorFilter(ui.brandColor)
                setOnClickListener { align(value); updateAlign(value) }
            }
            alignments.addView(icon, LinearLayout.LayoutParams(0,ui.minTouch,1f))
            choices[value] = icon
        }
        updateAlign(inherited.planString("align") ?: content.optJSONObject("sectionStyle")?.planString("align") ?: "center")
        panel.control(row, if (split) ui.px(444) else maxOf(ui.px(444),minimum),4)
        if (split) panel.control(alignments,ui.px(444),4)
    } else {
        tools("Micșorează" to { size(-2) }, "Standard" to { size(0) }, "Mărește" to { size(2) })
        tools("Stânga" to { align("left") }, "Centru" to { align("center") }, "Dreapta" to { align("right") })
    }
    if (canWrite) saveForm = ::retain
    val done = formButton("Gata",true) {
        val applied = editedSection()
        if (sameStudioValue(applied, sections.getJSONObject(index))) checkpoint()
        else edit { sections.put(index, applied) }
        editor()
    }
    if (panel == null) add(done,10) else {
        panel.control(done,ui.px(442),15)
        ui.add(panel,ui.px(476),top=ui.gap(17))
    }
    // A taller title can reflow the illustration while the keyboard opens.
    // Keep the text, alignment tools and confirmation together when they fit.
    fun revealTools() {
        ui.scroll.post {
            if (!input.isAttachedToWindow || !input.hasFocus() ||
                input.rootWindowInsets?.isVisible(android.view.WindowInsets.Type.ime()) != true) return@post
            val margin = ui.px(12)
            fun bounds(view: View) = android.graphics.Rect().also {
                view.getDrawingRect(it)
                ui.scroll.offsetDescendantRectToMyCoords(view,it)
            }
            val fieldBounds = bounds(input)
            val buttonBounds = bounds(done)
            val bottom = if (buttonBounds.bottom - fieldBounds.top + 2 * margin <= ui.scroll.height)
                buttonBounds.bottom else fieldBounds.bottom
            val offset = bottom + margin - (ui.scroll.scrollY + ui.scroll.height)
            if (offset > 0) ui.scroll.scrollBy(0, offset)
        }
    }
    val resize = View.OnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
        if (bottom - top < oldBottom - oldTop) revealTools()
    }
    ui.scroll.addOnLayoutChangeListener(resize)
    (panel ?: done).addOnLayoutChangeListener { _, _, _, _, b, _, _, _, old -> if (b != old) revealTools() }
    input.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
        override fun onViewAttachedToWindow(view: View) = Unit
        override fun onViewDetachedFromWindow(view: View) {
            ui.scroll.removeOnLayoutChangeListener(resize)
        }
    })
    // Selecting the cover alone must not open the keyboard. Restore the caret
    // after requesting focus so EditText cannot move it to the end of the name.
    val focus = !compact || restoreFocus
    if (focus) input.requestFocus()
    input.setSelection((start ?: input.length()).coerceIn(0,input.length()),
        (end ?: input.length()).coerceIn(0,input.length()))
    if (!focus) return@with
    input.post {
        if (input.isAttachedToWindow && input.hasFocus()) {
            input.windowInsetsController?.show(android.view.WindowInsets.Type.ime())
        }
    }
}

private fun Studio.orderSections(): Unit = with(flow) {
    sectionPage("Secțiuni", { editor() })
    val hint = ui.text("Ține apăsat pe o secțiune și trage-o în poziția dorită.", 20, 450, explicitColor = ui.directoryMuted)
    hint.gravity = Gravity.START
    add(hint, 6)
    val token = Any()
    var from = -1
    fun move(start: Int, end: Int) {
        if (start == end || start !in 0 until sections.length() || end !in 0 until sections.length()) return
        edit {
            val item = sections.get(start)
            val direction = if (start < end) 1 else -1
            var pos = start
            while (pos != end) {
                sections.put(pos, sections.get(pos + direction))
                pos += direction
            }
            sections.put(end, item)
        }
        activeSection = end
        orderSections()
    }
    for (i in 0 until sections.length()) {
        val item = sections.getJSONObject(i)
        val name = item.planString("title") ?: "Secțiune"
        val row = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            background = ui.box(ui.paper, radius = 16).apply {
                setStroke(maxOf(ui.px(1), 1), if (i == activeSection) ui.brandColor else ui.directoryRule)
            }
            val pad = ui.gap(7)
            setPadding(pad, pad, pad, pad)
        }
        val image = ui.art(sectionIcon(item.studioKind())).apply {
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            setColorFilter(ui.brandColor)
            background = ui.box(if (ui.dark) 0xff453143.toInt() else 0xfff0e2ed.toInt(), radius = 12)
            ui.fitIcon(this, 44, ui.gap(78), ui.gap(66))
        }
        val tight = ui.px(452) - ui.minTouch * 3 - ui.gap(92) < ui.fontPx(24) * 7
        if (!tight) row.addView(image, ui.gap(78), ui.gap(66))
        val select = ui.action("${i+1}   $name", false) { activeSection = i; editor() }
        select.gravity = Gravity.START or Gravity.CENTER_VERTICAL
        select.setPadding(ui.gap(12), ui.gap(8), ui.gap(5), ui.gap(8))
        select.background = null
        select.isSelected = i == activeSection
        if (!item.optBoolean("visible", true)) {
            select.alpha = 0.65f
            select.stateDescription = "Ascunsă"
        }
        select.setOnLongClickListener {
            from = i
            it.startDragAndDrop(ClipData.newPlainText("", ""), View.DragShadowBuilder(it), token, 0)
        }
        row.addView(select, LinearLayout.LayoutParams(0,-2,1f))
        for (dir in listOf(-1,1)) {
            val up = dir < 0
            val arrow = ui.action(if (up) "↑" else "↓",false) { move(i, i + dir) }
            ui.glyph(arrow, 25)
            arrow.background = null
            arrow.setPadding(0,0,0,0)
            arrow.contentDescription = "Mută $name " + if (up) "mai sus" else "mai jos"
            arrow.isEnabled = i + dir in 0 until sections.length()
            if (!arrow.isEnabled) arrow.alpha = 0.35f
            row.addView(arrow,ui.minTouch,ui.minTouch)
        }
        val options = ui.action("⋮", false) {
            if (!canWrite) return@action restricted()
            val actions = linkedMapOf<String, () -> Unit>()
            actions["Editează"] = { sectionEditor(i) }
            if (sections.length() < 50) actions["Duplică"] = {
                edit {
                    for (pos in sections.length() downTo i + 2) sections.put(pos, sections.get(pos - 1))
                    sections.put(i + 1, item.studioCopy().put("id", java.util.UUID.randomUUID().toString()))
                }
                activeSection = i + 1
                orderSections()
            }
            if (i > 0) actions["Mută mai sus"] = { move(i, i - 1) }
            if (i + 1 < sections.length()) actions["Mută mai jos"] = { move(i, i + 1) }
            val visible = item.optBoolean("visible", true)
            actions[if (visible) "Ascunde" else "Arată"] = {
                edit { item.put("visible", !visible) }
                orderSections()
            }
            if (sections.length() > 1) actions["Șterge"] = {
                confirmAtBottom("Elimini secțiunea?", name, "Elimină") {
                    edit { sections.remove(i) }
                    activeSection = i.coerceAtMost(sections.length() - 1)
                    orderSections()
                }
            }
            sectionOptions(name, actions)
        }.apply {
            ui.glyph(this, 25)
            contentDescription = "Opțiuni pentru $name · ${i+1}"
            background = null
            setPadding(0,0,0,0)
        }
        row.addView(options,ui.minTouch,ui.minTouch)
        row.setOnDragListener { v, e ->
            if (e.localState !== token) return@setOnDragListener false
            when (e.action) {
                DragEvent.ACTION_DRAG_ENTERED -> v.alpha = .55f
                DragEvent.ACTION_DRAG_EXITED, DragEvent.ACTION_DRAG_ENDED -> v.alpha = 1f
                DragEvent.ACTION_DROP -> { val start = from; v.post { if (v.isAttachedToWindow) move(start,i) } }
            }
            true
        }
        ui.add(row,ui.px(452),top = ui.gap(10))
    }
    if (sections.length() < 50) {
        ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(1, 0, 1f))
        button("Adaugă o secțiune") { addSection() }
    }
}
