package ro.sarbato.mobile

import android.widget.Toast
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONObject
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** Only an authenticated, freshly resolved account may see or act on a role. */
internal fun WorkspaceFlow.resumeInvitation(): Boolean {
    val ticket = activity.intent.getStringExtra(INVITE_TICKET) ?: return false
    val link = InviteTickets.get(ticket)
    if (link == null || link.isGuest) {
        activity.intent.removeExtra(INVITE_TICKET)
        page("Redeschide invitația", { refreshEvents() })
        text("Linkul nu mai este păstrat pe telefon. Deschide din nou mesajul primit.")
        button("Continuă în cont") { refreshEvents() }
        return true
    }
    fun close() {
        InviteTickets.remove(ticket)
        activity.intent.removeExtra(INVITE_TICKET)
    }
    val cancel: () -> Unit = { close(); refreshEvents() }
    val switch: () -> Unit = {
        confirm("Schimbi contul?", "Conectează-te cu adresa la care ai primit invitația.", "Schimbă contul") {
            activity.inviteLogin(ticket, useSession = false)
        }
    }
    val vendor = link.kind == InviteKind.VENDOR
    val teamPath = "/team-invitations/${link.token}"
    fun completed() {
        val acceptedId = link.acceptedId
        close()
        Toast.makeText(activity, if (acceptedId != null) "Invitația a fost acceptată." else "Invitația a fost refuzată.",
            Toast.LENGTH_LONG).show()
        if (!vendor && acceptedId != null) selectAfterInvite(acceptedId) else refreshEvents()
    }
    fun failure(error: Throwable) {
        val api = error as? ApiError
        page("Invitație în echipă", cancel, access.identity.email)
        val csrf = api?.code == "CSRF_TOKEN_INVALID"
        val terminal = !csrf && api?.status in setOf(403, 404, 409, 410)
        text(when {
            link.uncertain && terminal -> "Nu am putut confirma răspunsul. Invitația nu mai este disponibilă. Verifică accesul în cont."
            link.uncertain -> "Nu am putut confirma rezultatul. Verifică accesul sau recitește invitația înainte de a decide din nou."
            csrf -> "Verificarea sesiunii nu a reușit. Recitește invitația înainte de a răspunde."
            !vendor && api?.code == "INVITATION_REVOKED" -> "Organizatorul a retras invitația."
            !vendor && api?.code == "TOKEN_EXPIRED" -> "Invitația a expirat. Cere o invitație nouă organizatorului."
            !vendor && api?.status == 409 && api.code == "TOKEN_INVALID" -> "Invitația a primit deja un răspuns."
            !vendor && api?.status == 404 -> "Linkul invitației nu este valid. Verifică mesajul primit."
            api?.status == 403 || api?.status == 404 && vendor -> "Invitația nu este disponibilă pentru acest cont. Verifică adresa sau cere un link nou."
            terminal -> "Invitația a expirat, a fost retrasă sau a primit deja un răspuns."
            api?.status == 429 -> "Ai făcut prea multe încercări. Revino mai târziu."
            else -> "Nu am putut verifica invitația. Verifică internetul și încearcă din nou."
        })
        if (!terminal) {
            val retry = button("Recitește invitația") { resumeInvitation() }
            if (api?.status == 429) {
                val seconds = (api.retryAfterSeconds ?: 60L).coerceIn(1, Long.MAX_VALUE / 1000)
                val start = android.os.SystemClock.elapsedRealtime()
                val update = object : Runnable {
                    override fun run() {
                        val left = seconds - (android.os.SystemClock.elapsedRealtime() - start) / 1000
                        retry.isEnabled = left <= 0
                        retry.text = if (left <= 0) "Recitește invitația" else "Reîncearcă în $left s"
                        if (left > 0 && retry.isAttachedToWindow) retry.postDelayed(this, 1000)
                    }
                }
                retry.isEnabled = false
                retry.post(update)
            }
        }
        button("Schimbă contul", false, switch)
        button("Verifică accesul în cont", false, cancel)
    }
    if (link.acceptedId != null || link.declined) {
        completed()
        return true
    }
    page("Invitație în echipă", cancel, access.identity.email)
    if (link.submitting) {
        text("Răspunsul este în curs de procesare.")
        button("Verifică rezultatul") { resumeInvitation() }
        return true
    }
    val credentials = body("token" to link.token)
    request(call = {
        val result = if (vendor) fetch("/vendor-invitations/preview", "POST", credentials)
            else publicLink(teamPath)
        (result as JSONObject).also {
            it.planId()
            it.planId(if (vendor) "vendorOrganizationId" else "workspaceId")
            requireNotNull(it.planAt("expiresAt"))
            requireNotNull(it.planString(if (vendor) "organizationName" else "workspaceTitle"))
            if (vendor) requireNotNull(it.planString("roleName")) else {
                check(it.planString("status") == "pending")
                it.planVersion()
                requireNotNull(it.planString("email"))
                requireNotNull(it.planString("invitedByName"))
                check(it.planString("role") in setOf("couple_owner", "couple_partner", "wedding_planner",
                    "family_collaborator", "viewer"))
                if (!it.isNull("eventDate")) LocalDate.parse(it.getString("eventDate"))
            }
        }
    }, failure = ::failure) { preview ->
        link.uncertain = false
        if (!vendor && !access.identity.email.equals(preview.getString("email"), ignoreCase = true)) {
            text("Invitația este pentru altă adresă. Folosește contul care a primit mesajul.")
            button("Schimbă contul", click = switch)
            button("Înapoi la cont", false, cancel)
            return@request
        }
        val subject = preview.getString(if (vendor) "organizationName" else "workspaceTitle")
        val id = preview.planId(if (vendor) "vendorOrganizationId" else "workspaceId")
        val role = if (vendor) preview.getString("roleName") else when (preview.getString("role")) {
            "couple_owner" -> "Proprietar"
            "couple_partner" -> "Co-organizator"
            "wedding_planner" -> "Organizator de evenimente"
            "family_collaborator" -> "Colaborator"
            "viewer" -> "Vizualizator"
            else -> "Membru"
        }
        beginPage("Invitație în echipă",cancel)
        val header = ui.accessHeader({ back() }, if (vendor) 142 else 174)
        val tall = ui.height >= ui.px(960) && activity.resources.configuration.fontScale <= 1.15f
        fun space(weight: Float) {
            if (tall) ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(0, 0, weight))
        }
        val backOffset = minOf(ui.px(2), (ui.controlHeight(76) - ui.minTouch) / 2)
        if (vendor) {
            header.second.translationX = ui.px(1).toFloat()
            header.second.translationY = ui.px(1).toFloat()
            header.third.translationX = ui.px(4).toFloat()
            header.third.translationY = -backOffset.toFloat()
            val expiry = requireNotNull(preview.planAt("expiresAt")).atZone(ZoneId.systemDefault())
                .format(DateTimeFormatter.ofPattern("d MMMM yyyy · HH:mm", planRo))
            space(.20f)
            vendorInviteDetails(subject, role, expiry, switch, tall, ::space)
        } else {
            header.second.translationX = ui.px(2).toFloat()
            header.second.translationY = ui.gap(7).toFloat()
            // Keep the full Back target inside the header even at 320 dp width.
            header.third.translationY = backOffset.toFloat()
            space(.18f)
            add(ui.text("Invitație în echipă",55,770,true).apply {
                isAccessibilityHeading = true
                setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(55))
            },35)
            val sender = preview.getString("invitedByName")
            val letters = sender.split(" ").filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1) }.uppercase(planRo)
            val crest = LinearLayout(activity).apply {
                gravity = Gravity.CENTER
                translationX = ui.px(1).toFloat()
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
                fun sprig(mirror: Boolean) = ui.art(R.drawable.invite_sprig).apply {
                    if (mirror) scaleX = -1f
                    translationY = -ui.gap(8).toFloat()
                }
                addView(sprig(false),ui.gap(72),ui.gap(74))
                addView(ui.text(letters,54,680,true).apply {
                    background = ui.box(if (ui.dark) ui.directoryTint else 0xffebdfe7.toInt(),radius=62)
                    maxLines = 1
                    val maximum = minOf(ui.gap(54), ui.fontPx(54).toInt())
                    setAutoSizeTextTypeUniformWithConfiguration(ui.gap(16),maximum,1,TypedValue.COMPLEX_UNIT_PX)
                }, LinearLayout.LayoutParams(ui.gap(112),ui.gap(112)).apply {
                    marginStart = ui.px(4)
                    marginEnd = ui.px(4)
                })
                addView(sprig(true),ui.gap(72),ui.gap(74))
            }
            space(.12f)
            add(crest, 20)
            space(.15f)
            val description = "$sender te invită să organizați împreună evenimentul."
            add(ui.text(description,28,490).apply {
                setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(28))
                text = android.text.SpannableString(description).apply {
                    setSpan(android.text.style.StyleSpan(android.graphics.Typeface.BOLD), 0, sender.length,
                        android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                }
                setPadding(0,0,0,ui.gap(42))
            },19)
            space(.21f)
            fun detail(label: String, value: String, image: Int, first: Boolean = false) {
                directoryDivider()
                val row = LinearLayout(activity).apply {
                    gravity = Gravity.CENTER_VERTICAL
                    isScreenReaderFocusable = true
                    minimumHeight = ui.gap(if (first) 87 else 71) + if (tall) ui.gap(26) else 0
                    setPadding(ui.px(8),ui.gap(if (first) 20 else 6),ui.px(2),ui.gap(6))
                }
                row.addView(ImageView(activity).apply {
                    setImageResource(image)
                    setColorFilter(ui.ink)
                    ui.fitIcon(this, 38, ui.gap(38))
                    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
                },ui.gap(38),ui.gap(38))
                val stacked = activity.resources.configuration.fontScale > 1.15f
                val fields = LinearLayout(activity).apply {
                    orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
                    gravity = Gravity.CENTER_VERTICAL
                    addView(ui.text(label,23,700,explicitColor = ui.brandColor).apply {
                        setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(23))
                        gravity = Gravity.START
                    }, -2, -2)
                    addView(ui.text(value,23,480).apply {
                        setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(23))
                        gravity = if (stacked) Gravity.START else Gravity.END
                    }, if (stacked) LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.px(5) }
                    else LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(12) })
                }
                row.addView(fields, LinearLayout.LayoutParams(0,-2,1f).apply {
                    marginStart = ui.gap(if (stacked) 14 else 26)
                })
                add(row,0)
            }
            detail("Eveniment", subject, R.drawable.calendar, first = true)
            preview.planString("eventDate")?.let { detail("Data", LocalDate.parse(it.take(10)).planDate(), R.drawable.calendar) }
            detail("Rolul tău", role,R.drawable.plan_task_assignee)
            detail("Expiră", preview.planAt("expiresAt")!!.atZone(ZoneId.systemDefault())
                .format(DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm", planRo)), R.drawable.reset_clock)
            directoryDivider()
        }

        fun answer(accept: Boolean) {
            val verb = if (accept) "accept" else "decline"
            val label = if (accept) "Acceptă" else "Refuză"
            confirm("$label invitația?", "$subject · $role\n${access.identity.email}", label) {
                if (InviteTickets.get(ticket) !== link || link.submitting || link.uncertain) {
                    resumeInvitation()
                    return@confirm
                }
                link.submitting = true
                request(call = {
                    try {
                        val current = accountAccess().identity
                        check(current.userId == access.identity.userId && current.email == access.identity.email)
                        link.uncertain = true
                        val result = if (vendor) fetch("/vendor-invitations/$verb", "POST", credentials)
                            else fetch("$teamPath/$verb", "POST")
                        val response = result as JSONObject
                        if (accept) {
                            if (vendor) check(response.getBoolean("accepted") && response.planId("invitationId") == preview.planId())
                            check(response.planId(if (vendor) "vendorOrganizationId" else "workspaceId") == id)
                            response.planId("membershipId")
                            link.acceptedId = id
                        } else {
                            check(response.getBoolean("declined"))
                            link.declined = true
                        }
                        link.uncertain = false
                    } catch (error: ApiError) {
                        if (error.status in 400..499) link.uncertain = false
                        throw error
                    } finally {
                        link.submitting = false
                    }
                }, failure = ::failure) { completed() }
            }
        }
        if (vendor) {
            fun decision(label: String, accept: Boolean) {
                val control = ui.action(label, accept) { answer(accept) }
                val size = if (accept) 27 else 26
                ui.style(control, size, if (accept) 600 else 650, false, if (accept) PAPER else PLUM)
                control.setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(size))
                control.isSingleLine = false
                control.minHeight = ui.controlHeight(66)
                control.minimumHeight = control.minHeight
                control.translationX = ui.px(1).toFloat()
                control.setPadding(ui.px(10),ui.gap(9),ui.px(10),ui.gap(9))
                ui.add(control, ui.px(450), top = ui.gap(if (accept) 0 else 16))
            }
            space(.08f)
            decision("Acceptă invitația", true)
            space(.03f)
            decision("Refuză", false)
            space(.10f)
        } else {
            space(.11f)
            invitationAccount(switch)
            space(.08f)
            val accept = formButton("Acceptă invitația", true) { answer(true) }.apply {
                ui.style(this,28,680,false,PAPER)
                setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(28))
                minHeight = ui.controlHeight(75)
                minimumHeight = minHeight
                isSingleLine = false
                setPadding(ui.px(12),ui.gap(10),ui.px(12),ui.gap(10))
            }
            ui.add(accept,ui.px(452),top = ui.gap(7))
            add(ui.action("Refuză", false, true) { answer(false) }.apply {
                setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(26))
            }, 21)
            space(.15f)
        }
    }
    return true
}

