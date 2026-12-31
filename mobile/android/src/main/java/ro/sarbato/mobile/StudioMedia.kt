package ro.sarbato.mobile

import org.json.JSONArray
import org.json.JSONObject

/** A section background, a content photo, a gallery position or a decoration. */
internal data class PhotoSlot(val index: Int, val gallery: Int? = null, val layer: String? = null, val backdrop: Boolean = false, val poster: Boolean = false) {
    fun section(studio: Studio): JSONObject = studio.sections.getJSONObject(index)
    fun content(studio: Studio): JSONObject = section(studio).getJSONObject("content")
    fun hero(studio: Studio) = !backdrop && layer == null && section(studio).optString("type") == "hero"
    fun target(studio: Studio): JSONObject? {
        val content = content(studio)
        return when {
            layer != null -> content.peopleItems("decorations").firstOrNull { it.planString("id") == layer }
            gallery != null -> content.optJSONArray("items")?.optJSONObject(gallery)
            else -> content
        }
    }
    fun close(studio: Studio) {
        when {
            layer != null -> studio.layers(index)
            poster -> studio.sectionEditor(index)
            else -> studio.media(index)
        }
    }
    fun id(studio: Studio) = target(studio)?.planString(when {
        poster -> "posterMediaId"
        backdrop -> "backgroundMediaId"
        else -> "mediaId"
    })
    fun apply(studio: Studio, mediaId: String, alt: String, dark: Boolean, opacity: Int, position: StudioCrop) {
        val content = content(studio)
        if (poster) {
            if (section(studio).studioKind() != "video") return studio.editor()
            studio.edit {
                content.put("posterMediaId", mediaId).put("posterFileName", "Fotografie")
                    .put("posterUrl", "").put("alt", alt)
            }
            close(studio)
            return
        }
        val hero = hero(studio)
        val target = target(studio) ?: JSONObject()
        val previous = if (backdrop || hero) content.studioCopy() else null
        studio.edit {
            if (backdrop || hero) {
                val style = content.optJSONObject("sectionStyle") ?: JSONObject()
                style.put("backgroundMode", "image").put("tone", "custom")
                    .put("textColor", if (dark) "#281324" else "#FFFFFF")
                    .put("backgroundColor", if (dark) "#FFFFFF" else "#19151D")
                content.put("sectionStyle", style)
                content.put(if (hero) "overlayOpacity" else "backgroundOverlayOpacity", opacity)
                content.put(if (hero) "overlayColor" else "backgroundOverlayColor", if (dark) "#FFFFFF" else "#19151D")
                content.put("focalX", position.x).put("focalY", position.y)
                if (hero) {
                    val directions = content.optJSONObject("artDirection") ?: JSONObject()
                    val mobile = directions.optJSONObject("mobile") ?: JSONObject()
                    mobile.put("focalX", position.x).put("focalY", position.y)
                    content.put("artDirection", directions.put("mobile", mobile))
                    content.remove("backgroundMediaId")
                    content.remove("backgroundImage")
                }
            }
            if (gallery != null) {
                val items = content.optJSONArray("items") ?: JSONArray()
                target.put("fileName", "Fotografie").put("alt", alt)
                if (!target.has("caption")) target.put("caption", "")
                content.put("items", items.put(gallery, target))
            }
            if (layer != null) target.put("kind", "image")
            if (layer == null && !backdrop) target.put("alt", alt)
            if (gallery == null && layer == null)
                target.put(if (backdrop) "backgroundFileName" else "mediaName", "Fotografie")
            target.put(if (backdrop) "backgroundMediaId" else "mediaId", mediaId)
            target.put(when { backdrop -> "backgroundImage"; hero -> "coverImage"; else -> "url" }, "")
        }
        if (previous != null) studio.media(index,previous) else close(studio)
    }
}

internal fun Studio.layerPhoto(index: Int, layerId: String) {
    if (!canWrite) return flow.restricted()
    val slot = PhotoSlot(index, layer = layerId)
    if (slot.target(this) == null) return flow.message("Stratul nu mai există în schiță.")
    pickStudioPhoto(slot)
}

