package ro.sarbato.mobile

import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant

private val purposes = linkedMapOf("INVITATION" to "Invitație", "RSVP_REMINDER" to "Reamintire RSVP",
    "INFORMATION_UPDATE" to "Actualizare", "THANK_YOU" to "Mulțumire", "CUSTOM" to "Personalizat")
private val states = mapOf("draft" to "Schiță", "scheduled" to "Programată", "queued" to "În coadă",
    "sending" to "În curs", "completed" to "Finalizată", "partial" to "Parțială", "failed" to "Eșec",
    "paused" to "Suspendată", "cancelled" to "Anulată", "archived" to "Arhivată", "pending" to "În așteptare",
    "sent" to "Trimis", "delivered" to "Livrat", "opened" to "Deschis", "unsubscribed" to "Dezabonat")

private fun deliveryStatus(status: String) = when (status) {
    "failed" -> "Eșuat"
    "cancelled" -> "Anulat"
    else -> states[status] ?: "Necunoscut"
}

private class CampaignReviewChanged(val detail: String) : Exception()

private fun JSONObject.canRetryFailed(): Boolean {
    val counts = getJSONObject("statistics").getJSONObject("byStatus")
    return planString("status") in setOf("partial","failed") && counts.optInt("failed") > 0 &&
        counts.optInt("pending") == 0 && counts.optInt("queued") == 0
}

// The transition accepts a campaign version, not a list of recipient IDs.
// Check the confirmed counts again even when only a delivery has changed.
private fun SarbatoApi.checkCampaign(base: String, original: JSONObject): JSONObject {
    val id = original.planId()
    val fresh = fetch("$base/campaigns/$id") as JSONObject
    check(fresh.planId() == id && fresh.planId("workspaceId") == original.planId("workspaceId"))
    if (fresh.planVersion() != original.planVersion() || fresh.getString("status") != original.getString("status"))
        throw CampaignReviewChanged("Campania s-a schimbat. Verifică ultima versiune.")
    return fresh
}

private fun SarbatoApi.requireFailedDelivery(base: String, original: JSONObject, delivery: JSONObject) {
    val campaign = try {
        checkCampaign(base, original)
    } catch (_: CampaignReviewChanged) {
        throw ApiError("VERSION_CONFLICT", 412)
    }
    if (!campaign.canRetryFailed()) throw ApiError("VERSION_CONFLICT", 412)
    val path = "$base/campaigns/${campaign.planId()}/recipients"
    val seen = mutableSetOf<String>()
    var cursor: String? = null
    do {
        val page = fetch(path.distributionCursor(cursor)) as JSONObject
        val match = page.planItems().singleOrNull { it.planId() == delivery.planId() }
        if (match != null) {
            if (match.planString("status") == "failed" && match.planVersion() == delivery.planVersion() &&
                match.planId("invitationRecipientId") == delivery.planId("invitationRecipientId") &&
                match.planString("guestId") == delivery.planString("guestId") &&
                match.planString("householdId") == delivery.planString("householdId")) return
            break
        }
        cursor = page.planString("nextCursor")
    } while (cursor != null && seen.add(cursor))
    throw ApiError("VERSION_CONFLICT", 412)
}

internal fun PlanSession.campaigns(site: String?, cursor: String? = null): Unit = with(flow) {
    load({ base -> fetch("$base/campaigns".distributionCursor(cursor)) as JSONObject }) { result ->
        page("Campanii prin email", { if (cursor == null) distributionHome() else campaigns(site) }, event.title)
        if (can("campaign.write")) {
            button("Campanie nouă") {
                val options = mutableListOf("Toți destinatarii invitației")
                if (can("guest.read")) options.add("Alege grupuri")
                choose("Cine primește mesajul?", options) { choice ->
                    if (choice == 0) campaignEditor(site, filter = JSONObject(), audience = options[0])
                    else distributionGroups({ campaigns(site, cursor) }) { groups ->
                        campaignEditor(site, filter = body("householdIds" to JSONArray(groups.keys.toList())),
                            audience = groups.values.joinToString(", "))
                    }
                }
            }
        }
        if (result.planItems().isEmpty()) text("Nu există campanii.")
        result.planItems().forEach { item ->
            card(item.getString("name"), states[item.getString("status")].orEmpty() +
                (item.planAt("scheduledAt")?.let { " · " + date(it) } ?: "")) { campaign(site, item.planId()) }
        }
        result.planString("nextCursor")?.let { next ->
            button("Pagina următoare", false) { campaigns(site, next) }
        }
    }
}

