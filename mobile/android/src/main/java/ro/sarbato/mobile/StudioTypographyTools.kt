package ro.sarbato.mobile

import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.text.Editable
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView
import org.json.JSONObject

internal fun EditText.typographyWatch(changed: () -> Unit) {
    addTextChangedListener(object : TextWatcher {
        override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
        override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
        override fun afterTextChanged(s: Editable?) = changed()
    })
}

private fun SeekBar.typographySlider(changed: (Int) -> Unit) {
    setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
        override fun onProgressChanged(view: SeekBar, progress: Int, fromUser: Boolean) {
            if (fromUser) changed(progress)
        }
        override fun onStartTrackingTouch(view: SeekBar) = Unit
        override fun onStopTrackingTouch(view: SeekBar) = Unit
    })
}

// The inspector has less vertical space than the full invitation editor.
// Scale the optical enlargement uniformly so changing the size by one step stays proportional.
private fun EntryUi.inspectorTitle(label: TextView, settings: JSONObject, format: JSONObject) {
    if (settings.optString("template") != "bujor" || settings.studioFont() == "sans" ||
        format.has("fontFamily")) return
    val size = label.textSize * .82f
    label.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, size)
    if (!format.has("lineHeight")) label.setLineSpacing(-size * .11f, 1f)
}

internal fun EntryUi.inspectorPaper(paper: FrameLayout, width: Int, settings: JSONObject, content: JSONObject,
                                    device: String = "mobile", interactive: Boolean = false) {
    if (paper !is IllustratedEditorFrame || settings.optString("template") != "bujor") return
    paper.minimumHeight = width * (if (interactive) 123 else 112) / 100
    val title = paper.findViewWithTag<TextView>("names") ?: return
    inspectorTitle(title, settings, content.textFormat("names", device))
    val stack = title.parent as? LinearLayout ?: return
    val rawDate = content.planString("date") ?: return
    val date = runCatching { java.time.LocalDate.parse(rawDate).planDate() }.getOrDefault(rawDate)
    // Keep the floral header and hem clear. Take space out of the gap above the date.
    for (i in 0 until stack.childCount) {
        val line = stack.getChildAt(i) as? TextView ?: continue
        if (line !== title && line.text.toString() == date && line.paddingTop > px(16)) {
            line.setPadding(line.paddingLeft, px(16), line.paddingRight, px(6))
        }
    }
}

internal fun WorkspaceFlow.typeSizeControls(editor: EditText, inherited: Int) {
    var index = ui.content.indexOfChild(editor)
    ui.content.removeView(editor)
    val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val caption = ui.content.getChildAt(index - 1) as? TextView
    val inline = caption != null && caption.labelFor == editor.id &&
        activity.resources.configuration.fontScale <= 1.1f && ui.px(444) >= 7 * ui.minTouch
    if (inline && caption != null) {
        ui.content.removeView(caption)
        index--
        row.addView(caption, LinearLayout.LayoutParams(ui.px(154), -2).apply { marginEnd = ui.px(6) })
    }
    fun step(delta: Int, symbol: String, description: String) {
        val button = ui.action(symbol, false) {
            val current = editor.clean().toIntOrNull()?.coerceIn(8,160) ?: inherited.coerceIn(8,160)
            val next = (current + delta).coerceIn(8,160)
            editor.setText(next.toString())
            editor.setSelection(editor.length())
        }.apply {
            ui.glyph(this, 25)
            contentDescription = description
            minimumWidth = 0
            minWidth = 0
            setPadding(0,0,0,0)
        }
        row.addView(button, maxOf(ui.px(66), ui.minTouch), ui.minTouch)
    }
    step(-1, "−", "Micșorează textul")
    editor.accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    editor.gravity = Gravity.CENTER
    row.addView(editor, LinearLayout.LayoutParams(0,-2,1f).apply {
        marginStart = ui.px(if (inline) 6 else 12)
        marginEnd = marginStart
    })
    step(1, "+", "Mărește textul")
    ui.content.addView(row,index,LinearLayout.LayoutParams(ui.px(444),-2).apply { topMargin = ui.gap(12) })
}

internal fun WorkspaceFlow.typeTracking(editor: EditText, inherited: Double) {
    val seek = SeekBar(activity).apply {
        contentDescription = "Spațiu între litere, în pixeli"
        max = 280
        minimumHeight = ui.minTouch
        typographySlider { value ->
            val tracking = (value - 80) / 10.0
            editor.setText(tracking.toString().replace('.', ','))
            editor.setSelection(editor.length())
        }
    }
    fun refresh() {
        val value = editor.clean().replace(',','.').toDoubleOrNull() ?: inherited
        seek.progress = ((value + 8.0) * 10).toInt().coerceIn(0,280)
        seek.contentDescription = "Spațiu între litere · $value px"
    }
    refresh()
    editor.typographyWatch(::refresh)
    if (activity.resources.configuration.fontScale <= 1.15f && ui.px(444) >= 5 * ui.minTouch) {
        ui.content.removeView(editor)
        val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        row.addView(seek, LinearLayout.LayoutParams(0, ui.minTouch, 1f))
        row.addView(editor, LinearLayout.LayoutParams(ui.px(164), -2).apply { marginStart = ui.px(8) })
        add(row, 4)
    } else ui.add(seek, ui.px(444), ui.minTouch, ui.px(3))
}