internal fun Studio.media(index: Int, previous: JSONObject? = null) {
    if (!canWrite) return flow.restricted()
    val section = sections.optJSONObject(index) ?: return editor()
    val content = section.getJSONObject("content")
    val kind = section.studioKind()
    val hero = kind == "hero"
    val background = PhotoSlot(index, backdrop = !hero)
    with(flow) {
        sectionPage(when { hero -> "Fundal"; kind == "gallery" -> "Galerie"; else -> "Fotografii și fundal" },
            { sectionEditor(index) })
        if (previous != null) button("Revino la fundalul anterior",false) {
            edit { section.put("content",previous.studioCopy()) }
            media(index)
        }
        if (kind == "gallery") {
            photoGalleryPanel(index,content)
        } else if (kind == "media_text" || kind == "artwork") {
            text("Imaginea secțiunii", true)
            photoControls(PhotoSlot(index))
        }
        if (!hero) text("Fundalul secțiunii", true)
        if (hero) {
            val width = ui.px(420)
            val preview = ui.invitationSection(section,settings,width,this@media,thumbnail=true,compactPaper=true)
            ui.renderDecorations(preview,content,settings.studioInk("accent",PLUM),this@media)
            ui.add(preview,width,top=ui.px(12))
        }
        if (kind == "gallery") text("Fundalul se aplică întregii galerii.")
        if (!hero && background.id(this@media) == null) {
            val sample = android.widget.FrameLayout(activity)
            sample.setBackgroundColor(ui.studioSurface(settings,content))
            mediaBackground(sample,content,false)
            ui.add(sample,ui.px(444),ui.px(150),ui.px(12))
        }
        val actions = android.widget.LinearLayout(activity)
        val photoSelected = hero && background.id(this@media) != null
        val stacked = hero && activity.resources.configuration.fontScale > 1.3f
        if (stacked) actions.orientation = android.widget.LinearLayout.VERTICAL
        if (hero) actions.background = ui.box(ui.paper, ui.directoryRule, 16)
        fun tool(name: String, image: Int, run: () -> Unit) {
            val control = ui.action(name,false,click=run).apply {
                minWidth = 0
                minimumWidth = 0
                ui.style(this,22,650,true,PLUM)
                if (hero) {
                    isSelected = image == R.drawable.studio_photo && photoSelected
                    this.background = if (isSelected) ui.box(ui.directoryTint, radius = 16) else null
                    val icon = ui.inlineIcon(image, 32).apply { setTint(ui.ink) }
                    setCompoundDrawables(null, icon, null, null)
                    compoundDrawablePadding = ui.gap(4)
                    val pad = ui.gap(6)
                    setPadding(pad, pad, pad, pad)
                }
            }
            if (stacked) actions.addView(control,-1,-2)
            else actions.addView(control,android.widget.LinearLayout.LayoutParams(0,-2,1f).apply {
                if (!hero) marginEnd = ui.px(5)
            })
        }
        tool("Culoare", R.drawable.studio_palette) { backgroundPalette(index,hero) }
        tool("Textură", R.drawable.studio_layers) { photoPaper(background) }
        tool("Foto", R.drawable.studio_photo) { pickStudioPhoto(background) }
        add(actions)
        if (hero) {
            coverThumbnails(background)
            button("Gata") { sectionEditor(index) }
        }
        chooseDraftPhoto(background)
        photoControls(background,showImage = !hero)
        button("Previzualizează invitația", false) { preview(draft, { media(index,previous) }) }
        if (!hero && (kind != "gallery" || content.optJSONArray("items")?.length() == 0))
            button("Gata") { sectionEditor(index) }
    }
}

private fun Studio.cropDraftPhoto(slot: PhotoSlot, photo: String) = with(flow) {
    if (!canWrite) return@with restricted()
    request(call = { readStudioPhoto(event.id, photo) }, failure = { error ->
        if (error is ApiError && error.status == 403) restricted()
        else message("Fotografia este indisponibilă sau în verificare.")
    }) { bitmap -> StudioCropEditor(this@cropDraftPhoto, slot, bitmap, photo).show() }
}