internal fun PlanSession.thanksEmail(group: JSONObject, back: () -> Unit) {
    if (!listOf("guest.read","campaign.read","campaign.write","invitation.read").all { can(it) } ||
        group.planId("workspaceId") != workspaceId) return flow.restricted()
    load({ base ->
        (fetch("$base/invitation-site") as? JSONObject)?.takeIf {
            it.planString("status") == "published" && it.planId("workspaceId") == workspaceId
        }?.optJSONObject("published")?.planId()
    }) { site ->
        if (site == null) flow.message("Pentru email ai nevoie de o invitație publicată și de un destinatar înregistrat.")
        else campaignEditor(site, filter = body("householdIds" to JSONArray().put(group.planId())),
            audience = group.getString("name"), thanksBack = back)
    }
}

private fun PlanSession.campaignEditor(site: String?, original: JSONObject? = null,
    filter: JSONObject, audience: String, copy: JSONObject? = null, thanksBack: (() -> Unit)? = null,
    failedDelivery: JSONObject? = null): Unit = with(flow) {
    if (copy?.planString("invitationVersionId") != null && site == null) {
        message("Verifică invitația publicată înainte de a copia această campanie.")
        return@with
    }
    val source = original ?: copy
    val template = source?.getJSONObject("template")
    page(if (thanksBack != null) "Mulțumiri prin email" else if (original == null) "Campanie nouă" else "Editează campania",
        thanksBack ?: { if (source != null) campaign(site, source.planId()) else campaigns(site) }, event.title)
    card("Destinatari", audience)
    if (thanksBack != null) text("Salvarea creează o schiță. Verifică apoi că grupul are o singură adresă eligibilă.")
    val name = input("Nume campanie", if (thanksBack != null) "Mulțumiri · $audience" else source?.getString("name").orEmpty(), limit = 180)
    val purpose = peopleChoice("Scop", purposes.values.toList(),
        purposes.keys.indexOf(if (thanksBack != null) "THANK_YOU" else source?.getString("purpose")?.uppercase()).coerceAtLeast(0))
    val subject = input("Subiect", template?.optString("subject").orEmpty(), limit = 240)
    val content = input("Mesaj", template?.optString("body").orEmpty(),
        InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE, 10000)
    val intent = PlanIntent()
    button("Salvează schița") {
        val missing = listOf(name, subject, content).firstOrNull { it.text.isBlank() }
        if (missing != null) {
            missing.error = "Completează acest câmp."
            missing.requestFocus()
            return@button
        }
        val data = body("name" to name.text.toString().trim(),
            "purpose" to purposes.keys.elementAt(purpose.selectedItemPosition), "channel" to "EMAIL",
            "template" to body("subject" to subject.text.toString().trim(), "body" to content.text.toString().trim()))
        if (original == null) data.put("invitationVersionId", site ?: JSONObject.NULL).put("audienceFilter", filter)
        load({ base ->
            if (copy != null) requireFailedDelivery(base, copy, requireNotNull(failedDelivery))
            val saved = if (original == null) fetch("$base/campaigns", "POST", data, key = intent.keyFor(data))
            else fetch("$base/campaigns/" + original.planId(), "PATCH", data, original.planVersion())
            (saved as JSONObject).planId()
        }) { campaign(site, it) }
    }
}

