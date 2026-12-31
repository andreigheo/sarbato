package ro.sarbato.mobile

import android.animation.ValueAnimator
import android.content.res.ColorStateList
import android.graphics.*
import android.view.Gravity
import android.view.View
import android.widget.CheckBox
import android.widget.FrameLayout
import org.json.JSONObject

internal fun InviteActivity.directInvitation(
    sections: List<JSONObject>, design: JSONObject, guest: GuestCover, illustrated: Boolean, sectionRsvp: Boolean, envelope: Boolean = false
) {
    if (!illustrated && !envelope) label(guest.title, true)
    sections.forEachIndexed { index, section ->
        val cover = index == 0
        val width = when {
            cover && envelope -> ui.px(442)
            cover && illustrated -> minOf(ui.openingPaperWidth(), ui.px(448))
            illustrated -> ui.px(500)
            else -> ui.px(460)
        }
        val frame = (if (cover && envelope) ui.envelopeCard(section, design, width) else null)
            ?: ui.invitationSection(section, design, width, guestRsvp = sectionRsvp, guestCover = if (cover && illustrated && !envelope) guest else null)
        val content = section.getJSONObject("content")
        // A text-only opening can wrap its contents. Keep the original canvas
        // for authored artwork, photos, positioned text and envelope reveals.
        val plainOpening = cover && !envelope && !illustrated && design.optString("template") != "nocturne" &&
            content.planString("mediaId") == null &&
            content.optJSONArray("decorations").let { it == null || it.length() == 0 } &&
            !content.has("artDirection") && !content.has("sectionStyle") && !content.has("textStyles")
        if (plainOpening) {
            frame.minimumHeight = minOf(frame.minimumHeight, ui.gap(720), ui.height / 2)
        }
        ui.renderDecorations(frame, content, design.studioInk("accent", PLUM))
        val tallPaper = illustrated && !envelope && cover && ui.height >= ui.px(1210) &&
            resources.configuration.fontScale <= 1.15f
        ui.add(frame, width, top = when {
            plainOpening -> ui.gap(23)
            tallPaper -> ui.gap(76)
            cover -> ui.px(23)
            else -> 0
        })
        if (cover) {
            val confirm = (envelope || !illustrated) && guest.rsvp
            val program = action("Vezi programul", envelope || !confirm) { companionGuide() }
            if (tallPaper) {
                (program.layoutParams as android.widget.LinearLayout.LayoutParams).apply {
                    topMargin = ui.gap(112)
                    this.width = ui.px(452)
                    bottomMargin = ui.gap(18)
                }
                ui.style(program, 44, 700, false, PAPER)
                program.minHeight = ui.controlHeight(100)
                program.setPadding(ui.gap(12), ui.gap(9), ui.gap(12), ui.gap(9))
            }
            if (confirm) {
                val button = action("Confirmă prezența") { showRsvp() }
                if (!envelope) invitationButton(button, 408)
            }
        }
    }
}

internal fun EntryUi.openingPaperWidth() =
    ((height - px(145) - 3 * minTouch) * 100 / 204).coerceIn(px(248), px(455))

