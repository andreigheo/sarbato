package ro.sarbato.mobile

import android.graphics.Color
import android.graphics.drawable.Drawable
import android.text.SpannableStringBuilder
import android.text.Spanned
import android.text.style.DynamicDrawableSpan
import android.text.style.ImageSpan
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.*
import java.time.LocalDate

internal fun WorkspaceFlow.centerIcon(button: Button, icon: Drawable) {
    val gap = ui.gap(14)
    button.compoundDrawablePadding = gap
    button.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
        val inset = (button.width - button.paint.measureText(button.text.toString()).toInt() -
            icon.bounds.width() - gap) / 2
        val fits = inset >= ui.gap(14)
        if (fits != (button.compoundDrawablesRelative[0] != null))
            button.setCompoundDrawablesRelative(if (fits) icon else null, null, null, null)
        val start = if (fits) inset else ui.gap(14)
        if (button.paddingStart != start)
            button.setPaddingRelative(start, button.paddingTop, ui.gap(14), button.paddingBottom)
        button.gravity = if (fits) Gravity.START or Gravity.CENTER_VERTICAL else Gravity.CENTER
    }
}

internal fun WorkspaceFlow.showAddIcon(button: Button) {
    button.apply {
        val plus = ui.inlineIcon(R.drawable.people_directory_plus, 30).apply { setTint(currentTextColor) }
        val space = ui.gap(14)
        val group = kotlin.math.ceil(paint.measureText(text.toString())).toInt() + space + plus.bounds.width()
        val inset = (ui.px(444) - group) / 2 - ui.gap(2)
        if (inset >= paddingStart) {
            setPaddingRelative(inset, paddingTop, inset, paddingBottom)
            compoundDrawablePadding = space
            setCompoundDrawablesRelative(plus, null, null, null)
        }
    }
}

