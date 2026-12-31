package ro.sarbato.mobile

import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONObject

internal val caseAreas = setOf("support-cases","incidents","security-alerts")

private val caseIdentifier = Regex("""(?i)\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b""")
private val caseAddress = Regex("""\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b""")

private fun JSONObject.scrubField(key: String) {
    val raw = planString(key) ?: return
    put(key,raw.replace(caseIdentifier,"[identificator ascuns]").replace(caseAddress,"[adresă ascunsă]").maskedText())
}

// List views never need the case body, identity keys or the operational links.
internal fun JSONObject.trimCase(area: String, detail: Boolean = false) {
    for (key in listOf("requesterUserId","workspaceId","vendorOrganizationId","runbookUrl","dedupeKey")) remove(key)
    scrubField("title")
    scrubField("subject")
    scrubField("description")
    scrubField("summary")
    if (!detail) {
        for (key in listOf("assignedUserId","ownerUserId","description","summary","affectedServices")) remove(key)
    } else if (area == "support-cases") {
        val caseId = planId()
        require(platformRows("notes").all { it.planId("caseId") == caseId })
        platformRows("notes").forEach { note ->
            note.remove("authorUserId")
            note.scrubField("body")
        }
    } else if (area == "incidents") {
        put("hasOwner",!isNull("ownerUserId"))
        remove("ownerUserId")
    }
}

internal fun WorkspaceFlow.caseFilter(open: Boolean, change: (Boolean) -> Unit) {
    val large = activity.resources.configuration.fontScale > 1.25f
    val strip = LinearLayout(activity).apply {
        if (large) orientation = LinearLayout.VERTICAL
        background = ui.box(ui.directoryTint,radius=17)
        val pad = ui.gap(5)
        setPadding(pad,pad,pad,pad)
    }
    for (value in listOf(true,false)) {
        val selected = value == open
        val control = ui.action(if (value) "Doar deschise" else "Toate",selected) { if (!selected) change(value) }
        control.apply {
            isSelected = selected
            isEnabled = !selected
            isSingleLine = false
            if (!selected) background = null
            ui.style(this,22,if (selected) 700 else 520,false,if (selected) PAPER else INK)
            minimumWidth = 0
            minHeight = ui.controlHeight(58)
            minimumHeight = minHeight
            val inset = ui.gap(5)
            setPadding(inset,inset,inset,inset)
        }
        strip.addView(control,if (large) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
    }
    add(strip,20)
}

private fun WorkspaceFlow.caseStatus(item: JSONObject) = ui.text(item.state().platformStatus(),20,630).apply {
    background = ui.box(ui.directoryTint,radius=26)
    setPadding(ui.gap(15),ui.gap(6),ui.gap(15),ui.gap(6))
    if (item.state() in setOf("RESOLVED","CLOSED","IN_PROGRESS")) {
        setCompoundDrawablesRelative(ui.setupIcon("tick",23,ui.ink),null,null,null)
        compoundDrawablePadding = ui.gap(4)
    }
}

internal fun WorkspaceFlow.caseRow(area: String,item: JSONObject,open: () -> Unit) {
    val line = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(140)
        setPadding(0,ui.gap(18),0,ui.gap(18))
        isFocusable = true
        setOnClickListener { open() }
    }
    val icon = when (area) {
        "support-cases" -> R.drawable.mail
        "incidents" -> R.drawable.login_warning
        else -> R.drawable.workspace_bell
    }
    fun mark(resource: Int,size: Int) {
        val edge = ui.gap(size)
        line.addView(ImageView(activity).apply {
            setImageResource(resource)
            setColorFilter(ui.ink)
            ui.fitIcon(this, size, edge)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        },edge,edge)
    }
    mark(icon,40)
    val stack = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    val date = when (area) {
        "incidents" -> item.platformDate("startedAt")
        "security-alerts" -> item.platformDate("lastSeenAt")
        else -> item.platformDate("createdAt")
    }
    val ident = if (area == "support-cases") "#" + item.planId().take(8)
        else item.optString("severity").platformStatus()
    val reference = ui.text(ident,25,720,true).apply { gravity = Gravity.START }
    val status = caseStatus(item)
    val available = ui.px(444) - ui.gap(40) - ui.gap(23) - ui.gap(16) - ui.gap(8)
    val required = reference.paint.measureText(ident) + status.paint.measureText(status.text.toString()) +
        status.compoundPaddingLeft + status.compoundPaddingRight + ui.gap(10)
    val header = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        if (activity.resources.configuration.fontScale > 1.15f || required > available)
            orientation = LinearLayout.VERTICAL
    }
    header.addView(reference,
        if (header.orientation == LinearLayout.VERTICAL) LinearLayout.LayoutParams(-2,-2)
        else LinearLayout.LayoutParams(0,-2,1f))
    header.addView(status)
    stack.addView(header,-1,-2)
    stack.addView(ui.text(item.platformLabel(area),25,600).apply { gravity = Gravity.START },-1,-2)
    if (date != null) stack.addView(ui.text(date,21,480,false,ui.directoryMuted).apply { gravity = Gravity.START },-1,-2)
    line.addView(stack,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(16); marginEnd = ui.gap(8) })
    mark(R.drawable.people_directory_next,23)
    add(line,0)
    directoryDivider()
}

