package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Shader
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import org.json.JSONObject
import kotlin.math.cos

internal fun InviteActivity.guestEnvelope(
    experience: JSONObject, snapshot: JSONObject, recipient: String, back: () -> Unit, complete: (String) -> Unit
) {
    rsvpPage(recipient, back)
    refreshGuestOnReturn = ::cover
    val design = snapshot.getJSONObject("settings")
    val template = design.optString("template")
    val hero = snapshot.getJSONObject("document").planItems("sections")
        .firstOrNull { it.optBoolean("visible", true) && it.studioKind() == "hero" }
    val content = hero?.optJSONObject("content")
    val photo = experience.planString("coverMediaId")
    val hue = snapshot.openingHue()
    val opening = experience.planString("opening")
    val illustrated = photo == null &&
        (opening == "model" || opening == null && experience.optString("style") == "envelope") &&
        ui.stationery(design) != null
    val frame: FrameLayout
    val update: (Float) -> Unit
    if (illustrated) {
        frame = FrameLayout(this)
        val outer = StationeryImage(this, template, 0, hue)
        frame.addView(StationeryImage(this, template, 1, hue), -1, -1)
        frame.addView(outer, -1, -1)
        val width = ui.openingPaperWidth()
        ui.add(frame, width, width * 204 / 100, ui.px(18))
        update = { progress -> outer.alpha = openingCoverAlpha(progress) }
    } else {
        if (template == "bujor") {
            // Leave room between the embroidered corners and the recipient.
            // Do not shrink the envelope or force an extra gap on short screens.
            val spare = (ui.height - ui.px(845) - 3 * ui.minTouch).coerceIn(0, ui.gap(124))
            if (spare > 0 && resources.configuration.fontScale <= 1.15f) {
                ui.content.setPadding(0, 0, 0, ui.gap(12))
                ui.content.addView(android.widget.Space(this), 0, LinearLayout.LayoutParams(1, spare))
            }
            ui.bujorBorder(hue)
        }
        val width = ui.px(460)
        val paperWidth = width * 86 / 100
        val scene = EnvelopeScene(this, experience, snapshot, template).apply {
            setBackgroundColor(experience.optString("backgroundColor").studioColor(ui.paper))
        }
        val paper = when {
            photo != null -> guestArtwork(photo, cover = true)
            hero != null -> (ui.envelopeCard(hero, design, paperWidth) ?: ui.invitationSection(hero, design, paperWidth)).also {
                ui.renderDecorations(it, hero.getJSONObject("content"), design.studioInk("accent", PLUM))
            }
            else -> ui.text(recipient, 32, 700, true).apply { setBackgroundColor(ui.paper) }
        }
        paper.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        scene.addView(paper, paperWidth, if (photo != null || hero == null) paperWidth * 137 / 100 else -2)
        frame = scene
        ui.add(frame, width, (ui.height - ui.px(275) - 3 * ui.minTouch).coerceIn(ui.px(440), ui.px(646)))
        update = { progress -> scene.progress = progress }
    }
    frame.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
    frame.accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    content?.planString("inscription")?.let { label(it) }
    val caption = content?.planString("openLabel") ?: if (illustrated) "Deschide invitația" else "Atinge sigiliul"
    val description = if (illustrated) "Coperta ilustrată a invitației" else "Plicul invitației"
    guestOpeningControls(frame, experience, caption, description, "Închide plicul", update, complete)
}