internal fun WorkspaceFlow.eventMetadata(missingDate: String? = null) {
    val date = event.eventDate?.let { LocalDate.parse(it).planDate() }
    val details = SpannableStringBuilder()
    fun detail(icon: Int, label: String) {
        if (details.isNotEmpty()) details.append("   ")
        val symbol = ui.inlineIcon(icon, 28).apply { setTint(ui.directoryMuted) }
        details.append("\uFFFC", ImageSpan(symbol, DynamicDrawableSpan.ALIGN_CENTER), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        details.append("\u00A0").append(label)
    }
    val shownDate = date ?: missingDate
    shownDate?.let { detail(R.drawable.calendar, it) }
    val location = event.location
    if (location != null) detail(R.drawable.event_entry_pin, location)
    else if (missingDate == null) {
        if (date != null) details.append(" · ")
        details.append(event.eventTypeLabel)
    }
    add(ui.text("", 21, 520, explicitColor = ui.directoryMuted).apply {
        gravity = Gravity.START
        text = details
        val contextLabel = location ?: event.eventTypeLabel.takeIf { missingDate == null }
        contentDescription = listOfNotNull(shownDate, contextLabel).joinToString(" · ")
    }, 8)
}

internal fun WorkspaceFlow.icon(image: Int, label: String, click: () -> Unit) =
    ImageButton(activity).apply {
        setImageResource(image)
        scaleType = ImageView.ScaleType.FIT_CENTER
        val inset = (ui.minTouch - ui.iconPx(36)) / 2
        setPadding(inset, inset, inset, inset)
        setColorFilter(ui.brandColor)
        setBackgroundColor(Color.TRANSPARENT)
        contentDescription = label
        setOnClickListener { click() }
    }

internal fun WorkspaceFlow.pairedActions(first: String, onFirst: () -> Unit, second: String, onSecond: () -> Unit,
                                      longerSecond: String = second): android.widget.Button {
    val buttons = listOf(planAction(first, false, onFirst), planAction(second, false, onSecond))
    val gap = ui.gap(12)
    val half = (ui.px(444) - gap) / 2
    // Measure both labels with the user's font settings before sharing a row.
    if (half < ui.minTouch || buttons.last().run {
            paint.measureText(longerSecond) + compoundPaddingLeft + compoundPaddingRight > half
        } || buttons.any {
            it.paint.measureText(it.text.toString()) + it.compoundPaddingLeft + it.compoundPaddingRight > half
        }) {
        buttons.forEach { add(it, 6) }
        return buttons.last()
    }
    val row = LinearLayout(activity)
    buttons.forEachIndexed { index, button ->
        row.addView(button, LinearLayout.LayoutParams(0, -2, 1f).apply {
            if (index == 1) marginStart = gap
        })
    }
    add(row, 6)
    return buttons.last()
}

internal fun WorkspaceFlow.sectionPage(title: String, back: () -> Unit, edit: (() -> Unit)? = null,
                                       settings: (() -> Unit)? = null,
                                       create: Pair<String, () -> Unit>? = null,
                                       calendar: (() -> Unit)? = null,
                                       filter: (() -> Unit)? = null,
                                       startTitle: Boolean = false,
                                       createBackground: Int? = null,
                                       options: Pair<String, () -> Unit>? = null,
                                       createIcon: Int = R.drawable.people_directory_plus,
                                       titleSize: Int = 32) {
    beginPage(title,back)
    val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    line.addView(icon(R.drawable.back,"Înapoi") { this@sectionPage.back() }.apply {
        if (titleSize > 32 && roomyPortrait) ui.fitIcon(this, 46)
    },ui.minTouch,ui.minTouch)
    line.addView(ui.text(title,titleSize,760,true).apply {
        isAccessibilityHeading = true
        if (titleSize > 32) translationY = ui.gap(4).toFloat()
        if (startTitle) {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            setPaddingRelative(ui.px(12), 0, 0, 0)
        }
    },
        LinearLayout.LayoutParams(0,-2,1f))
    if (calendar != null) line.addView(icon(R.drawable.calendar,"Deschide calendarul",calendar),ui.minTouch,ui.minTouch)
    val action = when {
        options != null -> icon(R.drawable.contract_options, options.first, options.second)
        filter != null -> icon(R.drawable.people_directory_filter, "Filtrează activitatea", filter)
        create != null -> icon(createIcon, create.first, create.second).apply {
            if (createBackground != null) {
                val inset = (ui.minTouch - ui.iconPx(72)).coerceAtLeast(0) / 2
                background = android.graphics.drawable.InsetDrawable(ui.box(createBackground, radius = 14), inset)
                // InsetDrawable supplies its own padding. Keep the plus smaller than its tile.
                val pad = (ui.minTouch - ui.iconPx(45)).coerceAtLeast(0) / 2
                setPadding(pad, pad, pad, pad)
                setColorFilter(if (createBackground == ui.brandColor) ui.paper else ui.brandColor)
            }
        }
        settings != null -> icon(R.drawable.more_settings, "Preferințe de notificare", settings).apply {
            ui.fitIcon(this, 68)
        }
        edit != null -> icon(R.drawable.workspace_edit,"Editează",edit)
        else -> View(activity)
    }
    if (action is ImageButton && titleSize > 32 && roomyPortrait && (edit != null || filter != null))
        ui.fitIcon(action, if (filter != null) 54 else 50)
    if (!startTitle || action is ImageButton) line.addView(action, ui.minTouch, ui.minTouch)
    ui.add(line, ui.px(466), top = ui.gap(if (startTitle) 13 else 16))
}

internal fun WorkspaceFlow.eventHeading(date: String) {
    beginPage(event.title) { select(null) }
    accountHeader(true)
    add(ui.text(event.title,53,780,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, 24)
    val subtitle = android.text.SpannableStringBuilder("${event.eventTypeLabel} · ${event.roleLabel}")
    fun detail(image: Int, label: String) {
        val symbol = requireNotNull(activity.getDrawable(image)).mutate().apply {
            setTint(ui.directoryMuted)
            setBounds(0, 0, ui.iconPx(28), ui.iconPx(28))
        }
        val start = subtitle.length + 1
        // Keep the calendar or pin with the first word when a longer event
        // type wraps. Preserve the normal spaces for Android's text reader.
        val noBreak = android.os.Build.VERSION.SDK_INT >= 35
        subtitle.append(if (noBreak) " · " else " ·\u00A0").append(label)
        subtitle.setSpan(android.text.style.ImageSpan(symbol, android.text.style.DynamicDrawableSpan.ALIGN_CENTER),
            start, start + 1, android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        if (android.os.Build.VERSION.SDK_INT >= 35 && label.isNotEmpty()) {
            subtitle.setSpan(android.text.style.LineBreakConfigSpan.createNoBreakSpan(),
                start, start + 2 + label.substringBefore(' ').length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        }
    }
    detail(R.drawable.calendar, date)
    event.location?.let { detail(R.drawable.event_entry_pin, it) }
    if (event.status == "archived") subtitle.append(" · Arhivat")
    add(ui.text("", 21, 550, explicitColor = ui.directoryMuted).apply {
        gravity = Gravity.START
        breakStrategy = android.text.Layout.BREAK_STRATEGY_BALANCED
        text = subtitle
        setPadding(0, 0, 0, ui.px(14))
    }, 15)
}

// A selected label must still fit when the user changes tabs. Reserve its bold
// width on every page, sharing the remaining space equally between the buttons.
internal fun EntryUi.segmentWidths(labels: List<String>, gutter: Int = 0, size: (String) -> Int): IntArray? {
    val available = px(444)
    val sample = text("", 22, 750)
    val widths = IntArray(labels.size) { i ->
        val label = labels[i]
        sample.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, fontPx(size(label)))
        val labelWidth = kotlin.math.ceil(sample.paint.measureText(label)).toInt()
        maxOf(minTouch, labelWidth + 2 * gap(6)) + 2 * gutter
    }
    if (widths.sum() > available) return null
    // Zero base width lets LinearLayout give equal shares to short labels.
    if (widths.all { it * labels.size <= available }) widths.fill(0)
    return widths
}

internal fun WorkspaceFlow.removeNavigation() {
    val bar = navigation ?: return
    navigation = null
    (bar.parent as? ViewGroup)?.removeView(bar)
    (ui.scroll.layoutParams as? FrameLayout.LayoutParams)?.let {
        it.bottomMargin = 0
        ui.scroll.layoutParams = it
    }
}

internal fun WorkspaceFlow.eventTabs(current: String = "Acasă"): Boolean {
    removeNavigation()
    val root = ui.scroll.parent as? FrameLayout ?: return false
    if (ui.height < ui.px(710) || ui.width < 5 * ui.minTouch || activity.resources.configuration.fontScale > 1.3f) return false
    val choices = LinearLayout(activity).apply { setBackgroundColor(ui.paper) }
    val widths = mutableListOf<Int>()
    val slot = ui.tabIcon(52)
    fun tab(name: String, image: Int, selectedImage: Int, action: () -> Unit) {
        val selected = name == current
        val item = ui.action(name, false, click = action).apply {
            minWidth = 0
            minimumWidth = 0
            // Reserve the selected weight on every page, so switching tabs never moves a label.
            ui.style(this, 19, 740, false, if (selected) PLUM else INK)
            widths += maxOf(ui.minTouch, kotlin.math.ceil(paint.measureText(name)).toInt() + ui.tabGap(4))
            if (!selected) fontVariationSettings = "'wght' 550"
            isSelected = selected
            background = android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper, radius = 14))
            val tile = selected && image == R.drawable.nav_plan
            val symbol = requireNotNull(activity.getDrawable(if (selected) selectedImage else image)).mutate()
            symbol.setTint(if (tile) ui.paper else currentTextColor)
            val graphic = if (tile) android.graphics.drawable.LayerDrawable(arrayOf(
                ui.box(PLUM, radius = 8), android.graphics.drawable.InsetDrawable(symbol, ui.tabIcon(7))
            )) else symbol
            val edge = ui.tabIcon(when {
                tile -> 48
                selected && selectedImage == R.drawable.more_selected -> 52
                else -> 40
            })
            // Preserve each symbol's optical size in a common slot above the label.
            val inset = (slot - edge) / 2
            val end = slot - edge - inset
            val aligned = android.graphics.drawable.InsetDrawable(graphic, inset, inset, end, end)
            aligned.setBounds(0, 0, slot, slot)
            setCompoundDrawables(null, aligned, null, null)
            compoundDrawablePadding = ui.tabGap(2)
            // TextView anchors the top drawable at paddingTop. Share unused
            // vertical space with the bottom edge without moving the label.
            val room = ui.minTouch + ui.tabGap(24) - 2 * ui.tabGap(6) - slot -
                compoundDrawablePadding - lineHeight - maxOf(1, ui.tabGap(2))
            val pad = minOf(ui.tabGap(8), room.coerceAtLeast(0) / 2)
            setPadding(0, pad, 0, pad)
        }
        choices.addView(item, LinearLayout.LayoutParams(0, -1, 1f))
    }
    val grants = event.capabilities
    tab("Acasă", R.drawable.people_directory_home, R.drawable.home_selected) { home() }
    if ("timeline.read" in grants) tab("Plan", R.drawable.nav_plan, R.drawable.nav_plan) { plan() }
    if ("guest.read" in grants) tab(if (event.eventType in setOf("wedding","baptism")) "Invitați" else "Participanți",
        R.drawable.workspace_people, R.drawable.people_directory_guests) { people() }
    if ("budget.read" in grants) tab("Buget", R.drawable.people_directory_budget, R.drawable.nav_wallet_selected) { budget() }
    tab("Mai mult", R.drawable.nav_more, R.drawable.more_selected) { more() }
    val spare = ui.width - widths.sum()
    if (spare < 0) return false
    val gutter = minOf(ui.px(20), spare)
    choices.setPadding(gutter - gutter * 2 / 5, ui.tabGap(6), gutter * 2 / 5, ui.tabGap(6))
    if (widths.max() > (ui.width - gutter) / widths.size) {
        // On compact screens the longer “Participanți” needs more than an equal share.
        widths.forEachIndexed { index, width -> choices.getChildAt(index).layoutParams.width = width }
    }
    val height = ui.minTouch + ui.tabGap(24)
    val container = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(View(activity).apply { setBackgroundColor(if (ui.dark) 0xff4b3c50.toInt() else 0xffe2dadd.toInt()) }, -1, maxOf(1, ui.tabGap(2)))
        addView(choices,-1,-1)
    }
    val lp = ui.scroll.layoutParams as FrameLayout.LayoutParams
    lp.bottomMargin = height
    ui.scroll.layoutParams = lp
    root.addView(container, FrameLayout.LayoutParams(-1,height,Gravity.BOTTOM))
    navigation = container
    return true
}

