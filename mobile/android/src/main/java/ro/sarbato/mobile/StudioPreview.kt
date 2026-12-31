package ro.sarbato.mobile

import android.view.Gravity
import android.widget.FrameLayout
import android.widget.LinearLayout
import org.json.JSONObject

internal fun Studio.preview(snapshot: JSONObject, back: () -> Unit, narrow: Boolean = false, device: String = "mobile",
                            recipientLabel: String? = null, retainInput: (() -> WorkspaceDraft)? = null): Unit = with(flow) {
    if (snapshot.needsCountdownZone()) {
        retainInput?.let { retainDuringRestore(it()) }
        planning { this@preview.preview(snapshot.withCountdownZone(zone), back, narrow, device, recipientLabel, retainInput) }
        return@with
    }
    val design = snapshot.getJSONObject("settings")
    val width = ui.px(if (narrow) 336 else 460)
    sectionPage("Previzualizare", back, titleSize = 50)
    saveForm = retainInput
    if (recipientLabel != null) ui.add(ui.text(recipientLabel, 36, 680).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        background = ui.box(if (ui.dark) 0xff233a2a.toInt() else 0xffdfefdf.toInt(), radius = 16)
        setTextColor(if (ui.dark) 0xffc7efce.toInt() else 0xff20492a.toInt())
        setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.rsvp_checked, 51), null, null, null)
        compoundDrawablePadding = ui.gap(21)
        minimumHeight = ui.gap(95)
        setPadding(ui.gap(27), ui.gap(9), ui.gap(20), ui.gap(9))
    }, ui.px(454), top = ui.gap(20))
    fun resume() = preview(snapshot, back, narrow, device, recipientLabel, retainInput)
    fun footer() {
        if (recipientLabel != null && "rsvp.read" in event.capabilities) {
            button("Testează formularul") {
                planning {
                    load({ base -> (fetch("$base/rsvp-form") as? JSONObject)
                        ?.optJSONObject("published")?.optJSONObject("config") }) { config ->
                        if (config == null) message("Formularul nu a fost publicat.")
                        else testForm(config, ::resume)
                    }
                }
            }
            text("Răspunsurile de test nu se trimit.")
        } else text("Verifică textul și ordinea secțiunilor. Imaginile externe și efectele pot diferi pe pagina publică.")
    }
    val sizes = linkedMapOf("mobile" to "Telefon", "tablet" to "Tabletă", "desktop" to "Calculator")
    val devices = sizes.map { (key, label) ->
        formButton(label, device == key) {
            preview(snapshot, back, device = key, recipientLabel = recipientLabel, retainInput = retainInput)
        }.apply { isSelected = key == device }
    }.toMutableList()
    if (device == "mobile") {
        devices.add(formButton(if (narrow) "Lățime completă" else "Ecran îngust", false) {
            preview(snapshot, back, !narrow, device, recipientLabel, retainInput)
        })
    }
    // Keep the entire device selector in one row when all labels fit.
    // Larger type gets additional rows, never a clipped caption or a smaller touch target.
    val space = ui.gap(6)
    devices.forEach {
        it.setPadding(ui.gap(5), ui.gap(8), ui.gap(5), ui.gap(8))
    }
    val widest = devices.maxOf { button ->
        maxOf(ui.minTouch, kotlin.math.ceil(button.paint.measureText(button.text.toString())).toInt() +
            button.paddingStart + button.paddingEnd + ui.gap(3))
    }
    val columns = ((ui.px(456) + space) / (widest + space)).coerceIn(1, devices.size)
    devices.chunked(if (columns == 3 && devices.size == 4) 2 else columns).forEachIndexed { index, group ->
        val line = LinearLayout(activity)
        group.forEachIndexed { i, button ->
            line.addView(button, LinearLayout.LayoutParams(0, -2, 1f).apply { if (i > 0) marginStart = space })
        }
        ui.add(line, ui.px(456), top = if (index == 0) ui.gap(if (recipientLabel == null) 28 else 12) else space)
    }
    if (device != "mobile") {
        val target = if (device == "tablet") 768 else 1200
        ui.add(ui.text("Previzualizare la lățimea de $target de unități, micșorată pentru telefon.", 21),
            ui.px(460), top = ui.gap(11))
        ui.add(android.widget.Space(activity), 1, ui.gap(14))
        ui.invitationDocument(snapshot, ui.px(target), this@preview, ui.px(460), device)
        footer()
        return@with
    }
    val experience = design.optJSONObject("experience")
    if (experience?.optBoolean("enabled") == true && experience.optString("opening") != "direct") {
        button("Vezi deschiderea", false) {
            page("Deschiderea invitației", ::resume)
            saveForm = retainInput
            ui.openingPanels(experience, width, snapshot, this@preview) { resume() }
        }
    }
    ui.add(android.widget.Space(activity), 1, ui.gap(if (recipientLabel == null) 32 else 16))
    ui.invitationDocument(snapshot, width, this@preview)
    footer()
}