internal fun WorkspaceFlow.caseHeader(area: String,item: JSONObject) {
    platformSectionTitle(item.platformLabel(area))
    val line = LinearLayout(activity)
    line.addView(caseStatus(item))
    add(line,14)
    if (area == "support-cases") {
        text("#" + item.planId().take(8) + " · Prioritate · " + item.optString("priority").platformStatus())
        item.platformDate("createdAt")?.let { text("Creat · $it") }
    }
}

internal fun WorkspaceFlow.securityDetails(area: String,item: JSONObject,reload: () -> Unit) {
    val incident = area == "incidents"
    platformFact(if (incident) "Impact" else "Severitate",item.optString("severity").platformStatus(),R.drawable.login_warning)
    if (incident) {
        platformFact("Responsabil",if (item.optBoolean("hasOwner")) "Responsabil atribuit" else "Fără responsabil",
            R.drawable.plan_task_assignee)
        val services = item.optJSONArray("affectedServices")
        val labels = mapOf("api" to "API","worker" to "Procesare","email" to "Email","database" to "Bază de date",
            "web" to "Site","payment" to "Plăți","signature" to "Semnare","storage" to "Stocare")
        if (services != null && services.length() > 0) {
            text("Servicii afectate · ${services.length()}",true)
            val known = (0 until services.length()).mapNotNull { labels[services.optString(it).lowercase()] }.distinct()
            if (known.isNotEmpty()) text(known.joinToString(" · "))
        }
    } else (item.opt("occurrenceCount") as? Number)?.let { text("Apariții · $it",true) }
    item.planString("summary")?.let { card("Rezumat",it.maskedText()) }
    text("Istoric",true).isAccessibilityHeading = true
    val events = if (incident) mapOf("startedAt" to "Raportat","resolvedAt" to "Rezolvat","updatedAt" to "Ultima actualizare")
        else mapOf("firstSeenAt" to "Prima apariție","lastSeenAt" to "Ultima apariție",
            "resolvedAt" to "Rezolvat","updatedAt" to "Ultima actualizare")
    for ((field,label) in events.entries.sortedBy { item.optString(it.key) }) {
        val date = item.platformDate(field) ?: continue
        if (field == "updatedAt" && item.planString(field) in listOf("startedAt","lastSeenAt","resolvedAt")
                .mapNotNull { item.planString(it) }) continue
        platformFact(label,date,if (field == "resolvedAt") R.drawable.calendar else R.drawable.reset_clock)
    }
    text("Doar consultare. Serviciul nu oferă actualizări pentru acest tip de înregistrare.")
    button("Reîmprospătează",click=reload)
}

internal fun WorkspaceFlow.supportInput(label: String,limit: Int) =
    input(label,type=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS or
        InputType.TYPE_TEXT_FLAG_MULTI_LINE,limit=limit).apply {
        minLines = 3
        gravity = Gravity.START or Gravity.TOP
        importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
        importantForContentCapture = View.IMPORTANT_FOR_CONTENT_CAPTURE_NO
        imeOptions = imeOptions or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
    }