private fun WorkspaceFlow.vendorInviteDetails(
    subject: String, role: String, expiry: String, switch: () -> Unit,
    tall: Boolean, space: (Float) -> Unit
) {
    // Let the shadow fade behind the heading without moving the text baseline.
    ui.content.addView(VendorInvitationArt(activity), LinearLayout.LayoutParams(ui.gap(500), ui.gap(342)).apply {
        bottomMargin = -ui.gap(22)
    })
    space(.28f)
    add(ui.text("Invitație în echipă",54,780,true).apply {
        setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(54))
        isAccessibilityHeading = true
        gravity = Gravity.START
    },0)
    val description = ui.text("Ai primit o invitație de la $subject.",24,480).apply {
        setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(24))
        gravity = Gravity.START
        setPadding(ui.px(2),0,0,0)
        if (paint.measureText(text.toString()) > ui.px(442)) text = "Te invită $subject."
    }
    space(.09f)
    add(description,4)
    space(.13f)

    fun detail(label: String, value: String, glyph: View, first: Boolean = false, last: Boolean = false) {
        if (!first) directoryDivider()
        val row = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            isScreenReaderFocusable = true
            minimumHeight = ui.gap(if (last) 75 else 89) + if (tall) ui.gap(25) else 0
            setPadding(ui.px(5),ui.gap(if (last) 14 else 6),0,ui.gap(if (last) 0 else 6))
        }
        glyph.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        val tile = android.widget.FrameLayout(activity).apply {
            background = ui.box(if (ui.dark) ui.directoryTint else 0xfff0e7ed.toInt(), radius = 17)
            val side = ui.iconPx(if (last) 42 else 38)
            addView(glyph, android.widget.FrameLayout.LayoutParams(side, side, Gravity.CENTER))
        }
        row.addView(tile,ui.gap(65),ui.gap(61))
        val lines = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0,0,0,ui.gap(6))
            addView(ui.text(label,20,530,explicitColor = ui.brandColor).apply {
                setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(20))
                gravity = Gravity.START
            },-1,-2)
            addView(ui.text(value,23,520).apply {
                setTextSize(TypedValue.COMPLEX_UNIT_SP, ui.fontSp(23))
                gravity = Gravity.START
            },
                LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(4) })
        }
        row.addView(lines,LinearLayout.LayoutParams(0,-2,1f).apply {
            marginStart = ui.gap(if (activity.resources.configuration.fontScale > 1.4f) 14 else 29)
        })
        add(row,if (first) 16 else 0)
    }
    fun icon(resource: Int) = ImageView(activity).apply {
        setImageResource(resource)
        setColorFilter(ui.ink)
    }
    detail("Organizație",subject,VendorOfficeIcon(activity,ui.ink),first = true)
    detail("Rol",role,icon(R.drawable.plan_task_assignee))
    detail("Expiră",expiry,icon(R.drawable.calendar),last = true)

    space(.09f)
    invitationAccount(switch)
}

private fun WorkspaceFlow.invitationAccount(switch: () -> Unit) {
    val account = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        val address = ui.text(access.identity.email,19,490,explicitColor = ui.directoryMuted).apply {
            gravity = Gravity.START
        }
        val change = ui.action("Schimbă contul",false,true,switch)
        ui.style(change,19,600,false,PLUM)
        val stack = address.paint.measureText(access.identity.email) + change.paint.measureText(change.text.toString()) >
            ui.px(416)
        if (stack) orientation = LinearLayout.VERTICAL
        addView(address, if (stack) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
        addView(change, if (stack) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(-2,-2))
    }
    add(account,0)
}
