package ro.sarbato.mobile

import android.graphics.Color
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import org.json.JSONArray
import org.json.JSONObject

private data class DecorPhoto(val id: String, val label: String)
private data class StudioPalette(val title: String, val values: List<String>, val accent: String, val surface: String,
                                 val ink: String, val photo: DecorPhoto? = null, val concept: String? = null)

private fun studioPalette(title: String, values: List<String>, theme: JSONObject? = null): StudioPalette? {
    if (values.isEmpty()) return null
    val accent = theme?.planString("accent")?.takeIf(studioHex::matches) ?: values.first()
    val light = values.maxBy { Color.luminance(Color.parseColor(it)) }
    val dark = values.minBy { Color.luminance(Color.parseColor(it)) }
    val surface = theme?.planString("surface")?.takeIf(studioHex::matches)
        ?: if (light == dark && Color.luminance(Color.parseColor(light)) < .55f) "#FFF9FF" else light
    val preferred = theme?.planString("text")?.takeIf(studioHex::matches) ?: dark
    val ink = readableStudioInk(Color.parseColor(surface), Color.parseColor(preferred)).studioHexCode()
    return StudioPalette(title, values, accent, surface, ink)
}

internal fun Studio.palettes() {
    if (!canWrite) return
    val workspace = event.id
    val route = flow.path("/creative-state")
    flow.request(call = {
        val result = fetch(route) as JSONObject
        require(result.planId("workspaceId") == workspace)
        val rows = result.planItems("palette")
        val colors = rows.mapNotNull { it.planString("hex")?.uppercase() }.filter(studioHex::matches).distinct()
        val photo = result.planItems("boards").firstNotNullOfOrNull { board ->
            board.planItems().firstNotNullOfOrNull { item ->
                val id = runCatching { item.planId("mediaId") }.getOrNull()
                id?.let { DecorPhoto(it,item.planString("label") ?: board.getString("name")) }
            }
        }
        studioPalette("Din decor",colors)?.copy(photo=photo,concept=result.planString("conceptTitle"))
    }, failure = {
        if (it is ApiError && it.status == 403) flow.restricted()
        else availablePalettes(null, failed = true)
    }) { if (flow.event.id == workspace) availablePalettes(it) }
}

private fun Studio.paletteCover(snapshot: JSONObject,cardWidth: Int): FrameLayout {
    val ui = flow.ui
    val visible = snapshot.getJSONObject("document").planItems("sections").filter { it.optBoolean("visible",true) }
    val hero = visible.firstOrNull { it.studioKind() == "hero" }
    val label = hero?.getJSONObject("content")?.planString("names") ?: visible.firstOrNull()?.planString("title")
    return FrameLayout(flow.activity).apply {
        background = ui.box(PAPER,radius=14)
        clipToOutline = true
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
        contentDescription = if (hero == null) label ?: "Nicio secțiune vizibilă"
            else "Coperta invitației · " + (label ?: event.title)
        if (visible.isNotEmpty()) addView(coverSample(snapshot,cardWidth,compactPaper=true),-1,-2)
        else addView(ui.text("Nicio secțiune vizibilă",22),-1,ui.px(78))
    }
}

private fun WorkspaceFlow.paletteChips(palette: StudioPalette, choose: (String) -> Unit) {
    val strip = LinearLayout(activity).apply { gravity = Gravity.CENTER }
    val margin = ui.px(when (palette.values.size) { 4 -> 12; 3 -> 8; else -> 5 })
    val cell = ui.px(444) / palette.values.size.coerceIn(1, 6)
    val edge = maxOf(ui.minTouch, minOf(ui.px(82), cell - margin * 2))
    for (hex in palette.values) {
        val tone = Color.parseColor(hex)
        val selected = hex.equals(palette.accent,true)
        val tile = android.widget.ImageButton(activity).apply {
            isFocusable = true
            isSelected = selected
            contentDescription = "Alege culoarea $hex"
            val ink = readableStudioInk(tone,ui.brandColor)
            background = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.OVAL
                setColor(tone)
                setStroke(maxOf(1,ui.px(if (selected) 3 else 1)),if (selected) ink else ui.directoryRule)
            }
            if (selected) setImageDrawable(ui.setupIcon("tick",36,ink))
            ui.fitIcon(this, 36, edge)
            setOnClickListener { choose(hex) }
        }
        strip.addView(tile,LinearLayout.LayoutParams(edge,edge).apply {
            setMargins(margin,0,margin,0)
        })
    }
    add(HorizontalScrollView(activity).apply {
        isFillViewport = true
        addView(strip,-2,-2)
    },13)
}

