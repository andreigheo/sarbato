package ro.sarbato.mobile

import android.content.res.ColorStateList
import android.graphics.drawable.Drawable
import android.graphics.drawable.RippleDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import java.time.LocalDate

private fun WorkspaceFlow.moreIcon(resource: Int, size: Int, color: Int = ui.ink): Drawable =
    requireNotNull(activity.getDrawable(resource)).mutate().apply {
        val edge = ui.iconPx(size)
        setBounds(0, 0, edge, edge)
        setTint(color)
    }

private fun WorkspaceFlow.directOperation(open: PlanSession.() -> Unit) = planning {
    directFromMore = true
    open()
}

internal fun WorkspaceFlow.more() {
    beginPage("Mai mult") { home() }
    ui.content.setPadding(0, 0, 0, ui.px(8))
    accountHeader(true, onNotifications = { notifications() })
    val grants = event.capabilities
    val start = Gravity.START or Gravity.CENTER_VERTICAL
    val feedback = ColorStateList.valueOf(0x337f627b)
    data class Gap(val headerWeight: Int, val tallExtra: Int)
    val gaps = mutableMapOf<View, Gap>()
    val rows = mutableListOf<View>()
    ui.add(ui.text("Mai mult", 59, 785, true).apply {
        gaps[this] = Gap(10, 45)
        gravity = start
        isAccessibilityHeading = true
        minHeight = ui.gap(76)
    }, ui.px(444), top = ui.gap(24))
    val detail = listOfNotNull(event.title, event.eventDate?.let { LocalDate.parse(it).planDate() } ?: "Data nu e stabilită",
        event.location).joinToString(" · ")
    ui.add(ui.text(detail, 22, 510, explicitColor = ui.directoryMuted).apply {
        gaps[this] = Gap(5, 22)
        gravity = start
        minHeight = ui.gap(29)
        val inset = ui.px(19) - ui.iconPx(27) / 2
        setPaddingRelative(inset, 0, 0, 0)
        setCompoundDrawablesRelative(moreIcon(R.drawable.calendar, 27, ui.brandColor), null, null, null)
        compoundDrawablePadding = ui.px(46) - inset - ui.iconPx(27)
    }, ui.px(444), top = ui.gap(5))
    if ("planning.read" in grants) {
        val search = formButton("Caută în eveniment", false) { search() }.apply {
            gaps[this] = Gap(3, 12)
            ui.style(this, 22, 490, false, ui.directoryMuted)
            gravity = start
            isSingleLine = false
            val fill = if (ui.dark) 0xff241d25.toInt() else 0xfff0edea.toInt()
            val surface = ui.box(fill, radius = 16).apply { setStroke(maxOf(1, ui.px(1)), ui.directoryRule) }
            background = RippleDrawable(feedback, surface, null)
            minHeight = ui.controlHeight(60)
            minimumHeight = minHeight
            val inset = ui.px(38) - ui.iconPx(32) / 2
            setPaddingRelative(inset, ui.px(6), ui.px(12), ui.px(6))
            setCompoundDrawablesRelative(moreIcon(R.drawable.people_directory_search, 32), null, null, null)
            compoundDrawablePadding = ui.px(70) - inset - ui.iconPx(32)
        }
        ui.add(search, ui.px(444), top = ui.gap(22))
    }

    fun heading(label: String, gap: Int, first: Boolean = false) {
        ui.add(ui.text(label, 18, 730, explicitColor = ui.directoryMuted).apply {
            gaps[this] = if (first) Gap(3, 11) else Gap(0, 5)
            gravity = start
            isAccessibilityHeading = true
            letterSpacing = .11f
            minHeight = ui.px(22)
        }, ui.px(426), top = ui.gap(gap))
    }
    // Keep the text and rules on the same column when icons stop scaling on wide screens.
    val rowInset = ui.px(28) - ui.iconPx(40) / 2
    val labelOffset = ui.px(76)
    fun row(label: String, icon: Int, end: Boolean = false, action: () -> Unit) {
        val item = formButton(label, false, action).apply {
            ui.style(this, 23, 580, false, ui.ink)
            gravity = start
            isSingleLine = false
            background = RippleDrawable(feedback, null, ui.box(ui.paper, radius = 12))
            minHeight = ui.controlHeight(60)
            minimumHeight = minHeight
            setPaddingRelative(rowInset, ui.px(5), ui.px(3), ui.px(5))
            setCompoundDrawablesRelative(moreIcon(icon, 40), null,
                moreIcon(R.drawable.people_directory_next, 28), null)
            compoundDrawablePadding = labelOffset - rowInset - ui.iconPx(40)
        }
        rows.add(item)
        ui.add(item, ui.px(444))
        if (!end) ui.add(View(activity).apply {
            background = android.graphics.drawable.InsetDrawable(
                android.graphics.drawable.ColorDrawable(ui.directoryRule), labelOffset, 0, ui.px(3), 0)
        }, ui.px(444), maxOf(1, ui.px(1)))
    }

    heading("ORGANIZARE", 29, first = true)
    ui.add(View(activity), 1, ui.px(12))
    if (grants.any { it in setOf("marketplace.read", "booking.read", "offer.read", "rfq.read") })
        row("Furnizori", R.drawable.more_suppliers) { vendors() }
    if ("invitation.read" in grants) row("Inspirație", R.drawable.more_inspiration) {
        directOperation { if (requireAccess("invitation.read")) inspiration() }
    }
    if ("wedding_day.read" in grants) row("Ziua evenimentului", R.drawable.more_day) {
        directOperation { if (requireAccess("wedding_day.read")) coordination() }
    }
    row("După eveniment", R.drawable.more_after, end = true) { directOperation { closing() } }
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) }, ui.px(424),
        maxOf(1, ui.px(1)), ui.px(6))

    heading("SPAȚIUL MEU", 21)
    ui.add(View(activity), 1, ui.px(6))
    if ("team.read" in grants) row("Echipă", R.drawable.more_team) { team() }
    if ("workspace.read" in grants) row("Activitate", R.drawable.more_activity) { history() }
    row("Unelte", R.drawable.more_tools) { moreTools() }
    row("Setări", R.drawable.more_settings, end = true) { accountSettings() }
    if (!eventTabs("Mai mult")) return

    // Measure wrapped names and scaled labels before using any spare space above the fixed bar.
    val parent = ui.scroll.parent as ViewGroup
    val viewport = parent.height - parent.paddingTop - parent.paddingBottom -
        (ui.scroll.layoutParams as ViewGroup.MarginLayoutParams).bottomMargin
    // At 500 px the title starts at 122 and the list has a 60 px row rhythm.
    // Fit those positions on taller screens without enlarging text or icons.
    val headerShare = ((880f - viewport / ui.density) / 120f).coerceIn(0f, 1f)
    ui.content.measure(View.MeasureSpec.makeMeasureSpec(ui.width, View.MeasureSpec.EXACTLY),
        View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED))
    val spare = viewport - ui.content.measuredHeight
    if (spare <= 0) return
    val headerSpace = (minOf(ui.px(80), spare * 7 / 10) * headerShare).toInt()
    val shares = gaps.values.sumOf { it.headerWeight }
    val rowSpace = rows.associateWith { (ui.px(60) - it.measuredHeight).coerceAtLeast(0) }
    val extra = gaps.values.sumOf { ui.px(it.tallExtra) } + rowSpace.values.sum()
    val tallShare = (1f - headerShare) * minOf(1f, spare * .8f / extra.coerceAtLeast(1))
    rowSpace.forEach { (row, room) ->
        val increase = (room * tallShare).toInt()
        if (increase > 0) row.minimumHeight = row.measuredHeight + increase
    }
    gaps.forEach { (view, gap) ->
        val params = view.layoutParams as ViewGroup.MarginLayoutParams
        params.topMargin += headerSpace * gap.headerWeight / shares +
            (ui.px(gap.tallExtra) * tallShare).toInt()
        view.layoutParams = params
    }
}

