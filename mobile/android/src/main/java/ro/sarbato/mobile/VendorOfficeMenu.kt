package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.FrameLayout
import org.json.JSONObject

internal fun WorkspaceFlow.officeRule() {
    ui.add(View(activity).apply { setBackgroundColor(if (ui.dark) 0xff594a59.toInt() else 0xffe1d9df.toInt()) },
        ui.px(448), ui.px(1).coerceAtLeast(1), ui.px(7))
}

internal fun WorkspaceFlow.officeLink(label: String, icon: Int, click: () -> Unit) {
    val row = card(label, click = click)
    row.background = null
    row.orientation = LinearLayout.HORIZONTAL
    row.gravity = Gravity.CENTER_VERTICAL
    row.setPadding(ui.gap(7), ui.gap(6), ui.gap(7), ui.gap(6))
    row.minimumHeight = ui.controlHeight(91)
    (row.layoutParams as LinearLayout.LayoutParams).topMargin = ui.px(5)
    val slot = ui.gap(63)
    row.getChildAt(0).layoutParams = LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = ui.gap(40) }
    row.addView(ui.art(icon).apply {
        setColorFilter(ui.brandColor)
        ui.fitIcon(this, 50, slot)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, 0, LinearLayout.LayoutParams(slot, slot))
    row.addView(ui.art(R.drawable.chevron).apply {
        rotation = -90f
        setColorFilter(ui.brandColor)
        ui.fitIcon(this, 27, ui.px(27))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, ui.px(27), ui.px(27))
    officeRule()
}

private fun String?.officeRole() = when (this) {
    "vendor_owner" -> "Proprietar"
    "vendor_manager" -> "Manager"
    "vendor_sales" -> "Vânzări"
    "vendor_operations" -> "Operațiuni"
    "vendor_viewer" -> "Cititor"
    else -> "Membru"
}

internal fun VendorOffice.identityRow(subtitle: String) = with(flow) {
    val profile = org.optJSONObject("profile")?.takeIf {
        can("profile.read") && it.vendorId == this@identityRow.id && it.planString("publicationStatus") == "PUBLISHED"
    }
    val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val cover = profile?.vendorCover()
    val size = when {
        activity.resources.configuration.fontScale > 1.3f -> ui.gap(92)
        cover == null -> ui.gap(126)
        else -> ui.px(165)
    }
    line.addView(vendorPicture(name, cover, compact = true, initialsLimit = size).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
    }, size, size)
    val labels = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        val organization = subtitle == "Furnizor · $name"
        val title = if (organization) subtitle else name
        addView(ui.text(title, if (name.length >= 14) 29 else 34, 740, true).apply {
            gravity = Gravity.START
            breakStrategy = android.text.Layout.BREAK_STRATEGY_BALANCED
        }, -1, -2)
        addView(ui.text(if (organization) org.planString("role").officeRole() else subtitle, 24, 570).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            if (!organization && subtitle == "Activ") {
                val color = if (ui.dark) 0xffb0e8a9.toInt() else 0xff326e29.toInt()
                setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.plan_task_tick,37).apply { setTint(color) },null,null,null)
                compoundDrawablePadding = ui.gap(13)
            }
        }, -1, -2)
    }
    line.addView(labels, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = ui.gap(29) })
    line.setPadding(0, 0, 0, ui.gap(19))
    add(line, 32)
    officeRule()
}

internal fun VendorOffice.contactPage() {
    get("") { current ->
        if (current.planId() != id || current.planString("status") != "ACTIVE") return@get home()
        val office = VendorOffice(flow, current)
        with(flow) {
            sectionPage("Datele organizației", { office.menu() })
            card(current.getString("legalName"), listOfNotNull(current.planString("country"),
                current.planString("role").officeRole()).joinToString(" · "))
            if (!office.can("organization.write")) {
                text(office.name, true)
                current.planString("contactEmail")?.let { text(it) }
                current.planString("websiteUrl")?.let { text(it) }
                return@with
            }
            text("Aceste date sunt ale organizației. Contactul din profilul public și datele de facturare se editează separat.")
            val title = input("Nume afișat", office.name, limit = 180)
            val email = input("Email de contact", current.planString("contactEmail").orEmpty(), limit = 254)
            val website = input("Site web", current.planString("websiteUrl").orEmpty(), limit = 2048)
            button("Salvează modificările") {
                val changes = JSONObject()
                val display = title.requiredText() ?: return@button
                if (display != office.name) changes.put("displayName", display)
                if (email.clean() != current.planString("contactEmail").orEmpty()) {
                    if (!isRegistrationEmail(email.clean())) return@button activity.editError(email, "Verifică adresa de email.")
                    changes.put("contactEmail", email.clean())
                }
                if (website.clean() != current.planString("websiteUrl").orEmpty()) {
                    if (website.clean().isNotBlank() && (website.clean().startsWith("/") || !validProfileImage(website.clean())))
                        return@button activity.editError(website, "Introdu o adresă web completă, cu http sau https.")
                    changes.put("websiteUrl", website.officeNullable())
                }
                if (changes.length() == 0) return@button message("Nu ai modificat datele organizației.")
                confirm("Actualizezi datele organizației?", office.name, "Salvează") {
                    office.save("", changes, current, "PATCH") { office.contactPage() }
                }
            }
        }
    }
}