private fun Studio.coverThumbnails(slot: PhotoSlot) = with(flow) {
    val photos = draftPhotos().take(3)
    if (photos.isEmpty()) return@with
    val current = slot.id(this@coverThumbnails)
    val line = android.widget.LinearLayout(activity)
    val tileHeight = ui.controlHeight(108)
    photos.forEachIndexed { index, photo ->
        val tile = StudioPhotoView(this@coverThumbnails, photo).apply {
            isFocusable = true
            isSelected = photo == current
            contentDescription = "Fundal din schiță · fotografia ${index + 1} din ${photos.size}"
            background = ui.box(ui.directoryTint, radius = 14)
            clipToOutline = true
            if (isSelected) foreground = ui.box(android.graphics.Color.TRANSPARENT, ui.brandColor, 14)
            setOnClickListener { cropDraftPhoto(slot, photo) }
        }
        line.addView(tile,android.widget.LinearLayout.LayoutParams(0,-1,1f).apply { marginEnd = ui.gap(8) })
    }
    val pick = ui.action("Din telefon", false) { pickStudioPhoto(slot) }.apply {
        ui.style(this, 18, 600, false, PLUM)
        setCompoundDrawables(null, ui.inlineIcon(R.drawable.studio_photo, 32).apply { setTint(ui.ink) }, null, null)
        compoundDrawablePadding = ui.gap(4)
        minHeight = tileHeight
        setPadding(ui.gap(4),ui.gap(6),ui.gap(4),ui.gap(6))
    }
    line.addView(pick,ui.px(105),-2)
    add(line, 12)
}

internal fun Studio.chooseDraftPhoto(slot: PhotoSlot, prepare: () -> Boolean = { true }) {
    val selected = if (slot.index in 0 until sections.length()) slot.id(this) else null
    val candidates = draftPhotos().filterNot { it == selected }
    val gallery = slot.gallery != null
    if (candidates.isEmpty()) return
    with(flow) {
        val label = when {
            gallery -> "Adaugă din invitație"
            slot.poster -> "Alege coperta din invitație"
            else -> "Alege o fotografie din schiță"
        }
        button(label, false) {
            if (!canWrite || !prepare()) return@button
            sectionPage("Fotografii din invitație", { slot.close(this@chooseDraftPhoto) })
            for (photo in candidates) {
                val view = StudioPhotoView(this@chooseDraftPhoto,photo).apply { contentDescription = "Fotografie din invitație" }
                ui.add(view,ui.px(444),ui.px(230),ui.px(14))
                button(when {
                    gallery -> "Adaugă în galerie"
                    slot.poster -> "Folosește drept copertă"
                    else -> "Folosește ca fundal"
                },false) {
                    cropDraftPhoto(slot, photo)
                }
            }
        }
    }
}

internal fun Studio.photoControls(slot: PhotoSlot, showImage: Boolean = true, beforeChange: () -> Unit = {}) {
    val id = slot.id(this)
    val target = slot.target(this)
    with(flow) {
        if (id != null && target != null) {
            val preview = StudioPhotoView(this@photoControls, id).apply {
                contentDescription = target.planString("alt") ?: "Fotografie"
                crop = target.photoPosition(slot.hero(this@photoControls))
                if (slot.hero(this@photoControls) || slot.backdrop)
                    overlay = target.photoOverlay(slot.hero(this@photoControls))
            }
            if (showImage) ui.add(preview, ui.px(444), ui.px(300), ui.px(14))
            button("Încadrare și imagine", false) {
                request(call = { readStudioPhoto(event.id, id) }, failure = { error ->
                    when ((error as? ApiError)?.status) {
                        403 -> restricted()
                        else -> message("Imaginea nu este disponibilă. Dacă ai încărcat-o recent, reîncearcă după scanare.")
                    }
                }) { bitmap ->
                    beforeChange()
                    StudioCropEditor(this@photoControls, slot, bitmap, id).show()
                }
            }
        }
        button(if (id == null) "Alege din telefon" else "Înlocuiește fotografia", id == null) {
            beforeChange()
            pickStudioPhoto(slot)
        }
        if (id != null || slot.gallery != null) button("Elimină fotografia", false) {
            confirm("Elimini fotografia?", "Fotografia va fi eliminată doar din această parte a schiței.", "Elimină") {
                val previous = if (slot.backdrop || slot.hero(this@photoControls)) slot.content(this@photoControls).studioCopy() else null
                edit {
                    val content = slot.content(this@photoControls)
                    when {
                        slot.gallery != null -> content.removeGalleryPhoto(slot.gallery)
                        slot.backdrop -> clearBackdrop(content, false)
                        slot.hero(this@photoControls) -> clearBackdrop(content, true)
                        else -> listOf("mediaId", "mediaName", "url").forEach { content.remove(it) }
                    }
                }
                media(slot.index,previous)
            }
        }
    }
}

