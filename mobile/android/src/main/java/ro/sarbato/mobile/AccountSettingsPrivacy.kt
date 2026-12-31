package ro.sarbato.mobile

import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.StateListDrawable
import android.view.Gravity
import android.widget.Switch
import org.json.JSONObject

@Suppress("DEPRECATION")
internal fun WorkspaceFlow.notificationSwitch(label: String, checked: Boolean, activeColor: Int? = null) = Switch(activity).apply {
    ui.style(this, 24, 530, false, INK)
    gravity = Gravity.CENTER_VERTICAL or Gravity.START
    text = label
    minHeight = ui.controlHeight(72)
    isChecked = checked
    styleCompactSwitch(this, activeColor)
    add(this, 0)
}

@Suppress("DEPRECATION")
internal fun WorkspaceFlow.styleCompactSwitch(control: Switch, activeColor: Int? = null) = with(control) {
    val enabledColor = activeColor ?: if (ui.dark) 0xff60894b.toInt() else 0xff50793c.toInt()
    val disabledColor = if (ui.dark) 0xff726871.toInt() else 0xff8a8386.toInt()
    fun pill(color: Int, width: Int, height: Int) = GradientDrawable().apply {
        setColor(color)
        cornerRadius = ui.gap(height).toFloat()
        setSize(ui.gap(width), ui.gap(height))
    }
    showText = false
    splitTrack = false
    trackTintList = null
    thumbTintList = null
    switchMinWidth = ui.gap(76)
    trackDrawable = StateListDrawable().apply {
        addState(intArrayOf(android.R.attr.state_checked), pill(enabledColor,76,40))
        addState(intArrayOf(),pill(disabledColor,76,40))
    }
    // InsetDrawable also insets the native track. Draw the rim inside the thumb.
    fun thumb(rim: Int) = pill(if (activeColor != null && ui.dark) ui.paper else 0xfffaf8f6.toInt(),40,40).apply {
        setStroke(ui.gap(4).coerceAtLeast(1), rim)
    }
    thumbDrawable = StateListDrawable().apply {
        addState(intArrayOf(android.R.attr.state_checked), thumb(enabledColor))
        addState(intArrayOf(), thumb(disabledColor))
    }
    switchPadding = ui.gap(12)
}

internal fun JSONObject.openPrivacyRequest() = optString("status") !in setOf(
    "COMPLETED", "FULFILLED", "EXECUTED", "REJECTED", "DENIED", "CANCELED", "CANCELLED", "EXPIRED", "FAILED"
)

internal fun JSONObject.exportFor(scope: String, id: String) = optString("type") == "EXPORT" &&
    optString("scopeType") == scope && optString("scopeId") == id

internal fun JSONObject.pendingPersonalRequest(user: String, deletion: Boolean): Boolean {
    val records = planItems(if (deletion) "deletions" else "requests")
    return records.any { row ->
        row.openPrivacyRequest() && if (deletion) {
            row.optString("targetType") == "USER_ACCOUNT" && row.optString("targetId") == user
        } else row.exportFor("USER", user)
    }
}