internal fun InviteActivity.guestPanels(
    experience: JSONObject, snapshot: JSONObject, back: () -> Unit, complete: (String) -> Unit
) {
    rsvpPage("Panouri", back)
    refreshGuestOnReturn = ::cover
    val design = snapshot.getJSONObject("settings")
    val hero = snapshot.getJSONObject("document").planItems("sections")
        .firstOrNull { it.optBoolean("visible", true) && it.studioKind() == "hero" }
    // Both positions keep the same panel proportions. Reserve the full touch
    // targets for partial opening and reduced motion below the artwork.
    val tallPaper = ui.height >= ui.px(1210) && resources.configuration.fontScale <= 1.15f
    val width = minOf(ui.openingPaperWidth(), ui.px(448))
    val frame = FrameLayout(this).apply {
        background = ui.box(experience.optString("backgroundColor").studioColor(ui.paper))
        clipToOutline = true
        elevation = ui.px(5).toFloat()
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    }
    val photo = experience.planString("coverMediaId")
    if (photo != null) frame.addView(guestArtwork(photo, cover = true).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, -1, -1)
    else if (hero != null) {
        val inside = ui.invitationSection(hero, design, width)
        ui.renderDecorations(inside, hero.getJSONObject("content"), design.studioInk("accent", PLUM))
        inside.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        frame.addView(inside, FrameLayout.LayoutParams(-1, -2, Gravity.CENTER))
    }
    val doors = CoverPanels(this, experience, fallback = snapshot.openingInitials(),
        stockDefault = openingStock(design.optString("template")), portrait = true)
    frame.stateDescription = doors.contentDescription
    doors.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    frame.addView(doors, -1, -1)
    ui.add(frame, width, width * 204 / 100, if (tallPaper) ui.gap(71) else ui.gap(30))
    val caption = hero?.optJSONObject("content")?.planString("openLabel") ?: "Deschide invitația"
    guestOpeningControls(frame, experience, caption, "Panourile invitației", "Închide panourile",
        { doors.progress = it }, complete)
}

internal fun InviteActivity.guestOpeningControls(
    frame: FrameLayout, experience: JSONObject, caption: String, description: String, close: String,
    update: (Float) -> Unit, complete: (String) -> Unit
) {
    experience.planString("frontMessage")?.let { label(it) }
    var animation: ValueAnimator? = null
    val systemReduced = !ValueAnimator.areAnimatorsEnabled()
    var reduced = systemReduced || link?.reduceOpeningMotion == true
    var partial = false
    var finished = false
    fun finishOnce(source: String) {
        if (finished || !frame.isAttachedToWindow || isDestroyed || isFinishing) return
        finished = true
        animation?.cancel()
        complete(source)
    }
    frame.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
        override fun onViewAttachedToWindow(view: View) = Unit
        override fun onViewDetachedFromWindow(view: View) {
            animation?.cancel()
            animation = null
        }
    })
    val reduceMotion = CheckBox(this).apply {
        text = "Redu mișcarea"
        ui.style(this, 21, 550, false, ui.ink)
        buttonTintList = ColorStateList.valueOf(ui.brandColor)
        minHeight = ui.minTouch
        isSaveEnabled = false
        isChecked = reduced
        isEnabled = !systemReduced
    }
    lateinit var refresh: () -> Unit
    val open = action(caption) {
        if (animation != null || reduced || !ValueAnimator.areAnimatorsEnabled()) {
            finishOnce("skip")
        } else {
            val animator = ValueAnimator.ofFloat(0f, 1f)
            animation = animator
            animator.duration = experience.optLong("durationMs", 1800L).coerceIn(700L, 3200L)
            animator.addUpdateListener {
                val progress = it.animatedValue as Float
                update(progress)
                if (progress >= 1f) finishOnce("cover")
            }
            refresh()
            animator.start()
        }
    }
    frame.setOnClickListener { open.performClick() }
    val alternative = action("Sari peste animație", false) {
        if (!reduced) finishOnce("skip")
        else {
            partial = !partial
            refresh()
        }
    }
    ui.add(reduceMotion, ui.px(444), top = ui.px(12))
    refresh = {
        val playing = animation != null
        frame.contentDescription = description + when {
            partial -> " · Deschidere parțială"
            reduced -> " · Mișcare redusă"
            else -> ""
        }
        update(if (partial) .56f else 0f)
        open.text = when {
            playing -> "Sari peste animație"
            partial -> "Sari la invitație"
            else -> caption
        }
        if (playing || partial) {
            open.background = ui.box(ui.paper, ui.brandColor)
            open.setTextColor(ui.brandColor)
        } else {
            open.background = ui.box(ui.brandColor)
            open.setTextColor(ui.paper)
        }
        alternative.visibility = if (playing) View.GONE else View.VISIBLE
        alternative.text = when {
            !reduced -> "Sari peste animație"
            partial -> close
            else -> "Întredeschide"
        }
        reduceMotion.visibility = alternative.visibility
    }
    reduceMotion.setOnCheckedChangeListener { _, checked ->
        link?.reduceOpeningMotion = checked
        reduced = checked || !ValueAnimator.areAnimatorsEnabled()
        partial = false
        refresh()
    }
    refresh()
}

