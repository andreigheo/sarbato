package ro.sarbato.mobile

import android.content.Intent
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONObject
import java.time.LocalDate

/** Use the existing accessible card action, with a decorative photograph next to its labels. */
private fun WorkspaceFlow.entryRow(title: String, detail: String, image: Int, click: () -> Unit) {
    val row = card(title, detail, click)
    row.background = null
    row.setPadding(0, ui.px(8), 0, ui.px(8))
    if (activity.resources.configuration.fontScale <= 1.4f) {
        val labels = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        while (row.childCount > 0) {
            val child = row.getChildAt(0)
            row.removeView(child)
            labels.addView(child, -1, -2)
        }
        row.orientation = LinearLayout.HORIZONTAL
        row.gravity = Gravity.CENTER_VERTICAL
        row.addView(ui.art(image), ui.gap(146), ui.gap(154))
        row.addView(labels, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = ui.px(16) })
        row.addView(ui.art(R.drawable.chevron).apply {
            rotation = -90f
            ui.fitIcon(this, 30, ui.px(30))
        }, ui.px(30), ui.px(30))
    }
    ui.add(View(activity).apply { setBackgroundColor(0xffded8db.toInt()) }, ui.px(452), maxOf(1, ui.px(1)), ui.px(10))
}

private fun WorkspaceFlow.eventChoice(item: WorkspaceSummary, first: Boolean, rowInset: Int) {
    val row = card(item.title) { select(item.id) }
    val title = row.getChildAt(0) as TextView
    row.removeView(title)
    row.background = null
    row.isScreenReaderFocusable = true
    row.orientation = LinearLayout.HORIZONTAL
    row.gravity = Gravity.CENTER_VERTICAL
    row.setPadding(0, rowInset, 0, rowInset)
    row.layoutParams = LinearLayout.LayoutParams(ui.px(456), -2).apply {
        topMargin = ui.gap(if (first) 31 else 14)
    }
    if (activity.resources.configuration.fontScale <= 1.4f) {
        val image = when (item.eventType) {
            "wedding" -> R.drawable.event_entry_wedding
            "birthday", "anniversary" -> R.drawable.event_entry_birthday
            else -> R.drawable.event_entry_other
        }
        row.addView(ui.art(image).apply {
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            translationX = -ui.gap(5).toFloat()
        }, LinearLayout.LayoutParams(ui.gap(152), ui.gap(156)).apply {
            marginEnd = ui.gap(13)
        })
    }
    val labels = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    ui.style(title, if (activity.resources.configuration.fontScale > 1.4f) 31 else 33, 770, true, PLUM)
    title.gravity = Gravity.START
    labels.addView(title, -1, -2)
    fun detail(value: String, icon: Int, top: Int) {
        val symbol = requireNotNull(activity.getDrawable(icon)).mutate().apply {
            setBounds(0, 0, ui.iconPx(25), ui.iconPx(25))
            setTint(ui.ink)
        }
        labels.addView(ui.text(value, 20).apply {
            gravity = Gravity.START
            compoundDrawablePadding = ui.gap(9)
            setCompoundDrawablesRelative(symbol, null, null, null)
            setPadding(ui.gap(3), ui.gap(top), 0, 0)
        }, -1, -2)
    }
    val date = item.eventDate?.let { LocalDate.parse(it).format(entryDateFormat) } ?: "Data nu e stabilită"
    detail(date, R.drawable.calendar, 7)
    item.location?.let { detail(it, R.drawable.event_entry_pin, 3) }
    val status = when (item.status) {
        "archived" -> "Arhivat"
        "suspended" -> "Suspendat"
        else -> null
    }
    labels.addView(ui.text(listOfNotNull(item.roleLabel, status).joinToString(" · "), 19, 540).apply {
        gravity = Gravity.START
        setPadding(0, ui.gap(4), 0, 0)
    }, -1, -2)
    row.addView(labels, LinearLayout.LayoutParams(0, -2, 1f))
    row.addView(ui.art(R.drawable.chevron).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        rotation = -90f
        setColorFilter(ui.ink)
        ui.fitIcon(this, 26, ui.px(26))
    }, ui.px(26), ui.px(26))
    ui.add(View(activity).apply {
        setBackgroundColor(if (ui.dark) 0xff4b3c50.toInt() else 0xffded8db.toInt())
    }, ui.px(456), maxOf(1, ui.px(1)), ui.gap(7))
}