private fun PlanSession.campaign(site: String?, id: String): Unit = with(flow) {
    load({ base -> (fetch("$base/campaigns/$id") as JSONObject).also {
        check(it.planId() == id && it.planId("workspaceId") == workspaceId)
    } }) { row ->
        val status = row.getString("status")
        val template = row.getJSONObject("template")
        val stats = row.getJSONObject("statistics")
        val counts = stats.getJSONObject("byStatus")
        val filter = row.getJSONObject("audienceFilter")
        val audience = if (filter.length() == 0) "Toți destinatarii invitației" else
            filter.keys().asSequence().map { key ->
                val title = when (key) {
                    "guestIds" -> "Persoane"
                    "householdIds" -> "Grupuri"
                    "tagIds" -> "Etichete"
                    "countries" -> "Țări"
                    "preferredLanguages" -> "Limbi"
                    "sides" -> "Părți"
                    "categories" -> "Categorii"
                    "invitationStatuses" -> "Stări invitații"
                    "rsvpStatuses" -> "Stări RSVP"
                    "includeChildren" -> "Copii"
                    else -> "Însoțitori"
                }
                title + " · " + (filter.optJSONArray(key)?.length() ?: if (filter.optBoolean(key)) "Da" else "Nu")
            }.joinToString("\n")
        page(row.getString("name"), { campaigns(site) }, states[status])
        card(template.optString("subject"), template.optString("body"))
        card("Destinatari", audience)
        row.planAt("scheduledAt")?.let {
            val label = if (status == "scheduled") "Programată" else "Ora planificată inițial"
            text("$label · " + date(it) + " · $zone")
        }
        val intent = PlanIntent()
        fun transition(type: String, title: String, details: String, at: Instant? = null, revision: String? = null) {
            val data = body("transition" to type)
            if (at != null) data.put("scheduledAt", at.toString())
            if (revision != null) data.put("audienceRevision", revision)
            confirm(title, row.getString("name") + "\n" + details, title) {
                if (at != null && at <= Instant.now()) {
                    message("Alege o oră viitoare.")
                    return@confirm
                }
                val base = path("")
                val endpoint = "$base/campaigns/$id"
                val key = intent.keyFor(data)
                request(call = {
                    val latest = checkCampaign(base, row)
                    if (type == "RETRY_FAILED" && (!latest.canRetryFailed() ||
                        !sameStudioValue(stats, latest.getJSONObject("statistics")))) {
                        throw CampaignReviewChanged("Livrările s-au schimbat. Verifică din nou rezultatele înainte de reluare.")
                    }
                    if (revision != null) {
                        val preview = fetch("$endpoint/audience-preview") as JSONObject
                        if (revision != preview.getString("audienceRevision") || preview.getInt("valid") <= 0)
                            throw CampaignReviewChanged("Destinatarii s-au schimbat. Verifică din nou lista și adresele.")
                        val expected = latest.planString("invitationVersionId")
                        if (expected != null && can("invitation.read")) {
                            val posted = fetch("$base/invitation-site") as? JSONObject
                            if (posted == null || posted.planId("workspaceId") != workspaceId ||
                                posted.planString("status") != "published" ||
                                posted.optJSONObject("published")?.planString("id") != expected)
                                throw CampaignReviewChanged("Invitația s-a schimbat. Verifică versiunea publicată.")
                        }
                    }
                    if (at != null) {
                        val space = (fetch("$base/bootstrap") as JSONObject).getJSONObject("workspace")
                        if (space.planId() != workspaceId || space.getString("timezone") != zone.id ||
                            space.getString("status") != "active" || at <= Instant.now())
                            throw CampaignReviewChanged("Verifică fusul orar al evenimentului și alege o oră viitoare.")
                    }
                    val response = fetch("$endpoint/transitions", "POST", data, row.planVersion(), key) as JSONObject
                    val updated = response.getJSONObject("campaign")
                    check(updated.planId() == id && updated.planId("workspaceId") == workspaceId &&
                        updated.planVersion() > row.planVersion())
                    if (type == "RETRY_FAILED") check(response.getInt("newRecipients") == 0 &&
                        response.getInt("queuedRecipients") == counts.getInt("failed"))
                    if (at != null) check(updated.planString("status") == "scheduled" && updated.planAt("scheduledAt") == at)
                    Unit
                }, failure = { error ->
                    if (error is ApiError && error.status == 403) restricted()
                    else {
                        sectionPage("Verifică starea campaniei", { campaigns(site) })
                        text(when {
                            error is CampaignReviewChanged -> error.detail
                            error is ApiError && error.code == "CAMPAIGN_AUDIENCE_CHANGED" ->
                                "Destinatarii s-au schimbat. Verifică din nou lista și adresele."
                            error is ApiError && error.status in setOf(409,412) -> "Campania s-a schimbat. Verifică ultima versiune."
                            error is ApiError && error.status in 400..499 -> error.explanation
                            else -> "Nu am putut confirma rezultatul. Verifică starea campaniei înainte de a repeta acțiunea."
                        })
                        button("Actualizează") { planning { campaign(site, id) } }
                    }
                }) { campaign(site, id) }
            }
        }
        if (status == "draft") {
            if (can("campaign.write")) {
                button("Editează", false) { campaignEditor(site, row, filter, audience) }
                button("Șterge schița", false) {
                    confirm("Ștergi campania?", row.getString("name"), "Șterge") {
                        load({ base -> fetch("$base/campaigns/$id", "DELETE", version = row.planVersion()) }) { campaigns(site) }
                    }
                }
            }
            fun reviewAudience() {
                load({ base ->
                    val audienceDetails = fetch("$base/campaigns/$id/audience-preview") as JSONObject
                    val expected = row.planString("invitationVersionId")
                    val source = if (expected != null && can("invitation.read"))
                        (fetch("$base/invitation-site") as? JSONObject)?.takeIf {
                            it.planId("workspaceId") == event.id && it.optString("status") == "published" &&
                                it.optJSONObject("published")?.planString("id") == expected
                        } else null
                    val oneGroup = filter.optJSONArray("householdIds")?.takeIf { it.length() == 1 }?.getString(0)
                    val target = if (oneGroup != null && can("guest.read") && audienceDetails.getInt("total") == 1) {
                        val group = fetch("$base/households/${android.net.Uri.encode(oneGroup)}") as JSONObject
                        check(group.planId() == oneGroup && group.planId("workspaceId") == workspaceId)
                        group.getString("name")
                    } else audience
                    Triple(audienceDetails to target, source, if (source == null) emptyList() else TemplateLibrary.load(activity.applicationContext))
                }) { (review, source, models) ->
                    val (preview,target) = review
                    sectionPage("Verifică destinatarii", { campaign(site, id) },
                        titleSize = if (roomyPortrait) 56 else 32)
                    val valid = preview.getInt("valid")
                    val revision = preview.getString("audienceRevision")
                    val stacked = activity.resources.configuration.fontScale > 1.15f || ui.width / ui.density < 360f
                    val mailSize = minOf(ui.px(if (stacked) 55 else 88), ui.minTouch * 3 / 2)
                    val header = LinearLayout(activity).apply {
                        gravity = Gravity.CENTER_VERTICAL
                        addView(ui.art(R.drawable.mail).apply {
                            setColorFilter(ui.brandColor)
                            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
                        }, mailSize, mailSize)
                        val labels = LinearLayout(activity).apply {
                            orientation = LinearLayout.VERTICAL
                            addView(ui.text("Adrese valide · $valid din " + preview.getInt("total"),
                                if (stacked) 28 else 47, 750, true).apply {
                                gravity = Gravity.START
                                isAccessibilityHeading = true
                            }, -1, -2)
                            addView(ui.text(row.getString("name"), 22, 490, explicitColor = ui.directoryMuted).apply {
                                gravity = Gravity.START
                                setPadding(0, ui.gap(6), 0, 0)
                            }, -1, -2)
                        }
                        addView(labels, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = ui.gap(25) })
                        setPaddingRelative(ui.gap(6), ui.gap(17), 0, ui.gap(19))
                    }
                    add(header, 10)
                    directoryDivider()
                    fun detail(label: String, value: String, schedule: Boolean = false) {
                        val line = LinearLayout(activity).apply {
                            orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
                            if (schedule) setPadding(0, ui.gap(11), 0, ui.gap(6))
                            addView(ui.text(label, if (schedule) 34 else 22, 680, explicitColor = ui.directoryMuted).apply {
                                gravity = Gravity.START
                            }, if (stacked) -1 else ui.px(114), -2)
                            addView(ui.text(value, if (schedule) 34 else 24, 510).apply {
                                gravity = Gravity.START
                                if (stacked) setPadding(0, ui.gap(5), 0, 0)
                            }, -1, -2)
                        }
                        add(line, 15)
                    }
                    detail("Către", target)
                    if (preview.getInt("total") == 0) text("Nu există destinatari eligibili pentru selecția aleasă.")
                    detail("Subiect", template.optString("subject"))
                    detail("Mesaj", template.optString("body"))
                    if (source != null) {
                        val viewer = Studio(flow, models, source)
                        val published = source.getJSONObject("published")
                        val panel = LinearLayout(activity).apply {
                            orientation = LinearLayout.VERTICAL
                            gravity = Gravity.CENTER_HORIZONTAL
                            background = ui.box(ui.directoryTint, radius = 20)
                            setPadding(0, ui.gap(12), 0, ui.gap(12))
                        }
                        panel.addView(viewer.coverSample(published, 164, compactPaper = true), ui.px(164), -2)
                        val open = planAction("Deschide invitația", false) {
                            viewer.preview(published, { reviewAudience() })
                        }
                        val wide = open.paint.measureText(open.text.toString()) + open.compoundPaddingLeft +
                            open.compoundPaddingRight > ui.px(266)
                        panel.addView(open, LinearLayout.LayoutParams(ui.px(if (wide) 428 else 266), -2).apply {
                            topMargin = ui.gap(8)
                        })
                        ui.add(panel, ui.px(456), top = ui.gap(22))
                    }
                    peopleStretch()
                    if (preview.getInt("invalid") > 0) {
                        text("Fără adresă de email · " + preview.getInt("invalid") + ". Acești destinatari vor fi excluși.").apply {
                            gravity = Gravity.START or Gravity.CENTER_VERTICAL
                            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info, 50).apply { setTint(ui.ink) },
                                null, null, null)
                            compoundDrawablePadding = ui.gap(14)
                        }
                        if (can("invitation.manage_recipients")) button("Verifică lista", false) { recipients(site) }
                    }
                    if (row.planString("invitationVersionId") != null && can("invitation.read") && source == null) {
                        text("Versiunea aleasă nu mai este publicată. Verifică invitația înainte de trimitere.")
                    } else if (listOf("guestIds","householdIds").any { filter.optJSONArray(it)?.length() == 1 } &&
                        preview.getInt("total") > 1) {
                        text("Selecția include mai mulți destinatari. Verifică grupul înainte de trimitere.")
                    } else if (valid > 0 && can("campaign.send")) {
                        val count = if (valid == 1) "un mesaj" else "$valid mesaje"
                        val summary = "Către · $target\nSubiect · ${template.optString("subject")}\n"
                        button("Trimite acum") {
                            transition("SEND_NOW", "Trimite acum", summary + "Vei trimite $count prin email.", revision = revision)
                        }
                        button("Programează", false) {
                            val roomy = roomyPortrait && !stacked
                            sectionPage("Programare", { reviewAudience() }, titleSize = if (roomy) 62 else 32)
                            val schedule = LinearLayout(activity).apply {
                                gravity = Gravity.CENTER_VERTICAL
                                val side = if (roomy) ui.px(91) else ui.minTouch
                                addView(ui.art(R.drawable.calendar).apply {
                                    setColorFilter(ui.brandColor)
                                    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
                                }, side, side)
                                addView(LinearLayout(activity).apply {
                                    orientation = LinearLayout.VERTICAL
                                    addView(ui.text("Email", if (roomy) 109 else 44, 760, true).apply {
                                        gravity = Gravity.START
                                        isAccessibilityHeading = true
                                    }, -1, -2)
                                    addView(ui.text("Destinatari · $valid", if (roomy) 40 else 25, 560,
                                        explicitColor = ui.directoryMuted).apply { gravity = Gravity.START }, -1, -2)
                                }, LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(26) })
                                setPadding(0, ui.gap(if (roomy) 35 else 13), 0, ui.gap(if (roomy) 41 else 18))
                            }
                            add(schedule)
                            directoryDivider()
                            detail("Către", target, schedule = roomy)
                            detail("Subiect", template.getString("subject"), schedule = roomy)
                            ui.add(View(activity), 1, ui.gap(19))
                            directoryDivider()
                            add(ui.text("Când trimiți?", if (roomy) 69 else 32, 740, true).apply {
                                gravity = Gravity.START
                                isAccessibilityHeading = true
                                setPadding(0,0,0,ui.gap(20))
                            }, if (roomy) 42 else 20)
                            var chosen = row.planAt("scheduledAt")
                            fun timeLabel() = chosen?.let { date(it,"d MMMM yyyy · HH:mm XXX") } ?: "Alege data și ora"
                            lateinit var clock: android.widget.Button
                            clock = button(timeLabel(),false) {
                                pickInstant(chosen) { at ->
                                    chosen = at
                                    clock.text = timeLabel()
                                }
                            }
                            clock.apply {
                                if (roomy) {
                                    minimumHeight = ui.controlHeight(108)
                                    setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(31))
                                }
                                setCompoundDrawablesRelative(ui.setupIcon("calendar", 46), null, ui.setupIcon("down", 34), null)
                                compoundDrawablePadding = ui.gap(11)
                            }
                            text("Fusul orar al evenimentului · $zone").apply {
                                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                                setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info, 44).apply { setTint(ui.ink) }, null, null, null)
                                compoundDrawablePadding = ui.gap(14)
                                setPadding(0,ui.gap(10),0,ui.gap(16))
                            }
                            peopleStretch()
                            button("Programează") {
                                val at = chosen
                                if (at == null || at <= Instant.now()) message("Alege o oră viitoare.")
                                else transition("SCHEDULE", "Programează", summary + "Vei trimite $count prin email · " +
                                    timeLabel() + " · $zone", at, revision)
                            }
                        }
                    }
                }
            }
            button("Verifică destinatarii") { reviewAudience() }
        } else {
            card("Rezultate · " + stats.getInt("total"), counts.keys().asSequence().joinToString("\n") {
                deliveryStatus(it) + " · " + counts.getInt(it)
            })
            if (can("campaign.view_delivery")) button("Detalii livrare") { deliveries(site, row) }
            if (can("campaign.send")) {
                if (row.canRetryFailed())
                    button("Reîncearcă livrările eșuate") {
                        transition("RETRY_FAILED", "Reîncearcă", "Doar livrările eșuate · " + counts.getInt("failed") +
                            ". Se reiau toate eșecurile la adresele inițiale. Dacă ai corectat o adresă sau ai trimis separat, anulează și verifică livrările.")
                    }
                if (status in setOf("queued", "sending", "scheduled", "paused"))
                    button("Anulează trimiterea", false) {
                        transition("CANCEL", "Anulează trimiterea", "Mesajele deja trimise nu pot fi retrase.")
                    }
                if (status in setOf("partial", "failed", "completed")) button("Arhivează", false) {
                    transition("ARCHIVE", "Arhivează", "Campania arhivată nu mai poate fi reluată.")
                }
            }
        }
        button("Actualizează", false) { campaign(site, id) }
    }
}