internal fun WorkspaceFlow.linkRow(label: String, image: Int, detail: String? = null, action: () -> Unit) =
    inboxRow(label, image, detail, null, action = action)

internal val WorkspaceFlow.roomyPortrait get() = ui.width / ui.density >= 360f &&
    ui.height > ui.width && ui.height >= ui.px(1020)

internal fun WorkspaceFlow.inboxRow(label: String, image: Int, detail: String?, unread: Boolean?,
                                    searchType: String? = null, cover: VendorCover? = null,
                                    balance: String? = null, action: () -> Unit): LinearLayout {
    val search = searchType != null
    val roomy = search && roomyPortrait
    val tall = ui.height >= ui.px(1020) && activity.resources.configuration.fontScale <= 1.15f
    val tallInbox = unread != null && tall
    val vendor = searchType == "vendor"
    val ledger = searchType == "payment_schedule" || searchType == "document"
    val line = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = when {
            vendor && tall -> ui.px(202)
            ledger && tall -> ui.px(114)
            search && tall -> ui.controlHeight(153)
            tallInbox -> maxOf(ui.minTouch, ui.px(118))
            unread != null -> ui.controlHeight(114)
            else -> ui.controlHeight(72)
        }
        val inset = ui.gap(4)
        setPadding(if (search || tallInbox) 0 else inset, ui.gap(9),
            if (tallInbox || vendor || ledger) 0 else inset, ui.gap(9))
        foreground = android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(0x22481138),null,ui.box(Color.WHITE))
        isFocusable = true
        setOnClickListener(pageClick(action))
    }
    fun mark(id: Int, size: Int) = ImageView(activity).apply {
        setImageResource(id)
        setColorFilter(if (id != R.drawable.tools_automation) ui.brandColor
            else if (ui.dark) 0xffff987f.toInt() else 0xffbc4027.toInt())
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        line.addView(this, ui.iconPx(size), ui.iconPx(size))
    }
    if (vendor) {
        val width = minOf(ui.px(if (tall) 176 else 80), ui.minTouch * 3)
        line.addView(vendorPicture(label, cover, compact = true, initialsLimit = width * 3 / 4).apply {
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, width, width * 3 / 4)
    } else if (search) {
        val slot = minOf(ui.px(if (ledger && tall) 58 else 50), ui.minTouch)
        val size = if (ledger && tall) 82 else 54
        val symbol = minOf(ui.iconPx(size), slot)
        mark(image, size).apply {
            layoutParams = LinearLayout.LayoutParams(slot, slot)
            val inset = (slot - symbol) / 2
            setPadding(inset, inset, inset, inset)
            if (searchType == "task") {
                val complete = image == R.drawable.plan_task_tick
                val frame = ui.box(if (complete) ui.brandColor else ui.paper, ui.directoryMuted, radius = 8)
                background = android.graphics.drawable.InsetDrawable(frame, slot / 6)
                if (complete) setColorFilter(ui.paper) else setImageDrawable(null)
                setPadding(slot / 4, slot / 4, slot / 4, slot / 4)
            }
        }
    } else if (unread == null) mark(image,34)
    else mark(image, 64).apply {
        background = ui.box(ui.directoryTint, radius = 15)
        if (tallInbox) {
            val side = minOf(ui.px(62), ui.minTouch + ui.gap(4))
            layoutParams = LinearLayout.LayoutParams(side, side)
        }
        val padding = if (tallInbox) layoutParams.width / 4 else ui.iconPx(15)
        setPadding(padding, padding, padding, padding)
    }
    val stack = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(if (search || tallInbox) ui.px(20) else ui.gap(20),0,ui.gap(8),0)
        val nameSize = when {
            roomy && vendor -> 49
            roomy -> 43
            tallInbox && roomyPortrait -> 40
            search -> 26
            else -> 24
        }
        addView(ui.text(label, nameSize, if (unread == true || vendor) 740 else 590).apply { gravity = Gravity.START },-1,-2)
        if (!detail.isNullOrBlank()) addView(ui.text(detail, if (roomy || tallInbox && roomyPortrait) 30 else 20, 440).apply {
            gravity = Gravity.START
            setPadding(0,ui.gap(6),0,0)
        },-1,-2)
    }
    line.addView(stack,LinearLayout.LayoutParams(0,-2,1f))
    if (!balance.isNullOrBlank()) {
        val amount = ui.text(balance, if (roomy) 39 else 24, 620).apply {
            contentDescription = "Rest de plată · $balance"
        }
        if (amount.paint.measureText(balance) <= ui.px(162) && activity.resources.configuration.fontScale <= 1.15f) {
            line.addView(amount, -2, -2)
        } else {
            amount.gravity = Gravity.START
            stack.addView(amount, -1, -2)
        }
    }
    if (unread == true) line.addView(View(activity).apply {
        background = ui.box(0xffef6455.toInt(), radius = 8)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, LinearLayout.LayoutParams(ui.gap(13),ui.gap(13)).apply { marginEnd = ui.px(14) })
    if (balance.isNullOrBlank() && searchType != "task") mark(R.drawable.people_directory_next, when {
        roomy || tallInbox && roomyPortrait -> 49
        search || unread != null -> 34
        else -> 22
    })
    val rowWidth = ui.px(if (tallInbox) 452 else 444)
    if (tallInbox) ui.add(line, rowWidth) else add(line,0)
    ui.add(View(activity).apply {
        setBackgroundColor(if (ui.dark) 0xff4b3b4c.toInt() else 0xffe6dfe3.toInt())
    }, rowWidth, ui.px(2).coerceAtLeast(1))
    return line
}