internal fun WorkspaceFlow.accountRequest(row: JSONObject, fallback: String) {
    val name = when (row.optString("type")) {
        "EXPORT" -> "Exportul datelor"
        "ACCESS" -> "Acces la date"
        "RECTIFICATION" -> "Rectificarea datelor"
        "PORTABILITY" -> "Portabilitatea datelor"
        "RESTRICTION" -> "Restricționarea prelucrării"
        "OBJECTION" -> "Opoziție la prelucrare"
        else -> fallback
    }
    val state = when (row.optString("status")) {
        "SUBMITTED", "REQUESTED" -> "Cerere primită"
        "APPROVED" -> "Aprobată"
        "VERIFICATION_REQUIRED", "PENDING_VERIFICATION", "VERIFYING" -> "În verificare"
        "IN_REVIEW" -> "În analiză"
        "AWAITING_INFORMATION" -> "Sunt necesare informații suplimentare"
        "EXPIRED" -> "Expirată"
        "VERIFIED" -> "Verificată"
        "PROCESSING", "IN_PROGRESS" -> "În lucru"
        "BLOCKED", "ON_HOLD" -> "În așteptare"
        "SCHEDULED" -> "Programată"
        "COMPLETED", "FULFILLED", "EXECUTED" -> "Finalizată"
        "REJECTED", "DENIED" -> "Respinsă"
        "CANCELED", "CANCELLED" -> "Anulată"
        "FAILED" -> "Procesarea a eșuat"
        else -> "În analiză"
    }
    val scope = when (row.planString("scopeType") ?: row.planString("targetType")) {
        "USER", "USER_ACCOUNT" -> "Cont personal"
        "WORKSPACE" -> {
            val id = row.planString("scopeId") ?: row.planString("targetId")
            access.workspaces.firstOrNull { it.id == id }?.let { "Eveniment · ${it.title}" } ?: "Eveniment"
        }
        "VENDOR_ORGANIZATION" -> "Organizație furnizor"
        else -> null
    }
    val details = listOfNotNull(scope, state, row.planString("createdAt")?.take(10)?.let { "Trimisă la $it" },
        row.planString("scheduledAt")?.take(10)?.let { "Programată pentru $it" },
        row.planString("completedAt")?.take(10)?.let { "Finalizată la $it" },
        row.planString("dueAt")?.take(10)?.let { "Termen · $it" },
        row.planString("rejectionReason"),
        row.optJSONObject("plan")?.optInt("gracePeriodDays")?.takeIf { it > 0 }?.let { "Perioadă de grație · $it zile" },
        if (row.optString("status") == "COMPLETED" && row.planString("artifactId") != null && row.optString("type") == "EXPORT")
            "Fișier pregătit. Descărcarea acestei copii nu este disponibilă în aplicație." else null)
    card(name, details.joinToString("\n"))
}

internal fun WorkspaceFlow.accountConsents(data: JSONObject, back: () -> Unit) {
    sectionPage("Consimțăminte", back)
    val withdrawn = data.planItems("withdrawals").mapNotNull { it.planString("consentId") }.toSet()
    val records = data.planItems("consents").distinctBy { it.optString("purpose") }
    val names = mapOf("MARKETING" to "Marketing", "ANALYTICS" to "Analiza utilizării",
        "AI_EXTERNAL_DATA" to "Prelucrarea datelor prin servicii AI externe", "PRODUCT_RESEARCH" to "Cercetare de produs",
        "BETA_PARTICIPATION" to "Participare la programul beta", "BETA_PRODUCT_ANALYTICS" to "Analiza utilizării în beta")
    if (records.isEmpty()) text("Nu ai consimțăminte înregistrate.")
    for (row in records) {
        val name = names[row.optString("purpose")] ?: continue
        val removed = row.planId() in withdrawn || !row.isNull("withdrawnAt")
        val granted = row.optString("status") == "GRANTED" && !removed
        val state = if (granted) "Acordat" else if (removed) "Retras" else "Neacordat"
        card(name, listOfNotNull(state, row.planString("occurredAt")?.take(10)).joinToString(" · "))
        if (granted && row.optString("processingBasis") == "CONSENT") button("Retrage acordul", false) {
            confirm("Retragi acordul?", name, "Retrage") {
                request(call = { fetch("/me/consents/${row.planId()}/withdraw", "POST", JSONObject()) }) { back() }
            }
        }
    }
    val cookie = data.optJSONObject("cookie") ?: return
    text("Cookie-uri pe site", true)
    text("Cookie-urile esențiale rămân active.")
    val controls = mapOf("preferences" to "Preferințe", "analytics" to "Analiză", "marketing" to "Marketing")
        .mapValues { (key, name) -> notificationSwitch(name, cookie.optBoolean(key)) }
    button("Salvează opțiunile pentru site") {
        val payload = JSONObject(controls.mapValues { it.value.isChecked })
        request(call = {
            fetch("/me/cookie-preferences", "POST", payload)
            val actual = (fetch("/me/privacy") as JSONObject).getJSONObject("cookie")
            require(controls.keys.all { key -> actual.getBoolean(key) == payload.getBoolean(key) })
        }) { back() }
    }
}