private fun Studio.availablePalettes(decor: StudioPalette?, failed: Boolean = false) {
    val model = current?.design
    val source = settings.optJSONObject("editorStyle")
    val active = source?.optJSONArray("palette")?.hexValues().orEmpty()
    val own = studioPalette("Din schiță", active, source)
    val template = studioPalette(current?.name ?: "Din model", model?.optJSONArray("palette")?.hexValues().orEmpty(), model)
    with(flow) {
        sectionPage("Palete", { editor() })
        val photo = decor?.photo
        if (photo != null) {
            val image = StudioPhotoView(this@availablePalettes,photo.id).apply {
                contentDescription = "Din decor · " + photo.label
                background = ui.box(ui.directoryTint,radius=14)
                clipToOutline = true
            }
            ui.add(image,ui.px(462),minOf(ui.px(455),ui.height*44/100),ui.px(12))
        } else {
            // A locally sampled photograph is never uploaded. Use only a real saved board
            // reference or the current invitation artwork, without associating a stock photo.
            val size = minOf(304,(ui.height*.29f/ui.unit).toInt())
            ui.add(paletteCover(draft.studioCopy(),size),ui.px(size),top=ui.px(12))
        }
        fun option(palette: StudioPalette) {
            val heading = if (palette === template) "Din model" else palette.title
            add(ui.text(heading,32,760,true).apply {
                gravity = Gravity.START
                isAccessibilityHeading = true
            },17)
            paletteChips(palette) { accent ->
                tryPalette(palette.copy(accent = accent), { availablePalettes(decor, failed) })
            }
            palette.concept?.let { add(ui.text(it,21,610),8) }
            if (palette === template && palette.title != heading) add(ui.text(palette.title,21,610),8)
            button("Încearcă paleta · ${palette.title}",palette === decor || decor == null && palette === template) {
                tryPalette(palette, { availablePalettes(decor, failed) })
            }
        }
        if (decor != null) option(decor)
        else if (failed) {
            text("Nu am putut citi paleta evenimentului.")
            button("Reîncarcă paleta din decor", false) { palettes() }
        } else text("Nu ai salvat culori în Inspirație și decor.")
        if (template != null) {
            directoryDivider()
            option(template)
        }
        if (own != null && own.values != template?.values) {
            directoryDivider()
            option(own)
        }
        if (own == null && template == null && decor == null) button("Alege un model", false) { catalog() }
        else text("Alege o paletă sau atinge o culoare pentru a o folosi ca accent.")
    }
}

private data class PaletteSelection(
    val coverOnly: Boolean, val background: Boolean = true, val text: Boolean = true,
    val ornaments: Boolean = true, val accent: Boolean = true
)