internal fun WorkspaceFlow.accountHeader(withNotifications: Boolean, onNotifications: () -> Unit = { notifications(origin = InboxOrigin.HOME) }) {
    val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val brand = ui.art(R.drawable.sarbato_wordmark,"Sarbato")
    if (!withNotifications) brand.translationY = ui.px(4).toFloat()
    line.addView(brand,ui.gap(144),ui.gap(68))
    line.addView(View(activity),LinearLayout.LayoutParams(0,1,1f))
    if (withNotifications) line.addView(icon(R.drawable.workspace_bell,"Notificări",onNotifications),ui.minTouch,ui.minTouch)
    val initials = access.identity.name.split(" ").filter { it.isNotBlank() }.take(2)
        .joinToString("") { it.take(1).uppercase(planRo) }
    val account = ui.action(initials,false) { accountSettings() }.apply {
        contentDescription = "Setările contului"
        if (initials.isNotEmpty()) {
            // The initials share a fixed touch target even when system text is enlarged.
            maxLines = 1
            val width = paint.measureText(initials).coerceAtLeast(1f)
            val scale = minOf(if (withNotifications) 1f else .88f, ui.minTouch * .56f / width)
            setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, textSize * scale)
        }
        background = android.graphics.drawable.InsetDrawable(
            ui.box(if (ui.dark) 0xff3a263d.toInt() else 0xffe6d4e4.toInt(),radius = 45),
            (ui.minTouch - ui.iconPx(70)) / 2)
        minWidth = 0
        setPadding(0,0,0,0)
    }
    line.addView(account,ui.minTouch,ui.minTouch)
    add(line,12)
}