private fun clearBackdrop(content: JSONObject, hero: Boolean) {
    for (field in listOf("backgroundMediaId", "backgroundFileName", "backgroundImage")) content.remove(field)
    if (hero) for (field in listOf("mediaId", "mediaName", "coverImage")) content.remove(field)
    content.optJSONObject("sectionStyle")?.apply {
        put("backgroundMode", "solid")
        if (optString("tone") == "custom") {
            remove("tone")
            remove("backgroundColor")
            remove("textColor")
        }
    }
}

private fun Studio.backgroundPalette(index: Int, hero: Boolean) {
    val content = sections.getJSONObject(index).getJSONObject("content")
    val existing = content.optJSONObject("sectionStyle") ?: JSONObject()
    with(flow) {
        page("Culoare și degrade", { media(index) })
        val gradient = check("Degrade", existing.optString("backgroundMode") == "gradient")
        val color = input("Culoare de bază", existing.planString("backgroundColor") ?: "#F8F7F3", limit = 7)
        val from = input("Începutul degradeului", existing.planString("gradientFrom") ?: "#F6F1E8", limit = 7)
        val to = input("Sfârșitul degradeului", existing.planString("gradientTo") ?: "#E6EFE9", limit = 7)
        val angle = input("Unghi în grade", existing.optInt("gradientAngle", 135).toString(), android.text.InputType.TYPE_CLASS_NUMBER, 3)
        val light = check("Text deschis", existing.optString("textColor").equals("#FFFFFF", true))
        text("Folosește culori în formatul #RRGGBB.")
        button("Aplică fundalul") {
            val fields = if (gradient.isChecked) listOf(from, to) else listOf(color)
            for (field in fields) if (!field.clean().matches(Regex("#[0-9a-fA-F]{6}")))
                return@button activity.editError(field, "Introdu o culoare validă.")
            val degrees = angle.clean().toIntOrNull() ?: -1
            if (gradient.isChecked && degrees !in 0..360) return@button activity.editError(angle, "Alege între 0 și 360 de grade.")
            val previous = content.studioCopy()
            edit {
                clearBackdrop(content, hero)
                val style = existing.studioCopy().put("textColor", if (light.isChecked) "#FFFFFF" else "#281324")
                    .put("tone", "custom")
                if (gradient.isChecked) style.put("backgroundMode", "gradient").put("gradientAngle", degrees)
                    .put("gradientFrom", from.clean()).put("gradientTo", to.clean())
                else style.put("backgroundMode", "solid").put("backgroundColor", color.clean())
                content.put("sectionStyle", style)
            }
            media(index,previous)
        }
    }
}

private fun Studio.draftPhotos(): Set<String> = buildSet {
    for (i in 0 until sections.length()) {
        val content = sections.getJSONObject(i).getJSONObject("content")
        content.planString("mediaId")?.let { add(it) }
        content.planString("backgroundMediaId")?.let { add(it) }
        content.planString("posterMediaId")?.let { add(it) }
        for (key in listOf("items", "decorations")) {
            val rows = content.optJSONArray(key) ?: continue
            for (j in 0 until rows.length()) rows.optJSONObject(j)?.planString("mediaId")?.let { add(it) }
        }
    }
}
