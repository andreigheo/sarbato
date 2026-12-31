package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject

/** Render gallery media in stored order, via the account or guest loader for this screen. */
internal fun EntryUi.photoGallery(stack: LinearLayout, content: JSONObject, design: JSONObject,
    studio: Studio?, available: Int, device: String = "mobile", select: ((String) -> Unit)? = null,
    editPhoto: ((Int) -> Unit)? = null) {
    val items = content.optJSONArray("items") ?: return
    val entries = (0 until items.length()).filter { items.optJSONObject(it) != null }
    if (entries.isEmpty()) return
    val gap = px(8)
    val width = available.coerceAtLeast(gap * 4)
    val half = (width - gap) / 2
    val layout = content.optString("layout","mosaic")
    val guest = activity as? InviteActivity
    fun picture(index: Int, height: Int): LinearLayout {
        val record = items.getJSONObject(index)
        val block = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        val id = record.planString("mediaId")
        val label = record.planString("alt") ?: record.planString("caption") ?: "Fotografia " + (index + 1)
        if (studio != null && id != null) {
            val view = StudioPhotoView(studio,id).apply {
                contentDescription = label
                if (editPhoto != null) {
                    contentDescription = "Editează fotografia " + (index + 1) + " · " + label
                    setOnClickListener { editPhoto(index) }
                }
            }
            block.addView(view,-1,height)
        } else if (guest != null && id != null) {
            guest.mediaPreview(block,record,StudioCrop(),height)
            block.getChildAt(0)?.contentDescription = label
        } else {
            // Keep third-party URLs out of network requests and accessibility labels.
            val fallback = if (record.planString("url") != null) "Imagine externă" else "Fără fotografie"
            val message = text(fallback,19,600).apply {
                background = box(PAPER,radius=14)
                contentDescription = "$fallback · $label"
                if (editPhoto != null) setOnClickListener { editPhoto(index) }
            }
            block.addView(message,-1,height)
        }
        block.getChildAt(0)?.apply {
            background = box(PAPER, radius = 14)
            clipToOutline = true
            if (isClickable) isFocusable = true
        }
        record.planString("caption")?.let { caption ->
            val key = "items.$index.caption"
            val line = text(caption,19,480).apply {
                applyStudioText(this,design,content,key,false,device)
                if (select != null) { minimumHeight = minTouch; setOnClickListener { select(key) } }
                setPadding(px(4),px(6),px(4),px(6))
            }
            block.addView(line,-1,-2)
        }
        return block
    }
    fun append(view: View) {
        stack.addView(view,LinearLayout.LayoutParams(-1,-2).apply { topMargin = gap })
    }
    if (layout == "filmstrip") {
        val strip = LinearLayout(activity)
        val size = width * 78 / 100
        for (index in entries) strip.addView(picture(index,size),LinearLayout.LayoutParams(size,-2).apply { marginEnd = gap })
        val scroll = HorizontalScrollView(activity).apply {
            addView(strip)
            isSmoothScrollingEnabled = android.animation.ValueAnimator.areAnimatorsEnabled()
        }
        append(scroll)
        if (entries.size > 1) {
            var current = 0
            val actions = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
            val label = text("", 19, 650, explicitColor = readableStudioInk(studioSurface(design, content), INK))
            fun move(step: Int) {
                val x = ((current + step).coerceIn(0, entries.lastIndex)) * (size + gap)
                if (android.animation.ValueAnimator.areAnimatorsEnabled()) scroll.smoothScrollTo(x, 0)
                else scroll.scrollTo(x, 0)
            }
            val previous = action("‹", false) { move(-1) }.apply {
                glyph(this, 25)
                contentDescription = "Fotografia anterioară"
                setPadding(0,0,0,0)
            }
            val next = action("›", false) { move(1) }.apply {
                glyph(this, 25)
                contentDescription = "Fotografia următoare"
                setPadding(0,0,0,0)
            }
            fun update(x: Int) {
                current = ((x + (size + gap) / 2) / (size + gap)).coerceIn(0, entries.lastIndex)
                label.text = "${current + 1} din ${entries.size}"
                previous.isEnabled = current > 0
                next.isEnabled = current < entries.lastIndex
                previous.alpha = if (previous.isEnabled) 1f else .45f
                next.alpha = if (next.isEnabled) 1f else .45f
            }
            actions.addView(previous, minTouch, minTouch)
            actions.addView(label, LinearLayout.LayoutParams(0,-2,1f))
            actions.addView(next, minTouch, minTouch)
            append(actions)
            scroll.setOnScrollChangeListener { _, x, _, _, _ -> update(x) }
            update(0)
        }
        return
    }
    val mosaic = layout == "mosaic" && entries.size >= 3
    if (mosaic) {
        val row = LinearLayout(activity)
        val right = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        val side = half * 2 / 3
        fun captionHeight(position: Int): Int {
            val item = items.getJSONObject(entries[position])
            return if (editPhoto != null && item.planString("caption") != null &&
                !content.textFormat("items.${entries[position]}.caption", device).optBoolean("hidden"))
                px(12) + (px(23) * activity.resources.configuration.fontScale).toInt() else 0
        }
        // Reserve a line for each editor caption, without clipping wrapped or enlarged text.
        val inset = (captionHeight(1) + captionHeight(2) - captionHeight(0)) / 2
        val short = if (editPhoto != null) maxOf(minTouch, side - inset) else side
        row.addView(picture(entries[0],side * 2 + gap),half,-2)
        right.addView(picture(entries[1],short),-1,-2)
        right.addView(picture(entries[2],short),LinearLayout.LayoutParams(-1,-2).apply { topMargin = gap })
        row.addView(right,LinearLayout.LayoutParams(half,-2).apply { marginStart = gap })
        append(row)
    }
    for (pair in entries.drop(if (mosaic) 3 else 0).chunked(2)) {
        val row = LinearLayout(activity)
        for ((column,index) in pair.withIndex()) {
            val size = if (entries.size == 1) width else half
            row.addView(picture(index,size),LinearLayout.LayoutParams(size,-2).apply { marginStart = column * gap })
        }
        append(row)
    }
}