internal fun WorkspaceFlow.events() {
    creating(false)
    beginPage("Evenimentele mele", if (access.destination == AccountDestination.CHOOSE_CONTEXT)
        ({ contexts() }) else null)
    // Keep the entire button above the root navigation inset, inside the content clip.
    ui.content.setPadding(0, 0, 0, ui.px(11))
    accountHeader(false)
    // Keep short lists balanced without enlarging the thumbnails or text.
    val shortList = access.workspaces.size in 1..4 && ui.height >= ui.px(980) &&
        activity.resources.configuration.fontScale <= 1.15f
    add(ui.text("Evenimentele mele", 53, 770, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
        // At large font scales wrap between words before splitting the heading.
        val wordWidth = paint.measureText(text.toString().substringBefore(' '))
        val available = ui.px(440)
        if (wordWidth > available) {
            setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, textSize * available / wordWidth)
        }
    }, if (shortList) 68 else 37)
    if (access.workspaces.isEmpty()) text("Te-ai conectat. Nu ai încă evenimente în acest cont.")
    val rowInset = ui.gap(if (shortList) 24 else 6)
    access.workspaces.forEachIndexed { index, item -> eventChoice(item, index == 0, rowInset) }
    ui.content.addView(View(activity), LinearLayout.LayoutParams(1, 0, 1f))
    val stacked = activity.resources.configuration.fontScale > 1.3f
    val options = LinearLayout(activity).apply {
        orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
    }
    val actions = listOf("Spațiile mele" to { contexts() }, "Deconectare" to { logout() })
    for ((label, run) in actions) {
        val link = ui.action(label, false, click = run)
        link.background = android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper))
        ui.style(link, 21, 630, false, PLUM)
        options.addView(link, if (stacked) LinearLayout.LayoutParams(-1, -2)
            else LinearLayout.LayoutParams(0, -2, 1f))
    }
    add(options, 12)
    button("Creează un eveniment") { createEvent(fromContexts = false) }.apply {
        minimumHeight = ui.controlHeight(69)
        minHeight = minimumHeight
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(25))
        val size = ui.iconPx(34)
        val plus = requireNotNull(activity.getDrawable(R.drawable.people_directory_plus)).mutate().apply {
            setBounds(0, 0, size, size)
            setTint(currentTextColor)
        }
        compoundDrawablePadding = ui.gap(14)
        setCompoundDrawablesRelative(plus, null, null, null)
        layoutParams = LinearLayout.LayoutParams(ui.px(456), -2).apply {
            topMargin = ui.gap(14)
        }
        val side = ((ui.px(456) - size - compoundDrawablePadding - paint.measureText(text.toString())) / 2)
            .toInt().minus(ui.px(2)).coerceAtLeast(ui.px(14))
        setPadding(side, paddingTop, side, paddingBottom)
    }
}

internal fun WorkspaceFlow.restricted(teamAccessChanged: Boolean = false) =
    restricted(if (teamAccessChanged) AccessRestriction.TEAM_CHANGED else AccessRestriction.EVENT)

