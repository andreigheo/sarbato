package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.drawable.InsetDrawable
import android.text.SpannableStringBuilder
import android.text.Spanned
import android.text.style.DynamicDrawableSpan
import android.text.style.ImageSpan
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import java.time.LocalDate

internal val BudgetSession.tallOverview: Boolean
    get() = flow.ui.height >= flow.ui.px(1000) && flow.activity.resources.configuration.fontScale <= 1.15f

internal fun BudgetSession.budgetHeading(create: Pair<String, () -> Unit>?) {
    val event = flow.event
    val ui = flow.ui
    flow.beginPage("Buget") { flow.home() }
    if (flow.eventTabs("Buget")) {
        flow.accountHeader(true) { flow.notifications(origin = InboxOrigin.BUDGET) }
    } else {
        // Landscape and enlarged text can hide the bottom navigation.
        ui.accessHeader({ flow.back() })
    }
    val heading = if (tallOverview) 54 else 48
    flow.add(ui.text(event.title, heading, 780, true).apply { gravity = Gravity.START }, if (tallOverview) 36 else 16)
    flow.eventMetadata()
    budgetRule(if (tallOverview) 28 else 16)
    val strip = LinearLayout(flow.activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.gap(58)
    }
    strip.addView(ui.text("Buget", heading, 780, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, LinearLayout.LayoutParams(0, -2, 1f))
    if (create != null) {
        val (label, action) = create
        strip.addView(flow.formButton(label, true, action).apply {
            val plus = ui.inlineIcon(R.drawable.people_directory_plus, 36).apply { setTint(currentTextColor) }
            text = SpannableStringBuilder(label).apply {
                setSpan(ImageSpan(plus, DynamicDrawableSpan.ALIGN_CENTER), 0, length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            }
            contentDescription = label
            tooltipText = label
            background = InsetDrawable(background, (ui.minTouch - ui.iconPx(70)) / 2)
            minWidth = 0
            minimumWidth = 0
            setPadding(0, 0, 0, 0)
        }, ui.minTouch, ui.minTouch)
    }
    flow.add(strip, 8)
}

internal fun BudgetSession.budgetRule(top: Int = 0) {
    val ui = flow.ui
    ui.add(View(flow.activity).apply { setBackgroundColor(ui.directoryRule) },
        ui.px(444), maxOf(1, ui.px(1)), ui.gap(top))
}

internal fun WorkspaceFlow.budgetAction(label: String, primary: Boolean = true, click: () -> Unit) =
    formButton(label, primary, click).apply {
        val inset = ui.minTouch / 12
        background = InsetDrawable(background, 0, inset, 0, inset)
        val vertical = inset + ui.gap(7)
        setPadding(ui.gap(12), vertical, ui.gap(12), vertical)
        isSingleLine = false
    }.also { add(it, 5) }

internal fun WorkspaceFlow.budgetCard(title: String, detail: String, click: (() -> Unit)? = null) =
    card(title, detail, click).apply {
        val pad = ui.gap(12)
        setPadding(pad, ui.gap(9), pad, ui.gap(9))
        if (click == null) minimumHeight = 0
        (layoutParams as LinearLayout.LayoutParams).topMargin = ui.gap(9)
    }

internal fun BudgetSession.categoryRow(name: String, description: String?, allocated: Long, open: () -> Unit) {
    val ui = flow.ui
    val icon = when (name.trim().lowercase(planRo)) {
        "locație", "locatie", "sală" -> "venue"
        "foto", "foto și video", "foto-video", "fotografie" -> "photo"
        "muzică", "muzica", "dj" -> "music"
        "cazare" -> "bed"
        "flori și decor", "flori", "decor" -> "flowers"
        "transport" -> "ride"
        "meniu", "catering" -> "meal"
        "sonorizare", "tehnic" -> "speakers"
        else -> "wallet"
    }
    val row = flow.card("", click = open)
    row.removeAllViews()
    (row.layoutParams as LinearLayout.LayoutParams).topMargin = 0
    row.background = null
    row.orientation = LinearLayout.HORIZONTAL
    row.gravity = Gravity.CENTER_VERTICAL
    row.setPadding(ui.gap(8), ui.gap(7), 0, ui.gap(7))
    row.addView(android.widget.ImageView(flow.activity).apply {
        val symbol = when (icon) {
            "ride" -> ui.inlineIcon(R.drawable.people_directory_ride, 39)
            "meal" -> ui.inlineIcon(R.drawable.people_directory_meal, 39)
            else -> ui.setupIcon(icon, 39, ui.ink)
        }
        setImageDrawable(symbol)
        setColorFilter(ui.ink)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, ui.iconPx(39), ui.iconPx(39))
    val amount = ui.text(money(allocated), 22, 530).apply { gravity = Gravity.END }
    val stacked = flow.activity.resources.configuration.fontScale > 1.25f ||
        amount.paint.measureText(amount.text.toString()) > ui.px(175)
    val labels = LinearLayout(flow.activity).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(ui.gap(22), 0, ui.gap(8), 0)
        addView(ui.text(name, 23, 650).apply { gravity = Gravity.START })
        if (stacked) addView(amount.apply { gravity = Gravity.START })
        if (description != null) {
            addView(ui.text(description, 18, explicitColor = ui.directoryMuted).apply { gravity = Gravity.START })
        }
    }
    row.addView(labels, LinearLayout.LayoutParams(0, -2, 1f))
    if (!stacked) row.addView(amount)
    row.addView(ui.art(R.drawable.people_directory_next).apply {
        setColorFilter(ui.ink)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, LinearLayout.LayoutParams(ui.iconPx(28), ui.iconPx(28)).apply { marginStart = ui.gap(18) })
    budgetRule()
}

internal fun BudgetSession.chooseExpenseItem() {
    val eligible = items.filter { it.optString("status") != "CANCELLED" }
    val groups = categories.filter { group -> eligible.any { it.planId("categoryId") == group.planId() } }
    if (groups.isEmpty()) {
        flow.message("Adaugă o poziție într-o categorie de buget.")
        return
    }
    controls.choose("Categorie", groups.map { it.getString("name") }) { index ->
        val options = eligible.filter { it.planId("categoryId") == groups[index].planId() }
        controls.choose("Poziție și furnizor", options.map { line ->
            listOfNotNull(line.getString("name"), booking(line)?.vendorTitle(), money(line.itemTotal())).joinToString(" · ")
        }) { position -> expenseForm(options[position]) }
    }
}

internal fun org.json.JSONObject.vendorTitle() = optJSONObject("vendorSnapshot")?.planString("displayName")
    ?: getString("title")

internal fun BudgetSession.budgetBar(limit: Long, paid: Long, due: Long = 0, unallocated: Long? = null) {
    val ui = flow.ui
    val sage = 0xff94b797.toInt()
    val grey = if (ui.dark) 0xff716675.toInt() else 0xffd5d3d5.toInt()
    val over = 0xffe8583f.toInt()
    val total = maxOf(1L, limit, paid + due)
    val reserved = if (unallocated == null) 0L else (limit - unallocated.coerceAtLeast(0) - paid - due).coerceAtLeast(0)
    val neutral = if (ui.dark) 0xff4b4150.toInt() else 0xffeadfe9.toInt()
    val bar = object : View(flow.activity) {
        private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
        private val mask = Path()
        override fun onDraw(canvas: Canvas) {
            val rect = RectF(0f, 0f, width.toFloat(), height.toFloat())
            mask.rewind()
            mask.addRoundRect(rect, height / 2f, height / 2f, Path.Direction.CW)
            val state = canvas.save()
            canvas.clipPath(mask)
            canvas.drawColor(grey)
            fun fill(amount: Long, tint: Int) {
                paint.color = tint
                canvas.drawRect(0f, 0f, width * (amount.toDouble() / total).toFloat(), rect.bottom, paint)
            }
            if (reserved > 0) fill(paid + due + reserved, neutral)
            if (paid + due > limit) fill(total, over)
            fill(minOf(limit, paid + due), sage)
            fill(minOf(limit, paid), ui.brandColor)
            canvas.restoreToCount(state)
        }
    }
    if (unallocated == null) {
        ui.add(bar, ui.px(444), ui.gap(22), ui.gap(10))
        return
    }
    ui.add(bar, ui.px(444), ui.gap(24), ui.gap(11))
    if (paid + due > limit - unallocated) flow.text("Angajamentele depășesc alocările de categorie. Graficul reflectă soldul bugetului total.")
    for ((label, pair) in listOf("Achitat" to (paid to ui.brandColor), "De plată" to (due to sage),
        "Alocat liber" to (reserved to neutral), "Nealocat" to (unallocated.coerceAtLeast(0) to grey))) {
        if (pair.second == neutral && reserved == 0L) continue
        val row = LinearLayout(flow.activity).apply { gravity = Gravity.CENTER_VERTICAL }
        row.addView(View(flow.activity).apply { background = ui.box(pair.second, radius = 4) }, ui.iconPx(21), ui.iconPx(21))
        row.addView(ui.text(label,22).apply { setPadding(ui.gap(14),0,ui.gap(6),0); gravity = Gravity.START },
            LinearLayout.LayoutParams(0,-2,1f))
        row.addView(ui.text(money(pair.first),22,530).apply {
            gravity = Gravity.END
            maxWidth = ui.px(260)
        })
        flow.add(row, 8)
    }
}

internal fun BudgetSession.paymentRow(day: LocalDate?, title: String, description: String, amount: Long,
                                      installment: Boolean, shortList: Boolean, open: () -> Unit) {
    val ui = flow.ui
    val row = flow.card("", click = open)
    row.removeAllViews()
    row.background = null
    row.orientation = LinearLayout.HORIZONTAL
    row.gravity = Gravity.CENTER_VERTICAL
    (row.layoutParams as LinearLayout.LayoutParams).topMargin = 0
    val rowPadding = ui.gap(if (installment || ui.height >= ui.px(900)) 17 else 7)
    if (shortList) row.minimumHeight = ui.controlHeight(if (installment) 136 else 140)
    val value = ui.text(money(amount), 22, 740, explicitColor = ui.brandColor)
    val stacked = flow.activity.resources.configuration.fontScale > 1.25f ||
        value.paint.measureText(value.text.toString()) > ui.px(165)
    val spaced = shortList && day != null && !stacked
    row.setPadding(if (spaced && installment) ui.gap(22) else 0, rowPadding, 0, rowPadding)
    if (day != null) {
        val month = day.month.getDisplayName(java.time.format.TextStyle.SHORT, planRo).trimEnd('.').uppercase(planRo)
        row.addView(ui.text("${day.dayOfMonth}\n$month", 21, 740, true).apply {
            gravity = Gravity.CENTER
            background = ui.box(if (ui.dark) 0xff453143.toInt() else 0xffeadfe9.toInt(), radius = 12)
            minimumWidth = ui.gap(if (spaced && !installment) 88 else 74)
            minimumHeight = minimumWidth
            maxWidth = ui.px(135)
            setPadding(ui.gap(5), ui.gap(4), ui.gap(5), ui.gap(4))
            contentDescription = day.planDate()
        }, -2, -2)
    }
    val content = LinearLayout(flow.activity).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(ui.gap(if (spaced) 32 else 14), 0, ui.gap(9), 0)
        addView(ui.text(title,23,650).apply { gravity = Gravity.START })
        addView(ui.text(description, 18, explicitColor = ui.directoryMuted).apply { gravity = Gravity.START })
        if (stacked) addView(value.apply { gravity = Gravity.START })
    }
    row.addView(content,LinearLayout.LayoutParams(0,-2,1f))
    if (!stacked) row.addView(value.apply { gravity = Gravity.END })
    if (!stacked) row.addView(ui.art(R.drawable.people_directory_next).apply {
        setColorFilter(ui.ink)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, LinearLayout.LayoutParams(ui.iconPx(26), ui.iconPx(26)).apply {
        marginStart = ui.gap(if (spaced) 38 else 12)
    })
    ui.add(View(flow.activity).apply { setBackgroundColor(if (ui.dark) 0xff665763.toInt() else 0xffe5dfe2.toInt()) },
        ui.px(444),maxOf(1,ui.px(1)))
}

internal fun BudgetSession.attribute(icon: Int, label: String, value: String, rowHeight: Int = 104): LinearLayout {
    val ui = flow.ui
    val row = LinearLayout(flow.activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.gap(if (ui.height >= ui.px(900) &&
            flow.activity.resources.configuration.fontScale <= 1.15f) rowHeight else 65)
        setPadding(0, ui.gap(8), 0, ui.gap(8))
        isScreenReaderFocusable = true
    }
    val iconBox = ui.px(32)
    row.addView(ui.art(icon).apply {
        ui.fitIcon(this, 34, iconBox)
        setColorFilter(ui.ink)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, iconBox, iconBox)
    val key = ui.text(label, 22, 630).apply {
        gravity = Gravity.START
    }
    val detail = ui.text(value, 22, 500)
    val stacked = flow.activity.resources.configuration.fontScale > 1.25f ||
        key.paint.measureText(label) + detail.paint.measureText(value) > ui.px(355)
    val fields = LinearLayout(flow.activity).apply {
        setPadding(if (stacked) ui.gap(13) else ui.px(24), 0, 0, 0)
        orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
        addView(key, if (stacked) -1 else -2, -2)
        detail.gravity = if (stacked) Gravity.START else Gravity.END
        addView(detail, if (stacked) LinearLayout.LayoutParams(-1, -2) else LinearLayout.LayoutParams(0, -2, 1f))
    }
    row.addView(fields, LinearLayout.LayoutParams(0, -2, 1f))
    ui.add(row, ui.px(444))
    ui.add(View(flow.activity).apply { setBackgroundColor(if (ui.dark) 0xff665763.toInt() else 0xffe5dfe2.toInt()) },
        ui.px(444), maxOf(1, ui.px(1)))
    return row
}

internal fun WorkspaceFlow.budgetStatusLabel(status: String, waiting: Boolean): android.widget.TextView {
    val tint = if (!waiting) ui.ink else if (ui.dark) 0xffffdda1.toInt() else 0xff753e0a.toInt()
    val fill = if (!waiting) ui.directoryTint else if (ui.dark) 0xff48311e.toInt() else 0xffffedcb.toInt()
    return ui.text(status,21,620,false,tint).apply {
        maxWidth = ui.px(444)
        background = ui.box(fill,radius = 15)
        setPadding(ui.gap(15),ui.gap(7),ui.gap(15),ui.gap(7))
        if (waiting) {
            val clock = requireNotNull(activity.getDrawable(R.drawable.reset_clock)).mutate()
            clock.setTint(tint)
            clock.setBounds(0, 0, ui.iconPx(27), ui.iconPx(27))
            setCompoundDrawablesRelative(clock,null,null,null)
            compoundDrawablePadding = ui.gap(11)
        }
    }
}