// Delivery snapshots contain a masked address, not names. Resolve labels only within
// the same event, using the invitation recipient and its exact group or person.
private fun SarbatoApi.deliveryNames(base: String,items: List<JSONObject>): Map<String,String> {
    val waiting = items.associateBy { it.planId("invitationRecipientId") }.toMutableMap()
    val names = mutableMapOf<String,String>()
    val seen = mutableSetOf<String>()
    var cursor: String? = null
    if (waiting.isEmpty()) return names
    do {
        val page = fetch("$base/invitation-recipients".distributionCursor(cursor)) as JSONObject
        for (person in page.planItems()) {
            val delivery = waiting.remove(person.planId()) ?: continue
            val household = delivery.planString("householdId")
            val guest = delivery.planString("guestId")
            val name = when {
                household != null && household == person.planString("householdId") -> person.planString("householdName")
                guest != null && guest == person.planString("guestId") -> person.planString("guestName")
                else -> null
            }
            if (name != null) names[delivery.planId()] = name
        }
        cursor = page.planString("nextCursor")
    } while (waiting.isNotEmpty() && cursor != null && seen.add(cursor))
    return names
}

private fun PlanSession.deliveries(site: String?, source: JSONObject, cursor: String? = null,
    failedOnly: Boolean = false): Unit = with(flow) {
    val id = source.planId()
    if (!can("campaign.view_delivery")) return@with restricted()
    load({ base ->
        val latest = fetch("$base/campaigns/$id") as JSONObject
        check(latest.planId() == id && latest.planId("workspaceId") == workspaceId)
        val stats = fetch("$base/campaigns/$id/statistics") as JSONObject
        check(stats.planId("campaignId") == id)
        var after = cursor
        val seen = mutableSetOf<String>()
        val found = mutableListOf<JSONObject>()
        do {
            val page = fetch("$base/campaigns/$id/recipients".distributionCursor(after)) as JSONObject
            found.addAll(page.planItems().filter { !failedOnly || it.planString("status") == "failed" })
            after = page.planString("nextCursor")
            check(after == null || seen.add(after))
        } while (after != null && found.isEmpty())
        val names = if (can("invitation.manage_recipients") && can("guest.read") && can("guest.read_pii"))
            deliveryNames(base,found) else emptyMap()
        Triple(latest to stats,found to names,after)
    }) { (snapshot,page,next) ->
        val (campaign,stats) = snapshot
        val (items,names) = page
        sectionPage("Livrări", { if (cursor != null) deliveries(site,campaign,failedOnly = failedOnly) else campaign(site,id) },
            titleSize = if (roomyPortrait) 62 else 32)
        val counts = stats.getJSONObject("byStatus")
        val reached = counts.optInt("delivered") + counts.optInt("opened")
        val total = stats.getInt("total")
        deliveryProgress(total,reached,counts.optInt("failed"))
        deliveryFilters(counts.optInt("failed"),failedOnly) { only ->
            deliveries(site,campaign,failedOnly = only)
        }
        if (items.isEmpty()) text(if (failedOnly) "Nu există livrări eșuate pe această pagină." else "Nu există încă livrări.")
        items.forEach { item ->
            val address = item.getString("address")
            val status = item.getString("status")
            val key = when (status) {
                "queued" -> "queuedAt"
                "sent" -> "sentAt"
                "delivered" -> "deliveredAt"
                "opened" -> "openedAt"
                "failed" -> "failedAt"
                else -> null
            }
            val timestamp = key?.let { item.planAt(it) }?.let { date(it) }
            val group = item.planString("householdId")
            val guest = item.planString("guestId")
            val eligible = status == "failed" && campaign.canRetryFailed() && counts.optInt("pending") == 0 &&
                counts.optInt("queued") == 0 && (group != null || guest != null)
            val editable = eligible && can("guest.read") && can("guest.read_pii") && can("guest.write")
            val correct: (() -> Unit)? = if (!editable) null else ({
                deliveryContact(item,campaign,{ deliveries(site,campaign,cursor,failedOnly) }) { householdId, title ->
                    campaignEditor(site, filter = body("householdIds" to JSONArray(listOf(householdId))),
                        audience = title, copy = campaign, failedDelivery = item)
                }
            })
            deliveryLine(names[item.planId()],address,status,deliveryStatus(status),timestamp,correct)
            if (status == "failed" && (failedOnly || !editable)) {
                text(item.deliveryReason())
                if (correct != null) button("Corectează adresa",false,correct)
                if (can("guest.read")) {
                    if (group != null) button("Verifică grupul", false) { household(group) }
                    if (guest != null) button("Verifică persoana", false) { participant(guest) }
                }
                if (eligible && can("campaign.write")) {
                    text("După corectarea adresei, verifică publicul unei schițe noi pentru acest destinatar.")
                    button("Schiță pentru acest destinatar", false) {
                        val filter = if (group != null) body("householdIds" to JSONArray(listOf(group)))
                        else body("guestIds" to JSONArray(listOf(requireNotNull(guest))))
                        campaignEditor(site, filter = filter, audience = "Livrarea eșuată · $address", copy = campaign,
                            failedDelivery = item)
                    }
                }
            }
        }
        if (next != null) button("Pagina următoare", false) { deliveries(site, campaign, next, failedOnly) }
        button("Actualizează",false) { deliveries(site,campaign,failedOnly = failedOnly) }
    }
}