// Reuse only the two embroidered corners of the published Bujor stationery.
internal fun EntryUi.bujorBorder(hue: Int) {
    val strip = object : FrameLayout(activity) {
        private val edge = Paint(Paint.ANTI_ALIAS_FLAG)
        override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
            super.onSizeChanged(w, h, oldw, oldh)
            if (w == 0 || h == 0) return
            // Mirror the fade about the centre, preserving both embroidered corners.
            edge.shader = android.graphics.RadialGradient(0f, 0f, h * 1.06f,
                intArrayOf(paper and 0xffffff, paper and 0xffffff, paper),
                floatArrayOf(0f, .52f, 1f), Shader.TileMode.CLAMP)
        }
        override fun dispatchDraw(canvas: Canvas) {
            super.dispatchDraw(canvas)
            val half = width / 2f
            canvas.drawRect(0f, 0f, half, height.toFloat(), edge)
            canvas.save()
            canvas.scale(-1f, 1f, half, 0f)
            canvas.drawRect(0f, 0f, half, height.toFloat(), edge)
            canvas.restore()
        }
    }.apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        val size = px(500)
        val sheet = StationeryImage(activity, "bujor", 2, hue).apply { rotation = 180f }
        addView(sheet, FrameLayout.LayoutParams(size, size * 204 / 100).apply { topMargin = -px(44) })
        clipChildren = true
    }
    content.addView(strip, 0, LinearLayout.LayoutParams(px(500), px(90)))
}

// Only the undecorated, short version of Bujor uses this folded format. A
// richer hero must keep its own backgrounds, styles, photo and extra lines.
internal fun EntryUi.envelopeCard(hero: JSONObject, design: JSONObject, width: Int): FrameLayout? {
    if (design.optString("template") != "bujor" || design.has("editorStyle")) return null
    val content = hero.getJSONObject("content")
    val keys = listOf("eyebrow", "names", "date", "venue")
    if (content.keys().asSequence().any { key -> key !in keys &&
            key !in listOf("openLabel", "inscription", "sceneHue") && !content.isNull(key) }) return null
    val stock = stationery(design) ?: return null
    val ink = design.studioCopy().put("editorStyle", stock)
    val guest = activity is InviteActivity
    val inset = if (guest) width * 6 / 100 else 0
    val frame = FrameLayout(activity).apply {
        background = box(stock.optString("surface").studioColor(PAPER))
        clipToOutline = true
        elevation = px(5).toFloat()
        minimumHeight = width * 137 / 100
        // The folded card has a paper margin on all four sides. Keep the
        // same proportions inside the envelope and on the open invitation.
        addView(StationeryImage(activity, "bujor", 2, content.stationeryHue()),
            FrameLayout.LayoutParams(-1, -1).apply {
                setMargins(inset, inset, inset, inset * 2 / 3)
            })
    }
    val lines = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(px(12), width * 49 / 100, px(12), width * 25 / 100)
    }
    for (key in keys) {
        val raw = content.planString(key) ?: continue
        val title = key == "names"
        val value = if (key == "date") runCatching { java.time.LocalDate.parse(raw).planDate() }.getOrDefault(raw) else raw
        val line = text(value, if (title) 52 else 19, if (title) 600 else 680, title)
        applyStudioText(line, ink, content, key, title)
        if (title) {
            line.typeface = android.graphics.Typeface.create(studioTitleFace(design.studioFont()), android.graphics.Typeface.ITALIC)
            line.setTextColor(stock.optString("accent").studioColor())
        } else {
            line.isAllCaps = true
            line.letterSpacing = .11f
        }
        lines.addView(line, LinearLayout.LayoutParams(-1, -2).apply {
            val spacing = when (key) { "names" -> 18; "date" -> 28; "venue" -> 9; else -> 0 }
            topMargin = if (guest) gap(spacing) else px(spacing)
        })
    }
    frame.addView(lines, FrameLayout.LayoutParams(-1, -2, android.view.Gravity.CENTER))
    return frame
}

