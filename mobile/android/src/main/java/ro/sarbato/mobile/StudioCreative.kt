package ro.sarbato.mobile

import android.widget.LinearLayout
import org.json.JSONObject

// Studio keeps its original WorkspaceSummary. Never return to controls built with obsolete grants.
internal fun WorkspaceSummary.matchesStudioAccess(roleNow: String, grants: Set<String>): Boolean {
    val related = setOf("rsvp.read", "transport.read", "accommodation.read", "workspace.read")
    fun relevant(key: String) = key.startsWith("invitation.") || key in related
    return status == "active" && role == roleNow && "invitation.read" in grants && "invitation.write" in grants &&
        capabilities.filter(::relevant).toSet() == grants.filter(::relevant).toSet()
}

internal fun WorkspaceFlow.verifyStudioReturn(resume: (canReadBilling: Boolean) -> Unit): Unit {
    if (!hasEvent) return restricted()
    val selected = event
    request(call = {
        val bootstrap = fetch("/workspaces/${selected.id}/bootstrap") as JSONObject
        val workspace = bootstrap.getJSONObject("workspace")
        val membership = bootstrap.getJSONObject("membership")
        val capabilities = membership.getJSONArray("capabilities")
        val grants = List(capabilities.length(), capabilities::getString).toSet()
        val allowed = workspace.planId() == selected.id && workspace.getString("status") == "active" &&
            selected.matchesStudioAccess(membership.getString("roleTemplate"), grants) &&
            bootstrap.getJSONObject("subscription").getJSONObject("entitlements").getBoolean("INVITATION_STUDIO")
        allowed to ("workspace.billing.read" in grants)
    }, failure = { error ->
        if (error is ApiError && error.status in setOf(403, 404)) restricted()
        else {
            sectionPage("Verificarea accesului", { refreshEvents() })
            text("Nu am putut verifica accesul la editor. Schița nu a fost modificată.")
            button("Verifică din nou") { verifyStudioReturn(resume) }
        }
    }) { (allowed, billing) ->
        if (allowed) resume(billing)
        else {
            sectionPage("Accesul s-a schimbat", { refreshEvents() })
            text("Verifică din nou drepturile pentru acest eveniment înainte de a continua.")
            button("Actualizează accesul") { refreshEvents() }
        }
    }
}

private object StudioWorkshopReturn : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent) return false
        flow.retainDuringRestore(this)
        flow.verifyStudioReturn { flow.studio() }
        return true
    }
}

internal fun Studio.creative(returnToCatalog: (() -> Unit)? = null): Unit =
    flow.verifyStudioReturn { workshop(it, returnToCatalog) }

