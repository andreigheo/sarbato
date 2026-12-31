package ro.sarbato.mobile

import android.content.ActivityNotFoundException
import android.content.Intent
import android.graphics.Color
import android.net.Uri
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import org.json.JSONObject
import java.net.URI
import java.util.UUID

// The video contract is an external URL. Never probe a publisher's server with
// Sarbato credentials or load third-party content when merely viewing a page.
private fun externalMediaLink(value: String): URI? {
    if (value.length !in 1..2048 || value.any { it.isWhitespace() || it.isISOControl() }) return null
    val link = runCatching { URI(value) }.getOrNull() ?: return null
    val host = link.host?.lowercase() ?: return null
    if (link.scheme != "https" || link.rawUserInfo != null || link.port !in setOf(-1, 443) ||
        host.endsWith(".local") || host.endsWith(".localhost") || '.' !in host ||
        !host.substringAfterLast('.').matches(Regex("[a-z][a-z0-9-]*")) ||
        link.path.isNullOrBlank() || link.path == "/" || link.path.any { it == '\\' || it.isISOControl() }) return null
    val parsed = Uri.parse(link.toASCIIString())
    if (parsed.host?.lowercase() != host || parsed.userInfo != null) return null
    return link
}

private fun URI.hasVideoFormat(): Boolean {
    val name = path.substringAfterLast('/')
    // Some streaming services and signed playback routes do not use a file extension.
    return '.' !in name || name.substringAfterLast('.').lowercase() in setOf("mp4", "webm")
}

internal fun invitationVideoLink(value: String?) = value?.let(::externalMediaLink)?.takeIf { it.hasVideoFormat() }

private fun WorkspaceFlow.confirmVideo(link: URI, preserve: () -> Boolean) {
    confirm("Deschizi altă aplicație?", "Vei deschide un link extern către ${link.host}.", "Deschide") {
        if (!preserve()) return@confirm
        val intent = Intent(Intent.ACTION_VIEW, Uri.parse(link.toASCIIString())).addCategory(Intent.CATEGORY_BROWSABLE)
        try {
            activity.startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            message("Nu există o aplicație compatibilă.")
        } catch (_: SecurityException) {
            message("Dispozitivul nu permite deschiderea.")
        }
    }
}