internal fun WorkspaceFlow.typePalette(field: EditText, palette: List<String>) {
    val colors = (palette + listOf("#58161E", "#861C1F", "#DA5744", "#C35323", "#C59634", "#576431",
        "#19533C", "#66856F", "#307D84", "#18345D", "#8E325F", "#251629")).distinct().take(12)
    val choices = mutableMapOf<String, View>()
    val columns = minOf(6, (ui.px(444) / ui.minTouch).coerceAtLeast(1))
    colors.chunked(columns).forEach { group ->
        val row = LinearLayout(activity).apply { gravity = Gravity.CENTER }
        group.forEach { color ->
            val choice = View(activity).apply {
                contentDescription = "Alege culoarea $color"
                isFocusable = true
                setOnClickListener {
                    field.setText(color)
                    field.setSelection(color.length)
                    field.error = null
                }
            }
            choices[color] = choice
            row.addView(choice, LinearLayout.LayoutParams(0, ui.minTouch, 1f))
        }
        add(row, 6)
    }
    text("Personalizată", true)
    val hue = SeekBar(activity).apply {
        max = 359
        contentDescription = "Nuanța textului"
        minimumHeight = ui.minTouch
        progressDrawable = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
            intArrayOf(Color.RED, Color.YELLOW, Color.GREEN, Color.CYAN, Color.BLUE, Color.MAGENTA, Color.RED)).apply {
            cornerRadius = ui.px(16).toFloat()
        }
        typographySlider { angle ->
            val hsv = FloatArray(3)
            Color.colorToHSV(field.clean().studioColor(), hsv)
            hsv[0] = angle.toFloat()
            if (hsv[1] < .05f) hsv[1] = .8f
            if (hsv[2] < .05f) hsv[2] = .65f
            field.setText(Color.HSVToColor(hsv).studioHexCode())
            field.setSelection(field.length())
        }
    }
    ui.add(hue, ui.px(444), ui.minTouch, ui.px(4))
    val index = ui.content.indexOfChild(field)
    val caption = requireNotNull(ui.content.getChildAt(index - 1))
    ui.content.removeView(field)
    ui.content.removeView(caption)
    add(caption, 6)
    val result = View(activity).apply { importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO }
    val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    line.addView(field, LinearLayout.LayoutParams(0,-2,1f))
    line.addView(result, LinearLayout.LayoutParams(ui.px(65),ui.minTouch).apply { marginStart = ui.px(15) })
    add(line, 4)
    field.accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    fun sync() {
        val value = field.clean().uppercase()
        result.background = ui.box(value.studioColor(ui.paper), ui.brandColor, 14)
        choices.forEach { (code, view) ->
            view.isSelected = code == value
            val circle = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(Color.parseColor(code))
                setStroke(if (view.isSelected) ui.px(5) else maxOf(1, ui.px(1)), if (view.isSelected) ui.brandColor else ui.directoryTint)
            }
            val count = (view.parent as LinearLayout).childCount
            val diameter = minOf(ui.px(53), ui.minTouch)
            val gap = maxOf(0, (ui.px(444) / count - diameter) / 2)
            val vertical = (ui.minTouch - diameter) / 2
            view.background = android.graphics.drawable.InsetDrawable(circle, gap, vertical, gap, vertical)
        }
        if (studioHex.matches(value)) {
            val hsv = FloatArray(3)
            Color.colorToHSV(Color.parseColor(value), hsv)
            if (!hue.isPressed) hue.progress = hsv[0].toInt()
            hue.contentDescription = "Nuanță · ${hue.progress} grade"
        }
    }
    sync()
    field.typographyWatch(::sync)
}

