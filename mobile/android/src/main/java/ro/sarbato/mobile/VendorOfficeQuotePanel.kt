package ro.sarbato.mobile

import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter

internal fun WorkspaceFlow.nextBookingRow(booking: JSONObject, open: () -> Unit) {
    val instant = booking.planAt("serviceStartAt") ?: return
    val date = instant.atZone(ZoneId.systemDefault())
    val row = card(booking.getString("title"), instant.officeDate(), open)
    row.background = null
    row.setPadding(0,0,0,0)
    if (activity.resources.configuration.fontScale > 1.3f) return
    val labels = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    while (row.childCount > 0) {
        val label = row.getChildAt(0)
        row.removeViewAt(0)
        labels.addView(label,-1,-2)
    }
    val calendar = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        background = ui.box(ui.directoryTint, radius = 20)
        importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        gravity = Gravity.CENTER
        minimumHeight = ui.gap(167)
        setPadding(0,ui.gap(12),0,ui.gap(12))
        addView(ui.text(date.dayOfMonth.toString(),52,760,true),-1,-2)
        addView(ui.text(date.format(DateTimeFormatter.ofPattern("MMM\nyyyy",planRo)),25,590),-1,-2)
    }
    row.orientation = LinearLayout.HORIZONTAL
    row.gravity = Gravity.CENTER_VERTICAL
    row.addView(calendar,ui.gap(151),-2)
    row.addView(labels,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(32) })
}

internal fun JSONObject.officePlace() = optJSONObject("locationSnapshot")?.let { location ->
    listOf("city","county","name","address").firstNotNullOfOrNull { location.planString(it) }
}

internal fun WorkspaceFlow.requestHeading(request: JSONObject, image: VendorCover? = null) {
    val title = request.getString("title")
    val date = request.planString("eventDate")?.let { LocalDate.parse(it.take(10)).format(entryDateFormat) }
    val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val showIcon = activity.resources.configuration.fontScale <= 1.3f
    if (showIcon) {
        if (image != null) {
            val size = ui.px(182)
            row.addView(vendorPicture(title,image,compact = true,initialsLimit = size).apply {
                importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
            },size,size)
        } else row.addView(ui.art(R.drawable.studio_mail).apply {
            setColorFilter(ui.brandColor)
            ui.fitIcon(this, 55, ui.px(49))
            importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
        },LinearLayout.LayoutParams(ui.px(49),ui.px(49)).apply { gravity = Gravity.TOP })
    }
    val labels = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(ui.text(title,36,740,true).apply { gravity = Gravity.START; isAccessibilityHeading = true },-1,-2)
        fun detail(value: String?, icon: Int? = null) {
            if (value == null) return
            addView(ui.text(value,23,530).apply {
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                if (showIcon && image == null && icon != null) {
                    setCompoundDrawablesRelative(ui.inlineIcon(icon,35).apply { setTint(ui.brandColor) },null,null,null)
                    compoundDrawablePadding = ui.gap(12)
                }
            },LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(8) })
        }
        detail(vendorCategories[request.planString("category")])
        detail(date,R.drawable.calendar)
        detail(request.officePlace(),R.drawable.event_entry_pin)
    }
    row.addView(labels,LinearLayout.LayoutParams(0,-2,1f).apply {
        if (showIcon) marginStart = ui.gap(if (image == null) 35 else 27)
    })
    row.setPadding(0,0,0,ui.gap(15))
    add(row,28)
    officeRule()
}

internal fun WorkspaceFlow.offerTimeline(offer: JSONObject, state: String) {
    val status = offer.getString("status")
    val version = offer.getJSONObject("currentVersion")
    val total = offer.vendorPrice("totalMinor")
    add(ui.text(total,if (total.length < 15) 48 else 34,760,true).apply { gravity = Gravity.START },18)
    text("Versiunea ${offer.getInt("currentVersionNumber")} · $total")
    officeRule()
    fun step(label: String, date: Instant? = null, pending: Boolean = false) {
        val row = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = ui.gap(if (date == null) 60 else 86)
        }
        val color = if (pending) ui.brandColor else if (ui.dark) 0xff9edb93.toInt() else 0xff426f35.toInt()
        row.addView(ui.text(if (pending) "○" else "✓",32,700,explicitColor = color).apply {
            ui.glyph(this, 47)
            importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
        },ui.gap(78),-2)
        val labels = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            addView(ui.text(label,28,710,true,color).apply { gravity = Gravity.START },-1,-2)
            if (date != null) addView(ui.text(date.officeDate(),21,490).apply { gravity = Gravity.START },-1,-2)
        }
        row.addView(labels,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(26) })
        add(row,18)
    }
    val draft = status in setOf("DRAFT","REVISED")
    if (draft) {
        step(state,version.planAt("createdAt"))
        step("Trimitere neconfirmată",pending = true)
        text("Această versiune este salvată. Trimiterea se confirmă separat.")
        offer.planAt("submittedAt")?.let { text("Trimiterea versiunii anterioare · " + it.officeDate()) }
    } else {
        offer.planAt("submittedAt")?.let { step("Trimisă",it) }
        when (status) {
            "ACCEPTED" -> step(state,offer.planAt("acceptedAt"))
            "REJECTED" -> step(state,offer.planAt("rejectedAt"),true)
            "SUBMITTED", "UNDER_REVIEW" -> {
                if (status == "UNDER_REVIEW") step(state)
                val expired = offer.planAt("validUntil")?.let { it <= Instant.now() } == true
                step(if (expired) "Valabilitatea a expirat" else "Răspuns în așteptare",pending = true)
            }
            else -> step(state,pending = true)
        }
    }
    officeRule()
}
