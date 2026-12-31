package ro.sarbato.mobile

import android.text.InputType
import android.view.Gravity
import android.widget.LinearLayout
import android.widget.ImageButton
import android.view.View
import android.widget.SeekBar
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

internal fun Studio.layers(index: Int) {
    if (!canWrite) return flow.restricted()
    OrnamentEditor(this, index).show()
}

private enum class LayerTab(val label: String) {
    ADD("Ornamente"), MOVE("Poziție"), STACK("Straturi")
}

private class OrnamentEditor(private val studio: Studio, private val index: Int) {
    private val flow = studio.flow
    private val section = studio.sections.getJSONObject(index)
    private var content = section.getJSONObject("content")
    private var layers = content.optJSONArray("decorations") ?: JSONArray()
    private val accent = studio.settings.studioInk("accent", PLUM)
    private val selected get() = layers.orderedLayers().find { it.optString("id") == selectedId }
    private var selectedId: String? = layers.orderedLayers().lastOrNull { it.showsOnPhone() }?.planString("id")
    private var mode = if (selectedId != null) LayerTab.MOVE else LayerTab.ADD
    private var surface: DecorationSurface? = null
    private var panelStart = 0
    private val devices = linkedMapOf("mobile" to "Telefon", "tablet" to "Tabletă", "desktop" to "Calculator")
    private var device = "mobile"

    private data class History(val data: String, val selection: String?, val tab: LayerTab, val format: String)
    private val history = java.util.ArrayDeque<History>()
    private val undone = java.util.ArrayDeque<History>()
    private var undo: ImageButton? = null
    private var redo: View? = null

    private fun change(action: () -> Unit) {
        val before = content.toString()
        studio.edit(action)
        if (before == content.toString()) return
        if (history.size >= 12) history.removeFirst()
        history.addLast(History(before, selectedId, mode, device))
        undone.clear()
        redo?.visibility = View.GONE
        undo?.isEnabled = true
        undo?.alpha = 1f
    }

    private fun restore(redoChange: Boolean) {
        val source = if (redoChange) undone else history
        val destination = if (redoChange) history else undone
        val previous = source.pollLast() ?: return
        destination.addLast(History(content.toString(), selectedId, mode, device))
        studio.edit {
            content = JSONObject(previous.data)
            section.put("content", content)
            layers = content.optJSONArray("decorations") ?: JSONArray()
        }
        selectedId = previous.selection
        mode = previous.tab
        device = previous.format
        if (selected == null && mode == LayerTab.MOVE) mode = LayerTab.ADD
        show()
    }

    private fun done() {
        val finish = flow.button("Gata") { studio.sectionEditor(index) }
        if (mode == LayerTab.MOVE) {
            (finish.layoutParams as LinearLayout.LayoutParams).topMargin = flow.ui.px(3)
        }
    }

    private fun redrawStack() {
        val scroll = flow.ui.scroll
        val offset = scroll.scrollY
        show()
        val frame = flow.ui.content.getChildAt(panelStart - 1)
        scroll.post { if (frame.isAttachedToWindow) scroll.scrollTo(0, offset) }
    }

    fun show(): Unit = with(flow) {
        beginPage("Invitația mea") { studio.sectionEditor(index) }
        // Studio.edit already checkpointed each completed gesture. Never persist an in-flight pose.
        saveStudioInput = { studio.canWrite && activity.fileSelection == null }
        val header = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        fun icon(image: Int, label: String, action: () -> Unit): ImageButton {
            val control = ImageButton(activity).apply {
                contentDescription = label
                setImageResource(image)
                setColorFilter(ui.brandColor)
                setBackgroundColor(android.graphics.Color.TRANSPARENT)
                ui.fitIcon(this, 36)
                setOnClickListener { action() }
            }
            header.addView(control, ui.minTouch, ui.minTouch)
            return control
        }
        icon(R.drawable.back, "Înapoi") { back() }
        if (activity.resources.configuration.fontScale <= 1.12f) header.addView(View(activity), ui.minTouch, 1)
        header.addView(ui.text("Invitația mea", 30, 770, true).apply {
            isAccessibilityHeading = true
        }, LinearLayout.LayoutParams(0,-2,1f))
        undo = icon(R.drawable.studio_undo, "Anulează modificarea") { restore(false) }.apply {
            isEnabled = history.isNotEmpty()
            alpha = if (isEnabled) 1f else .38f
        }
        icon(R.drawable.studio_play, "Previzualizează") {
            studio.preview(studio.draft, ::show, device = device)
        }.apply {
            background = ui.box(ui.brandColor, radius = 14)
            setColorFilter(ui.paper)
        }
        ui.add(header,ui.px(464),top = ui.px(12))
        // Reserve room for both 48 dp sliders and the completion action.
        val width = ui.px(420)
        val frame = ui.invitationSection(section, studio.settings, width, studio, editing = "__ornament", device = device)
        frame.contentDescription = "Suprafață ornamente"
        frame.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
        surface = if (content.hidesOrnaments(device)) null else DecorationSurface(
            ui, frame, layers, accent, studio, device = device,
            select = { id ->
                selectedId = id
                mode = LayerTab.MOVE
                panel()
            },
            commit = { current, value ->
                change {
                    for (key in listOf("x", "y", "scale", "rotation")) {
                        if (value.has(key) && current.optDouble(key) != value.optDouble(key)) current.put(key, value.get(key))
                    }
                }
            })
        ui.add(frame, width, top = ui.px(14))
        panelStart = ui.content.childCount
        panel()
    }

