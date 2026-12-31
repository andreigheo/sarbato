package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import org.json.JSONObject
import java.time.Duration

internal fun VendorOffice.agreementPage(title: String, back: () -> Unit) = with(flow) {
    sectionPage(title,back)
    text("Furnizor · $name")
}

internal fun WorkspaceFlow.agreementDatum(label: String, value: String, icon: Int) {
    val stacked = activity.resources.configuration.fontScale > 1.15f
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(82)
        orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
    }
    if (!stacked) row.addView(ui.art(icon).apply {
        setColorFilter(ui.brandColor)
        ui.fitIcon(this, 32, ui.px(32))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },LinearLayout.LayoutParams(ui.px(32),ui.px(32)).apply { marginEnd = ui.gap(31) })
    row.addView(ui.text(label,23,650).apply { gravity = Gravity.START },
        if (stacked) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
    row.addView(ui.text(value,23,570).apply { gravity = if (stacked) Gravity.START else Gravity.END },
        if (stacked) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1.35f))
    add(row,6)
    officeRule()
}

internal fun VendorOffice.bookingPanel(row: JSONObject) = with(flow) {
    val title = row.getString("title")
    val profile = org.optJSONObject("profile")?.takeIf {
        can("profile.read") && it.vendorId == this@bookingPanel.id && it.planString("publicationStatus") == "PUBLISHED"
    }
    profile?.vendorCover()?.let {
        val width = ui.px(456)
        ui.add(vendorPicture(name,it),width,width * 265 / 456,ui.gap(15))
    }
    add(ui.text(title,43,760,true).apply { gravity = Gravity.START; isAccessibilityHeading = true },14)
    val color = if (row.planString("status") in setOf("COMPLETED","CONFIRMED")) {
        if (ui.dark) 0xffb0e8a9.toInt() else 0xff326e29.toInt()
    } else ui.brandColor
    add(ui.text(row.commercialStatus(),25,670,explicitColor = color).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        if (row.planString("status") in setOf("COMPLETED","CONFIRMED")) {
            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.plan_task_tick,38).apply { setTint(color) },null,null,null)
            compoundDrawablePadding = ui.gap(14)
        }
    },6)
    val start = row.planAt("serviceStartAt")
    val end = row.planAt("serviceEndAt")
    if (start != null && start == end) {
        val date = java.time.LocalDate.parse(row.getString("serviceStartAt").take(10))
        agreementDatum("Data serviciului",date.format(entryDateFormat),R.drawable.calendar)
    } else {
        start?.let { agreementDatum("Început",it.officeDate(),R.drawable.calendar) }
        end?.let { agreementDatum("Sfârșit",it.officeDate(),R.drawable.reset_clock) }
        if (start != null && end != null && start < end) {
            val minutes = Duration.between(start,end).toMinutes()
            val duration = listOfNotNull((minutes/60).takeIf { it > 0 }?.let { if (it == 1L) "1 oră" else "$it ore" },
                (minutes%60).takeIf { it > 0 }?.let { "$it min" }).joinToString(" ")
            if (duration.isNotBlank()) agreementDatum("Durată",duration,R.drawable.reset_clock)
        }
    }
}

internal fun WorkspaceFlow.directNotice(value: String) {
    text(value).apply {
        background = ui.box(ui.directoryTint,radius = 16)
        val pad = ui.gap(18)
        setPadding(pad,pad,pad,pad)
        if (activity.resources.configuration.fontScale <= 1.3f) {
            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info,46).apply { setTint(ui.ink) },null,null,null)
            compoundDrawablePadding = ui.gap(20)
        }
    }
}

internal fun WorkspaceFlow.contractPanel(version: JSONObject, label: String) {
    val panel = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        background = ui.box(ui.directoryTint,radius = 18)
        val pad = ui.gap(24)
        setPadding(pad,pad,pad,pad)
    }
    val summary = ui.text(version.getString("summary"),34,720,true).apply {
        isAccessibilityHeading = true
        maxLines = 4
        ellipsize = android.text.TextUtils.TruncateAt.END
        setPadding(0,ui.gap(10),0,ui.gap(8))
    }
    val pad = ui.gap(19)
    val page = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        background = ui.box(ui.paper,radius = 8)
        setPadding(pad,pad,pad,pad)
        minimumHeight = minOf(ui.gap(296), ui.height / 4)
        val edge = ui.gap(87)
        addView(ui.art(R.drawable.contract_sheet).apply {
            setColorFilter(ui.brandColor)
            ui.fitIcon(this, 84, edge)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        },edge,edge)
        addView(summary,-1,-2)
    }
    val pageWidth = if (activity.resources.configuration.fontScale > 1.3f ||
        summary.paint.measureText(summary.text.toString()) > 2 * (ui.px(276) - 2 * pad)) -1 else ui.px(276)
    panel.addView(page,pageWidth,-2)
    ui.add(panel,ui.px(428),top=ui.gap(12))
    ui.add(ui.text(label,24,670,true).apply {
        background = ui.box(ui.directoryTint,radius = 14)
        setPadding(ui.gap(18),ui.gap(8),ui.gap(18),ui.gap(8))
        maxWidth = ui.px(444)
    },-2,top=ui.gap(14))
    officeRule()
    version.planAt("createdAt")?.let { agreementDatum("Creată",it.officeDate(),R.drawable.calendar) }
}