private fun WorkspaceFlow.moreTools() {
    sectionPage("Unelte", { more() })
    val grants = event.capabilities
    if (grants.any { it in setOf("guest.read", "rsvp.read", "menu.read", "seating.read",
            "transport.read", "accommodation.read") })
        linkRow("Logistică", R.drawable.people_directory_chair) { logistics() }
    if ("invitation.read" in grants) {
        linkRow("Studio de invitații", R.drawable.workspace_edit) { studio() }
        linkRow("Destinatari și răspunsuri", R.drawable.workspace_people) { distribution() }
    }
    linkRow("Instrumente și coordonare", R.drawable.workspace_plan) { operations() }
    if ("document.read" in grants) linkRow("Documente", R.drawable.plan_task_state) { documents() }
    if ("contract.read" in grants) linkRow("Contracte", R.drawable.workspace_edit) { contracts() }
    if ("copilot.read" in grants) linkRow("Asistent", R.drawable.workspace_more) { conversations() }
    if ("workspace.update" in grants && event.status == "active")
        linkRow("Configurarea evenimentului", R.drawable.workspace_edit) { onboarding() }
    if ("workspace.billing.read" in grants)
        linkRow("Abonamentul evenimentului", R.drawable.workspace_budget) { subscription() }
    linkRow("Schimbă evenimentul", R.drawable.workspace_home, access.identity.name) { refreshEvents() }
    button("Deconectare", false) { logout() }
}