internal fun WorkspaceFlow.typePreview(value: String, key: String, settings: JSONObject,
                                      content: JSONObject, device: String,
                                      section: JSONObject, studio: Studio): () -> Unit {
    val width = ui.px(420)
    val cover = if (section.studioKind() == "hero" && !key.startsWith("items.")) {
        ui.invitationSection(section.studioCopy().put("content", content), settings, width,
            studio, editing = key, device = device).also {
            ui.inspectorPaper(it, width, settings, content, device)
            ui.renderDecorations(it, content, settings.studioInk("accent", PLUM), studio, device)
        }
    } else null
    val selected = cover?.findViewWithTag<android.widget.TextView>(key)
    val parent = selected?.parent as? LinearLayout
    val frame = android.widget.FrameLayout(activity).apply {
        background = ui.box(ui.studioSurface(settings,content), ui.directoryTint, 17)
        setPadding(ui.px(16), ui.px(18), ui.px(16), ui.px(18))
        minimumHeight = ui.px(128)
    }
    if (cover != null && selected != null && parent != null) {
        val anchor = parent.indexOfChild(selected)
        parent.removeView(selected)
        frame.minimumHeight = ui.minTouch
        frame.foreground = selected.background
        frame.background = null
        frame.setPadding(selected.paddingLeft, selected.paddingTop, selected.paddingRight, selected.paddingBottom)
        parent.addView(frame,anchor,LinearLayout.LayoutParams(-1,-2))
        ui.add(cover, width, top = ui.gap(6))
    } else add(frame, 12)
    fun redraw() {
        val heading = key == "names" || key == "title"
        val sample = ui.text(value, if (heading) 38 else 21, if (heading) 720 else 450, heading)
        ui.applyStudioText(sample, settings, content, key, heading, device)
        if (cover is IllustratedEditorFrame && key == "names") {
            val effective = content.textFormat(key, device)
            val proof = JSONObject().put("textStyles", JSONObject().put(key, JSONObject().put("all", effective)))
            ui.editingTitle(sample, settings, proof)
            ui.inspectorTitle(sample, settings, effective)
        }
        // Keep the text in reach when adjusting offsets. The invitation preview shows the true displacement.
        sample.translationX = 0f
        sample.translationY = 0f
        sample.breakStrategy = android.text.Layout.BREAK_STRATEGY_BALANCED
        sample.includeFontPadding = true
        if (sample.visibility == View.GONE) {
            sample.visibility = View.VISIBLE
            sample.alpha = .55f
        }
        frame.removeAllViews()
        val placement = sample.gravity and Gravity.RELATIVE_HORIZONTAL_GRAVITY_MASK
        frame.addView(sample, android.widget.FrameLayout.LayoutParams(-1,-2,placement or Gravity.CENTER_VERTICAL))
    }
    redraw()
    return ::redraw
}

// Reuse the rendered paper during hue drags. Do not fetch a photograph on every slider tick.
internal fun WorkspaceFlow.typeColorPreview(section: JSONObject, settings: JSONObject, studio: Studio,
                                           key: String?, value: String): (Int, Int?) -> Unit {
    val width = ui.px(420)
    val holder = android.widget.FrameLayout(activity)
    ui.add(holder, width, top = ui.gap(6))
    val content = section.getJSONObject("content")
    val hero = section.studioKind() == "hero" && key != null && !key.startsWith("items.")
    val paper = if (hero) ui.invitationSection(section, settings, width, studio, editing = key) else null
    val selected = if (key == null) null else paper?.findViewWithTag<android.widget.TextView>(key)
    val labels = selected?.parent as? LinearLayout
    if (paper != null && labels != null) {
        ui.inspectorPaper(paper, width, settings, content)
        ui.renderDecorations(paper, content, settings.studioInk("accent", PLUM), studio)
        holder.addView(paper, -1, -2)
    }
    val sample = ui.text(value, 38, 650, true).apply {
        if (key != null) ui.applyStudioText(this, settings, content, key, key == "names" || key == "title")
        translationX = 0f
        translationY = 0f
        visibility = View.VISIBLE
        includeFontPadding = true
        minHeight = ui.px(160)
        setPadding(ui.px(18),ui.px(25),ui.px(18),ui.px(25))
    }
    holder.addView(sample, android.widget.FrameLayout.LayoutParams(-1, -2, Gravity.CENTER))
    return { ink, solid ->
        val showPaper = solid == null && labels != null
        paper?.visibility = if (showPaper) View.VISIBLE else View.INVISIBLE
        sample.visibility = if (showPaper) View.GONE else View.VISIBLE
        holder.setBackgroundColor(solid ?: Color.TRANSPARENT)
        if (showPaper) {
            for (i in 0 until labels.childCount) {
                (labels.getChildAt(i) as? android.widget.TextView)?.setTextColor(ink)
            }
        } else {
            sample.setTextColor(ink)
            val style = content.optJSONObject("sectionStyle")
            val start = solid ?: ui.studioSurface(settings, content)
            val end = if (solid == null && style?.optString("backgroundMode") == "gradient")
                style.optString("gradientTo").studioColor(start) else start
            sample.background = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(start, end)).apply {
                cornerRadius = ui.px(18).toFloat()
            }
        }
    }
}