internal data class GuestCover(val title: String, val rsvp: Boolean)

internal fun EntryUi.invitationDocument(snapshot: JSONObject, width: Int, studio: Studio? = null, available: Int = width,
                                      device: String = "mobile", guestCover: GuestCover? = null, guestRsvp: Boolean = guestCover?.rsvp == true) {
    val design = snapshot.getJSONObject("settings")
    val sections = snapshot.getJSONObject("document").getJSONArray("sections")
    var pending = guestCover
    for (i in 0 until sections.length()) {
        val section = sections.getJSONObject(i)
        if (!section.optBoolean("visible", true)) continue
        val frame = invitationSection(section, design, width, studio, device = device, guestCover = pending, guestRsvp = guestRsvp)
        pending = null
        renderDecorations(frame, section.getJSONObject("content"), design.studioInk("accent", PLUM), studio, device)
        if (width <= available) add(frame, width)
        else add(scaledSection(frame,width,available),available)
    }
}

internal fun EntryUi.scaledSection(frame: FrameLayout, targetWidth: Int, available: Int): FrameLayout {
    val ratio = available.toFloat() / targetWidth
    val container = object : FrameLayout(activity) {
        override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
            frame.measure(MeasureSpec.makeMeasureSpec(targetWidth, MeasureSpec.EXACTLY),
                MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED))
            setMeasuredDimension(available, kotlin.math.ceil(frame.measuredHeight * ratio).toInt())
        }
    }
    frame.pivotX = 0f
    frame.pivotY = 0f
    frame.scaleX = ratio
    frame.scaleY = ratio
    container.addView(frame,targetWidth,-2)
    return container
}

internal fun Studio.coverSample(snapshot: JSONObject, size: Int, compactPaper: Boolean = false): FrameLayout {
    val ui = flow.ui
    val settings = snapshot.getJSONObject("settings")
    val visible = snapshot.getJSONObject("document").planItems("sections").filter { it.optBoolean("visible", true) }
    val section = visible.firstOrNull { it.studioKind() == "hero" }
        ?: visible.firstOrNull() ?: return FrameLayout(flow.activity)
    val width = ui.px(444)
    val frame = ui.invitationSection(section, settings, width, this, thumbnail = size <= 100, compactPaper = compactPaper)
    ui.renderDecorations(frame,section.getJSONObject("content"),settings.studioInk("accent",PLUM),this)
    return ui.scaledSection(frame,width,ui.px(size)).apply {
        importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
    }
}