private fun Studio.tryPalette(
    palette: StudioPalette, back: () -> Unit,
    selection: PaletteSelection = PaletteSelection((0 until sections.length()).any { sections.getJSONObject(it).optString("type") == "hero" })
) {
    val cover = (0 until sections.length()).firstOrNull { sections.getJSONObject(it).optString("type") == "hero" }
    with(flow) {
        beginPage("Aplică paleta",back)
        val bar = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        fun icon(res: Int,label: String,draw: Boolean = false,go: () -> Unit) {
            bar.addView(ImageButton(activity).apply {
                contentDescription = label
                setImageResource(res)
                setColorFilter(if (draw) ui.paper else ui.brandColor)
                background = if (draw) ui.box(PLUM,radius=13) else null
                ui.fitIcon(this, 36)
                setOnClickListener { go() }
            },ui.minTouch,ui.minTouch)
        }
        icon(R.drawable.back,"Înapoi la palete",go=back)
        if (activity.resources.configuration.fontScale <= 1.12f) bar.addView(View(activity),ui.minTouch,1)
        bar.addView(ui.text("Invitația mea",32,760,true).apply { isAccessibilityHeading = true },
            LinearLayout.LayoutParams(0,-2,1f))
        icon(R.drawable.studio_undo,"Resetează opțiunile paletei") { tryPalette(palette,back) }
        lateinit var inspect: () -> Unit
        icon(R.drawable.studio_play,"Previzualizează invitația",true) { inspect() }
        ui.add(bar,ui.px(460),top=ui.px(12))
        val paper = FrameLayout(activity)
        val size = minOf(418,(ui.height*.40f/ui.unit).toInt())
        ui.add(paper,ui.px(size),top=ui.px(17))
        ui.add(View(activity).apply { background = ui.box(ui.directoryRule,radius=8) },ui.px(55),ui.px(6),ui.px(23))
        add(ui.text("Aplică paleta",33,770,true).apply {
            isAccessibilityHeading = true
            gravity = Gravity.START
        },12)
        val scope = RadioGroup(activity).apply {
            orientation = LinearLayout.VERTICAL
            contentDescription = "Unde aplici culorile?"
        }
        fun radio(label: String): RadioButton {
            val control = RadioButton(activity).apply {
                id = View.generateViewId()
                text = label
                ui.style(this,22,510,false,INK)
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                setPadding(ui.px(13),ui.gap(8),ui.px(8),ui.gap(8))
                minHeight = ui.controlHeight(60)
                buttonTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
            }
            scope.addView(control,RadioGroup.LayoutParams(-1,-2).apply { topMargin = ui.px(10) })
            return control
        }
        val only = radio("Doar coperta")
        val all = radio("Toată invitația")
        if (cover == null) {
            only.visibility = View.GONE
            text("Nu există o secțiune de copertă. Paleta se aplică întregii invitații.")
        }
        ui.add(scope,ui.px(456),top=ui.gap(15))
        scope.check(if (cover != null && selection.coverOnly) only.id else all.id)
        lateinit var applySelection: () -> Unit
        ui.add(formButton("Aplică",true) { applySelection() },ui.px(462),top=ui.gap(28))
        add(ui.action("Renunță",false,link=true) { editor() },6)
        directoryDivider()
        text(palette.title,true)
        text("Fundal ${palette.surface} · Text ${palette.ink} · Accent ${palette.accent}")
        val background = check("Fundal uniform", selection.background)
        val textColor = check("Culoarea textului", selection.text)
        val ornaments = check("Ornamente neblocate", selection.ornaments)
        val accent = check("Accentul și paleta documentului", selection.accent)
        text("Păstrăm textele și imaginile. Fundalul uniform înlocuiește fundalul grafic. Nuanța textului se ajustează dacă nu are suficient contrast.")
        fun selected() = PaletteSelection(only.isChecked,background.isChecked,textColor.isChecked,
            ornaments.isChecked,accent.isChecked)
        fun redraw() {
            for (choice in listOf(only,all)) {
                choice.background = if (choice.isChecked) ui.box(ui.directoryTint,radius=15)
                    else ui.box(PAPER,ui.directoryRule,15)
            }
            accent.isEnabled = all.isChecked
            val candidate = paletteDraft(palette,selected(),cover)
            paper.removeAllViews()
            paper.addView(paletteCover(candidate,size),-1,-2)
        }
        scope.setOnCheckedChangeListener { _,_ -> redraw() }
        for (box in listOf(background,textColor,ornaments,accent)) box.setOnCheckedChangeListener { _,_ -> redraw() }
        redraw()
        fun candidate(): JSONObject? {
            val result = paletteDraft(palette, selected(), cover)
            if (result.toString() == draft.toString()) {
                message("Selecția nu schimbă schița. Verifică elementele bifate.")
                return null
            }
            return result
        }
        inspect = {
            val previous = selected()
            preview(paletteDraft(palette,previous,cover), { tryPalette(palette,back,previous) })
        }
        button("Previzualizează",false) { inspect() }
        applySelection = savePalette@ {
            val result = candidate() ?: return@savePalette
            edit {
                draft.put("settings", result.getJSONObject("settings"))
                draft.put("document", result.getJSONObject("document"))
            }
            editor()
        }
    }
}

private fun Studio.paletteDraft(palette: StudioPalette, selection: PaletteSelection, cover: Int?): JSONObject {
    val result = draft.studioCopy()
    val next = result.getJSONObject("settings")
    val items = result.getJSONObject("document").getJSONArray("sections")
    for (i in 0 until items.length()) {
        if (selection.coverOnly && i != cover) continue
        val content = items.getJSONObject(i).getJSONObject("content")
        if (selection.background || selection.text) {
            val style = content.studioObject("sectionStyle")
            val oldSurface = flow.ui.studioSurface(settings, content)
            val surface = if (selection.background) Color.parseColor(palette.surface) else oldSurface
            val current = style.optString("textColor").studioColor(settings.studioInk("text", INK))
            val preferred = if (selection.text) Color.parseColor(palette.ink) else current
            // Adding a custom paper to an illustrated cover would remove its artwork,
            // even if its color matched. A text-only edit leaves the original paper intact.
            if (selection.background || style.planString("tone") in setOf("soft","dark","accent")) {
                style.put("tone","custom")
                style.put("backgroundColor",surface.studioHexCode())
            }
            if (selection.background) style.put("backgroundMode","solid")
            style.put("textColor", readableStudioInk(surface, preferred).studioHexCode())
        }
        if (selection.ornaments) {
            val layers = content.optJSONArray("decorations") ?: continue
            for (j in 0 until layers.length()) {
                val layer = layers.optJSONObject(j) ?: continue
                if (!layer.optBoolean("locked") && layer.optString("kind") in setOf("monogram", "shape"))
                    layer.put("color", palette.accent)
            }
        }
    }
    if (!selection.coverOnly && (selection.accent || selection.text || selection.background)) {
        val colors = next.studioObject("colors")
        val design = next.studioObject("editorStyle")
        fun change(key: String, value: String) {
            colors.put(key, value)
            design.put(key, value)
        }
        if (selection.background) {
            change("background", palette.surface)
            change("surface", palette.surface)
        }
        if (selection.text) change("text", palette.ink)
        if (selection.accent) {
            change("accent", palette.accent)
            design.put("palette", JSONArray((listOf(palette.accent) + palette.values).distinct().take(12)))
        }
    }
    return result
}