// Keep both halves of the configured seal attached to their respective inside edges.
internal fun drawSplitDoors(canvas: Canvas, width: Float, height: Float, color: Int, stock: Shader?,
                            progress: Float, seal: (Float, Float, Float) -> Unit) {
    if (progress >= 1f || width <= 0f || height <= 0f) return
    val half = width / 2f
    val middle = height / 2f
    val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    for (side in intArrayOf(-1, 1)) {
        canvas.save()
        canvas.translate(side * half * progress, 0f)
        canvas.clipRect(if (side < 0) 0f else half, 0f, if (side < 0) half else width, height)
        canvas.save()
        if (side > 0) canvas.scale(-1f, 1f, half, middle)
        // Preserve the outer floral border as the inner edge recedes.
        canvas.translate(half * progress, 0f)
        canvas.scale(half * (1f - progress) / 100f, height / 400f)
        paint.color = color
        paint.style = Paint.Style.FILL
        canvas.drawRect(0f, 0f, 100f, 400f, paint)
        if (stock != null) {
            paint.shader = stock
            canvas.drawRect(0f, 0f, 100f, 400f, paint)
        }
        paint.shader = LinearGradient(0f, 0f, 100f, 0f,
            intArrayOf(0x49000000, 0x18ffffff, 0x00000000, 0x4a000000, 0x95000000.toInt()),
            floatArrayOf(0f, .05f, .78f, .98f, 1f), Shader.TileMode.CLAMP)
        canvas.drawRect(0f, 0f, 100f, 400f, paint)
        paint.shader = null
        for (lower in listOf(false, true)) {
            canvas.save()
            if (lower) canvas.scale(1f, -1f, 50f, 200f)
            paint.style = Paint.Style.STROKE
            paint.strokeWidth = 1.1f
            paint.color = 0xffe6bd77.toInt()
            canvas.drawPath(Path().apply {
                moveTo(10f, 200f)
                lineTo(10f, 26f)
                quadTo(24f, 23f, 26f, 10f)
                lineTo(94f, 10f)
            }, paint)
            canvas.translate(55f, 64f)
            canvas.drawPath(Path().apply {
                moveTo(-38f, 64f)
                cubicTo(-24f, -2f, -8f, 42f, 17f, -25f)
                quadTo(21f, -35f, 32f, -36f)
            }, paint)
            paint.style = Paint.Style.FILL
            for (i in 0..7) {
                canvas.save()
                canvas.rotate(i * 45f)
                paint.color = 0xffb5a052.toInt()
                canvas.drawPath(Path().apply {
                    moveTo(0f, -15f)
                    quadTo(-9f, -30f, 2f, -39f)
                    quadTo(8f, -28f, 0f, -15f)
                }, paint)
                canvas.restore()
            }
            paint.shader = LinearGradient(0f, -26f, 0f, 0f,
                intArrayOf(0xffffe8a7.toInt(), 0xffe94a26.toInt(), 0xff840d17.toInt()), null, Shader.TileMode.CLAMP)
            for (layer in 0..2) {
                repeat(9) {
                    canvas.rotate(40f)
                    canvas.drawOval(-9f, -26f, 9f, 0f, paint)
                }
                canvas.scale(.72f, .72f)
                canvas.rotate(20f)
            }
            paint.shader = null
            paint.color = 0xfff0c672.toInt()
            canvas.drawCircle(0f, 0f, 10f, paint)
            canvas.restore()
        }
        canvas.restore()
        seal(half, middle, width * .185f)
        canvas.restore()
    }
}