// Keep the recipient selection in sync with resolveCampaignAudience in Nest.
// The delivery itself contains a redacted snapshot, never an editable email.
private fun SarbatoApi.deliveryPerson(base: String, workspace: String, delivery: JSONObject): Pair<JSONObject,JSONObject>? {
    val groupId = delivery.planString("householdId") ?: run {
        val guestId = delivery.planId("guestId")
        val guest = fetch("$base/guests/$guestId") as JSONObject
        check(guest.planId() == guestId && guest.planId("workspaceId") == workspace)
        guest.planId("householdId")
    }
    val group = fetch("$base/households/$groupId") as JSONObject
    check(group.planId() == groupId && group.planId("workspaceId") == workspace)
    if (!group.isNull("deletedAt")) return null
    val members = group.planItems("guests").filter { it.planString("status") == "active" && it.isNull("deletedAt") }
    check(members.all { it.planId("householdId") == groupId && it.planId("workspaceId") == workspace })
    val primary = members.singleOrNull { it.planId() == group.planString("primaryGuestId") }
    val target = primary?.takeIf { it.planString("email") != null } ?: members
        .filter { it.planString("email") != null }
        .minWithOrNull(compareBy<JSONObject> { it.optBoolean("isChild") }
            .thenBy { it.planAt("createdAt") }.thenBy { it.planId() })
        ?: primary ?: members.singleOrNull() ?: return null
    return group to target
}