    private fun panel(): Unit = with(flow) {
        ui.content.removeViews(panelStart, ui.content.childCount - panelStart)
        surface?.highlight(if (mode == LayerTab.MOVE) selectedId else null)
        val tabs = LinearLayout(activity)
        if (activity.resources.configuration.fontScale > 1.2f) tabs.orientation = LinearLayout.VERTICAL
        LayerTab.entries.forEach { tab ->
            val item = ui.action(tab.label, primary = mode == tab) {
                mode = tab
                panel()
            }
            ui.style(item, 22, 650, true, PLUM)
            item.isSelected = mode == tab
            item.setPadding(ui.px(4),0,ui.px(4),0)
            item.background = if (item.isSelected) ui.box(ui.directoryTint, radius = 16) else null
            item.minHeight = ui.minTouch
            item.minimumHeight = ui.minTouch
            val lp = if (tabs.orientation == LinearLayout.VERTICAL) LinearLayout.LayoutParams(-1, -2)
            else LinearLayout.LayoutParams(0, -2, 1f)
            if (tabs.childCount > 0) {
                if (tabs.orientation == LinearLayout.VERTICAL) lp.topMargin = ui.px(6) else lp.marginStart = ui.px(6)
            }
            tabs.addView(item, lp)
        }
        add(tabs, if (mode == LayerTab.MOVE) 5 else 12)
        if (content.hidesOrnaments(device)) {
            text("Secțiunea ascunde ornamentele în acest format.")
            button("Arată pe ${devices.getValue(device).lowercase(planRo)}", false) {
                change { content.studioObject("artDirection").studioObject(device).put("hideDecorations", false) }
                show()
            }
        }
        when (mode) {
            LayerTab.ADD -> library()
            LayerTab.MOVE -> position()
            LayerTab.STACK -> stack()
        }
        redo = if (undone.isNotEmpty()) button("Refă modificarea",false) { restore(true) } else null
    }

    private fun library(): Unit = with(flow) {
        text("Ornamente · ${layers.length()} din 8", true)
        if (layers.length() >= 8) {
            text("Elimină un strat pentru a face loc unui ornament nou.")
            done()
            return@with
        }
        studio.ornamentLibrary(selected?.takeIf { it.planString("kind") == "image" }?.planString("label")) { name, mediaId -> create("image", name, mediaId = mediaId) }
        done()
        val choices = linkedMapOf("✿" to "Floare", "❦" to "Frunză", "✦" to "Stea", "❖" to "Romb")
        val row = LinearLayout(activity)
        choices.forEach { (glyph, name) ->
            val option = ui.action(glyph, false) { create("monogram", name, glyph) }
            option.contentDescription = "Adaugă ornamentul $name"
            ui.style(option, 38, 600, true, PLUM)
            option.minHeight = ui.controlHeight(84)
            row.addView(option, LinearLayout.LayoutParams(0, -2, 1f).apply {
                if (row.childCount > 0) marginStart = ui.px(9)
            })
        }
        add(row)
        button("Adaugă o monogramă", false) {
            val letters = (content.planString("names") ?: event.title)
                .split(Regex("[^\\p{L}]+")).filter { it.isNotBlank() }.take(2)
                .joinToString("") { it.take(1).uppercase(planRo) }
            create("monogram", "Monogramă", letters.ifBlank { "✦" })
        }
        button("Adaugă o formă", false) { create("shape", "Formă") }
        button("Adaugă o imagine", false) { create("image", "Imagine decorativă") }
    }