internal fun WorkspaceFlow.restricted(reason: AccessRestriction) {
    restrictSelection(reason)
    beginPage("Acces restricționat", { refreshEvents() })
    val header = ui.accessHeader({ back() })
    header.second.translationX = ui.px(2).toFloat()
    header.second.translationY = ui.px(2).toFloat()
    header.third.translationX = ui.px(2).toFloat()
    header.third.translationY = -minOf(ui.px(2), (ui.px(76) - ui.minTouch).coerceAtLeast(0) / 2).toFloat()
    fun TextView.scaled(size: Int) =
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(size))
    val largeText = activity.resources.configuration.fontScale > 1.4f
    val compact = largeText || ui.height < ui.px(940)
    entrySpace(.14f)
    add(ui.text("Acces restricționat", 55, 770, true).apply {
        scaled(if (compact) 50 else 55)
        minimumHeight = ui.gap(if (compact) 60 else 74)
        setPadding(ui.px(1),0,0,0)
        gravity = Gravity.START
        isAccessibilityHeading = true
        val longest = paint.measureText(text.toString().substringAfter(' '))
        if (longest > ui.px(440)) {
            setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, textSize * ui.px(440) / longest)
        }
    }, if (compact) 16 else 27)
    val doorHeight = if (compact) minOf(ui.gap(218), ui.height / 6) else ui.gap(358)
    entrySpace(.15f)
    ui.add(ui.art(R.drawable.event_entry_door).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        if (ui.dark) {
            background = ui.box(ui.paper, radius = 22)
            clipToOutline = true
        }
    }, doorHeight * 440 / 358, doorHeight)
    val explanation = when (reason) {
        AccessRestriction.TEAM_CHANGED -> "Drepturile tale s-au schimbat. Modificarea nu a fost trimisă."
        AccessRestriction.TASK -> "Acest cont nu are acces la sarcină."
        AccessRestriction.EVENT -> "Acest cont nu are acces la eveniment."
    }
    entrySpace(.20f)
    add(ui.text(explanation, 23, 490).apply {
        scaled(23)
    }, if (ui.dark) 12 else 0)
    entrySpace(.10f)
    add(ui.text("Cont folosit", 21, 530, explicitColor = ui.directoryMuted).apply {
        scaled(21)
    }, if (compact) 16 else 26)
    add(ui.text(access.identity.email, 25, 650, explicitColor = ui.brandColor).apply {
        scaled(25)
        textDirection = View.TEXT_DIRECTION_LTR
    }, 5)
    entrySpace(.09f)
    ui.add(View(activity).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        setBackgroundColor(if (ui.dark) ui.directoryRule else 0xffd5cbcf.toInt())
    }, ui.px(286), maxOf(1, ui.px(2)), ui.gap(if (compact) 22 else 41))
    val suggestion = if (reason != AccessRestriction.EVENT) "Redeschide evenimentul pentru a vedea drepturile actuale."
        else "Cere acces organizatorului sau folosește adresa din invitație."
    entrySpace(.09f)
    add(ui.text(suggestion, 23, 480).apply {
        scaled(23)
        setLineSpacing(ui.px(3).toFloat(), 1f)
        val edge = ui.px(if (largeText) 0 else 20)
        setPadding(edge,0,edge,ui.gap(if (compact) 12 else 32))
    }, if (compact) 18 else 30)
    val change = formButton("Schimbă contul", true) { changeAccount() }.apply {
        scaled(27)
        minHeight = ui.controlHeight(72)
        minimumHeight = minHeight
        isSingleLine = false
    }
    entrySpace(.12f)
    ui.add(change,ui.px(448),top = ui.gap(20))
    entrySpace(.06f)
    add(ui.action("Înapoi la evenimente", false, true) { refreshEvents() }.apply {
        scaled(23)
        isSingleLine = false
    }, 16)
    entrySpace(.05f)
}

private fun WorkspaceFlow.contextDivider() {
    ui.add(View(activity).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        setBackgroundColor(ui.directoryRule)
    }, ui.px(446), maxOf(1, ui.px(1)))
}

private fun WorkspaceFlow.contextArrow() = ui.art(R.drawable.chevron).apply {
    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    rotation = -90f
    setColorFilter(ui.brandColor)
    ui.fitIcon(this, 30, ui.px(30))
}

private fun WorkspaceFlow.contextLine(label: String, click: () -> Unit): Pair<LinearLayout, TextView> {
    val row = card(label, click = click)
    val title = row.getChildAt(0) as TextView
    row.removeView(title)
    row.background = null
    row.orientation = LinearLayout.HORIZONTAL
    row.gravity = Gravity.CENTER_VERTICAL
    row.isScreenReaderFocusable = true
    return row to title
}

private val WorkspaceFlow.roomyContexts get() = ui.height >= ui.px(960) &&
    activity.resources.configuration.fontScale <= 1.15f

private fun WorkspaceFlow.entrySpace(weight: Float) {
    if (roomyContexts) ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(0, 0, weight))
}

private fun WorkspaceFlow.contextRow(
    label: String, detail: String, image: Int, first: Boolean, last: Boolean, click: () -> Unit
) {
    val (row, title) = contextLine(label, click)
    row.layoutParams = LinearLayout.LayoutParams(ui.px(448), -2).apply {
        topMargin = ui.gap(if (first) 31 else 0)
    }
    val inset = ui.gap(if (roomyContexts) 39 else 19)
    row.setPadding(0, inset, 0, inset + if (last) ui.gap(16) else 0)
    val withPhoto = activity.resources.configuration.fontScale <= 1.4f
    if (withPhoto) row.addView(ui.art(image).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        if (ui.dark) {
            background = ui.box(ui.paper, radius = 19)
            clipToOutline = true
        }
    }, ui.gap(158), ui.gap(138))
    ui.style(title, 32, 770, true, PLUM)
    title.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(32))
    title.gravity = Gravity.START
    val labels = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(0, 0, 0, ui.gap(10))
        addView(title, -1, -2)
        if (detail.isNotEmpty()) addView(ui.text(detail, 20, explicitColor = ui.directoryMuted).apply {
            setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(20))
            gravity = Gravity.START
            setPadding(0, ui.gap(9), 0, 0)
        }, -1, -2)
    }
    row.addView(labels, LinearLayout.LayoutParams(0, -2, 1f).apply {
        marginStart = ui.gap(if (withPhoto) 24 else 2)
    })
    row.addView(contextArrow(), ui.px(30), ui.px(30))
    contextDivider()
}

