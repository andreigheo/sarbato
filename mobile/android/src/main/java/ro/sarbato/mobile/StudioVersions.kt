package ro.sarbato.mobile

import android.net.Uri
import android.widget.LinearLayout
import android.view.Gravity
import org.json.JSONArray
import org.json.JSONObject

internal fun Studio.save(): Unit = with(flow) {
    val sent = draft.studioCopy()
    request(call = {
        val updated = fetch("$endpoint/draft", "PUT", sent, version) as JSONObject
        val latest = fetch(endpoint) as JSONObject
        require(latest.getString("workspaceId") == event.id &&
            latest.getJSONObject("draft").planId() == updated.getJSONObject("draft").planId())
        latest
    }, failure = { error ->
        when {
            error is ApiError && error.status in setOf(409, 412, 428) ->
                confirm("Schița s-a schimbat", "Verifică ultima versiune de pe server și alege ce modificări locale păstrezi.",
                    "Compară") {
                    request(call = {
                        val latest = fetch(endpoint) as JSONObject
                        require(latest.getString("workspaceId") == event.id)
                        latest
                    }) { latest -> Studio(flow, models, latest, fromPlan).reconcile(sent, { editor() }) }
                }
            error is ApiError && error.status == 403 -> restricted()
            error is ApiError && error.status < 500 -> message(error.explanation)
            error is java.io.IOException && error !is ApiError && modified -> offlineDraft(sent)
            else -> confirm("Salvare neconfirmată", "Verifică istoricul înainte să încerci din nou. Editările rămân aici.",
                "Verifică istoricul") { versions() }
        }
    }) { saved -> recovery.clear(); Studio(flow, models, saved, fromPlan).editor() }
}

private fun Studio.update(suffix: String, data: JSONObject, source: JSONObject? = null): Unit = with(flow) {
    val route = "$endpoint/$suffix"
    val intent = EventEntryIntent(activity, access.identity.userId, route, body("version" to requireNotNull(version), "data" to data))
    request(call = {
        val result = fetch(route, "POST", data, version, intent.key()) as JSONObject
        val read = fetch(endpoint) as JSONObject
        val previous = requireNotNull(site)
        check(read.planId("workspaceId") == event.id && read.planId() == previous.planId() &&
            read.planVersion() == result.planVersion() && read.planVersion() == previous.planVersion() + 1)
        if (suffix == "publish") {
            val published = result.getJSONObject("publication").planId("baseVersionId")
            check(published == previous.getJSONObject("draft").planId() &&
                read.planString("status") == "published" && read.getJSONObject("published").planId() == published &&
                read.getJSONObject("draft").planId() == published)
        } else {
            val original = requireNotNull(source)
            val restored = read.getJSONObject("draft")
            check(restored.planId() == result.getJSONObject("draft").planId() &&
                restored.planId() != original.planId() && restored.planId() != previous.optJSONObject("draft")?.planId() &&
                restored.getInt("versionNumber") > original.getInt("versionNumber") &&
                listOf("document", "settings", "language", "contentHash").all {
                    sameStudioValue(restored.get(it), original.get(it))
                } && sameStudioValue(previous.opt("published"), read.opt("published")) &&
                previous.getString("status") == read.getString("status"))
        }
        intent.complete()
        // Distribution can publish a server draft without ever entering the editor.
        // Resolve an independent checkpoint exactly as on a fresh Studio launch.
        read to if (canWrite) recovery.read() else null
    }) { (read, checkpoint) -> Studio(flow, models, read, fromPlan).start(checkpoint) }
}