private fun EntryUi.selectionOutline() = object : android.graphics.drawable.Drawable() {
    private val pen = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
        strokeWidth = px(2).coerceAtLeast(1).toFloat()
    }
    override fun draw(canvas: android.graphics.Canvas) {
        val r = px(7).coerceAtLeast(2).toFloat()
        val x = bounds.width()-r
        val y = bounds.height()-r
        val tint = 0xff752168.toInt()
        pen.style = android.graphics.Paint.Style.STROKE
        pen.color = tint
        canvas.drawRect(r,r,x,y,pen)
        for (cx in listOf(r,x)) for (cy in listOf(r,y)) {
            pen.style = android.graphics.Paint.Style.FILL
            pen.color = PAPER
            canvas.drawCircle(cx,cy,r*.84f,pen)
            pen.style = android.graphics.Paint.Style.STROKE
            pen.color = tint
            canvas.drawCircle(cx,cy,r*.84f,pen)
        }
    }
    override fun setAlpha(alpha: Int) { pen.alpha = alpha }
    override fun setColorFilter(filter: android.graphics.ColorFilter?) { pen.colorFilter = filter }
    @Deprecated("Deprecated in Android")
    override fun getOpacity() = android.graphics.PixelFormat.TRANSLUCENT
}

internal fun EntryUi.editingTitle(label: android.widget.TextView, settings: JSONObject, content: JSONObject) {
    // Optical enlargement is confined to the editable selection. Never write it to the invitation.
    if (settings.optString("template") != "bujor" || settings.studioFont() == "sans") return
    val format = content.textFormat("names", "mobile")
    if (format.has("fontFamily")) return
    val size = format.optInt("fontSize",38).coerceIn(8,160)
    val scale = if (label.text.length <= 12) 1.84f else 1.48f
    label.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, size * unit / density * scale)
    label.textScaleX = .81f
    label.typeface = android.graphics.Typeface.create(studioTitleFace(settings.studioFont()), 450, true)
    // Italic glyphs can extend beyond their advance, especially the last dot in “Mihai”.
    if (android.os.Build.VERSION.SDK_INT >= 35) {
        label.setUseBoundsForWidth(true)
        label.setShiftDrawingOffsetForStartOverhang(true)
    }
    if (!format.has("lineHeight")) label.setLineSpacing(-label.textSize * .11f, 1f)
}

internal class IllustratedEditorFrame(activity: android.app.Activity) : FrameLayout(activity)