/** Layer the published page between the unfolded back and the front pocket. */
internal class EnvelopeScene(
    host: android.content.Context, experience: JSONObject, snapshot: JSONObject, template: String
) : FrameLayout(host) {
    private val stamp = CoverPanels(host, experience, fallback = snapshot.openingInitials(),
        stockDefault = openingStock(template))
    init { stateDescription = stamp.contentDescription }
    private val panel = experience.optString("panelColor").studioColor(PLUM)
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG)
    private val fold = Path()
    private val depth = LinearGradient(0f, 0f, 0f, 330f, 0x22ffffff, 0x66000000, Shader.TileMode.CLAMP)
    var progress = 0f
        set(value) { field = value; invalidate() }

    private fun fill(canvas: Canvas, overlay: Int = 0) {
        pen.style = Paint.Style.FILL
        pen.color = panel
        canvas.drawPath(fold, pen)
        stamp.guestTexture()?.let {
            pen.shader = it
            canvas.drawPath(fold, pen)
            pen.shader = null
        }
        if (overlay != 0) {
            pen.color = overlay
            canvas.drawPath(fold, pen)
        }
    }

    private fun flap(canvas: Canvas, fraction: Float) {
        val tip = 246f * fraction
        fold.rewind()
        fold.moveTo(10f, 0f)
        fold.lineTo(450f, 0f)
        fold.quadTo(450f, 26f * fraction, 431f, 45f * fraction)
        fold.lineTo(251f, tip * .95f)
        fold.quadTo(230f, tip * 1.04f, 209f, tip * .95f)
        fold.lineTo(29f, 45f * fraction)
        fold.quadTo(10f, 26f * fraction, 10f, 0f)
        if (fraction > 0) {
            canvas.save()
            canvas.translate(0f, 8f)
            pen.color = 0x59000000
            canvas.drawPath(fold, pen)
            canvas.restore()
        }
        fill(canvas, if (fraction < 0) 0x36000000 else 0x12ffffff)
        pen.shader = depth
        canvas.drawPath(fold, pen)
        pen.shader = null
    }

    // The letter is only a preview. Its controls become active on the full page.
    override fun onInterceptTouchEvent(event: android.view.MotionEvent) = true

    override fun dispatchDraw(canvas: Canvas) {
        val scale = minOf(width / 460f, height / 620f)
        if (scale <= 0f) return
        val lift = ((progress - .15f) / .41f).coerceIn(0f, 1f)
        val release = ((progress - .62f) / .38f).coerceIn(0f, 1f)
        val flapAngle = cos((progress / .46f).coerceAtMost(1f) * Math.PI).toFloat()
        canvas.save()
        canvas.translate((width - scale * 460f) / 2f, (height - scale * 620f) / 2f)
        canvas.scale(scale, scale)
        val y = 175f + 98f * lift + 656f * release
        canvas.translate(0f, y)
        pen.color = 0x3e000000
        canvas.drawRoundRect(10f, 6f, 450f, 342f, 18f, 18f, pen)
        fold.rewind()
        fold.addRoundRect(10f, 0f, 450f, 334f, 16f, 16f, Path.Direction.CW)
        fill(canvas, 0x4e000000)
        if (flapAngle < 0) flap(canvas, flapAngle)
        if (progress > .04f) {
            canvas.save()
            val top = 14f - 227f * lift - 700f * release
            canvas.clipRect(31f, top, 429f, 330f)
            canvas.translate(32f, top)
            val factor = 396f / getChildAt(0).width.coerceAtLeast(1)
            canvas.scale(factor, factor)
            super.dispatchDraw(canvas)
            canvas.restore()
        }
        fold.rewind()
        fold.moveTo(10f, 4f + lift * 63f)
        fold.lineTo(230f, 246f)
        fold.lineTo(450f, 4f + lift * 63f)
        fold.lineTo(450f, 319f)
        fold.quadTo(450f, 334f, 435f, 334f)
        fold.lineTo(25f, 334f)
        fold.quadTo(10f, 334f, 10f, 319f)
        fold.close()
        fill(canvas, 0x20000000)
        fold.rewind()
        fold.moveTo(13f, 328f)
        fold.lineTo(192f, 150f + lift * 42f)
        fold.quadTo(230f, 114f + lift * 42f, 268f, 150f + lift * 42f)
        fold.lineTo(447f, 328f)
        fold.quadTo(444f, 334f, 435f, 334f)
        fold.lineTo(25f, 334f)
        fold.close()
        fill(canvas)
        pen.shader = depth
        canvas.drawPath(fold, pen)
        pen.shader = null
        if (flapAngle > 0) flap(canvas, flapAngle)
        stamp.guestSeal(canvas, 230f, 197f + 9f * lift, 72f)
        canvas.restore()
    }
}