internal fun VendorOffice.officeTeam() {
    rows("/members") { members ->
        with(flow) {
            sectionPage("Echipa organizației", { menu() })
            text(name, true)
            text("Membri activi · " + members.count { it.planString("status") == "ACTIVE" })
            for (member in members) {
                val state = when (member.planString("status")) {
                    "ACTIVE" -> "Activ"
                    "SUSPENDED" -> "Suspendat"
                    "REMOVED" -> "Eliminat"
                    "INVITED" -> "Invitat"
                    else -> "Inactiv"
                }
                val me = if (member.planString("userId") == access.identity.userId) " · Tu" else ""
                card(member.getString("name") + me, member.planString("role").officeRole() + " · " + state)
            }
            button("Reîncarcă echipa", false) { officeTeam() }
        }
    }
}

internal fun VendorOffice.officeTabs(): Boolean = with(flow) {
    val root = ui.scroll.parent as? FrameLayout ?: return@with false
    val space = ui.scroll.layoutParams as? FrameLayout.LayoutParams ?: return@with false
    if (ui.height < ui.px(760) || ui.width < 5 * ui.minTouch ||
        activity.resources.configuration.fontScale > 1.15f) return@with false
    val bar = LinearLayout(activity).apply { setBackgroundColor(ui.paper) }
    val widths = mutableListOf<Int>()
    val edge = ui.tabIcon(40)
    val tabHeight = ui.minTouch + ui.tabGap(24)
    val inset = ui.tabGap(6)
    fun tab(label: String, icon: Int, action: () -> Unit) {
        val button = ui.action(label, false, click = action).apply {
            isSelected = label == "Acasă"
            ui.style(this, 19, if (isSelected) 740 else 550, false, if (isSelected) PLUM else INK)
            widths += maxOf(ui.minTouch, kotlin.math.ceil(paint.measureText(label)).toInt() + ui.tabGap(5))
            background = android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper, radius = 14))
            minWidth = 0
            minimumWidth = 0
            compoundDrawablePadding = ui.tabGap(5)
            val room = tabHeight - 2 * inset - edge - compoundDrawablePadding - lineHeight - 1
            val pad = room.coerceAtLeast(0) / 2
            setPadding(0, pad, 0, pad)
            val image = activity.getDrawable(icon)!!.mutate()
            image.setBounds(0, 0, edge, edge)
            image.setTint(currentTextColor)
            setCompoundDrawables(null, image, null, null)
        }
        bar.addView(button, LinearLayout.LayoutParams(0,-1,1f))
    }
    tab("Acasă", R.drawable.home_selected) { this@officeTabs.home() }
    if (can("rfq.read")) tab("Cereri primite", R.drawable.studio_mail) { incoming() }
    if (can("offer.read")) tab("Ofertele mele", R.drawable.studio_layers) { sentOffers() }
    if (can("booking.read")) tab("Rezervări", R.drawable.calendar) { officeBookings() }
    tab("Mai mult", R.drawable.workspace_more) { menu() }
    // Keep the full names on one baseline. Narrow screens use the existing links in the page.
    val spare = ui.width - widths.sum()
    if (spare < 0) return@with false
    val gutter = minOf(ui.px(20), spare)
    bar.setPadding(gutter / 2, inset, gutter - gutter / 2, inset)
    if (widths.max() > (ui.width - gutter) / widths.size) {
        widths.forEachIndexed { index, width -> bar.getChildAt(index).layoutParams.width = width }
    }
    val container = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(View(activity).apply { setBackgroundColor(if (ui.dark) 0xff594a59.toInt() else 0xffe1d9df.toInt()) }, -1, 1)
        addView(bar, -1, -1)
    }
    removeNavigation()
    space.bottomMargin = tabHeight
    ui.scroll.layoutParams = space
    root.addView(container, FrameLayout.LayoutParams(-1, tabHeight, Gravity.BOTTOM))
    flow.navigation = container
    true
}