internal fun Studio.versions(cursor: String? = null): Unit = with(flow) {
    val query = cursor?.let { "?cursor=${Uri.encode(it)}" }.orEmpty()
    request(call = { fetch("$endpoint/versions$query") as JSONObject }) { result ->
        sectionPage("Istoric", { editor() }, titleSize = 51)
        if (cursor == null) result.planItems().firstOrNull { it.optBoolean("isCurrentDraft") }?.let { current ->
            val size = if (roomyPortrait && activity.resources.configuration.fontScale <= 1.15f) 416 else 332
            ui.add(coverSample(current, size, compactPaper = true), ui.px(size), top = ui.gap(17))
        }
        result.planItems().forEach { item ->
            val number = item.getInt("versionNumber")
            val title = "Versiunea $number"
            val detail = listOfNotNull(item.planAt("createdAt")?.atZone(java.time.ZoneId.systemDefault())
                    ?.format(java.time.format.DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm",planRo)),
                if (item.optBoolean("isCurrentDraft")) "Schiță actuală" else null,
                if (item.optBoolean("isPublished")) "Publicată" else null).joinToString(" · ")
            val row = card("", click = { preview(item, { versions(cursor) }) })
            row.removeAllViews()
            row.orientation = LinearLayout.HORIZONTAL
            row.gravity = Gravity.CENTER_VERTICAL
            row.layoutParams.width = ui.px(460)
            row.setPadding(ui.px(12), ui.gap(9), ui.px(12), ui.gap(9))
            row.addView(coverSample(item, 67, compactPaper = true), ui.px(67), -2)
            val labels = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(ui.px(15), 0, ui.px(8), 0)
                addView(ui.text(title, 32, 700).apply { gravity = Gravity.START }, -1, -2)
                addView(ui.text(detail, 24, 500).apply { gravity = Gravity.START }, -1, -2)
            }
            row.addView(labels, LinearLayout.LayoutParams(0, -2, 1f))
            val current = item.optBoolean("isCurrentDraft")
            if (current) row.background = ui.box(if (ui.dark) 0xff453143.toInt() else 0xfff0e2ed.toInt(), radius = 16)
            val mark = if (current) ui.art(R.drawable.rsvp_checked) else ui.art(R.drawable.chevron).apply {
                rotation = -90f
                setColorFilter(ui.ink)
            }
            mark.importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
            val edge = ui.iconPx(if (current) 54 else 34)
            row.addView(mark, edge, edge)
            if (canWrite && !item.optBoolean("isCurrentDraft") && version != null) {
                button("Restaurează versiunea $number", false) {
                    confirm("Înlocuiești schița?", "$title va deveni schița curentă. O copie locală diferită se păstrează pentru comparație. Versiunea publicată nu se schimbă.",
                        "Restaurează") { update("versions/${item.planId()}/restore", JSONObject(), item) }
                }
            }
        }
        result.planString("nextCursor")?.let { button("Versiuni anterioare") { versions(it) } }
    }
}

private fun JSONObject.publicationIssue() = when (optString("code")) {
    "INVITATION_SITE_MISSING", "INVITATION_DRAFT_MISSING" -> "Salvează schița invitației înainte de publicare."
    "RSVP_FORM_NOT_PUBLISHED" -> "Publică formularul de confirmare înainte de invitație."
    "GUEST_EVENT_MISSING" -> "Adaugă în program un moment vizibil invitaților, cu confirmarea participării activată."
    "INVITATION_STARTER_CONTENT" -> "Înlocuiește textele de exemplu din invitație."
    "VARIANT_DRAFT_MISSING" -> "O variantă activă nu are o schiță salvată."
    "VARIANT_STARTER_CONTENT" -> "O variantă conține încă texte de exemplu."
    "VARIANT_SECTION_MISSING" -> "O variantă folosește secțiuni eliminate. Verifică variantele invitației."
    "RECIPIENT_VARIANT_UNAVAILABLE" -> "Un destinatar are o variantă indisponibilă. Alege o variantă activă."
    "NO_RECIPIENTS" -> "Încă nu ai destinatari. Îi poți alege după publicare."
    "INVITATION_MEDIA_INVALID", "INVITATION_MEDIA_UNAVAILABLE" -> "Verifică imaginile invitației în biblioteca media."
    "VARIANT_MEDIA_INVALID", "VARIANT_MEDIA_UNAVAILABLE" -> "O variantă folosește o imagine indisponibilă."
    else -> "Verifică schița și încearcă din nou."
}

