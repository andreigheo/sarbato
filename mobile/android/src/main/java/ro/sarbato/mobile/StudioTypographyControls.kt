package ro.sarbato.mobile

import android.graphics.Color
import android.graphics.Typeface
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject

internal fun JSONArray.hexValues() = List(length()) { optString(it).uppercase() }.filter(studioHex::matches).distinct()

internal fun WorkspaceFlow.studioSwatches(colors: List<String>, choose: (String) -> Unit) {
    val row = LinearLayout(activity)
    colors.forEach { color ->
        val tile = View(activity).apply {
            isFocusable = true
            contentDescription = "Alege culoarea $color"
            background = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.OVAL
                setColor(Color.parseColor(color))
                setStroke(maxOf(ui.px(2),1), ui.brandColor)
            }
            setOnClickListener { choose(color) }
        }
        row.addView(tile, LinearLayout.LayoutParams(ui.minTouch, ui.minTouch).apply { marginEnd = ui.px(10) })
    }
    add(HorizontalScrollView(activity).apply { addView(row) })
}

internal fun Studio.colorInput(label: String, initial: String): EditText {
    val field = flow.input(label, initial, limit = 7)
    val palette = settings.optJSONObject("editorStyle")?.optJSONArray("palette")
        ?: current?.design?.optJSONArray("palette")
    val options = palette?.hexValues().orEmpty() + listOf("#861C1F", "#DA5744", "#C59634",
        "#576431", "#19533C", "#307D84", "#18345D", "#8E325F", "#251629", "#FFF8EE", "#FFFFFF")
    flow.studioSwatches(options.distinct()) { field.setText(it); field.setSelection(it.length); field.error = null }
    return field
}

internal fun EditText.studioHexInput(): String? {
    val value = clean().uppercase()
    if (studioHex.matches(value)) return value
    error = "Folosește formatul #RRGGBB."
    requestFocus()
    return null
}

private val typographyKeys = (studioFields - listOf("url", "coverImage", "alt")) +
    mapOf("text" to "Text", "message" to "Mesaj", "description" to "Descriere")

private data class StudioLine(val key: String, val label: String, val value: String)

private fun JSONObject.studioLines(): List<StudioLine> = buildList {
    fun collect(item: JSONObject, index: Int?) {
        for ((key, name) in typographyKeys) {
            val value = item.planString(key) ?: continue
            add(if (index == null) StudioLine(key, name, value) else
                StudioLine("items.$index.$key", "Elementul ${index+1} · $name", value))
        }
    }
    collect(this@studioLines, null)
    val items = optJSONArray("items") ?: return@buildList
    for (i in 0 until items.length()) items.optJSONObject(i)?.let { collect(it, i) }
}

internal fun Studio.typography(index: Int) {
    if (!canWrite || index !in 0 until sections.length()) return
    StudioTextInspector(this, index).show()
}

private class StudioTextInspector(val studio: Studio, val index: Int) {
    val snapshot = studio.draft.studioCopy()
    val section = snapshot.getJSONObject("document").getJSONArray("sections").getJSONObject(index)
    val content = section.getJSONObject("content")
    val settings = snapshot.getJSONObject("settings")
    val lines = content.studioLines()
    val flow get() = studio.flow
    val scopes = mapOf("all" to "Toate ecranele", "mobile" to "Telefon", "tablet" to "Tabletă", "desktop" to "Calculator")