internal fun EntryUi.invitationSection(section: JSONObject, design: JSONObject, width: Int,
    studio: Studio? = null, editing: String? = null, thumbnail: Boolean = false, device: String = "mobile",
    guestCover: GuestCover? = null, compactPaper: Boolean = false, guestRsvp: Boolean = false, select: ((String) -> Unit)? = null): FrameLayout {
    val content = section.getJSONObject("content")
    val style = content.optJSONObject("sectionStyle")
    val kind = section.studioKind()
    val hero = kind == "hero"

    val template = design.optString("template")
    val plain = hero && content.planString("mediaId") == null &&
        style?.planString("backgroundMode") in listOf(null,"solid") &&
        style?.planString("tone") in listOf(null,"plain") && style?.planString("backgroundColor") == null
    val ornament = if (plain) coverOrnament(template,design) else null
    val model = if (plain && ornament == null) stationery(design) else null
    val compact = (editing != null || compactPaper) && model != null && studio != null
    val glass = plain && template == "nocturne"
    val ink = if (model != null && !design.has("editorStyle"))
        design.studioCopy().put("editorStyle",model) else design
    val surface = studioSurface(ink, content)
    val hue = content.stationeryHue()
    val frame = if (compact) IllustratedEditorFrame(activity) else FrameLayout(activity)
    frame.setBackgroundColor(surface)
    if (hero) {
        frame.minimumHeight = when {
            compact -> minOf(width * 128 / 100, maxOf(width, height * 53 / 100))
            model != null -> width * 204 / 100
            editing != null -> width * 3 / 5
            else -> width * 5 / 4
        }
        if (ornament != null) frame.addView(ornament,-1,-1)
        if (compact) {
            frame.background = android.graphics.drawable.GradientDrawable().apply {
                setColor(surface)
                cornerRadius = px(13).toFloat()
            }
            frame.clipToOutline = true
            val paper = if (template == "bujor") BujorEditorPaper() else null
            frame.addView(StationeryImage(activity, template, 2, hue, editorPaper = paper), -1, -1)
        } else if (model != null || glass) frame.addView(StationeryImage(activity, template, 2, hue, thumbnail), -1, -1)
    }
    studio?.mediaBackground(frame, content, hero)
    (activity as? InviteActivity)?.mediaBackground(frame, content, hero)
    val stack = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
    }
    val spacing = when (design.optString("spacing")) { "compact" -> 16; "airy" -> 48; else -> 30 }
    val vertical = px(style?.optInt("padding", spacing)?.coerceIn(0, 180) ?: spacing)
    // The paper already has clear space for text. Add a backing only for a
    // custom palette or the single full-bleed glass illustration.
    if (glass || model != null && surface != model.getString("surface").studioColor()) {
        stack.background = android.graphics.drawable.GradientDrawable().apply {
            setColor((surface and 0xffffff) or 0xf0000000.toInt())
            cornerRadius = px(14).toFloat()
        }
    }
    val space = if (glass && style?.has("padding") != true) px(16) else vertical
    stack.setPadding(px(18), space, px(18), space)
    if (model != null) {
        val inset = width * 6 / 100
        val paper = FrameLayout(activity)
        if (compact) {
            val top = if (template == "bujor") width * 49 / 100 else width * model.getInt("header") / 160
            val bottom = if (template == "bujor") width * 19 / 100 else width * 21 / 100
            paper.setPadding(inset,top,inset,bottom)
            val side = px(if (template == "bujor") 9 else 11)
            stack.setPadding(side,px(3),side,px(3))
        } else paper.setPadding(inset, width * model.getInt("header") / 100, inset, width * 26 / 100)
        paper.addView(stack, -1, -2)
        frame.addView(paper, FrameLayout.LayoutParams(-1, -2, Gravity.CENTER))
        stack.stationeryPortrait(template, model, if (compact) width * 55 / 100 else width, hue, thumbnail)
    } else frame.addView(stack, FrameLayout.LayoutParams(-1, -2, Gravity.CENTER).apply {
        if (ornament != null && editing == null) setMargins(px(22),px(60),px(22),px(60))
        if (glass) setMargins(px(18),px(14),px(18),px(14))
    })
    fun line(key: String, raw: String?) {
        // An empty selection is still editable after a pause between deleting and typing.
        val value = if (editing == key) raw.orEmpty() else raw?.takeIf(String::isNotBlank) ?: return
        val heading = key == "names" || key == "title"
        val shown = if (editing != key && ((key == "date" && kind == "hero") || (key == "deadline" && kind == "rsvp")))
            runCatching { java.time.LocalDate.parse(value).planDate() }.getOrDefault(value) else value
        val label = text(shown, if (heading) 38 else 21, if (heading) 720 else 450, heading, INK)
        label.setPadding(px(5), px(5), px(5), px(5))
        applyStudioText(label, ink, content, key, heading, device)
        if (compact && template == "bujor") {
            if (key == "names") {
                editingTitle(label,design,content)
                // Fit a single long name on the small paper sample without
                // changing the saved typography or shrinking a multi-line title.
                if (compactPaper && editing == null && select == null && shown.none { it.isWhitespace() }) {
                    val available = width - 2 * (width * 6 / 100) - stack.paddingLeft - stack.paddingRight -
                        label.paddingLeft - label.paddingRight
                    val measured = label.paint.measureText(shown)
                    if (available > 0 && measured > available) {
                        label.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,
                            label.textSize * (available * .97f / measured).coerceAtLeast(.78f))
                    }
                }
            }
            if (style?.planString("textColor") == null && hue == 0 &&
                ink.studioInk("text", INK) == model.getString("text").studioColor() &&
                surface == model.getString("surface").studioColor()) {
                label.setTextColor(when (key) {
                    "names", "eyebrow" -> 0xff840f0e.toInt()
                    "date", "venue" -> 0xff231b26.toInt()
                    else -> label.currentTextColor
                })
            }
            if (key in setOf("date","venue","eyebrow") && editing != key) {
                if (key == "date") label.text = runCatching { java.time.LocalDate.parse(value).planDate() }.getOrDefault(value)
                label.isAllCaps = true
                val format = content.textFormat(key,device)
                label.typeface = android.graphics.Typeface.create(studioTitleFace(design.studioFont()),android.graphics.Typeface.BOLD)
                if (!format.has("letterSpacing")) label.letterSpacing = if (key == "eyebrow") .23f else .17f
                if (!format.has("fontSize")) label.setTextSize(
                    android.util.TypedValue.COMPLEX_UNIT_PX,px(19)*activity.resources.configuration.fontScale)
                if (key == "eyebrow") label.setPadding(px(4),px(1),px(4),px(17))
                if (key == "date") label.setPadding(px(4),px(38),px(4),px(10))
                if (key != "venue" && label.gravity and Gravity.HORIZONTAL_GRAVITY_MASK == Gravity.CENTER_HORIZONTAL)
                    label.paperRules(this, key == "date")
            }
        }
        if (editing == key) {
            label.tag = key
            if (compact) {
                val bujorNames = template == "bujor" && key == "names"
                val verticalInset = if (bujorNames) px(5) else px(9)
                val shift = if (bujorNames) px(3) else 0
                // Allow wrapping before enlarged italic text touches the selection handles.
                val side = if (bujorNames && activity.resources.configuration.fontScale <= 1f) px(8) else px(11)
                label.setPadding(side,verticalInset-shift,side,verticalInset+shift)
            }
            label.background = if (compact) selectionOutline() else android.graphics.drawable.GradientDrawable().apply {
                setStroke(maxOf(px(2), 1), label.currentTextColor)
                cornerRadius = px(6).toFloat()
            }
        }
        if (select != null) {
            label.minimumHeight = minTouch
            label.gravity = label.gravity or Gravity.CENTER_VERTICAL
            label.setOnClickListener { select(key) }
        }
        stack.addView(label, -1, -2)
    }
    val guest = activity as? InviteActivity
    if (kind == "divider") {
        studioSeparator(stack, content, ink, device, editing, select)
        return frame
    }
    if (kind == "video") {
        line("title", content.planString("title"))
        videoSection(stack, content, studio, (width - stack.paddingLeft - stack.paddingRight).coerceAtLeast(px(64)),
            interactive = select == null && editing == null && !thumbnail)
        line("caption", content.planString("caption"))
        return frame
    }
    if (kind == "artwork" || kind == "media_text") {
        val after = kind == "media_text" && content.planString("mediaPosition") == "right"
        fun image() = blockImage(stack, content, studio, width - stack.paddingLeft - stack.paddingRight, device)
        if (kind == "media_text" && !after) image()
        line("title", content.planString("title"))
        if (kind == "artwork") {
            image()
            line("caption", content.planString("caption"))
        } else {
            line("body", content.planString("body"))
            line("buttonLabel", content.planString("buttonLabel"))
            if (after) image()
        }
        return frame
    }
    if (guestCover != null) {
        stack.addView(text(guestCover.title,23,680, explicitColor = readableStudioInk(surface,
            ink.studioInk("accent", PLUM))).apply {
            isAccessibilityHeading = true
            gravity = Gravity.CENTER
            setPadding(px(8),0,px(8),px(26))
        }, -1, -2)
    }
    for (key in listOf("eyebrow","names","title","date","hour","venue","subtitle","body","details",
        "text","message","description","quote","name","phone","deadline","ornament","label","caption","buttonLabel")) {
        if (guestCover != null && key == "buttonLabel") continue
        if (guest != null && kind == "rsvp" && key == "buttonLabel") {
            if (guestRsvp && !content.textFormat(key, device).optBoolean("hidden")) {
                val caption = content.planString(key) ?: "Confirmă prezența"
                stack.addView(action(caption) { guest.showRsvp() }.apply { setSingleLine(false) }, -1, -2)
            }
            continue
        }
        if (guest != null && key == "buttonLabel" && kind in setOf("registry","custom") &&
            content.planString("url") != null) continue
        if (kind == "countdown" && key == "date" && select == null) {
            val date = content.planString(key)
            if (date != null) stack.addView(countdownView(date, ink, content, device), -1, -2)
        } else line(key, content.planString(key))
    }
    if (guest != null && guestCover?.rsvp == true) {
        stack.addView(action("Confirmă prezența") { guest.showRsvp() },
            LinearLayout.LayoutParams(-1,-2).apply { topMargin = px(38) })
    }
    fun hidden(field: String) = content.textFormat(field, device).optBoolean("hidden")
    if (kind == "contact" && !hidden("phone") || kind in setOf("registry","custom") && !hidden("buttonLabel"))
        guest?.sectionAction(stack,kind,content)
    if (kind == "dress_code") dressSwatches(stack, content, studioTextInk(ink, content))
    val rows = content.optJSONArray("items")
    if (kind == "gallery") {
        photoGallery(stack,content,ink,studio,width - stack.paddingLeft - stack.paddingRight,device,select)
        return frame
    }
    if (rows != null) for (j in 0 until rows.length()) {
        val row = rows.optJSONObject(j) ?: continue
        if (kind == "schedule" && select == null && editing == null && width >= px(310) &&
            activity.resources.configuration.fontScale <= 1.3f && style?.planString("align") in listOf(null,"center") &&
            listOf("time","title","detail").all { content.textFormat("items.$j.$it",device).length() == 0 } &&
            row.planString("time") != null && row.planString("title") != null) {
            val foreground = readableStudioInk(surface, studioTextInk(ink, content))
            val accent = readableStudioInk(surface, ink.studioInk("accent", PLUM), 3.0)
            val moment = LinearLayout(activity).apply {
                gravity = Gravity.TOP
                setPadding(px(4),px(12),px(4),px(12))
            }
            moment.addView(text(studioMomentTime(row.getString("time")), 22, 710, explicitColor = foreground).apply {
                gravity = Gravity.END
                setPadding(0,0,px(14),0)
            }, -2, -2)
            moment.addView(android.view.View(activity).apply {
                setBackgroundColor(accent)
                importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }, maxOf(1,px(2)), -1)
            val description = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(px(14),0,0,0)
                addView(text(row.getString("title"),22,680,explicitColor = foreground).apply {
                    gravity = Gravity.START
                },-1,-2)
                row.planString("detail")?.let { place ->
                    addView(text(place,20,460,explicitColor = foreground).apply {
                        gravity = Gravity.START
                    },-1,-2)
                }
            }
            moment.addView(description, LinearLayout.LayoutParams(0,-2,1f))
            stack.addView(moment,-1,-2)
            continue
        }
        val question = row.planString("question")
        val answer = row.planString("answer")
        if (kind == "faq" && guest != null && question != null && answer != null) {
            if (hidden("items.$j.question")) continue
            if (hidden("items.$j.answer")) {
                line("items.$j.question", question)
                continue
            }
            val reply = text(answer, 21, 450).apply {
                applyStudioText(this, ink, content, "items.$j.answer", false, device)
                visibility = android.view.View.GONE
                setPadding(px(8), px(12), px(8), px(18))
                accessibilityLiveRegion = android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE
            }
            val toggle = action(question, false) {
                reply.visibility = if (reply.isShown) android.view.View.GONE else android.view.View.VISIBLE
            }.apply { setSingleLine(false) }
            stack.addView(toggle, -1, -2)
            stack.addView(reply, -1, -2)
            continue
        }
        for (field in listOf("time","title","name","address","question","answer","caption","detail")) {
            val value = row.planString(field) ?: continue
            line("items.$j.$field", if (kind == "schedule" && field == "time") studioMomentTime(value) else value)
        }
        if (kind == "locations" && !hidden("items.$j.address") || kind == "accommodation" && !hidden("items.$j.name"))
            guest?.sectionAction(stack,kind,row)
    }
    return frame
}