internal fun EntryUi.videoPoster(content: JSONObject, studio: Studio?, width: Int, editor: Boolean = false): FrameLayout {
    val guest = activity as? InviteActivity
    val title = content.planString("title") ?: "Videoclipul invitației"
    val poster = FrameLayout(activity).apply {
        background = box(0xff372430.toInt(), radius = 16)
        clipToOutline = true
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
        contentDescription = listOfNotNull(title, content.planString("alt")).joinToString(" · ")
        minimumHeight = if (editor) maxOf(minTouch, px(165) - 2 * px(4)) else width * 9 / 16
    }
    val id = content.planString("posterMediaId")?.let { runCatching { UUID.fromString(it).toString() }.getOrNull() }
    val picture = when {
        id == null -> null
        guest != null && invitationVideoLink(content.planString("url")) != null -> guest.guestArtwork(id, cover = true)
        studio != null -> StudioPhotoView(studio, id)
        else -> null
    }
    if (picture != null) {
        picture.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        poster.addView(picture, -1, -1)
    }
    val diameter = minOf(px(if (editor) 53 else 68), width / 3)
    val play = art(R.drawable.studio_play).apply {
        setColorFilter(Color.WHITE)
        background = box(0x99000000.toInt(), Color.WHITE, 60)
        val inset = ((diameter - px(28) - iconPx(40)) / 2).coerceAtLeast(0)
        setPadding(px(16) + inset, px(14) + inset, px(12) + inset, px(14) + inset)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    poster.addView(play, FrameLayout.LayoutParams(diameter, diameter, Gravity.CENTER))
    return poster
}

internal fun EntryUi.videoSection(
    stack: LinearLayout, content: JSONObject, studio: Studio?, width: Int, interactive: Boolean
) {
    val guest = activity as? InviteActivity
    val poster = videoPoster(content, studio, width)
    stack.addView(poster, LinearLayout.LayoutParams(-1, width * 9 / 16).apply {
        topMargin = px(10)
        bottomMargin = px(10)
    })
    val link = invitationVideoLink(content.planString("url"))
    if (link == null) {
        stack.addView(text("Videoclip indisponibil", 21), -1, -2)
        return
    }
    if (guest != null) {
        guest.sectionAction(stack, "video", content)
        val button = stack.getChildAt(stack.childCount - 1) as? Button ?: return
        poster.setOnClickListener { button.performClick() }
    } else if (studio != null && interactive) {
        poster.setOnClickListener { studio.flow.confirmVideo(link) { true } }
    }
}

private fun Studio.videoPaper(content: JSONObject, entries: Map<String, EditText>): FrameLayout = with(flow) {
    val bujor = settings.optString("template") == "bujor"
    val cover = (0 until sections.length()).map(sections::getJSONObject)
        .firstOrNull { it.studioKind() == "hero" && it.optBoolean("visible", true) }?.getJSONObject("content")
    val sheet = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        background = ui.box(ui.studioSurface(settings, content), radius = 16)
        clipToOutline = true
        setPadding(ui.px(7), ui.px(9), ui.px(7), ui.px(8))
    }
    if (bujor) sheet.addView(ui.embroideredBand(content, top = false, blossom = true), -1, ui.px(127))
    if (cover != null) {
        for (key in listOf("names", "date", "venue")) {
            val value = cover.planString(key) ?: continue
            if (cover.textFormat(key,"mobile").optBoolean("hidden")) continue
            val heading = key == "names"
            val label = if (key == "date") runCatching { java.time.LocalDate.parse(value).planDate() }.getOrDefault(value) else value
            val view = ui.text(label, if (heading) 43 else 18, 660, true, ui.studioTextInk(settings, content)).apply {
                typeface = android.graphics.Typeface.create(ui.studioTitleFace(settings.studioFont()), 600,
                    bujor && heading && settings.studioFont() == "display")
                if (!heading) {
                    letterSpacing = .13f
                    isAllCaps = true
                }
                includeFontPadding = true
            }
            sheet.addView(view, LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.px(if (heading) 2 else 4) })
        }
    }
    val heading = ui.text("", 21, 690, true).apply {
        ui.applyStudioText(this,settings,content,"title",true)
        if (bujor && content.textFormat("title","mobile").length() == 0) {
            isAllCaps = true
            letterSpacing = .14f
        }
        translationX = 0f
        translationY = 0f
    }
    sheet.addView(heading, LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.px(15) })
    // The editor shows a wider crop than the published 16:9 player. StudioPhotoView
    // scales uniformly and centres the poster without changing its saved framing.
    val pad = ui.px(4)
    val width = ui.px(364) - 2 * pad
    val sample = ui.videoPoster(content, this@videoPaper, width, editor = true)
    val border = FrameLayout(activity).apply {
        setPadding(pad,pad,pad,pad)
        background = ui.box(Color.TRANSPARENT, 0xff752168.toInt(), 16)
        addView(sample,-1,-1)
    }
    sheet.addView(border, LinearLayout.LayoutParams(width + 2 * pad, sample.minimumHeight + 2 * pad).apply {
        topMargin = ui.gap(12)
    })
    val legend = ui.text("", 19, 490).apply {
        ui.applyStudioText(this,settings,content,"caption",false)
        translationX = 0f
        translationY = 0f
    }
    sheet.addView(legend, LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.px(5) })
    if (bujor) sheet.addView(ui.embroideredBand(content, top = false), -1, ui.px(56))
    val showTitle = heading.visibility == View.VISIBLE
    val showLegend = legend.visibility == View.VISIBLE
    fun update() {
        val title = entries.getValue("title").clean()
        val caption = entries.getValue("caption").clean()
        heading.text = title
        legend.text = caption
        heading.visibility = if (showTitle && title.isNotEmpty()) View.VISIBLE else View.GONE
        legend.visibility = if (showLegend && caption.isNotEmpty()) View.VISIBLE else View.GONE
        sample.contentDescription = listOfNotNull(title.ifEmpty { "Videoclipul invitației" },
            entries.getValue("alt").clean().takeIf { it.isNotBlank() }).joinToString(" · ")
    }
    listOf("title","caption","alt").forEach { entries.getValue(it).typographyWatch(::update) }
    update()
    add(sheet, 16)
    sample
}

private fun WorkspaceFlow.videoControl(label: String, icon: Int): Button {
    val button = button(label, false) {}
    val shape = requireNotNull(activity.getDrawable(icon)).mutate()
    shape.setTint(ui.brandColor)
    shape.setBounds(0, 0, ui.iconPx(33), ui.iconPx(33))
    button.setCompoundDrawablesRelative(shape,null,null,null)
    button.compoundDrawablePadding = ui.gap(18)
    button.gravity = Gravity.START or Gravity.CENTER_VERTICAL
    val inset = (ui.minTouch - ui.gap(75)).coerceAtLeast(0) / 2
    button.background = android.graphics.drawable.InsetDrawable(ui.box(ui.paper, ui.directoryTint, 13),0,inset,0,inset)
    button.setPaddingRelative(ui.gap(23), inset + ui.gap(6), ui.gap(14), inset + ui.gap(6))
    button.minHeight = ui.minTouch
    button.minimumHeight = ui.minTouch
    (button.layoutParams as LinearLayout.LayoutParams).topMargin = ui.gap(10)
    return button
}

internal class VideoFields(
    val validate: () -> Boolean,
    val connect: (Int, () -> Boolean) -> Unit
)