    private fun create(kind: String, name: String, glyph: String? = null, mediaId: String? = null) {
        if (layers.length() >= 8) return
        val id = "decor-" + UUID.randomUUID()
        val z = layers.maxOrnamentZ()
        val item = body("kind" to kind, "label" to name, "id" to id, "x" to 50,
            "y" to if (kind == "monogram") 24 else 50, "rotation" to 0, "opacity" to 100,
            "scale" to if (kind == "monogram") 100 else 70, "zIndex" to (z + 1).coerceIn(0, 60),
            "visibleOn" to JSONArray(listOf("desktop", "tablet", "mobile")))
        if (glyph != null) item.put("text", glyph)
        if (mediaId != null) item.put("mediaId", mediaId).put("url", "").put("y", 84)
        if (kind != "image") item.put("color", accent.studioHexCode())
        change { content.put("decorations", layers.put(item)) }
        selectedId = id
        mode = LayerTab.MOVE
        show()
        if (kind == "image" && mediaId == null) studio.layerPhoto(index, id)
    }

    private fun position(): Unit = with(flow) {
        val layer = selected
        if (layer == null) {
            text("Alege un strat sau adaugă un ornament.")
            done()
            return@with
        }
        val locked = layer.optBoolean("locked")
        val available = layer.showsOn(device) && !content.hidesOrnaments(device)
        if (locked || !available) text(layer.optString("label", "Ornament"), true)
        when {
            locked -> text("Poziție blocată.")
            !layer.showsOn(device) || content.hidesOrnaments(device) -> {
                text("Acest ornament nu este vizibil în acest format.")
                if (!content.hidesOrnaments(device)) button("Arată în acest format", false) {
                    change { layer.revealOrnament(device) }
                    show()
                }
            }
            else -> {
                alignment(layer)
                slider(layer, "scale", "Mărime", 25, 200, 100, "%")
                slider(layer, "rotation", "Rotire", -180, 180, 0, "°")
                done()
                text(layer.optString("label", "Ornament"), true)
                text("Trage ornamentul pentru a-l muta, un colț pentru a-i schimba mărimea și mânerul rotund pentru a-l roti. Cu două degete poți mări, micșora și roti. Cu suprafața selectată, Alt și săgețile mută ornamentul cu 1%.")
                slider(layer, "opacity", "Opacitate", 10, 100, 100, "%")
                button("Centrează în secțiune", false) {
                    change { layer.put("x", 50).put("y", 50) }
                    surface?.annotate(layer)
                    panel()
                }
            }
        }
        button(if (locked) "Deblochează poziția" else "Blochează poziția", false) {
            change { layer.put("locked", !locked) }
            panel()
        }
        if (locked || !available) done()
        button("Editează valorile și vizibilitatea", false) { editLayer(layer) }
        if (layers.length() < 8 && (layer.optString("kind") != "image" || layer.planString("mediaId") != null))
            button("Duplică ornamentul", false) {
                val copy = layer.studioCopy().put("id", "decor-" + UUID.randomUUID())
                    .put("label", layer.optString("label").take(72) + " · copie")
                    .put("locked", false).put("zIndex", (layers.maxOrnamentZ() + 1).coerceAtMost(60))
                for (key in listOf("x", "y")) {
                    val origin = layer.optInt(key, 50)
                    copy.put(key, (origin + if (origin > 88) -7 else 7).coerceIn(4, 96))
                }
                change { layers.put(copy) }
                selectedId = copy.getString("id")
                show()
            }
        if (layer.optString("kind") == "image" && !locked) button("Alege fotografia", false) {
            studio.layerPhoto(index, layer.getString("id"))
        }
    }