private fun EntryUi.countdownView(date: String, design: JSONObject, content: JSONObject, device: String): LinearLayout {
    val group = LinearLayout(activity).apply {
        gravity = Gravity.CENTER
        isFocusable = true
        importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_YES
    }
    val showHours = content.optBoolean("showHours", true)
    val zone = content.timerZone()
    if (content.textFormat("date", device).optBoolean("hidden")) {
        group.visibility = android.view.View.GONE
        return group
    }
    if (showHours && activity.resources.configuration.fontScale > 1.4f) group.orientation = LinearLayout.VERTICAL
    val cells = List(if (showHours) 4 else 1) {
        text("", 20, 600).apply {
            applyStudioText(this, design, content, "date", false, device)
            gravity = Gravity.CENTER
            importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
            if (group.orientation == LinearLayout.VERTICAL) group.addView(this, -1, -2)
            else group.addView(this, LinearLayout.LayoutParams(0, -2, 1f))
        }
    }
    fun render(): Boolean {
        val remaining = studioCountdown(date, zone = zone)
        if (remaining.first().first == "N/A") {
            val label = "Data sau fusul orar nu sunt disponibile."
            group.contentDescription = label
            group.removeAllViews()
            group.addView(text(label, 21), -1, -2)
            return false
        }
        val parts = remaining.take(cells.size)
        parts.forEachIndexed { index, (value, label) ->
            cells[index].text = if (!showHours || group.orientation == LinearLayout.VERTICAL) "$value $label" else "$value\n$label"
        }
        group.contentDescription = parts.joinToString(", ") { (value, label) -> "$value $label" }
        return remaining.any { (value, _) -> (value.toLongOrNull() ?: 0L) > 0L }
    }
    val tick = object : Runnable {
        override fun run() {
            if (!group.isAttachedToWindow) return
            if (!group.isShown || render()) group.postDelayed(this, 1000L)
        }
    }
    if (render()) group.addOnAttachStateChangeListener(object : android.view.View.OnAttachStateChangeListener {
        override fun onViewAttachedToWindow(view: android.view.View) { view.post(tick) }
        override fun onViewDetachedFromWindow(view: android.view.View) { view.removeCallbacks(tick) }
    })
    return group
}