internal fun Studio.photoGalleryPanel(index: Int, content: JSONObject): Unit = with(flow) {
    val items = content.optJSONArray("items") ?: JSONArray()
    val list = ui.studioPaperPanel(settings, content, timer = false)
    val title = ui.paperHeading(settings,content).apply {
        if (settings.optString("template") == "bujor" && content.textFormat("title","mobile").length() == 0) {
            isAllCaps = true
            letterSpacing = .16f
        }
        setPadding(ui.px(5),ui.px(16),ui.px(5),ui.px(16))
    }
    list.addView(title,-1,-2)
    if (items.length() == 0) text("Alege o fotografie din telefon sau din invitație.")
    else {
        ui.photoGallery(list,content,settings,this@photoGalleryPanel,ui.px(424),
            editPhoto = { photoDetails(index,it) })
        if (settings.optString("template") == "bujor") {
            list.addView(ui.embroideredBand(content, top = false), -1, ui.px(74))
        }
        ui.add(list,ui.px(444),top=ui.gap(15))
    }
    add(ui.text("Fotografii · " + items.length(), 32, 740, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, 22)
    val strip = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val spacing = ui.gap(8)
    val tileWidth = maxOf((ui.px(444) - 3 * spacing) / 4, ui.minTouch)
    // The picture can be square while both edit and remove keep their full touch targets.
    val tileHeight = maxOf(tileWidth, 2 * ui.minTouch)
    val verticalInset = (tileHeight - tileWidth) / 2
    for (i in 0 until items.length()) {
        val row = items.optJSONObject(i) ?: continue
        val thumb = if (row.planString("mediaId") != null)
            StudioPhotoView(this@photoGalleryPanel,row.planString("mediaId")) else ui.text((i+1).toString(),24,640,true)
        thumb.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        val tileBox = FrameLayout(activity)
        val picture = FrameLayout(activity).apply {
            background = ui.box(ui.directoryTint, radius = 14)
            clipToOutline = true
            addView(thumb,-1,-1)
        }
        tileBox.addView(picture,FrameLayout.LayoutParams(tileWidth,tileWidth,Gravity.CENTER))
        val open = ui.action("", false) { photoDetails(index,i) }.apply {
            contentDescription = "Editează fotografia " + (i + 1) + " din " + items.length()
            background = null
        }
        tileBox.addView(open, FrameLayout.LayoutParams(-1,tileHeight - ui.minTouch,Gravity.BOTTOM))
        tileBox.addView(View(activity).apply {
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            setOnClickListener { open.performClick() }
        }, FrameLayout.LayoutParams(tileWidth - ui.minTouch, ui.minTouch, Gravity.TOP or Gravity.START))
        val remove = ui.action("×", false) {
            confirm("Elimini fotografia?", "Fotografia va fi eliminată doar din această parte a schiței.", "Elimină") {
                edit { content.removeGalleryPhoto(i) }
                media(index)
            }
        }.apply {
            contentDescription = "Elimină fotografia ${i + 1} din ${items.length()}"
            ui.style(this, 31, 700, true, ui.brandColor)
            ui.glyph(this, 31)
            setPadding(0,0,0,0)
            background = android.graphics.drawable.InsetDrawable(ui.box(ui.paper, radius = 40),
                ((ui.minTouch - ui.gap(48)) / 2).coerceAtLeast(0))
            minWidth = 0
            minimumWidth = 0
            minHeight = ui.minTouch
            minimumHeight = ui.minTouch
        }
        tileBox.addView(remove,FrameLayout.LayoutParams(ui.minTouch, ui.minTouch, Gravity.TOP or Gravity.END))
        strip.addView(tileBox,LinearLayout.LayoutParams(tileWidth,tileHeight).apply { marginEnd = spacing })
    }
    val slot = PhotoSlot(index,gallery=items.length())
    if (items.length() > 0) {
        val addPhoto = ui.action("Adaugă",false) { pickStudioPhoto(slot) }.apply {
            contentDescription = "Adaugă o fotografie din telefon"
            ui.style(this, 19, 650, false, ui.brandColor)
            minWidth = tileWidth
            minimumWidth = tileWidth
            minHeight = tileHeight
            minimumHeight = tileHeight
            setPadding(0,0,0,0)
            val photo = requireNotNull(activity.getDrawable(R.drawable.studio_photo)).mutate()
            photo.setTint(ui.brandColor)
            photo.setBounds(0, 0, ui.iconPx(35), ui.iconPx(35))
            setCompoundDrawables(null,photo,null,null)
            compoundDrawablePadding = ui.gap(8)
            background = android.graphics.drawable.InsetDrawable(ui.box(ui.paper, ui.directoryTint, 15),
                0,verticalInset,0,verticalInset)
        }
        strip.addView(addPhoto, -2, -2)
        add(HorizontalScrollView(activity).apply { addView(strip) })
    }
    if (items.length() == 0) {
        button("Adaugă o fotografie") { pickStudioPhoto(slot) }
        chooseDraftPhoto(slot)
        return@with
    }
    add(ui.text("Aranjarea galeriei", 21, 620).apply { gravity = Gravity.START }, 9)
    val choices = linkedMapOf("mosaic" to "Mozaic","grid" to "Grilă","filmstrip" to "Carusel")
    val options = LinearLayout(activity).apply {
        background = ui.box(ui.paper, ui.directoryTint, 16)
        if (resources.configuration.fontScale > 1.25f) orientation = LinearLayout.VERTICAL
    }
    for ((key,name) in choices) {
        val current = key == content.optString("layout","mosaic")
        val control = ui.action(name,current) {
            edit { content.put("layout",key) }
            media(index)
        }.apply {
            isSelected = current
            minWidth = 0
            minimumWidth = 0
        }
        ui.style(control, 21, 650, false, PLUM)
        control.setPadding(0,0,0,0)
        control.background = if (current) ui.box(ui.directoryTint, radius = 15) else null
        options.addView(control, if (options.orientation == LinearLayout.VERTICAL)
            LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
    }
    add(options, 5)
    button("Gata") { sectionEditor(index) }
    button("Adaugă o fotografie",false) { pickStudioPhoto(slot) }
    chooseDraftPhoto(slot)
}

private fun Studio.photoDetails(index: Int, position: Int): Unit = with(flow) {
    val slot = PhotoSlot(index,gallery=position)
    val items = slot.content(this@photoDetails).getJSONArray("items")
    val row = items.getJSONObject(position)
    sectionPage("Fotografia " + (position + 1) + " din " + items.length(),{ media(index) })
    val caption = input("Legendă",row.planString("caption").orEmpty(),limit=240)
    val alt = input("Descriere accesibilă",row.planString("alt").orEmpty(),limit=240)
    fun save(other: Int) {
        edit {
            row.put("caption",caption.entryValue).put("alt",alt.entryValue)
            if (other != position) {
                val styles = slot.content(this@photoDetails).optJSONObject("textStyles")
                fun key(at: Int) = "items.$at.caption"
                val previous = styles?.remove(key(position))
                val direction = if (other > position) 1 else -1
                var at = position
                while (at != other) {
                    val next = at + direction
                    items.put(at, items.get(next))
                    if (styles != null) styles.put(key(at), styles.remove(key(next)))
                    at = next
                }
                items.put(other,row)
                if (styles != null) styles.put(key(other), previous)
            }
        }
        media(index)
    }
    button("Aplică modificările") { save(position) }
    if (position > 0) button("Mută fotografia mai sus",false) { save(position-1) }
    if (position + 1 < items.length()) button("Mută fotografia mai jos",false) { save(position+1) }
    if (items.length() > 2) button("Mută la poziția…", false) {
        val choices = (0 until items.length()).map { i ->
            val photo = items.optJSONObject(i)
            val label = if (i == position) "Poziția actuală" else
                photo?.planString("alt") ?: photo?.planString("caption") ?: "Fotografie"
            "${i + 1} · $label"
        }
        selectOption("Poziția fotografiei", choices) { destination ->
            if (destination != position) save(destination)
        }
    }
    photoControls(slot) {
        if (caption.entryValue != row.planString("caption").orEmpty() || alt.entryValue != row.planString("alt").orEmpty()) {
            edit { row.put("caption", caption.entryValue).put("alt", alt.entryValue) }
        }
    }
}

internal fun JSONObject.removeGalleryPhoto(index: Int) {
    val items = getJSONArray("items")
    items.remove(index)
    val formats = optJSONObject("textStyles") ?: return
    for (i in index..items.length()) {
        val next = formats.remove("items." + (i + 1) + ".caption")
        if (next == null) formats.remove("items.$i.caption") else formats.put("items.$i.caption",next)
    }
}