    fun show() {
        with(flow) {
            sectionPage("Stil", { studio.editor() })
            val width = ui.px(424)
            val style = content.optJSONObject("sectionStyle")
            val selected = if (section.studioKind() == "hero" && settings.optString("template") == "bujor" &&
                style?.planString("backgroundMode") in listOf(null, "solid") &&
                style?.planString("tone") in listOf(null, "plain") && style?.planString("backgroundColor") == null &&
                content.planString("names") != null && content.planString("mediaId") == null) "names" else null
            val canvas = ui.invitationSection(section, settings, width, studio, editing = selected, compactPaper = true) { key ->
                lines.firstOrNull { it.key == key }?.let { format(it, "all") }
            }
            ui.inspectorPaper(canvas, width, settings, content, interactive = true)
            ui.renderDecorations(canvas, content, settings.studioInk("accent", PLUM), studio)
            ui.add(canvas, width, top = ui.px(12))
            fun applyStyle() {
                studio.edit {
                    studio.draft.put("settings", settings)
                    studio.sections.put(index, section)
                }
            }
            fun option(title: String, icon: Int, go: () -> Unit) {
                val control = formButton(title, false, go).apply {
                    isSingleLine = false
                    ui.style(this, 22, 560, false, INK)
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    setPadding(ui.px(10), ui.gap(7), ui.px(10), ui.gap(7))
                    val graphic = requireNotNull(activity.getDrawable(icon)).mutate()
                    graphic.setTint(ui.brandColor)
                    graphic.setBounds(0, 0, ui.iconPx(32), ui.iconPx(32))
                    setCompoundDrawablesRelative(graphic, null, null, null)
                    compoundDrawablePadding = ui.px(17)
                    minimumHeight = ui.minTouch
                    minHeight = ui.minTouch
                    background = android.graphics.drawable.RippleDrawable(
                        android.content.res.ColorStateList.valueOf(0x33481138), null, ui.box(ui.paper, radius = 12))
                }
                add(control, 0)
                ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) }, ui.px(444), maxOf(1, ui.px(1)))
            }
            option("Fontul titlurilor", R.drawable.studio_text) { font() }
            option("Culoarea textului și fundalul", R.drawable.studio_palette) { sectionColors() }
            option("Palete și culori din decor", R.drawable.studio_photo) { applyStyle(); studio.palettes() }
            option("Ornamente și straturi", R.drawable.studio_layers) { applyStyle(); studio.layers(index) }
            button("Aplică stilul") { applyStyle(); studio.editor() }
            text("Format", true)
            if (lines.isEmpty()) text("Adaugă text în secțiune pentru a-i modifica formatul.")
            for (line in lines) {
                val heading = line.key == "names" || line.key == "title"
                val sample = ui.text(line.value, if (heading) 38 else 21).apply {
                    setBackgroundColor(ui.studioSurface(settings, content))
                    setPadding(ui.px(16), ui.px(14), ui.px(16), ui.px(14))
                    maxLines = 4
                }
                ui.applyStudioText(sample, settings, content, line.key, heading)
                sample.translationX = 0f
                sample.translationY = 0f
                card(line.label, if (sample.visibility == View.GONE) "Ascuns pe telefon" else "Mărime, aliniere și spațiere") {
                    format(line, "all")
                }
                add(sample, 6)
            }
            button("Previzualizează", false) { studio.preview(snapshot, { show() }) }
            button("Renunță", false) { studio.editor() }
        }
    }

    private fun font() {
        with(flow) {
            sectionPage("Font", { show() })
            val sample = lines.firstOrNull { it.key in setOf("names", "title") }
            if (sample != null && section.studioKind() == "hero") {
                val width = ui.px(420)
                val canvas = ui.invitationSection(section, settings, width, studio, editing = sample.key)
                ui.inspectorPaper(canvas, width, settings, content)
                ui.renderDecorations(canvas, content, settings.studioInk("accent", PLUM), studio)
                ui.add(canvas, width, top = ui.gap(6))
            }
            text("Alegerea se aplică titlurilor din întreaga invitație.")
            for ((code, name) in mapOf("display" to "Fraunces", "sans" to "Inter")) {
                val face = ui.studioTitleFace(code)
                val selected = settings.studioFont() == code
                val row = LinearLayout(activity).apply {
                    gravity = Gravity.CENTER_VERTICAL
                    background = ui.box(if (selected) ui.directoryTint else ui.paper,
                        if (selected) ui.brandColor else ui.directoryTint, 16)
                    setPadding(ui.px(12),ui.gap(5),ui.px(12),ui.gap(5))
                }
                val glyph = ui.text("Aa", 57, 620).apply {
                    typeface = Typeface.create(face, 600, code == "display")
                    if (selected) setTextColor(ui.brandColor)
                    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
                }
                val words = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
                val label = ui.text(sample?.value ?: event.title, 26, 600).apply {
                    typeface = Typeface.create(face, 600, false)
                    gravity = Gravity.START
                    includeFontPadding = true
                    breakStrategy = android.text.Layout.BREAK_STRATEGY_HIGH_QUALITY
                }
                val choose = ui.action(name + if (selected) " · ales" else "", false) {
                    settings.studioObject("typography").put("heading", code)
                    settings.studioObject("editorStyle").put("headingFont", code)
                    show()
                }.apply {
                    isSelected = selected
                    background = null
                    ui.style(this, 21, 500, false, INK)
                    gravity = Gravity.CENTER_VERTICAL or Gravity.START
                    minHeight = ui.minTouch
                    minimumHeight = ui.minTouch
                    if (selected) setCompoundDrawables(null,null,ui.setupIcon("tick", 29),null)
                }
                words.addView(label,-1,-2)
                words.addView(choose,-1,-2)
                row.addView(glyph,ui.px(106),-2)
                row.addView(words, LinearLayout.LayoutParams(0,-2,1f))
                row.setOnClickListener { choose.performClick() }
                add(row, 10)
            }
            button("Gata") { show() }
        }
    }

    private fun format(line: StudioLine, scope: String, working: JSONObject = content.studioCopy()) {
        with(flow) {
            sectionPage("Format", { show() })
            val actual = working.textFormat(line.key, scope)
            val inherited = working.studioCopy().apply {
                optJSONObject("textStyles")?.optJSONObject(line.key)?.remove(scope)
            }.textFormat(line.key, scope)
            val entry = working.optJSONObject("textStyles")?.optJSONObject(line.key)
            val scoped = entry?.optJSONObject(scope)
            val preview = working.studioCopy()
            val redraw = typePreview(line.value, line.key, settings, preview, scope, section, studio)
            val screenPicker = button("Ecrane · ${scopes[scope]}", false) {}
            fun chooseScope() {
                selectOption("Alege ecranele", scopes.values.toList()) { i ->
                    format(line, scopes.keys.elementAt(i), working)
                }
            }
            fun finish() {
                val updated = working.optJSONObject("textStyles")
                if (updated == null) content.remove("textStyles") else content.put("textStyles", updated)
                show()
            }
            if (actual.optBoolean("locked")) {
                screenPicker.setOnClickListener { chooseScope() }
                text("Textul este blocat în acest format.")
                button("Deblochează textul") {
                    working.studioObject("textStyles").studioObject(line.key).studioObject(scope).put("locked", false)
                    format(line, scope, working)
                }
                return@with
            }
            val editors = linkedMapOf<String, Pair<EditText, ClosedFloatingPointRange<Double>>>()
            fun field(key: String, label: String, bounds: ClosedFloatingPointRange<Double>) {
                val number = (scoped?.opt(key) as? Number)?.let {
                    if (it.toDouble() == it.toLong().toDouble()) it.toLong().toString() else it.toString()
                }.orEmpty()
                val editor = input(label, number, limit = 10)
                editor.keyListener = android.text.method.DigitsKeyListener.getInstance("0123456789-.,")
                editor.setRawInputType(InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL or InputType.TYPE_NUMBER_FLAG_SIGNED)
                editor.hint = (inherited.opt(key) as? Number)?.toString() ?: "Din model"
                editors[key] = editor to bounds
            }
            field("fontSize", "Mărime · 8–160 px", 8.0..160.0)
            typeSizeControls(editors.getValue("fontSize").first, inherited.optInt("fontSize",
                if (line.key in setOf("title","names")) 38 else 21))
            val alignments = mapOf("" to "Din model", "left" to "Stânga", "center" to "Centru", "right" to "Dreapta")
            var align = scoped?.planString("align").orEmpty()
            val alignment = LinearLayout(activity).apply {
                if (resources.configuration.fontScale > 1.15f) orientation = LinearLayout.VERTICAL
            }
            val live = preview.studioObject("textStyles").studioObject(line.key).studioObject(scope)
            fun selectAlign(key: String) {
                align = key
                if (key.isBlank()) live.remove("align") else live.put("align",key)
                alignments.keys.forEachIndexed { index, code ->
                    val choice = alignment.getChildAt(index) as android.widget.Button
                    choice.isSelected = code == key
                    choice.background = if (choice.isSelected) ui.box(ui.directoryTint,ui.brandColor,14) else null
                }
                redraw()
            }
            val inheritedAlign = inherited.planString("align") ?: working.optJSONObject("sectionStyle")?.planString("align") ?: "center"
            val alignLabel = text("Aliniere", true)
            alignments.forEach { (key,title) ->
                val choice = ui.action(title, false) {
                    selectAlign(key)
                    alignLabel.stateDescription = alignments[key.ifEmpty { inheritedAlign }]
                }.apply {
                    ui.style(this, 19, 560, false, INK)
                    minHeight = ui.minTouch
                    minimumHeight = ui.minTouch
                    minWidth = 0
                    minimumWidth = 0
                }
                alignment.addView(choice, if (alignment.orientation == LinearLayout.VERTICAL)
                    LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
            }
            selectAlign(align)
            alignLabel.stateDescription = alignments[align.ifEmpty { inheritedAlign }]
            add(alignment, 5)
            field("letterSpacing", "Spațiu între litere · −8–20 px", -8.0..20.0)
            typeTracking(editors.getValue("letterSpacing").first, inherited.optDouble("letterSpacing", 0.0))
            val advancedStart = ui.content.childCount
            field("lineHeight", "Spațiu între rânduri · 0,7–2,5", 0.7..2.5)
            field("width", "Lățime · 30–100%", 30.0..100.0)
            field("offsetX", "Poziție orizontală · −240–240 px", -240.0..240.0)
            field("offsetY", "Poziție verticală · −200–200 px", -200.0..200.0)
            field("zIndex", "Ordinea stratului · 0–60", 0.0..60.0)
            editors.forEach { (key, pair) ->
                val (field, bounds) = pair
                field.typographyWatch {
                    val value = field.clean().replace(',', '.').toDoubleOrNull()
                    if (value != null && value in bounds) live.put(key,value) else live.remove(key)
                    redraw()
                }
            }
            text("Câmpurile goale păstrează valorile moștenite. Poziția se vede în previzualizarea invitației.")
            val locked = check("Blochează textul în acest format", false)
            val visible = check("Vizibil pe aceste ecrane", !actual.optBoolean("hidden"))
            val advanced = (advancedStart until ui.content.childCount).map { requireNotNull(ui.content.getChildAt(it)) }
            val details = button("Mai multe opțiuni", false) {}
            ui.content.removeView(details)
            ui.content.addView(details, advancedStart)
            fun expand(expanded: Boolean) {
                advanced.forEach { it.visibility = if (expanded) View.VISIBLE else View.GONE }
                details.text = if (expanded) "Ascunde opțiunile avansate" else "Mai multe opțiuni"
                details.stateDescription = if (expanded) "Extins" else "Restrâns"
                details.isSelected = expanded
            }
            details.setOnClickListener { expand(!details.isSelected) }
            expand(actual.optBoolean("hidden") || listOf("lineHeight","width","offsetX","offsetY","zIndex").any { scoped?.has(it) == true })
            fun commit(reset: Boolean): Boolean {
                val update = scoped?.studioCopy() ?: JSONObject()
                for ((key, pair) in editors) {
                    val (editor, bounds) = pair
                    val value = editor.clean().replace(',', '.')
                    if (reset || value.isBlank()) update.remove(key)
                    else {
                        val number = value.toDoubleOrNull()
                        if (number == null || number !in bounds || key in setOf("width", "fontSize", "zIndex", "offsetX", "offsetY") && number % 1 != 0.0) {
                            if (editor in advanced) expand(true)
                            editor.error = "Verifică valoarea și intervalul."
                            editor.requestFocus()
                            return false
                        }
                        if (number % 1.0 == 0.0) update.put(key, number.toInt()) else update.put(key, number)
                    }
                }
                if (reset || align.isEmpty()) update.remove("align") else update.put("align", align)
                if (reset) update.remove("locked")
                else if (locked.isChecked) update.put("locked", true)
                if (reset) update.remove("hidden")
                else if (visible.isChecked == actual.optBoolean("hidden")) update.put("hidden", !visible.isChecked)
                val styles = working.studioObject("textStyles")
                val target = styles.studioObject(line.key)
                if (update.length() == 0) target.remove(scope) else target.put(scope, update)
                if (target.length() == 0) styles.remove(line.key)
                if (styles.length() == 0) working.remove("textStyles")
                return true
            }
            screenPicker.setOnClickListener { if (commit(false)) chooseScope() }
            button("Gata") { if (commit(false)) finish() }
            button("Verifică formatul în invitație", false) {
                if (!commit(false)) return@button
                val proof = snapshot.studioCopy()
                proof.getJSONObject("document").getJSONArray("sections").getJSONObject(index)
                    .put("content", working.studioCopy())
                studio.preview(proof, { format(line, scope, working) },
                    device = if (scope == "all") "mobile" else scope)
            }
            button("Resetează acest format", false) { if (commit(true)) finish() }
        }
    }

    private fun sectionColors() {
        with(flow) {
            sectionPage("Culoarea textului", { show() })
            val style = content.optJSONObject("sectionStyle")
            val mode = style?.planString("backgroundMode")
            val original = ui.studioSurface(settings, content)
            val ink = ui.studioTextInk(settings, content)
            val initial = ink.studioHexCode()
            val focus = lines.firstOrNull { it.key in setOf("names","title") } ?: lines.firstOrNull()
            val primaryPhoto = section.studioKind() == "hero" && content.planString("mediaId") != null
            val proof = typeColorPreview(section, settings, studio, focus?.key, focus?.value ?: event.title)
            val color = input("Text", initial, limit = 7).apply { setSelectAllOnFocus(true) }
            val palette = settings.optJSONObject("editorStyle")?.optJSONArray("palette")?.hexValues()
                ?: studio.current?.design?.optJSONArray("palette")?.hexValues().orEmpty()
            typePalette(color, listOf(initial) + palette.take(3))
            val summary = text("")
            val help = text("")
            lateinit var applyColors: () -> Unit
            button("Gata") { applyColors() }
            val global = check("Culoare implicită pentru întreaga invitație")
            val graphic = mode == "gradient" || mode == "image"
            val uniform = if (graphic && !primaryPhoto) check("Înlocuiește fundalul grafic cu o culoare uniformă") else null
            val background = input("Fundal", original.studioHexCode(), limit = 7).apply { setSelectAllOnFocus(true) }
            fun preserve() = (primaryPhoto || uniform != null && !uniform.isChecked) && !global.isChecked
            fun fill() = when {
                global.isChecked -> settings.studioInk("surface", Color.WHITE)
                preserve() -> original
                else -> background.clean().studioColor(original)
            }
            fun end() = if (preserve() && mode == "gradient")
                style.optString("gradientTo").studioColor(original) else fill()
            fun contrast(value: Int) = minOf(studioContrast(value, fill()), studioContrast(value, end()))
            fun redraw() {
                if (uniform != null) uniform.isEnabled = !global.isChecked
                background.isEnabled = !global.isChecked && !preserve()
                val value = color.clean().studioColor(ink)
                val solid = !global.isChecked && !preserve() &&
                    (value != ink || fill() != original || uniform?.isChecked == true)
                val shown = if (global.isChecked) {
                    val design = settings.studioCopy()
                    design.studioObject("colors").put("text", value.studioHexCode())
                    ui.studioTextInk(design, content)
                } else value
                proof(shown, if (solid) fill() else null)
                summary.text = when {
                    !studioHex.matches(color.clean()) || background.isEnabled && !studioHex.matches(background.clean()) ->
                        "Folosește formatul #RRGGBB."
                    preserve() && (mode == "image" || primaryPhoto) -> "Verifică lizibilitatea pe fotografia din previzualizare."
                    else -> "Contrast · " + String.format(planRo, "%.2f", contrast(value)) +
                        if (contrast(value) < 4.5) " · insuficient" else " · bun"
                }
                help.text = when {
                    global.isChecked && shown != value -> "Această secțiune are culori proprii. Modifici culoarea implicită a celorlalte secțiuni."
                    global.isChecked -> "Păstrezi grafica și fundalurile. Secțiunile cu text personalizat își păstrează culoarea."
                    preserve() -> "Schimbi textul acestei secțiuni și păstrezi fundalul."
                    else -> "Culoarea locală folosește un fundal uniform. Pentru a păstra ilustrația, modifică textul implicit al invitației."
                }
                // Keep the scope warning next to confirmation whenever the selection changes.
                help.visibility = if (global.isChecked || preserve() || solid) View.VISIBLE else View.GONE
            }
            color.typographyWatch(::redraw)
            background.typographyWatch(::redraw)
            var localColor = initial
            var globalColor = settings.studioInk("text", INK).studioHexCode()
            global.setOnCheckedChangeListener { _, checked ->
                if (checked) localColor = color.clean() else globalColor = color.clean()
                color.setText(if (checked) globalColor else localColor)
                color.setSelection(color.length())
                color.error = null
                redraw()
            }
            uniform?.setOnCheckedChangeListener { _, _ -> redraw() }
            redraw()
            button("Ajustează contrastul", false) {
                if (preserve() && (mode == "image" || primaryPhoto))
                    return@button message("Contrastul variază pe fotografie. Verifică textul direct pe imagine.")
                val value = color.studioHexInput() ?: return@button
                val best = listOf(readableStudioInk(fill(), Color.parseColor(value)), Color.WHITE, Color.BLACK)
                    .firstOrNull { contrast(it) >= 4.5 }
                if (best == null) message("Alege un fundal cu nuanțe mai apropiate.")
                else color.setText(best.studioHexCode())
            }
            button("Restabilește culorile inițiale", false) {
                global.isChecked = false
                uniform?.isChecked = false
                globalColor = settings.studioInk("text", INK).studioHexCode()
                color.setText(initial)
                background.setText(original.studioHexCode())
                color.error = null
                background.error = null
                redraw()
            }
            applyColors = applySelection@ {
                val foreground = color.studioHexInput() ?: return@applySelection
                if (background.isEnabled && background.studioHexInput() == null) return@applySelection
                if (!(preserve() && (mode == "image" || primaryPhoto)) && contrast(Color.parseColor(foreground)) < 4.5) {
                    color.error = "Contrast insuficient. Alege o culoare mai deschisă sau mai închisă."
                    color.requestFocus()
                    return@applySelection
                }
                when {
                    global.isChecked -> {
                        settings.studioObject("colors").put("text", foreground)
                        settings.studioObject("editorStyle").put("text", foreground)
                    }
                    preserve() && foreground != initial -> {
                        val target = content.studioObject("sectionStyle").put("textColor", foreground)
                        if (primaryPhoto) target.put("backgroundMode", "image")
                    }
                    foreground != initial || fill() != original || uniform?.isChecked == true ->
                        content.studioObject("sectionStyle").put("tone", "custom").put("backgroundMode", "solid")
                            .put("textColor", foreground).put("backgroundColor", fill().studioHexCode())
                }
                show()
            }
        }
    }
}