    private fun alignment(layer: JSONObject): Unit = with(flow) {
        val row = LinearLayout(activity).apply { isBaselineAligned = false }
        val values = listOf("x" to 10, "x" to 50, "x" to 90, "y" to 10, "y" to 90)
        val titles = listOf("Stânga", "Centru pe orizontală", "Dreapta", "Sus", "Jos")
        fun refreshAlignment() {
            values.forEachIndexed { index, (axis, value) ->
                val item = row.getChildAt(index)
                item.isSelected = layer.optInt(axis, 50) == value
                item.background = if (item.isSelected) ui.box(ui.directoryTint, radius = 14)
                    else ui.box(ui.paper,ui.directoryTint,14)
            }
        }
        listOf("←", "↔", "→", "↑", "↓").forEachIndexed { index, glyph ->
            val item = ui.action(glyph, false) {
                if (!layer.optBoolean("locked")) {
                    change { layer.put(values[index].first, values[index].second) }
                    surface?.annotate(layer)
                    refreshAlignment()
                }
            }
            ui.glyph(item, 25)
            item.contentDescription = titles[index]
            item.minWidth = 0
            item.minimumWidth = 0
            item.setPadding(0,0,0,0)
            item.minHeight = ui.minTouch
            item.minimumHeight = ui.minTouch
            if (index < 3) {
                val res = listOf(R.drawable.studio_align_left,R.drawable.studio_align_center,R.drawable.studio_align_right)[index]
                val icon = requireNotNull(activity.getDrawable(res)).mutate()
                icon.setTint(ui.brandColor)
                icon.setBounds(0, 0, ui.iconPx(33), ui.iconPx(33))
                item.text = ""
                item.setCompoundDrawables(null,icon,null,null)
                item.setPadding(0, (ui.minTouch-ui.iconPx(33)).coerceAtLeast(0)/2, 0, 0)
            }
            row.addView(item, LinearLayout.LayoutParams(0, ui.minTouch, 1f).apply {
                if (index > 0) marginStart = ui.px(6)
            })
        }
        refreshAlignment()
        add(row, 2)
    }