private fun PlanSession.deliveryContact(item: JSONObject, campaign: JSONObject, back: () -> Unit,
    draft: (String,String) -> Unit): Unit = with(flow) {
    if (!listOf("guest.read","guest.read_pii","guest.write","campaign.view_delivery").all { can(it) } ||
        item.planString("status") != "failed") return@with restricted()
    load({ base ->
        requireFailedDelivery(base,campaign,item)
        val contact = deliveryPerson(base,workspaceId,item) ?: return@load null
        val expected = campaign.planString("invitationVersionId")
        val publication = if (expected != null && can("invitation.read"))
            (fetch("$base/invitation-site") as? JSONObject)?.takeIf {
                it.planString("workspaceId") == workspaceId && it.planString("status") == "published" &&
                    it.optJSONObject("published")?.planString("id") == expected
            }?.also { it.remove("draft") } else null
        Triple(contact,publication,if (publication != null) TemplateLibrary.load(activity.applicationContext) else emptyList())
    }) { result ->
        if (result == null) {
            message("Nu se poate identifica un contact activ. Verifică persoana de contact a grupului.")
            return@load
        }
        val (contact,publication,models) = result
        val (group,person) = contact
        val groupId = group.planId()
        val title = group.getString("name")
        val guestId = person.planId()
        val initial = person.planString("email").orEmpty()
        sectionPage("Livrare eșuată",back, titleSize = if (roomyPortrait) 62 else 32)
        failedDeliveryNotice(title,item)
        val email = deliveryEmail(initial)
        text("Contactul actual · " + person.personName(),true).apply {
            setPadding(0,0,0,ui.gap(16))
        }
        directoryDivider()
        val template = campaign.getJSONObject("template")
        deliveryPreview(template.getString("subject"),template.getString("body"),
            publication?.let { Studio(flow,models,it) },publication?.getJSONObject("published"))
        text("Modificarea actualizează fișa persoanei. Adresa din livrarea veche rămâne neschimbată.")
        peopleStretch()
        button("Salvează adresa") {
            val address = email.entryValue
            if (!isRegistrationEmail(address)) {
                activity.editError(email,"Verifică adresa de email.")
                return@button
            }
            if (address.equals(initial,true)) {
                message("Adresa este deja salvată.")
                return@button
            }
            confirm("Actualizezi adresa?", "${person.personName()} · $title\n$address\nNu se trimite niciun mesaj.", "Salvează") {
                load({ base ->
                    requireFailedDelivery(base,campaign,item)
                    val current = deliveryPerson(base,workspaceId,item)
                    if (current == null || current.first.planId() != groupId || current.second.planId() != guestId ||
                        current.second.planVersion() != person.planVersion()) throw ApiError("VERSION_CONFLICT",412)
                    val saved = fetch("$base/guests/$guestId","PATCH",body("email" to address),person.planVersion()) as JSONObject
                    check(saved.planId() == guestId && saved.planId("workspaceId") == workspaceId &&
                        saved.planVersion() > person.planVersion())
                    val fresh = deliveryPerson(base,workspaceId,item)
                    fresh != null && fresh.first.planId() == groupId && fresh.second.planId() == guestId &&
                        address.equals(fresh.second.planString("email"),true)
                }) saved@ { verified ->
                    if (!verified) {
                        message("Contactul s-a schimbat după salvare. Verifică grupul înainte de a continua.")
                        return@saved
                    }
                    sectionPage("Adresă actualizată",back)
                    card(title,person.personName())
                    text("Nu s-a trimis niciun mesaj. Pentru adresa nouă verifică publicul unei schițe separate.")
                    if (can("campaign.write")) button("Schiță pentru acest destinatar") { draft(groupId,title) }
                    button("Înapoi la livrări",false) { back() }
                }
            }
        }
    }
}