internal fun Studio.videoFields(content: JSONObject, entries: Map<String, EditText>, controlsStart: Int): VideoFields {
    val url = entries.getValue("url")
    url.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
    url.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
    val caption = entries.getValue("caption")
    val posterId = content.planString("posterMediaId")
    val hasPoster = posterId != null || content.planString("posterUrl") != null
    // Keep the original label/editor pairs and all validation listeners intact.
    val stack = flow.ui.content
    val fields = (controlsStart until stack.childCount).map { stack.getChildAt(it) }
    stack.removeViews(controlsStart, fields.size)
    val sample = videoPaper(content, entries)
    flow.add(flow.ui.text("Video", 33, 740, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, 16)
    val check = flow.videoControl("Verifică videoclipul", R.drawable.studio_play)
    val pick = flow.videoControl(if (hasPoster) "Înlocuiește coperta" else "Imagine de copertă", R.drawable.studio_photo)
    val remove = if (hasPoster) flow.videoControl("Elimină coperta", R.drawable.studio_undo) else null
    val showCaption = flow.check("Afișează legenda", true)
    var previousCaption = ""
    showCaption.setOnCheckedChangeListener { _, visible ->
        if (visible) {
            caption.setText(previousCaption)
            caption.setSelection(caption.length())
            caption.isEnabled = true
        } else {
            previousCaption = caption.text.toString()
            caption.clearFocus()
            caption.setText("")
            caption.isEnabled = false
        }
    }
    val captionNotice = flow.text("Legenda va fi eliminată când aplici modificările. Bifează din nou pentru a recupera textul.")
    captionNotice.visibility = View.GONE
    showCaption.setOnClickListener {
        captionNotice.visibility = if (!showCaption.isChecked && previousCaption.isNotBlank()) View.VISIBLE else View.GONE
    }
    val done = flow.button("Gata") {}
    flow.button("Schimbă linkul video", false) {
        url.requestFocus()
        url.selectAll()
        flow.ui.scroll.smoothScrollTo(0, (url.top - flow.ui.px(80)).coerceAtLeast(0))
    }
    fields.forEach { stack.addView(it) }
    flow.text("MP4 sau WebM. Redarea începe numai la cerere, în aplicația aleasă pe telefon. Legenda apare sub videoclip.")
    val external = if (posterId == null) flow.input("Poster extern opțional",
        content.planString("posterUrl").orEmpty(), InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI, 2048) else null
    if (external != null) flow.text("Pentru confidențialitate, aplicația nu descarcă automat postere externe. Poți alege o imagine din telefon.")
    fun video(): URI? {
        val link = externalMediaLink(url.clean())
        val issue = when {
            link == null -> "Introdu un link video HTTPS valid."
            !link.hasVideoFormat() -> "Alege un videoclip MP4 sau WebM."
            else -> return link
        }
        url.requestFocus()
        flow.message(issue)
        return null
    }
    fun validate(): Boolean {
        if (video() == null) return false
        if (external != null) {
            val value = external.clean()
            if (value.isNotEmpty() && externalMediaLink(value) == null) {
                external.requestFocus()
                flow.message("Introdu o adresă HTTPS validă pentru imaginea de copertă.")
                return false
            }
            if (value.isNotBlank() || content.has("posterUrl")) content.put("posterUrl", value)
        }
        return true
    }
    return VideoFields(::validate) { index, apply ->
        fun verify() {
            video()?.let { link -> flow.confirmVideo(link, apply) }
        }
        done.setOnClickListener { if (apply()) editor() }
        check.setOnClickListener { verify() }
        sample.setOnClickListener { verify() }
        val slot = PhotoSlot(index, poster = true)
        pick.setOnClickListener {
            if (canWrite && apply()) pickStudioPhoto(slot)
        }
        chooseDraftPhoto(slot, apply)
        if (posterId != null) flow.button("Ajustează încadrarea copertei", false) {
            if (!canWrite || !apply()) return@button
            flow.request(call = { readStudioPhoto(event.id, posterId) }, failure = { error ->
                if (error is ApiError && error.status == 403) flow.restricted()
                else flow.message("Imaginea nu este disponibilă. Reîncearcă după scanare.")
            }) { bitmap -> StudioCropEditor(this@videoFields, slot, bitmap, posterId).show() }
        }
        remove?.setOnClickListener {
            flow.confirm("Elimini coperta?", "Videoclipul și legenda rămân în schiță.", "Elimină") {
                if (!canWrite) return@confirm
                external?.setText("")
                if (apply()) {
                    edit {
                        val target = sections.getJSONObject(index).getJSONObject("content")
                        for (key in listOf("posterMediaId", "posterFileName", "posterUrl")) target.remove(key)
                    }
                    sectionEditor(index)
                }
            }
        }
    }
}