    @android.annotation.SuppressLint("ClickableViewAccessibility")
    private fun slider(layer: JSONObject, key: String, title: String, low: Int, high: Int,
                       fallback: Int, suffix: String): Unit = with(flow) {
        val initial = layer.optInt(key, fallback).coerceIn(low, high)
        val caption = ui.text("$title · $initial$suffix", 21, 650).apply { gravity = Gravity.START }
        add(caption, 1)
        val slider = SeekBar(activity).apply {
            min = low
            max = high
            progress = initial
            minimumHeight = ui.minTouch
            contentDescription = title
            stateDescription = "$initial$suffix"
            progressTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
            thumbTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
            keyProgressIncrement = 1
        }
        var sliding = false
        var cancelled = false
        slider.setOnTouchListener { _, event ->
            cancelled = event.actionMasked == android.view.MotionEvent.ACTION_CANCEL
            false
        }
        fun save() {
            if (layer.optBoolean("locked")) return
            change { layer.put(key, slider.progress) }
            surface?.annotate(layer)
        }
        slider.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(view: SeekBar, value: Int, user: Boolean) {
                if (!user) return
                caption.text = "$title · $value$suffix"
                view.stateDescription = "$value$suffix"
                if (sliding) surface?.annotate(layer.studioCopy().put(key, value))
                else save() // keyboard or accessibility increment
            }
            override fun onStartTrackingTouch(view: SeekBar) { sliding = true }
            override fun onStopTrackingTouch(view: SeekBar) {
                sliding = false
                if (!cancelled) return save()
                val value = layer.optInt(key, fallback).coerceIn(low,high)
                view.progress = value
                view.stateDescription = "$value$suffix"
                caption.text = "$title · $value$suffix"
                surface?.annotate(layer)
            }
        })
        ui.add(slider, ui.px(444), ui.minTouch, ui.px(2))
    }

    private fun stack(): Unit = with(flow) {
        text("Straturi · din față spre fundal", true)
        val ordered = layers.orderedLayers().reversed()
        if (ordered.isEmpty()) text("Nu ai adăugat ornamente în această secțiune.")
        ordered.forEachIndexed { i, layer ->
            val name = layer.planString("label") ?: "Ornament"
            val visible = layer.showsOn(device) && !content.hidesOrnaments(device)
            val locked = layer.optBoolean("locked")
            val wide = activity.resources.configuration.fontScale <= 1.15f
            val inline = wide && ui.px(444) - ui.minTouch * 5 - ui.gap(78) >= ui.fontPx(24) * 5
            val status = (if (visible) "Vizibil" else "Ascuns în acest format") +
                if (locked) " · Blocat" else " · Selectează"
            val entry = card(name, if (inline) "" else status) {
                selectedId = layer.getString("id")
                mode = LayerTab.MOVE
                panel()
                ui.scroll.scrollTo(0, 0)
            }
            val labels = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
            while (entry.childCount > 0) {
                val label = entry.getChildAt(0)
                entry.removeView(label)
                labels.addView(label, -1, -2)
            }
            entry.orientation = LinearLayout.HORIZONTAL
            entry.gravity = Gravity.CENTER_VERTICAL
            entry.setPadding(ui.gap(8),ui.gap(4),ui.gap(4),ui.gap(4))
            if (inline) entry.stateDescription = status
            val image = layer.planString("mediaId")
            val miniature = if (image != null && layer.planString("kind") == "image")
                StudioPhotoView(studio, image) else ui.text(layer.planString("text") ?: "○", 25, 690, true)
            miniature.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            miniature.background = ui.box(ui.directoryTint, radius = 9)
            miniature.clipToOutline = true
            miniature.alpha = if (visible) 1f else .42f
            if (wide) entry.addView(miniature, ui.gap(56), ui.gap(56))
            entry.addView(labels, LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(10) })
            val row = LinearLayout(activity)
            fun tool(glyph: String, description: String, allowed: Boolean = true, icon: String? = null, run: () -> Unit) {
                val control = ui.action(glyph, false, click = run)
                ui.glyph(control, 25)
                control.contentDescription = "$description · $name"
                control.isEnabled = allowed
                if (!allowed) control.alpha = .4f
                control.minWidth = 0
                control.minimumWidth = 0
                control.setPadding(0,0,0,0)
                control.minHeight = ui.minTouch
                control.minimumHeight = ui.minTouch
                if (icon != null) {
                    val symbol = ui.setupIcon(icon, 33)
                    control.text = ""
                    control.setCompoundDrawables(null, symbol, null, null)
                    control.setPadding(0, (ui.minTouch - symbol.bounds.height()) / 2, 0, 0)
                }
                if (inline || wide && entry.childCount < 4) {
                    control.background = null
                    entry.addView(control, ui.minTouch, ui.minTouch)
                } else row.addView(control, LinearLayout.LayoutParams(0, ui.minTouch, 1f).apply {
                    if (row.childCount > 0) marginStart = ui.px(6)
                })
            }
            val hidden = !layer.showsOn(device)
            tool("", if (hidden) "Arată" else "Ascunde", !content.hidesOrnaments(device),
                if (visible) "show" else "hide") {
                change { if (hidden) layer.revealOrnament(device) else layer.put("hidden", true) }
                redrawStack()
            }
            tool(if (locked) "🔒" else "🔓", if (locked) "Deblochează" else "Blochează") {
                change { layer.put("locked", !locked) }
                panel()
            }
            tool("↑", "Mută înainte", !locked && i > 0) { reorder(layer, i - 1) }
            tool("↓", "Mută înapoi", !locked && i < ordered.lastIndex) { reorder(layer, i + 1) }
            tool("✎", "Editează") { editLayer(layer) }
            if (row.childCount > 0) add(row, 6)
        }
        done()
        val formats = LinearLayout(activity)
        for ((key, label) in devices) {
            val option = ui.action(label, device == key) { device = key; redrawStack() }
            option.isSelected = key == device
            ui.style(option, 18, 650, false, if (device == key) PAPER else PLUM)
            option.setPadding(0, ui.px(8), 0, ui.px(8))
            formats.addView(option, LinearLayout.LayoutParams(0, -2, 1f).apply {
                if (formats.childCount > 0) marginStart = ui.px(5)
            })
        }
        add(formats)
        if (device != "mobile") text("Verifici straturile pentru acest format. Pentru dimensiuni, deschide previzualizarea.")
        if (!content.hidesOrnaments(device) && layers.length() > 0) button("Ascunde ornamentele în acest format", false) {
            change { content.studioObject("artDirection").studioObject(device).put("hideDecorations", true) }
            redrawStack()
        }
        studio.textLayerPanel(content, device, ::redrawStack, ::change)
        card("Fundal", "Fotografie și fundalul secțiunii") { studio.media(index) }
    }

    private fun reorder(layer: JSONObject, position: Int) {
        if (layer.optBoolean("locked")) return
        change { layers.moveOrnament(layer, position) }
        if (mode == LayerTab.STACK) redrawStack() else show()
    }

    private fun editLayer(layer: JSONObject): Unit = with(flow) {
        sectionPage("Ornament", ::show)
        saveStudioInput = { studio.canWrite }
        val label = input("Etichetă", layer.optString("label"), limit = 80)
        val kind = layer.optString("kind")
        val monogram = if (kind == "monogram") input("Text", layer.planString("text").orEmpty(), limit = 32) else null
        val color = if (kind in setOf("monogram", "shape"))
            studio.colorInput("Culoare", layer.planString("color") ?: "#FFFFFF") else null
        val locked = check("Blochează poziția", layer.optBoolean("locked"))
        val hidden = check("Ascunde", layer.optBoolean("hidden"))
        val values = listOf("x" to "Orizontal (%)", "y" to "Vertical (%)", "scale" to "Dimensiune (%)",
            "rotation" to "Rotire în grade", "opacity" to "Opacitate (%)", "zIndex" to "Ordine strat")
        val ranges = listOf(4..96, 4..96, 25..200, -180..180, 10..100, 0..60)
        val initial = listOf(50, 50, 100, 0, 100, (0 until layers.length()).indexOfFirst { layers.opt(it) === layer } + 1)
        val fields = values.mapIndexed { pos, (key, title) ->
            input(title, layer.optInt(key, initial[pos]).coerceIn(ranges[pos]).toString(),
                InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_SIGNED, 4)
        }
        val original = layer.optJSONArray("visibleOn")
        val toggles = devices
            .mapValues { (id, name) -> check(name, original == null || original.length() == 0 ||
                (0 until original.length()).any { original.optString(it) == id }) }
        val originallyVisible = toggles.filterValues { it.isChecked }.keys
        val initialValues = fields.map { it.text.toString() }
        var positionEditable = !locked.isChecked
        fun toggle() {
            if (!locked.isChecked) positionEditable = true
            fields.forEachIndexed { i, view -> view.isEnabled = i == 4 || !locked.isChecked }
        }
        toggle()
        locked.setOnCheckedChangeListener { _, _ -> toggle() }
        button("Aplică") {
            val visible = toggles.filterValues { it.isChecked }.keys.toList()
            if (visible.isEmpty()) return@button message("Alege cel puțin un dispozitiv.")
            val name = label.text.toString().trim()
            if (name.isBlank()) {
                label.error = "Introdu o etichetă."
                return@button
            }
            val next = layer.studioCopy()
            for ((pos, field) in fields.withIndex()) {
                if (field.text.toString() == initialValues[pos] || (!positionEditable && pos != 4)) continue
                val n = field.text.toString().toIntOrNull()
                if (n == null || n !in ranges[pos]) {
                    if (!field.isEnabled) locked.isChecked = false
                    field.error = "Alege o valoare între ${ranges[pos].first} și ${ranges[pos].last}."
                    field.requestFocus()
                    return@button
                }
                next.put(values[pos].first, n)
            }
            if (color != null && !color.clean().equals(layer.planString("color") ?: "#FFFFFF", ignoreCase = true))
                next.put("color", color.studioHexInput() ?: return@button)
            if (monogram != null) next.put("text", monogram.requiredText(1) ?: return@button)
            next.put("label", name)
            if (locked.isChecked != layer.optBoolean("locked")) next.put("locked", locked.isChecked)
            if (hidden.isChecked != layer.optBoolean("hidden")) next.put("hidden", hidden.isChecked)
            if (visible.toSet() != originallyVisible) next.put("visibleOn", JSONArray(visible))
            change { next.keys().forEach { key -> layer.put(key, next.get(key)) } }
            show()
        }
        if (!layer.optBoolean("locked")) {
            button("Adu în față", false) { reorder(layer, 0) }
            button("Trimite în spate", false) { reorder(layer, layers.orderedLayers().lastIndex) }
            button("Elimină ornamentul", false) {
                confirm("Elimini ornamentul?", layer.optString("label"), "Elimină") {
                    val pos = (0 until layers.length()).firstOrNull { layers.opt(it) === layer }
                    if (pos != null) change { layers.remove(pos) }
                    selectedId = layers.orderedLayers().lastOrNull()?.planString("id")
                    show()
                }
            }
        }
    }
}
