package ro.sarbato.mobile

import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.EditorInfo
import android.widget.LinearLayout
import org.json.JSONObject

internal fun SarbatoApi.betaParticipant(id: String): JSONObject {
    val status = fetch("/beta/status") as JSONObject
    val current = status.optJSONObject("participant")
    if (!status.optBoolean("betaAccess") || current == null || current.planString("id") != id ||
        current.optString("status") !in setOf("ONBOARDING", "ACTIVE", "COMPLETED"))
        throw ApiError("BETA_ACCESS", 403)
    return current
}

internal fun WorkspaceFlow.betaFailure(error: Throwable) {
    when {
        error is ApiError && error.status == 404 -> {
            // Never leave a stale report or a usable form behind on a retired route.
            accountSettings()
            message("Programul sau raportul solicitat nu mai este disponibil.")
        }
        error is ApiError && error.status == 403 -> {
            sectionPage("Acces beta", { accountSettings() })
            text("Accesul la program nu mai este activ pentru acest cont.")
            button("Verifică accesul") { betaReports() }
        }
        error is ApiError && error.status in listOf(409,412) -> confirm("Raport actualizat", "Recitește datele înainte de a trimite alte modificări.", "Recitește") { betaReports() }
        error is ApiError -> message(error.explanation)
        else -> message("Nu am putut verifica rezultatul. Recitește rapoartele înainte să trimiți din nou.")
    }
}

internal fun WorkspaceFlow.betaInvite(status: JSONObject) {
    sectionPage("Sarbato Beta", { accountSettings() })
    val side = ui.gap(154)
    ui.add(ui.art(R.drawable.mail).apply {
        background = ui.box(ui.directoryTint, radius = 90)
        setColorFilter(ui.brandColor)
        ui.fitIcon(this, 92, side)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, side, side, ui.gap(32))
    add(ui.text("Ai o invitație?", 43, 760, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, 22)
    if (!status.isNull("participant")) text("Accesul anterior nu mai este activ.")
    text("Introdu codul primit pentru acest cont. Citește termenii, informarea și limitările din invitație.")
        .setPadding(0, 0, 0, ui.gap(16))
    directoryDivider()
    add(ui.text(access.identity.email, 24, 640).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.plan_task_assignee, 38).apply { setTint(ui.ink) }, null, null, null)
        compoundDrawablePadding = ui.gap(26)
        minimumHeight = ui.gap(86)
    }, 0)
    directoryDivider()
    val code = input("Codul invitației", type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD, limit = 500)
    code.isSaveEnabled = false
    code.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
    code.imeOptions = code.imeOptions or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
    val secure = WindowManager.LayoutParams.FLAG_SECURE
    val alreadySecure = activity.window.attributes.flags and secure != 0
    code.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
        override fun onViewAttachedToWindow(view: View) = Unit
        override fun onViewDetachedFromWindow(view: View) {
            code.text.clear()
            if (!alreadySecure) activity.window.clearFlags(secure)
        }
    })
    code.setOnFocusChangeListener { _, hasFocus -> if (hasFocus) activity.window.addFlags(secure) }
    val terms = check("Accept termenii programului beta.")
    val privacy = check("Am citit informarea privind datele personale.")
    val limits = check("Am citit limitările cunoscute ale versiunii.")
    val analytics = check("Permit analiza utilizării aplicației (opțional).")
    ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(1, 0, 1f))
    button("Acceptă invitația") {
        val token = code.clean()
        if (token.length < 32 || !terms.isChecked || !privacy.isChecked || !limits.isChecked)
            return@button message("Verifică invitația și primele trei confirmări.")
        val payload = body("token" to token, "betaTermsAccepted" to true,
            "privacyNoticeAcknowledged" to true, "knownLimitationsAcknowledged" to true,
            "analyticsConsent" to analytics.isChecked)
        code.text.clear()
        request(call = { fetch("/beta/invitations/accept", "POST", payload) }, failure = { error ->
            val notice = when ((error as? ApiError)?.code) {
                "TOKEN_INVALID" -> "Codul invitației nu este valid."
                "TOKEN_EXPIRED" -> "Invitația a expirat."
                "INVITATION_REVOKED" -> "Invitația a fost retrasă."
                "VERSION_CONFLICT" -> "Invitația a fost deja folosită. Verifică accesul."
                "FORBIDDEN" -> "Invitația este destinată altui cont."
                else -> "Nu am putut confirma înscrierea. Verifică din nou accesul."
            }
            message(notice)
        }) { betaReports() }
    }
    button("Verifică accesul", false) { betaReports() }
    button("Renunță", false) { accountSettings() }
}

internal fun WorkspaceFlow.betaIssues(status: JSONObject, participantId: String) {
    sectionPage("Program beta", { betaReports() })
    add(ui.text("Probleme cunoscute", 40, 750, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, 24)
    status.planString("releaseVersion")?.let { text("Versiunea $it", true) }
    fun note(icon: Int, title: String, detail: String) {
        val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        val side = ui.gap(58)
        row.addView(ui.art(icon).apply {
            setColorFilter(ui.ink)
            ui.fitIcon(this, 40, side)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, side, side)
        row.addView(LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPaddingRelative(ui.gap(18), ui.gap(14), 0, ui.gap(14))
            addView(ui.text(title, 24, 670).apply { gravity = Gravity.START }, -1, -2)
            addView(ui.text(detail, 21).apply {
                gravity = Gravity.START
                setPadding(0, ui.gap(4), 0, 0)
            }, -1, -2)
        }, LinearLayout.LayoutParams(0, -2, 1f))
        add(row, 0)
        directoryDivider()
    }
    if (status.optBoolean("sandbox")) note(R.drawable.workspace_budget, "Plăți de test", "Nu folosi date reale de card sau de cont bancar în acest mediu.")
    note(R.drawable.mail, "Livrarea emailurilor", "Înainte de a trimite invitații, verifică împreună cu echipa beta dacă livrarea este activă pentru acest mediu.")
    note(R.drawable.plan_task_assignee, "Date private", "Explică pașii și rezultatul obținut fără parole, coduri, date de plată sau informații despre participanți.")
    note(R.drawable.reset_clock, "Durata accesului", "Organizatorul programului poate retrage accesul. Rapoartele sunt supuse regulilor de păstrare comunicate în invitație.")
    ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(1, 0, 1f))
    button("Raportează o problemă") { betaForm(participantId) }
}