internal fun Studio.preflight(): Unit = with(flow) {
    request(call = {
        val result = fetch("$endpoint/preflight", "POST", JSONObject()) as JSONObject
        result to if (canWrite) recovery.read() else null
    }) { (result, checkpoint) ->
        val local = checkpoint?.getOrNull()?.optJSONObject("draft")
        val divergent = local != null && !sameStudioValue(local, draft)
        val ready = result.optBoolean("ready") && result.optJSONArray("errors")?.length() == 0
        sectionPage("Verificarea invitației", { if (divergent) studio(fromPlan) else editor() },
            titleSize = if (ready && roomyPortrait) 56 else 32)
        val savedId = site?.optJSONObject("draft")?.planString("id")
        if (modified || savedId == null || result.planString("baseVersionId") != savedId) {
            text(event.title).apply { if (ready) gravity = Gravity.CENTER }
            text("Schița de pe server s-a schimbat. Verifică ultima versiune înainte de publicare.")
            button("Reîncarcă invitația") { studio(fromPlan) }
            return@request
        }
        val errors = result.planItems("errors")
        val missingForm = errors.any { it.planString("code") == "RSVP_FORM_NOT_PUBLISHED" }
        if (!missingForm) text(event.title).apply { if (ready) gravity = Gravity.CENTER }
        val coverSize = when {
            !missingForm -> 200
            ui.width > ui.height || activity.resources.configuration.fontScale > 1.15f -> 250
            else -> minOf(404, (ui.height * .39f / ui.unit).toInt())
        }
        val cover = android.widget.FrameLayout(activity).apply {
            addView(coverSample(draft, coverSize, compactPaper = true), ui.px(coverSize), -2)
            contentDescription = "Vezi invitația"
            setOnClickListener { preview(draft, { preflight() }) }
            // The ready state has a separate, labelled button for the same action.
            isFocusable = !ready
            if (ready) importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        }
        if (ready) {
            // Fit the actual portrait cover, without cropping the invitation or
            // overlaying controls on the text chosen by the organizer.
            val panel = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER_HORIZONTAL
                background = ui.box(ui.directoryTint, radius = 20)
                setPadding(0, ui.gap(12), 0, ui.gap(10))
            }
            panel.addView(cover, ui.px(coverSize), -2)
            val view = planAction("Vezi invitația") { preview(draft, { preflight() }) }
            val wide = view.paint.measureText(view.text.toString()) + view.compoundPaddingLeft +
                view.compoundPaddingRight > ui.px(254)
            panel.addView(view, LinearLayout.LayoutParams(ui.px(if (wide) 428 else 254), -2).apply {
                topMargin = ui.gap(8)
            })
            ui.add(panel, ui.px(460), top = ui.gap(14))
            val passed = ui.text("Verificarea a trecut. Poți publica invitația.", 26, 650).apply {
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                minimumHeight = ui.controlHeight(100)
                setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.rsvp_checked, 66), null, null, null)
                compoundDrawablePadding = ui.gap(20)
            }
            add(passed, 20)
            directoryDivider()
        } else {
            ui.add(cover, ui.px(coverSize), top = ui.px(if (missingForm) 12 else 14))
            if (missingForm) {
                add(ui.text(event.title, 23, 640).apply {
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    minimumHeight = ui.controlHeight(78)
                }, 7)
                directoryDivider()
            } else button("Vezi invitația", false) { preview(draft, { preflight() }) }
        }
        for (kind in listOf("errors", "warnings")) {
            for (issue in result.planItems(kind)) {
                if (issue.planString("code") == "RSVP_FORM_NOT_PUBLISHED") continue
                if (ready && kind == "warnings") {
                    val notice = ui.text(issue.publicationIssue(), 23).apply {
                        gravity = Gravity.START or Gravity.CENTER_VERTICAL
                        minimumHeight = ui.controlHeight(110)
                        setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.login_warning, 49).apply { setTint(ui.brandColor) },
                            null, null, null)
                        compoundDrawablePadding = ui.gap(20)
                        contentDescription = "Atenție. " + text
                    }
                    add(notice, 10)
                    directoryDivider()
                } else if (missingForm && issue.planString("code") == "NO_RECIPIENTS") {
                    add(ui.text(issue.publicationIssue(), 21, 480).apply {
                        gravity = Gravity.START
                    }, 10)
                } else card(if (kind == "errors") "De rezolvat" else "Atenție", issue.publicationIssue())
            }
        }
        if (ready) peopleStretch()
        if (!missingForm) text("Publicarea nu trimite invitația.").apply {
            if (ready) {
                minimumHeight = ui.controlHeight(94)
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info, 50).apply { setTint(ui.ink) },
                    null, null, null)
                compoundDrawablePadding = ui.gap(16)
            }
        }
        if (ready) {
            button("Publică invitația") {
                val notice = if (divergent) " Copia diferită de pe telefon se păstrează și nu va fi publicată." else ""
                confirm("Publici invitația?", "Participanții cu acces vor vedea versiunea salvată. Mesajele se trimit separat." + notice,
                    "Publică") { update("publish", JSONObject()) }
            }
        } else {
            if (missingForm) {
                val ink = if (ui.dark) 0xffffdda1.toInt() else 0xff753e0a.toInt()
                val warning = LinearLayout(activity).apply {
                    gravity = Gravity.CENTER_VERTICAL
                    background = ui.box(if (ui.dark) 0xff48311e.toInt() else 0xffffedcb.toInt(), radius = 15)
                    minimumHeight = ui.gap(116)
                    setPadding(ui.gap(22), ui.gap(12), ui.gap(16), ui.gap(12))
                }
                val icon = ui.art(R.drawable.reset_clock).apply {
                    setColorFilter(ink)
                    importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
                }
                val side = ui.iconPx(39)
                warning.addView(icon, side, side)
                val words = LinearLayout(activity).apply {
                    orientation = LinearLayout.VERTICAL
                    addView(ui.text("Formular nepublicat", 24, 710, explicitColor = ink).apply {
                        gravity = Gravity.START
                        isAccessibilityHeading = true
                    }, -1, -2)
                    addView(ui.text("Invitații nu pot confirma încă.", 21, 470).apply {
                        gravity = Gravity.START
                    }, -1, -2)
                }
                warning.addView(words, LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(22) })
                ui.add(warning, ui.px(450), top = ui.gap(20))
            }
            if (missingForm && "rsvp.read" in event.capabilities) {
                peopleStretch()
                button("Deschide formularul") { planning { reviewRsvpForm { preflight() } } }
            } else text("Rezolvă problemele semnalate înainte de publicare.")
            button("Înapoi la ciornă",false) { if (divergent) studio(fromPlan) else editor() }
        }
    }
}

