package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import java.time.LocalDate

internal fun WorkspaceFlow.lodgingHeader(title: String, back: () -> Unit, create: Pair<String, () -> Unit>? = null,
                                        edit: (() -> Unit)? = null) {
    sectionPage(title, back, edit = edit, create = create)
    add(ui.text(event.title,46,760,true).apply { gravity = Gravity.START }, 14)
    val day = event.eventDate?.let { LocalDate.parse(it).planDate() } ?: "Data nu e stabilită"
    val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    fun info(key: String, value: String) = ui.text(value,20,510,explicitColor = ui.directoryMuted).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        compoundDrawablePadding = ui.px(8)
        setCompoundDrawablesRelative(ui.setupIcon(key,26,ui.ink),null,null,null)
    }
    val date = info("calendar",day)
    line.addView(date)
    event.location?.let {
        val place = info("venue",it)
        val stack = date.paint.measureText(day) + place.paint.measureText(it) > ui.px(350)
        if (stack) line.orientation = LinearLayout.VERTICAL
        line.addView(place,LinearLayout.LayoutParams(-2,-2).apply {
            if (stack) topMargin = ui.gap(8) else marginStart = ui.px(16)
        })
    }
    add(line,6)
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) },ui.px(446),ui.px(2),ui.px(18))
}

internal fun WorkspaceFlow.lodgingTitle(title: String, dates: String) {
    add(ui.text(title,43,750,true).apply { gravity = Gravity.START },14)
    add(ui.text(dates,20,540,explicitColor = ui.directoryMuted).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        compoundDrawablePadding = ui.px(11)
        setCompoundDrawablesRelative(ui.setupIcon("calendar",26,ui.ink),null,null,null)
    },6)
}

internal fun WorkspaceFlow.lodgingRoomRow(title: String, detail: String, select: () -> Unit) {
    val row = LinearLayout(activity).apply {
        minimumHeight = ui.controlHeight(83)
        gravity = Gravity.CENTER_VERTICAL
        setPadding(0,ui.gap(9),0,ui.gap(9))
        isFocusable = true
        setOnClickListener { select() }
    }
    val bed = ui.gap(46)
    row.addView(ImageView(activity).apply {
        setImageDrawable(ui.setupIcon("bed",46,ui.ink))
        ui.fitIcon(this, 46, bed)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },bed,bed)
    val lines = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(ui.text(title,23,690).apply { gravity = Gravity.START })
        addView(ui.text(detail,20,470,explicitColor = ui.directoryMuted).apply {
            gravity = Gravity.START
            setPadding(0,ui.gap(3),0,0)
        })
    }
    row.addView(lines,LinearLayout.LayoutParams(0,-2,1f).apply {
        marginStart = ui.gap(28)
        marginEnd = ui.gap(8)
    })
    row.addView(ImageView(activity).apply {
        setImageResource(R.drawable.people_directory_next)
        setColorFilter(ui.ink)
        ui.fitIcon(this, 22, ui.gap(22))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },ui.gap(22),ui.gap(22))
    add(row,0)
    directoryDivider()
}

internal fun WorkspaceFlow.lodgingOccupant(name: String, period: String, toggle: ((Boolean) -> Unit)?) {
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(86)
        setPadding(0,ui.gap(9),0,ui.gap(9))
    }
    row.addView(directoryAvatar(name,52))
    val label = ui.text(name,22,510).apply { gravity = Gravity.START }
    val lines = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(label)
        addView(ui.text(period,18,470,explicitColor = ui.directoryMuted).apply { gravity = Gravity.START })
    }
    row.addView(lines,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(20) })
    if (toggle != null) {
        val action = ui.action("−",false) {}
        val red = if (ui.dark) 0xffffac9a.toInt() else 0xffc72b18.toInt()
        ui.style(action,31,540,false,red)
        ui.glyph(action, 31)
        action.minWidth = 0
        action.minimumWidth = 0
        action.background = ui.box(PAPER,red,32).let { circle ->
            android.graphics.drawable.InsetDrawable(circle, ((ui.minTouch-ui.gap(46))/2).coerceAtLeast(0))
        }
        fun paint(remove: Boolean) {
            action.isSelected = remove
            action.text = if (remove) "+" else "−"
            action.contentDescription = if (remove) "Păstrează în cameră · $name" else "Scoate din cameră · $name"
            label.paint.isStrikeThruText = remove
            label.invalidate()
        }
        paint(false)
        action.setOnClickListener {
            val remove = !action.isSelected
            paint(remove)
            toggle(remove)
        }
        row.addView(action,ui.minTouch,ui.minTouch)
    }
    add(row,0)
    directoryDivider()
}

internal fun WorkspaceFlow.lodgingPeriod(label: String, person: String, initial: LocalDate,
    earliest: LocalDate, latest: LocalDate, fixed: Boolean): () -> LocalDate {
    var date = initial
    fun caption() = "$label · " + date.planDate()
    if (fixed || earliest == latest) {
        text(caption())
    } else {
        val pick = button(caption(),false) {}
        fun display() {
            pick.text = caption()
            pick.contentDescription = "${caption()} · $person"
        }
        display()
        pick.setOnClickListener {
            val dialog = android.app.DatePickerDialog(activity,{ _,year,month,day ->
                date = LocalDate.of(year,month+1,day)
                display()
            },date.year,date.monthValue-1,date.dayOfMonth)
            val zone = java.time.ZoneId.systemDefault()
            dialog.datePicker.minDate = earliest.atStartOfDay(zone).toInstant().toEpochMilli()
            dialog.datePicker.maxDate = latest.atStartOfDay(zone).toInstant().toEpochMilli()
            dialog.show()
        }
    }
    return { date }
}

internal fun WorkspaceFlow.lodgingGuest(name: String, child: Boolean, existing: String?) {
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(75)
    }
    row.addView(directoryAvatar(name,52))
    val lines = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(ui.text(name,25,690).apply { gravity = Gravity.START; isAccessibilityHeading = true })
        val age = if (child) "Copil" else "Adult"
        addView(ui.text(listOfNotNull(age,existing).joinToString(" · "),19,510,false,ui.directoryMuted)
            .apply { gravity = Gravity.START })
    }
    row.addView(lines,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(19) })
    add(row,8)
}
