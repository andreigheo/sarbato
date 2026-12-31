package ro.sarbato.mobile

import android.graphics.Color
import android.view.Gravity
import android.view.View
import android.widget.*

internal val WorkspaceFlow.peopleFamily: Boolean get() = event.eventType == "wedding" || event.eventType == "baptism"

internal fun WorkspaceFlow.personAvatar(name: String, size: Int = 62, green: Boolean = false) =
    ui.text(name.directoryInitials(), (size * .37f).toInt().coerceIn(19, 42), 710).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        background = ui.box(if (!green) ui.directoryTint else if (ui.dark) 0xff284431.toInt() else 0xffcbdcc5.toInt(),
            radius = size)
        setTextColor(ui.ink)
    }

internal fun WorkspaceFlow.peopleRow(title: String, detail: String = "", person: Boolean = false,
                                      action: (() -> Unit)? = null) =
    peopleRowContent(title, detail, person, null, action)

internal fun WorkspaceFlow.householdLink(icon: Int, title: String, detail: String = "", action: () -> Unit) =
    peopleRowContent(title, detail, false, icon, action)

internal fun WorkspaceFlow.teamRecipient(title: String, role: String) =
    peopleRowContent(title, role, true, null, null, recipient = true)

internal fun WorkspaceFlow.teamMemberRow(title: String, role: String, collaborator: Boolean, action: () -> Unit) =
    peopleRowContent(title, role, true, null, action, member = true, green = collaborator)

internal fun WorkspaceFlow.teamInvitationRow(email: String, role: String) =
    peopleRowContent(email, role, true, null, null, invitation = true)

private fun WorkspaceFlow.peopleRowContent(title: String, detail: String, person: Boolean, icon: Int?,
                                           action: (() -> Unit)?, recipient: Boolean = false, member: Boolean = false,
                                           green: Boolean = false, invitation: Boolean = false) {
    val wideAvatar = recipient && ui.width / ui.density >= 360f && activity.resources.configuration.fontScale <= 1.15f
    val tallMember = (member || invitation && roomyPortrait) && ui.height >= ui.px(1020) && activity.resources.configuration.fontScale <= 1.15f
    val folder = icon == R.drawable.document_folder
    val file = icon == R.drawable.contract_sheet
    val group = icon != null && !folder && !file && roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
    val guest = icon == R.drawable.plan_task_assignee
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = if (guest) maxOf(ui.minTouch, ui.px(122))
        else if (group) maxOf(ui.minTouch, ui.px(80))
        else if (tallMember) maxOf(ui.minTouch, ui.px(if (invitation) 98 else 110)) else ui.controlHeight(when {
            folder -> 132
            file -> 115
            person -> 100
            else -> 86
        })
        setPadding(0, ui.gap(10), 0, ui.gap(10))
    }
    if (person) {
        val avatar = directoryAvatar(title.removeSuffix(" (tu)"), when {
            tallMember -> 104
            wideAvatar -> 80
            else -> 62
        }, green)
        if (tallMember && roomyPortrait) {
            avatar.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(49))
            avatar.fitInitials(ui.gap(104))
        }
        row.addView(avatar)
        row.addView(View(activity), when {
            tallMember -> ui.px(24)
            wideAvatar -> ui.gap(37)
            else -> ui.gap(20)
        }, 1)
    } else if (icon != null) {
        val side = if (group) ui.px(48) else ui.gap(if (folder || file) 82 else 62)
        row.addView(ImageView(activity).apply {
            if (folder) background = ui.box(ui.directoryTint, radius = 13)
            setImageResource(icon)
            setColorFilter(ui.ink)
            ui.fitIcon(this, if (guest) 60 else if (group) 74 else if (file) 52 else 40, side, side)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, side, side)
        val inset = when {
            group -> 37
            folder -> 39
            file -> 31
            else -> 20
        }
        row.addView(Space(activity), ui.gap(inset), 1)
    }
    val largeLabel = group || tallMember && roomyPortrait
    val headingSize = when {
        group -> 49
        largeLabel && invitation -> 34
        largeLabel -> 43
        else -> 24
    }
    val heading = ui.text(title, headingSize, 670).apply { gravity = Gravity.START }
    val status = detail.takeIf { it.isNotEmpty() }?.let { ui.text(it, if (largeLabel && invitation) 23 else if (largeLabel) 35 else 20, 470, explicitColor = ui.directoryMuted) }
    val inline = icon != null && !folder && !guest && status != null &&
        heading.paint.measureText(title) + status.paint.measureText(detail) + ui.gap(if (file || group) 145 else 114) + ui.px(22) <= ui.px(444)
    val lines = LinearLayout(activity).apply {
        orientation = if (inline) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
        gravity = Gravity.CENTER_VERTICAL
        if (inline) addView(heading, LinearLayout.LayoutParams(0, -2, 1f)) else addView(heading)
        if (status != null) {
            if (recipient || member) {
                status.setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.rsvp_checked, if (tallMember) 36 else 26), null, null, null)
                status.compoundDrawablePadding = ui.gap(7)
            }
            status.gravity = if (inline) Gravity.END else Gravity.START
            status.setPaddingRelative(0, if (inline) 0 else ui.gap(4), if (inline) ui.gap(16) else 0, 0)
            addView(status, -2, -2)
        }
    }
    row.addView(lines, LinearLayout.LayoutParams(0, -2, 1f))
    if (action != null) {
        row.addView(ImageView(activity).apply {
            setImageResource(R.drawable.people_directory_next)
            setColorFilter(ui.ink)
            val side = ui.px(if (tallMember) 27 else 22)
            ui.fitIcon(this, if (group) 42 else if (tallMember) 46 else if (member) 34 else 22, side)
        }, ui.px(if (tallMember) 27 else 22), ui.px(if (tallMember) 27 else 22))
        row.isFocusable = true
        row.setOnClickListener { action() }
    }
    add(row, 0)
    directoryDivider()
}

internal fun WorkspaceFlow.peopleStretch(weight: Float = 1f) {
    ui.content.addView(View(activity), LinearLayout.LayoutParams(1, 0, weight))
}

internal fun WorkspaceFlow.peopleSegments(first: String, second: String, chosen: Boolean,
                                           select: (Boolean) -> Unit): (Boolean) -> Unit {
    val tabs = LinearLayout(activity).apply {
        background = ui.box(if (ui.dark) 0xff261f28.toInt() else 0xffefede9.toInt(), ui.directoryRule, 17)
        setPadding(ui.px(3), ui.px(3), ui.px(3), ui.px(3))
    }
    val choices = listOf(first, second).map { label ->
        ui.action(label, false) {}.apply {
            minHeight = ui.minTouch
            minimumHeight = minHeight
            tabs.addView(this, LinearLayout.LayoutParams(0, -2, 1f))
        }
    }
    fun paint(selected: Boolean) {
        choices.forEachIndexed { index, control ->
            val active = selected == (index == 1)
            control.isSelected = active
            ui.style(control, 22, if (active) 640 else 470, false, if (active) PAPER else INK)
            control.background = if (active) ui.box(PLUM, radius = 15) else null
        }
    }
    choices.forEachIndexed { i, control -> control.setOnClickListener { select(i == 1) } }
    paint(chosen)
    add(tabs, 22)
    return ::paint
}