private fun Studio.workshop(canReadBilling: Boolean, returnToCatalog: (() -> Unit)? = null): Unit = with(flow) {
    fun edit() = verifyStudioReturn { editor() }
    sectionPage("Atelier de invitații", {
        if (returnToCatalog == null) edit() else verifyStudioReturn { returnToCatalog() }
    })
    saveForm = { StudioWorkshopReturn }
    val coverSize = if (activity.resources.configuration.fontScale > 1.15f || ui.width > ui.height) 244 else 336
    ui.add(coverSample(draft,coverSize,compactPaper=true),ui.px(coverSize),top=ui.gap(15))
    add(ui.text("Atelier de invitații", 39, 760, true).apply {
        gravity = android.view.Gravity.START
        isAccessibilityHeading = true
    }, 22)
    text("Generarea grafică nu este disponibilă, inclusiv în pachetul Pro. Nu se consumă credite.").apply {
        setPadding(0, ui.gap(4), 0, ui.gap(16))
    }
    directoryDivider()
    button("Continuă manual") { edit() }
    button("Descriere și referințe", false) { verifyStudioReturn { concept() } }
    button("Compară modele",false) { verifyStudioReturn { catalog("", "all") } }
    fun loadPro(details: Boolean): Unit = request(call = {
        val billing = fetch(path("/billing")) as JSONObject
        val subscription = billing.getJSONObject("subscription")
        val plan = billing.planItems("plans").singleOrNull { it.planString("key") == "PRO" }
        subscription to plan
    },failure = { text("Abonamentul nu a putut fi verificat.") }) { (subscription, pro) ->
        if (pro == null) text("Pachetul Pro nu este disponibil.")
        else {
            val active = subscription.planString("plan") == "PRO" && subscription.planString("status") == "ACTIVE"
            if (!details) button(if (active) "Pro este activ · vezi beneficiile" else "Vezi pachetul Pro",false) {
                verifyStudioReturn { billing -> if (billing) loadPro(true) else workshop(false, returnToCatalog) }
            } else {
                sectionPage("Pachet Pro", { creative(returnToCatalog) })
                saveForm = { StudioWorkshopReturn }
                text(event.title).gravity = android.view.Gravity.CENTER
                val green = if (ui.dark) 0xffc7efce.toInt() else 0xff214b2e.toInt()
                if (active) {
                    val side = ui.gap(74)
                    ui.add(android.widget.ImageView(activity).apply {
                        background = ui.box(0xff427a36.toInt(), radius = 60)
                        setImageDrawable(ui.setupIcon("tick", 43, android.graphics.Color.WHITE))
                        ui.fitIcon(this, 43, side)
                        importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
                    }, side, side, ui.gap(18))
                    add(ui.text("Pro este activ", 43, 760, true).apply { isAccessibilityHeading = true })
                }
                val size = if (active) 212 else 248
                ui.add(coverSample(draft,size,compactPaper=true),ui.px(size),top=ui.gap(16))
                directoryDivider()
                for (feature in pro.officeStrings("features")) {
                    add(ui.text("✓  $feature", 22, 510).apply {
                        gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
                        val margin = paint.measureText("✓  ").toInt()
                        text = android.text.SpannableString(text).apply {
                            setSpan(android.text.style.ForegroundColorSpan(green), 0, 1, android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                            setSpan(android.text.style.LeadingMarginSpan.Standard(0, margin), 0, length,
                                android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                        }
                        setPadding(ui.gap(4), ui.gap(8), 0, ui.gap(8))
                    }, 0)
                    directoryDivider()
                }
                text("Generarea grafică nu este disponibilă în acest atelier.").setPadding(0, 0, 0, ui.gap(8))
                if (!active) {
                    val policies = LinearLayout(activity)
                    if (activity.resources.configuration.fontScale > 1.15f) policies.orientation = LinearLayout.VERTICAL
                    fun link(label: String, path: String) {
                        val layout = if (policies.orientation == LinearLayout.VERTICAL) LinearLayout.LayoutParams(-1,-2)
                            else LinearLayout.LayoutParams(0,-2,1f)
                        policies.addView(ui.action(label,false,true) { activity.openPolicy(path) },layout)
                    }
                    link("Termeni","termeni")
                    link("Rambursări","rambursari")
                    add(policies,4)
                }
                button(if (active) "Deschide abonamentul" else "Vezi prețul și opțiunile") {
                    accountBilling(fromStudio = true) { workshop(true, returnToCatalog) }
                }
                button("Înapoi în editor",false) { edit() }
                if (active) button("Istoricul plăților",false) {
                    studioBillingHistory { workshop(true, returnToCatalog) }
                }
            }
        }
    }
    if (canReadBilling && "workspace.billing.read" in event.capabilities) loadPro(false)
}

internal fun Studio.modelPair(existing: StudioTemplate, model: StudioTemplate, proposal: JSONObject): Unit = with(flow) {
    val pair = LinearLayout(activity)
    val width = ui.px(206)
    val height = ui.px(278)
    fun tile(template: StudioTemplate, snapshot: JSONObject, proposed: Boolean) {
        val column = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            gravity = android.view.Gravity.CENTER_HORIZONTAL
            contentDescription = (if (proposed) "Model propus · " else "Model actual · ") + template.name
        }
        val image = android.widget.FrameLayout(activity)
        if (template.art) {
            image.addView(illustration(template, false, 278f / 206f), width, height)
        } else {
            // Use the real invitation for designs without a catalogue image.
            image.minimumHeight = height
            image.addView(coverSample(snapshot, 206, compactPaper = true),
                android.widget.FrameLayout.LayoutParams(width, -2, android.view.Gravity.CENTER))
        }
        if (proposed) {
            val mark = ui.art(R.drawable.rsvp_checked)
            val side = ui.iconPx(63)
            image.addView(mark, android.widget.FrameLayout.LayoutParams(side, side,
                android.view.Gravity.TOP or android.view.Gravity.END).apply {
                topMargin = ui.gap(5)
                marginEnd = ui.gap(5)
            })
        }
        column.addView(image, width, -2)
        column.addView(ui.text(template.name, 32, 690).apply {
            setPadding(0, ui.gap(12), 0, 0)
        }, width, -2)
        pair.addView(column, width, -2)
    }
    tile(existing, draft, false)
    val arrow = ui.art(R.drawable.chevron).apply {
        rotation = -90f
        setColorFilter(ui.brandColor)
    }
    val space = ui.px(44)
    ui.fitIcon(arrow, 42, space, height)
    pair.addView(arrow, space, height)
    tile(model, proposal, true)
    ui.add(pair, width * 2 + space, top = ui.gap(if (roomyPortrait) 72 else 21))
}

internal fun Studio.compareTemplate(model: StudioTemplate, back: () -> Unit, selected: List<Boolean> = listOf(true,true,true,false)): Unit = with(flow) {
    sectionPage("Compară modelele", back, titleSize = 48)
    text("Modificările se aplică doar în editor. Secțiunile, imaginile și textele se păstrează.")
    val pair = LinearLayout(activity)
    fun column(label: String): LinearLayout {
        val box = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            gravity = android.view.Gravity.CENTER_HORIZONTAL
            addView(ui.text(label, 30, 650).apply { minHeight = ui.gap(57) })
        }
        pair.addView(box, LinearLayout.LayoutParams(0,-2,1f))
        return box
    }
    column("Înainte").addView(coverSample(draft, 210, compactPaper = true), ui.px(210), -2)
    val after = column("După")
    add(pair)
    text("Elemente din modelul „${model.name}”",true)
    val color = check("Paleta de culori",true)
    val font = check("Fontul titlurilor",true)
    val spacing = check("Spațierea",true)
    val template = check("Modelul de bază")
    listOf(color,font,spacing,template).forEachIndexed { index, box -> box.isChecked = selected[index] }
    fun candidate(): JSONObject {
        val next = settings.studioCopy()
        val design = model.design
        val style = next.optJSONObject("editorStyle") ?: current?.design?.studioCopy() ?: JSONObject()
        if (color.isChecked) {
            val colors = next.optJSONObject("colors") ?: JSONObject()
            listOf("accent","surface","text","background").forEach { key ->
                colors.put(key,design.getString(key))
                style.put(key,design.getString(key))
            }
            next.put("colors",colors)
            style.put("palette",design.getJSONArray("palette"))
        }
        if (font.isChecked) {
            val heading = design.getString("headingFont")
            style.put("headingFont",heading)
            next.put("typography",(next.optJSONObject("typography") ?: JSONObject()).put("heading",heading))
        }
        if (spacing.isChecked) {
            next.put("spacing",design.getString("spacing"))
            style.put("spacing",design.getString("spacing"))
        }
        if (template.isChecked) {
            next.put("template",model.id)
            style.put("template",model.id)
        }
        if (style.has("template")) next.put("editorStyle",style)
        return next
    }
    val fields = listOf(color,font,spacing,template)
    fun selection() = fields.map { it.isChecked }
    fun proposal() = draft.studioCopy().put("settings",candidate())
    fun update() {
        if (after.childCount > 1) after.removeViewAt(1)
        after.addView(coverSample(proposal(), 210, compactPaper = true), ui.px(210), -2)
    }
    fields.forEach { it.setOnCheckedChangeListener { _, _ -> update() } }
    update()
    fun applySelection() {
        if (fields.none { it.isChecked }) return message("Alege cel puțin un element.")
        val next = proposal()
        request(call = {
            val latest = fetch(endpoint)
            require(latest === JSONObject.NULL || latest is JSONObject && latest.planId("workspaceId") == event.id)
            latest as? JSONObject
        }) { latest ->
            when {
                latest?.planVersion() == version -> {
                    edit { draft.put("settings",next.getJSONObject("settings")) }
                    editor()
                }
                latest == null -> message("Invitația de pe server nu mai este disponibilă. Selecția nu a fost aplicată.")
                else -> confirm("Invitația s-a schimbat", "Verifică ce vrei să preiei din selecția ta în noua versiune. Copia locală rămâne intactă până la confirmare.", "Compară") {
                    val keep = selection()
                    Studio(flow, models, latest, fromPlan).reconcile(next,{ compareTemplate(model,back,keep) })
                }
            }
        }
    }
    button("Compară pe tot ecranul",false) {
        val keep = selection()
        val next = proposal()
        fun cancel() = compareTemplate(model,back,keep)
        sectionPage("Invitația mea", ::cancel, titleSize = 51)
        val container = android.widget.FrameLayout(activity)
        ui.add(container, ui.px(460), top = ui.gap(22))
        val switch = LinearLayout(activity)
        fun show(new: Boolean) {
            val displayed = if (new) next else draft
            val width = if (ui.stationery(displayed.getJSONObject("settings")) == null) 460 else 308
            container.removeAllViews()
            container.addView(coverSample(displayed,width),android.widget.FrameLayout.LayoutParams(
                ui.px(width),-2,android.view.Gravity.CENTER_HORIZONTAL))
            switch.removeAllViews()
            listOf("Inițial", "Nou").forEachIndexed { index, label ->
                val chosen = new == (index == 1)
                val tab = formButton(label, chosen) { show(index == 1) }
                tab.isSelected = chosen
                ui.style(tab, 33, if (chosen) 700 else 500, false, if (chosen) PAPER else PLUM)
                tab.setPadding(ui.gap(7), ui.gap(8), ui.gap(7), ui.gap(8))
                switch.addView(tab,LinearLayout.LayoutParams(0,-2,1f))
            }
        }
        show(true)
        ui.add(switch, ui.px(460), top = ui.gap(38))
        peopleStretch()
        if (canWrite) button("Aplică selecția") { applySelection() }
        button("Renunță",false) { cancel() }
    }
    button("Vezi invitația actuală",false) {
        val keep = selection()
        preview(draft,{ compareTemplate(model,back,keep) })
    }
    button("Previzualizează selecția",false) {
        val keep = selection()
        preview(proposal(), { compareTemplate(model,back,keep) })
    }
    if (canWrite) button("Aplică selecția") { applySelection() }
}