private fun WorkspaceFlow.professionalIcon() = object : View(activity) {
    private val pen = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
        color = ui.brandColor
        style = android.graphics.Paint.Style.STROKE
        strokeWidth = 2.7f
        strokeJoin = android.graphics.Paint.Join.ROUND
    }
    override fun onDraw(canvas: android.graphics.Canvas) {
        canvas.scale(width / 34f, height / 34f)
        canvas.drawRoundRect(3f, 8f, 31f, 30f, 4f, 4f, pen)
        canvas.drawLine(3f, 15f, 31f, 15f, pen)
        canvas.drawRoundRect(11f, 3f, 23f, 8f, 2f, 2f, pen)
    }
}

private fun WorkspaceFlow.contextAction(
    label: String, icon: View, first: Boolean = false, last: Boolean = false, click: () -> Unit
) {
    val (row, title) = contextLine(label, click)
    row.minimumHeight = ui.controlHeight(if (roomyContexts) 125 else if (last) 85 else 100)
    row.layoutParams = LinearLayout.LayoutParams(ui.px(444), -2).apply {
        topMargin = ui.gap(if (first) 16 else 0)
    }
    row.setPadding(ui.px(4), ui.gap(if (last) 19 else 10), 0, ui.gap(if (last) 4 else 10))
    val tile = android.widget.FrameLayout(activity).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        background = ui.box(if (ui.dark) ui.directoryTint else 0xfff0e7ed.toInt(), radius = 17)
        addView(icon, android.widget.FrameLayout.LayoutParams(ui.iconPx(34), ui.iconPx(34), Gravity.CENTER))
    }
    row.addView(tile, ui.gap(63), ui.gap(62))
    ui.style(title, 23, 540, false, PLUM)
    title.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(23))
    title.gravity = Gravity.START
    row.addView(title, LinearLayout.LayoutParams(0, -2, 1f).apply {
        marginStart = ui.gap(if (activity.resources.configuration.fontScale > 1.4f) 12 else 25)
    })
    row.addView(contextArrow(), ui.px(30), ui.px(30))
    if (!last) contextDivider()
}

internal fun WorkspaceFlow.contexts() {
    creating(false)
    val first = access.identity.name.substringBefore(' ')
    val returnToEvents = access.destination in setOf(AccountDestination.EVENTS, AccountDestination.CREATE_EVENT)
    val title = if (first.isEmpty()) "Bun venit!" else "Bun venit, $first!"
    beginPage(title, if (returnToEvents) ({ events() }) else null)
    val header = ui.accessHeader({ back() }, 174)
    header.second.translationY = ui.gap(10).toFloat()
    if (!returnToEvents) header.third.visibility = View.GONE
    entrySpace(.26f)
    add(ui.text(title, 55, 770, true).apply {
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(55))
        isAccessibilityHeading = true
        gravity = Gravity.START
    }, 50)
    add(ui.text("Unde vrei să intri?", 27, 480).apply {
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(27))
        setPadding(ui.px(2), 0, 0, 0)
        gravity = Gravity.START
    }, 12)
    entrySpace(.24f)
    if (access.workspaces.isNotEmpty()) contextRow("Evenimentele mele",
        access.workspaces.joinToString(" · ", limit = 3) { it.title }, R.drawable.event_entry_workspace,
        first = true, last = !access.vendor) { events() }
    if (access.vendor) contextRow("Cont de furnizor", "Organizațiile mele", R.drawable.event_entry_vendor,
        first = access.workspaces.isEmpty(), last = true) {
        organizations()
    }
    if (access.platform) card("Administrarea platformei") { platformSummary() }
    if (access.destination == AccountDestination.INVITATIONS) {
        text("Folosește linkul primit pentru a intra în eveniment.")
    }
    fun symbol(drawable: Int) = ui.art(drawable).apply { setColorFilter(ui.brandColor) }
    contextAction("Creează un eveniment", symbol(R.drawable.people_directory_plus), first = true) {
        createEvent(fromContexts = true)
    }
    contextAction("Adaugă un profil profesional", professionalIcon()) { newOrganization() }
    contextAction("Deschide o invitație", symbol(R.drawable.mail), last = true) {
        activity.startActivity(Intent(activity, EntryActivity::class.java).putExtra("screen", Destination.INVITATION.name))
    }
    entrySpace(.50f)
    button("Deconectare", false) { logout() }.apply {
        layoutParams = LinearLayout.LayoutParams(ui.px(444), -2)
        ui.style(this, 20, 600, false, PLUM)
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(20))
        minHeight = ui.minTouch
        minimumHeight = ui.minTouch
        background = android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper))
    }
}

