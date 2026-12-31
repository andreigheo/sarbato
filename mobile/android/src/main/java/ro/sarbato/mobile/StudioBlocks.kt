package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.SeekBar
import org.json.JSONObject

private fun WorkspaceFlow.blockSlider(label: String, initial: Int, low: Int, high: Int, unit: String,
                                      changed: (Int) -> Unit): SeekBar {
    val caption = text("$label · $initial $unit")
    val slider = SeekBar(activity).apply {
        min = low
        max = high
        progress = initial
        minimumHeight = ui.minTouch
        contentDescription = label
        setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onStartTrackingTouch(bar: SeekBar) = Unit
            override fun onStopTrackingTouch(bar: SeekBar) = Unit
            override fun onProgressChanged(bar: SeekBar, value: Int, user: Boolean) {
                caption.text = "$label · $value $unit"
                if (user) changed(value)
            }
        })
    }
    ui.add(slider, ui.px(444), ui.minTouch, ui.px(2))
    return slider
}

private fun JSONObject.blockCrop(device: String): StudioCrop {
    val local = optJSONObject("artDirection")?.optJSONObject(device)
    fun value(key: String) = (local?.optInt(key, optInt(key, 50)) ?: optInt(key, 50)).coerceIn(0, 100)
    return StudioCrop(value("focalX"), value("focalY"))
}

internal fun EntryUi.blockImage(stack: LinearLayout, content: JSONObject, studio: Studio?, available: Int, device: String) {
    val media = content.planString("mediaId")
    val alt = content.planString("alt")
    val guest = activity as? InviteActivity
    val position = content.blockCrop(device)
    val width = available.coerceAtLeast(px(64))
    val height = when {
        content.planString("blockKind") == "media_text" -> width * 5 / 4
        device == "mobile" -> width * 3 / 4
        else -> width * 9 / 16
    }
    when {
        media != null && studio != null -> {
            val view = StudioPhotoView(studio, media).apply {
                crop = position
                contentDescription = alt
                if (alt == null) importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }
            stack.addView(view, -1, height)
        }
        media != null && guest != null -> {
            guest.mediaPreview(stack, content, position, height)
        }
        content.planString("url") != null -> {
            // No third-party requests from the private editor or the ticket viewer.
            stack.addView(text(alt ?: "Imagine externă", 20, 560).apply {
                background = box(PAPER, radius = 12)
                setPadding(px(12), px(18), px(12), px(18))
                if (alt == null && guest != null) importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }, -1, -2)
        }
    }
}

internal fun Studio.pictureFields(kind: String, content: JSONObject, fields: Map<String, EditText>): () -> Boolean {
    val alt = fields.getValue("alt")
    val url = fields.getValue("url")
    val media = content.planString("mediaId")
    val decorative = flow.check("Imagine decorativă", alt.clean().isEmpty() && content.has("alt") &&
        (media != null || url.clean().isNotBlank()))
    decorative.setOnCheckedChangeListener { _, checked ->
        alt.isEnabled = !checked
        if (checked) alt.error = null
    }
    alt.isEnabled = !decorative.isChecked
    flow.text("Descrie imaginea pentru cititoarele de ecran sau marcheaz-o ca decorativă. Imaginile externe se verifică în pagina web.")
    var after = content.planString("mediaPosition") == "right"
    val ui = flow.ui
    val sample = LinearLayout(flow.activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        setBackgroundColor(ui.studioSurface(settings,content))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
    }
    val copy = ui.text("", 27, 530).apply {
        setPadding(ui.gap(8), ui.gap(10), ui.gap(8), ui.gap(10))
        setTextColor(readableStudioInk(ui.studioSurface(settings, content), settings.studioInk("text", INK)))
    }
    fun refresh() {
        copy.text = listOfNotNull(fields["title"]?.clean(), fields["body"]?.clean()).filter { it.isNotBlank() }.joinToString("\n")
        copy.visibility = if (copy.text.isEmpty()) View.GONE else View.VISIBLE
    }
    fields["title"]?.typographyWatch(::refresh)
    fields["body"]?.typographyWatch(::refresh)
    refresh()
    // Keep the published crop ratio while fitting both focal point controls
    // on short screens. A longer caption still takes as many lines as needed.
    val portrait = kind == "media_text"
    val previewWidth = minOf(ui.px(if (portrait) 234 else 274),
        flow.ui.height * (if (portrait) 23 else 29) / 100).coerceAtLeast(ui.px(164))
    ui.blockImage(sample, content, this, previewWidth, "mobile")
    val picture = sample.getChildAt(0) as? StudioPhotoView
    picture?.foreground = ui.box(android.graphics.Color.TRANSPARENT, ui.brandColor, 4)
    fun order() {
        sample.removeView(copy)
        sample.addView(copy, if (kind == "media_text" && !after) sample.childCount else 0,
            LinearLayout.LayoutParams(-1,-2))
    }
    order()
    ui.add(sample, previewWidth, top = ui.gap(18))
    if (kind == "media_text") {
        flow.text("Poziția imaginii", true)
        val row = LinearLayout(flow.activity)
        fun select(second: Boolean) {
            after = second
            for (i in 0 until row.childCount) {
                val option = row.getChildAt(i)
                option.isSelected = (i == 1) == after
                option.background = ui.box(if (option.isSelected) ui.directoryTint else ui.paper,
                    if (option.isSelected) ui.brandColor else ui.directoryTint, 12)
            }
            order()
        }
        listOf("Sus", "Jos").forEachIndexed { index, label ->
            val option = ui.action(label, false) { select(index == 1) }.apply {
                ui.style(this, 30, 620, false, PLUM)
                val icon = ui.inlineIcon(R.drawable.studio_photo, 54).apply { setTint(ui.ink) }
                setCompoundDrawables(null, icon, null, null)
                compoundDrawablePadding = ui.gap(5)
                setPadding(ui.gap(8), ui.gap(8), ui.gap(8), ui.gap(8))
                minimumHeight = ui.controlHeight(114)
            }
            row.addView(option, LinearLayout.LayoutParams(0,-2,1f).apply { if (index == 1) marginStart = ui.gap(16) })
        }
        select(after)
        flow.add(row)
        flow.text("Pe web, în două coloane, Sus corespunde poziției din stânga, iar Jos celei din dreapta.")
    }
    val original = content.blockCrop("mobile")
    var focal = original
    if (picture != null) {
        flow.text("Încadrare pe telefon", true)
        fun update(next: StudioCrop) {
            focal = next
            picture.crop = next
            picture.invalidate()
        }
        flow.blockSlider("Poziție orizontală", original.x, 0, 100, "%") { update(focal.copy(x = it)) }
        flow.blockSlider("Poziție verticală", original.y, 0, 100, "%") { update(focal.copy(y = it)) }
    }
    return apply@{
        if ((media != null || url.clean().isNotBlank()) && !decorative.isChecked && alt.clean().isBlank()) {
            alt.error = "Descrie imaginea sau marcheaz-o ca decorativă."
            alt.requestFocus()
            return@apply false
        }
        if (decorative.isChecked) {
            alt.setText("")
            content.put("alt", "")
        }
        if (kind == "media_text") content.put("mediaPosition", if (after) "right" else "left")
        if (original != focal) content.studioObject("artDirection").studioObject("mobile")
            .put("focalX", focal.x).put("focalY", focal.y)
        true
    }
}