// A lost response can mean a successful PUT. Never replay it on reconnect.
private fun Studio.offlineDraft(sent: JSONObject): Unit = with(flow) {
    recovery.save(sent, version)
    request(call = {
        val copy = recovery.read().getOrNull()
        copy != null && copy.optInt("version", -1) == (version ?: 0) &&
            copy.optJSONObject("draft")?.toString() == sent.toString()
    }) { persisted ->
        sectionPage("Invitația mea", { editor() }, titleSize = 51)
        val size = if (roomyPortrait && activity.resources.configuration.fontScale <= 1.15f) 416 else 330
        val cover = android.widget.FrameLayout(activity).apply {
            addView(coverSample(sent, size, compactPaper = true), ui.px(size), -2)
        }
        cover.contentDescription = "Previzualizează invitația"
        cover.isFocusable = true
        cover.setOnClickListener { preview(sent, { offlineDraft(sent) }) }
        ui.add(cover, ui.px(size), top = ui.gap(17))
        val banner = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            accessibilityLiveRegion = android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE
            background = ui.box(ui.directoryTint)
            minimumHeight = ui.gap(114)
            setPadding(ui.gap(30), ui.gap(10), ui.gap(25), ui.gap(10))
            addView(android.widget.ImageView(activity).apply {
                setImageResource(R.drawable.studio_offline)
                setColorFilter(ui.brandColor)
                ui.fitIcon(this, 73, ui.px(49))
                importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }, ui.px(49), ui.px(49))
            val labels = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                addView(ui.text("Fără conexiune", 42, 740, true).apply { gravity = Gravity.START })
                val status = if (persisted) "Salvat pe telefon" else "Copia locală nu a putut fi verificată."
                addView(ui.text(status, 29).apply { gravity = Gravity.START })
            }
            addView(labels, LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.px(24) })
        }
        ui.add(banner, ui.px(460), top = ui.gap(27))
        text("Salvarea pe server nu a fost confirmată. Verifică versiunea înainte să trimiți din nou.")
        val resume = formButton("Continuă editarea", true) { editor() }
        val verify = formButton("Verifică versiunea de pe server", false) {
            request(call = {
                val remote = fetch(endpoint)
                require(remote === JSONObject.NULL || remote is JSONObject && remote.planId("workspaceId") == event.id)
                remote as? JSONObject
            }, failure = { error ->
                if (error is ApiError && error.status == 403) restricted()
                else message("Nu am putut verifica versiunea. Modificările sunt încă în editor.")
            }) { remote ->
                val latest = Studio(flow, models, remote, fromPlan)
                when {
                    sameStudioValue(latest.draft, sent) -> {
                        recovery.clear()
                        latest.editor()
                    }
                    latest.version == version -> {
                        editor()
                        message("Versiunea de pe server nu s-a schimbat. Poți salva schița.")
                    }
                    else -> latest.start(Result.success(body("draft" to sent, "version" to (version ?: 0))))
                }
            }
        }
        val actions = LinearLayout(activity)
        val space = ui.gap(12)
        val buttons = listOf(resume, verify)
        val widths = buttons.map { button ->
            kotlin.math.ceil(button.paint.measureText(button.text.toString())).toInt() +
                button.paddingStart + button.paddingEnd + ui.gap(7)
        }
        if (widths.sum() + space <= ui.px(460)) {
            actions.addView(resume, widths.first(), -2)
            actions.addView(verify, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = space })
        } else {
            actions.orientation = LinearLayout.VERTICAL
            actions.addView(resume, -1, -2)
            actions.addView(verify, LinearLayout.LayoutParams(-1, -2).apply { topMargin = space })
        }
        ui.add(actions, ui.px(460), top = ui.gap(15))
        add(ui.text("Mai multe", 46, 760, true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        }, 24)
        if (site != null) linkRow("Istoric", R.drawable.reset_clock, "Necesită conexiune") { versions() }
        if (canWrite) linkRow("Schimbă modelul", R.drawable.studio_layers) { catalog() }
    }
}