internal fun WorkspaceFlow.organizations() {
    request(call = {
        val items = (fetch("/vendor-organizations") as JSONObject).getJSONArray("items")
        List(items.length()) { items.getJSONObject(it) }.filter { it.optString("status") == "ACTIVE" }
    }) { organizations ->
        page("Organizațiile mele", back = { contexts() })
        if (organizations.isEmpty()) text("Nu ai organizații active.")
        for (org in organizations) {
            val role = when (org.optString("role")) {
                "vendor_owner" -> "Proprietar"
                "vendor_manager" -> "Manager"
                "vendor_sales" -> "Vânzări"
                "vendor_operations" -> "Operațiuni"
                "vendor_viewer" -> "Vizualizator"
                else -> "Membru"
            }
            entryRow(org.getString("displayName"), "Furnizor · $role", R.drawable.event_entry_vendor) {
                vendorOffice(org.planId())
            }
        }
        button("Adaugă un profil profesional") { newOrganization() }
        button("Înapoi la spațiile mele", false) { refreshEvents() }
    }
}

private fun WorkspaceFlow.newOrganization() {
    beginPage("Profil profesional", { contexts() })
    ui.accessHeader({ back() })
    entrySpace(.12f)
    add(ui.text("Profil profesional", 50, 770, true).apply {
        isAccessibilityHeading = true
        gravity = Gravity.START
    }, 52)
    entrySpace(.12f)
    val legal = input("Nume legal", limit = 180)
    legal.minimumHeight = ui.controlHeight(60)
    text("Pentru contracte și verificări.").apply {
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(20))
        setTextColor(ui.directoryMuted)
    }
    entrySpace(.10f)
    val name = input("Nume public", limit = 180)
    val countries = java.util.Locale.getISOCountries().map {
        java.util.Locale.Builder().setRegion(it).build().getDisplayCountry(planRo)
    }.distinct().sortedWith(java.text.Collator.getInstance(planRo))
    entrySpace(.10f)
    val country = peopleChoice("Țară", countries, countries.indexOf("România")).apply {
        val arrow = requireNotNull(activity.getDrawable(R.drawable.chevron)).mutate()
        arrow.setTint(ui.ink)
        foreground = android.graphics.drawable.LayerDrawable(arrayOf(arrow)).apply {
            val size = ui.iconPx(30)
            setLayerSize(0, size, size)
            setLayerGravity(0, Gravity.END or Gravity.CENTER_VERTICAL)
            setLayerInsetEnd(0, ui.gap(16) + (ui.gap(30) - size) / 2)
        }
        setPaddingRelative(paddingStart, paddingTop, ui.gap(56), paddingBottom)
        minimumHeight = ui.controlHeight(60)
    }
    entrySpace(.10f)
    val email = input("Email de contact", access.identity.email, EMAIL, 254)
    ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(0, 0, .46f))
    button("Creează profilul") {
        val invalid = listOf(legal, name).firstOrNull { it.text.trim().length < 2 }
        val address = email.text.trim().toString()
        when {
            invalid != null -> activity.editError(invalid, "Introdu cel puțin două caractere.")
            !isRegistrationEmail(address) -> activity.editError(email, "Introdu o adresă de email validă.")
            else -> {
                val payload = body("displayName" to name.text.trim().toString(),
                    "legalName" to legal.text.trim().toString(), "country" to countries[country.selectedItemPosition],
                    "contactEmail" to address)
                val intent = EventEntryIntent(activity, access.identity.userId, "/vendor-organizations", payload)
                request(call = {
                    val created = fetch("/vendor-organizations", "POST", payload, key = intent.key()) as JSONObject
                    val items = (fetch("/vendor-organizations") as JSONObject).getJSONArray("items")
                    check((0 until items.length()).any { items.getJSONObject(it).getString("id") == created.getString("id") })
                    created.planId()
                }) { id ->
                    intent.complete()
                    vendorOffice(id, startProfile = true)
                }
            }
        }
    }
}