// Keep rules outside the text even when the heading wraps or the font is enlarged.
private fun android.widget.TextView.paperRules(ui: EntryUi, above: Boolean) {
    val label = this
    background = object : android.graphics.drawable.Drawable() {
        private val pen = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
            color = if (above) 0xffae3420.toInt() else label.currentTextColor
            strokeWidth = ui.unit * 1.5f
            alpha = if (above) 90 else 200
        }
        override fun draw(canvas: android.graphics.Canvas) {
            val layout = label.layout ?: return
            val mid = bounds.exactCenterX()
            if (above) {
                val y = label.paddingTop * .35f
                canvas.drawLine(mid * .58f, y, mid * 1.42f, y, pen)
            } else if (layout.lineCount == 1) {
                val inner = mid - layout.getLineWidth(0) / 2 - ui.px(14)
                val edge = ui.px(14).toFloat()
                if (inner <= edge) return
                val y = label.paddingTop + layout.height * .5f
                canvas.drawLine(edge, y, inner, y, pen)
                canvas.drawLine(bounds.width() - inner, y, bounds.width() - edge, y, pen)
            }
        }
        override fun setAlpha(alpha: Int) { pen.alpha = alpha }
        override fun setColorFilter(filter: android.graphics.ColorFilter?) { pen.colorFilter = filter }
        @Deprecated("Deprecated in Android")
        override fun getOpacity() = android.graphics.PixelFormat.TRANSLUCENT
    }
}