internal fun EntryUi.studioSeparator(stack: LinearLayout, content: JSONObject, design: JSONObject,
                                     device: String, editing: String?, select: ((String) -> Unit)?) {
    val label = content.planString("label")
    val key = if (label == null) "ornament" else "label"
    val row = LinearLayout(activity).apply { gravity = Gravity.CENTER }
    val middle = text(label ?: content.planString("ornament") ?: "✦", 29, 650, true).apply {
        applyStudioText(this, design, content, key, false, device)
        gravity = Gravity.CENTER
        setPadding(px(8),px(6),px(8),px(6))
        if (editing == key) {
            tag = key
            background = box(android.graphics.Color.TRANSPARENT, currentTextColor, 6)
        }
        if (select != null) {
            minimumHeight = minTouch
            contentDescription = label ?: "Editează ornamentul"
            setOnClickListener { select(key) }
        } else if (label == null) importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    fun bar() = View(activity).apply {
        setBackgroundColor(middle.currentTextColor)
        alpha = .3f
    }
    row.addView(bar(), px(42), maxOf(1,px(2)))
    row.addView(middle, LinearLayout.LayoutParams(0,-2,1f))
    row.addView(bar(), px(42), maxOf(1,px(2)))
    stack.addView(row,-1,-2)
}

internal fun Studio.separatorFields(content: JSONObject, fields: Map<String, EditText>, style: JSONObject,
                                    gap: EditText): () -> Boolean {
    val ornament = fields.getValue("ornament")
    val label = fields.getValue("label")
    val ui = flow.ui
    val surface = ui.studioSurface(settings, content)
    val sample = LinearLayout(flow.activity).apply {
        orientation = LinearLayout.VERTICAL
        setBackgroundColor(surface)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
    }
    flow.add(sample)
    val options = LinearLayout(flow.activity)
    listOf("✦  ✦  ✦" to "Stele", "❧  ✿  ☙" to "Flori", "◇  ◆  ◇" to "Romburi").forEachIndexed { index, (value, name) ->
        val option = ui.action(value, false) {
            ornament.setText(value)
            if (label.clean().isNotBlank()) flow.message("Golește eticheta pentru a afișa ornamentul.")
        }.apply {
            contentDescription = name
            ui.style(this, 34, 610, false, PLUM)
            setPadding(ui.gap(4), ui.gap(6), ui.gap(4), ui.gap(6))
            minimumHeight = ui.controlHeight(94)
            minWidth = 0
            tag = value
        }
        options.addView(option, LinearLayout.LayoutParams(0,-2,1f).apply { if (index > 0) marginStart = ui.gap(14) })
    }
    flow.add(options)
    flow.text("Dacă adaugi o etichetă, aceasta înlocuiește ornamentul.")
    val space = flow.blockSlider("Spațiu", gap.clean().toIntOrNull()?.coerceIn(24,120) ?: 28, 24,120, "px") {
        gap.setText(it.toString())
    }
    val initial = style.planString("textColor")?.takeIf { studioHex.matches(it) }
        ?: readableStudioInk(surface, settings.studioInk("text", INK)).studioHexCode()
    val color = colorInput("Culoare", initial)
    fun paint(target: JSONObject, hex: String) {
        if (hex.equals(initial, true)) return
        target.put("tone", "custom").put("textColor", hex).put("backgroundColor", surface.studioHexCode())
    }
    fun update() {
        val padding = gap.clean().toIntOrNull()?.coerceIn(24,120) ?: 28
        space.progress = padding
        val copy = content.studioCopy().put("ornament", ornament.clean()).put("label", label.clean())
        val hex = color.clean().takeIf { studioHex.matches(it) } ?: initial
        paint(copy.studioObject("sectionStyle"), hex)
        sample.removeAllViews()
        sample.setPadding(0,ui.px(padding),0,ui.px(padding))
        ui.studioSeparator(sample, copy, settings, "mobile", null, null)
        for (i in 0 until options.childCount) {
            val item = options.getChildAt(i) as android.widget.Button
            item.isSelected = item.tag == ornament.clean()
            val fill = if (item.isSelected) ui.directoryTint else ui.paper
            item.background = ui.box(fill, if (item.isSelected) ui.brandColor else ui.directoryTint, 12)
            item.setTextColor(readableStudioInk(fill, hex.studioColor()))
        }
    }
    listOf(gap, ornament, label, color).forEach { it.typographyWatch(::update) }
    update()
    return apply@{
        val padding = gap.clean().toIntOrNull()
        if (padding == null || padding !in 24..120) {
            gap.error = "Alege între 24 și 120 px."
            gap.requestFocus()
            return@apply false
        }
        val hex = color.studioHexInput() ?: return@apply false
        if (!hex.equals(initial, true) && studioContrast(surface, hex.studioColor()) < 4.5) {
            color.error = "Alege o culoare cu un contrast mai bun pe acest fundal."
            color.requestFocus()
            return@apply false
        }
        paint(style, hex)
        if (ornament.clean().isEmpty()) ornament.setText("✦")
        true
    }
}

internal fun WorkspaceFlow.studioBlockChoice(type: String, name: String, design: JSONObject, pick: () -> Unit) {
    val row = card(name, click = pick)
    row.orientation = LinearLayout.HORIZONTAL
    row.gravity = Gravity.CENTER_VERTICAL
    val title = row.getChildAt(0) as android.widget.TextView
    val side = ui.px(21)
    val space = ui.px(23)
    val arrow = ui.px(24)
    val room = ui.px(454) - side * 2 - space - arrow
    // Let long labels use the space first. The four previews keep the same aspect.
    val sampleWidth = (room - kotlin.math.ceil(title.paint.measureText(name)).toInt())
        .coerceIn(ui.px(100), ui.px(174))
    val sampleHeight = sampleWidth * 119 / 174
    val stacked = activity.resources.configuration.fontScale > 1.3f || room - sampleWidth < ui.minTouch
    (row.layoutParams as LinearLayout.LayoutParams).apply {
        width = ui.px(454)
        topMargin = ui.gap(19)
    }
    row.setPadding(side, ui.px(20), side, ui.px(20))
    title.layoutParams = LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = if (stacked) 0 else space }
    val thumbnail = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        background = ui.box(ui.studioSurface(design, JSONObject()), radius = 14)
        clipToOutline = true
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
    }
    val ink = ui.studioTextInk(design, JSONObject())
    when (type) {
        "divider" -> ui.studioSeparator(thumbnail, JSONObject().put("ornament","✦"), design, "mobile", null, null)
        "video" -> thumbnail.addView(ui.art(R.drawable.studio_play).apply {
            setColorFilter(ink)
            ui.fitIcon(this, 60, ui.gap(60))
        },ui.gap(60),ui.gap(60))
        else -> {
            thumbnail.addView(ui.art(R.drawable.rsvp_flower).apply { setColorFilter(ink) },-1,ui.gap(if (type == "artwork") 75 else 42))
            if (type == "media_text") for (length in listOf(96,112,65)) {
                thumbnail.addView(View(activity).apply { setBackgroundColor(ink) },
                    LinearLayout.LayoutParams(ui.gap(length),ui.gap(2)).apply { topMargin = ui.gap(9) })
            }
        }
    }
    if (stacked) {
        row.orientation = LinearLayout.VERTICAL
        title.layoutParams = LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(10) }
        title.setCompoundDrawablesRelative(null,null,ui.inlineIcon(R.drawable.people_directory_next, 24).apply {
            setTint(ui.brandColor)
        },null)
        row.addView(thumbnail,0,LinearLayout.LayoutParams(ui.px(174),ui.px(119)).apply { gravity = Gravity.CENTER_HORIZONTAL })
        return
    }
    row.addView(thumbnail,0,LinearLayout.LayoutParams(sampleWidth,sampleHeight))
    row.addView(ui.text("›", 35, 550).apply {
        ui.glyph(this, 34)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },
        arrow,-2)
}
