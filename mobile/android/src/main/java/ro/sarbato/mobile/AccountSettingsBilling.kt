package ro.sarbato.mobile

import android.content.Intent
import android.net.Uri
import android.view.Gravity
import android.widget.LinearLayout
import android.widget.ProgressBar
import org.json.JSONObject

internal fun WorkspaceFlow.subscription() = accountBilling { more() }

internal fun WorkspaceFlow.accountBilling(fromStudio: Boolean = false, back: () -> Unit) {
    if (!hasEvent || "workspace.billing.read" !in event.capabilities) return restricted()
    AccountBilling(this, back, fromStudio).read()
}

internal fun WorkspaceFlow.studioBillingHistory(back: () -> Unit) {
    if (!hasEvent || "workspace.billing.read" !in event.capabilities) return restricted()
    AccountBilling(this, back, true).read(null, false, history = true)
}

private fun billingState(raw: String) = when (raw.uppercase()) {
    "FREE" -> "Gratuit"
    "ACTIVE" -> "Activ"
    "PAST_DUE" -> "Plată restantă"
    "PAUSED" -> "Suspendat"
    "CANCELED", "CANCELLED" -> "Anulat"
    "PAID", "COMPLETED" -> "Plătit"
    "FAILED" -> "Plată nereușită"
    "INCOMPLETE" -> "Activare nefinalizată"
    else -> "În verificare"
}

// Short-lived return context only. Never persist checkout URLs or payment details.
private data class Selection(val key: String, val pack: Boolean)
private data class BillingCheck(
    val choice: Selection?, val transaction: String?, val portal: Boolean,
    val interrupted: Boolean = false, val browserFailed: Boolean = false, val reconciling: Boolean = false,
    val started: Long = android.os.SystemClock.elapsedRealtime(), val automaticReads: Int = 0,
    val purchasedBefore: Int? = null
) {
    fun recent() = android.os.SystemClock.elapsedRealtime() - started in 0L..1_800_000L
}

private fun WorkspaceSummary.editorAccess() = status == "active" &&
    "invitation.write" in capabilities && "invitation.read" in capabilities

private data class BillingDraft(
    val fromStudio: Boolean,
    val chosen: Selection? = null,
    val abandoned: Boolean = false,
    val checkout: BillingCheck? = null,
    val lastCheck: BillingCheck? = null,
    val history: Boolean = false,
    val created: Long = android.os.SystemClock.elapsedRealtime()
) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || android.os.SystemClock.elapsedRealtime() - created !in 0L..1_800_000L) return false
        val editor = fromStudio && flow.event.editorAccess()
        if ("workspace.billing.read" !in flow.event.capabilities) {
            if (!editor) return false
            flow.retainDuringRestore(this)
            flow.verifyStudioReturn { flow.studio() }
            return true
        }
        flow.retainDuringRestore(this)
        AccountBilling(flow, { if (editor) flow.studio() else flow.more() }, editor,
            checkout?.takeIf { it.recent() }, lastCheck?.takeIf { it.recent() }).read(chosen, abandoned, history)
        return true
    }
}

private data class BillingReturn(val owner: String, val workspace: String, val draft: BillingDraft)
private var billingReturn: BillingReturn? = null

internal fun WorkspaceFlow.resumeAccountBilling(): Boolean {
    val pending = billingReturn ?: return false
    billingReturn = null
    return hasEvent && pending.owner == access.identity.userId && pending.workspace == event.id &&
        pending.draft.restore(this)
}

private data class BillingCover(val models: List<StudioTemplate>, val site: JSONObject?, val local: JSONObject?,
    val localVersion: Int?, val unreadable: Boolean)

private class AccountBilling(val flow: WorkspaceFlow, onBack: () -> Unit, val fromStudio: Boolean,
                             private var checkout: BillingCheck? = null,
                             private var lastCheck: BillingCheck? = null) {
    private var cover: BillingCover? = null
    private val endpoint = flow.path("/billing")
    private val eventId = flow.event.id
    private val back: () -> Unit = {
        if (fromStudio) flow.verifyStudioReturn { billing -> if (billing) onBack() else flow.studio() }
        else onBack()
    }

    private fun SarbatoApi.accessNow(): WorkspaceSummary {
        val current = accountAccess(eventId).workspaces.singleOrNull { it.id == eventId }
        if (current == null || "workspace.billing.read" !in current.capabilities) throw ApiError("", 403)
        return current
    }

    private fun WorkspaceSummary.manage() = status == "active" && "workspace.billing.manage" in capabilities

    private fun retain(draft: BillingDraft) {
        val retained = draft.copy(lastCheck = lastCheck?.takeIf { it.recent() })
        flow.saveForm = { retained }
        flow.retainDuringRestore(retained)
    }

    fun read(): Unit = read(null, false)

    fun read(selection: Selection?, abandoned: Boolean, history: Boolean = false): Unit = with(flow) {
        val pending = checkout
        if (pending != null) {
            billingReturn = null
            sectionPage("Verificare plată", back)
            text("Verificăm starea abonamentului pentru " + event.title + ".")
            button("Verifică starea plății") { read() }
        }
        retain(BillingDraft(fromStudio, selection, abandoned, pending, history = history))
        val siteEndpoint = if (fromStudio) path("/invitation-site") else null
        val context = activity.applicationContext
        request(call = {
            val current = accessNow()
            val result = fetch(endpoint) as JSONObject
            val preview = if (siteEndpoint != null && current.editorAccess() &&
                event.matchesStudioAccess(current.role, current.capabilities) &&
                result.optJSONObject("subscription")?.optJSONObject("entitlements")?.optBoolean("INVITATION_STUDIO") == true
            ) runCatching {
                val site = fetch(siteEndpoint)
                require(site === JSONObject.NULL || site is JSONObject && site.planId("workspaceId") == eventId)
                val recovery = StudioRecovery(flow).read()
                val saved = recovery.getOrNull()
                val local = saved?.optJSONObject("draft")
                if (local == null && site === JSONObject.NULL && !recovery.isFailure) null
                else BillingCover(TemplateLibrary.load(context), site as? JSONObject, local,
                    saved?.optInt("version"), recovery.isFailure)
            }.getOrElse { error ->
                if (error is ApiError && error.sessionExpired) throw error
                null
            } else null
            Triple(current, result, preview)
        }, failure = { error ->
            sectionPage(if (pending != null) "Verificare plată" else "Abonamentul evenimentului", back)
            if (error is ApiError && error.status in listOf(403,404)) {
                text("Nu mai ai acces la facturarea acestui eveniment.")
                button("Actualizează accesul") { refreshEvents() }
                if (fromStudio) button("Înapoi în editor", false) { returnToEditor() }
            } else {
                retain(BillingDraft(fromStudio, selection, abandoned, pending, history = history))
                text("Nu am putut verifica abonamentul. Verifică din nou înainte de a porni o plată.")
                button("Verifică din nou") { read(selection, abandoned, history) }
                if (pending != null) button("Înapoi la abonament", false) {
                    lastCheck = pending.takeIf { it.recent() && it.choice != null && !it.portal }
                    checkout = null
                    read()
                }
            }
        }) { (current, result, preview) ->
            cover = preview
            when {
                history -> transactions(result)
                pending != null -> verification(current, result)
                selection != null -> choose(current, result, selection, abandoned)
                else -> overview(current, result)
            }
        }
    }

    private fun returnToEditor(): Unit = flow.verifyStudioReturn { flow.studio() }

    private fun showCover(size: Int = 264) {
        val snapshot = cover ?: return
        if (snapshot.unreadable) flow.text("Nu am putut verifica schița de pe telefon.")
        if (snapshot.site == null && snapshot.local == null) return
        val studio = Studio(flow, snapshot.models, snapshot.site)
        val frame = runCatching { studio.coverSample(snapshot.local ?: studio.draft, size, compactPaper = true) }
            .getOrElse {
                flow.text("Nu am putut afișa coperta. Verifică schița în editor.")
                return
            }
        flow.ui.add(frame, flow.ui.px(size), -2, top = flow.ui.gap(16))
        when {
            snapshot.local != null && snapshot.localVersion != (snapshot.site?.planVersion() ?: 0) ->
                flow.text("Versiunea de pe server s-a schimbat. Verifică schița de pe telefon în editor.")
            snapshot.local != null -> flow.text("Schița este păstrată pe acest telefon.").apply {
                gravity = Gravity.CENTER
                minimumHeight = flow.ui.gap(34)
            }
            snapshot.site?.optJSONObject("draft") != null -> flow.text("Schița este salvată pe server.").apply {
                gravity = Gravity.CENTER
                minimumHeight = flow.ui.gap(34)
            }
        }
    }

    private fun overview(current: WorkspaceSummary, result: JSONObject): Unit = with(flow) {
        val active = result.getJSONObject("subscription")
        val plan = active.getString("plan")
        val plans = result.planItems("plans")
        val actual = plans.firstOrNull { it.optString("key") == plan }
        sectionPage("Abonamentul evenimentului", back)
        retain(BillingDraft(fromStudio))
        val banner = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            background = ui.box(PLUM, radius = 20)
            setPadding(ui.gap(14),ui.gap(16),ui.gap(14),ui.gap(16))
            val decorated = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
            fun sprig(mirrored: Boolean) = ui.art(R.drawable.invite_sprig).apply {
                if (mirrored) scaleX = -1f
                setColorFilter(ui.paper)
                importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }
            if (decorated) addView(sprig(false), ui.gap(80), ui.gap(96))
            addView(LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER_HORIZONTAL
                addView(ui.text(actual?.planString("name") ?: plan, 58, 770, true, ui.paper), -1,-2)
                addView(android.view.View(activity).apply {
                    background = ui.box(0xfff06449.toInt(), radius = 2)
                }, LinearLayout.LayoutParams(ui.gap(48), ui.gap(3)).apply {
                    topMargin = ui.gap(6)
                    bottomMargin = ui.gap(6)
                })
                addView(ui.text(current.title, 24, 620, true, ui.paper), -1,-2)
            }, LinearLayout.LayoutParams(0, -2, 1f))
            if (decorated) addView(sprig(true), ui.gap(80), ui.gap(96))
        }
        add(banner, 20)
        text("Pachetul actual · " + billingState(active.getString("status")), true)
        active.planString("currentPeriodEnd")?.let {
            text((if (active.optBoolean("cancelAtPeriodEnd")) "Se încheie la " else "Perioada curentă se încheie la ") + it.take(10))
        }
        if (!current.manage()) text("Ai acces de citire. Administratorul evenimentului poate gestiona abonamentul.")
        if (result.optString("paddleEnvironment") == "sandbox") text("Mediu de test. Nu folosi date reale de plată.")
        actual?.let { benefits(it) }
        usage(result)
        if (current.manage() && result.optBoolean("portalAvailable")) button("Gestionează abonamentul") {
            start("/portal", JSONObject())
        }
        if (lastCheck?.recent() == true) text("Poți verifica din nou ultima plată fără a începe alta.")
        button("Verifică starea plății", false) {
            checkout = lastCheck?.takeIf { it.recent() } ?: BillingCheck(null, null, false)
            read()
        }
        button("Istoricul plăților", false) { read(null, false, history = true) }
        if (current.manage() && !result.optBoolean("checkoutAvailable")) text("Plățile online nu sunt disponibile acum.")
        for (choice in plans) {
            if (choice.optString("key") == plan || choice.optString("key") == "FREE") continue
            card(choice.getString("name") + " · " + choice.vendorPrice("amountMinor") + " pe lună", choice.optString("description")) {
                choose(current, result, Selection(choice.getString("key"), false))
            }
        }
        for (pack in result.planItems("messageCreditPacks")) {
            card(pack.getString("name"), pack.vendorPrice("amountMinor")) {
                choose(current, result, Selection(pack.getString("key"), true))
            }
        }
    }

    private fun benefits(plan: JSONObject): Unit = with(flow) {
        add(ui.text("Inclus în plan", 36, 740, true).apply { gravity = Gravity.START }, 20)
        for (feature in plan.officeStrings("features")) text("✓  $feature")
    }

    private fun usage(result: JSONObject): Unit = with(flow) {
        val entries = result.getJSONObject("usage")
        add(ui.text("Utilizare", 36, 740, true).apply { gravity = Gravity.START }, 20)
        for ((key, name) in listOf("MAX_GUESTS" to "Persoane", "MAX_COLLABORATORS" to "Colaboratori",
            "AI_ACTIONS_MONTHLY" to "Acțiuni AI", "MAX_ACTIVE_AUTOMATIONS" to "Automatizări active", "STORAGE_BYTES" to "Spațiu")) {
            val item = entries.optJSONObject(key) ?: continue
            val used = item.getLong("used")
            val limit = item.getLong("limit")
            fun value(n: Long) = if (key == "STORAGE_BYTES") android.text.format.Formatter.formatShortFileSize(activity, n) else n.toString()
            text(name + " · " + value(used) + " din " + value(limit))
            add(ProgressBar(activity, null, android.R.attr.progressBarStyleHorizontal).apply {
                max = 100
                progress = if (limit == 0L) 0 else (used.toDouble() / limit * 100).toInt().coerceIn(0,100)
                progressTintList = android.content.res.ColorStateList.valueOf(if (ui.dark) 0xff9fc78b.toInt() else 0xff50793c.toInt())
                importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }, 1)
        }
        val credits = result.getJSONObject("messageCredits")
        card("Credite de mesaje disponibile · " + credits.getInt("available"),
            listOfNotNull("Incluse · " + credits.getInt("included"), "Cumpărate · " + credits.getInt("purchased"),
                credits.planString("resetsAt")?.take(10)?.let { "Se reînnoiesc la $it" }).joinToString("\n"))
    }

    private fun transactions(result: JSONObject): Unit = with(flow) {
        val rows = result.planItems("transactions")
        sectionPage("Istoricul plăților", ::read)
        retain(BillingDraft(fromStudio, checkout = checkout, history = true))
        if (rows.isNotEmpty()) text("Aici apar cel mult 12 tranzacții recente pentru abonament. Creditele se verifică separat în sold.")
        if (rows.isEmpty()) text("Nu există plăți înregistrate.")
        for (row in rows) {
            val name = result.planItems("plans").singleOrNull { it.planString("key") == row.planString("plan") }
                ?.planString("name")
            val matching = (checkout ?: lastCheck)?.takeIf { it.recent() && it.choice?.pack == false &&
                it.choice.key == row.planString("plan") && it.transaction != null &&
                it.transaction == row.planString("providerTransactionId") }
            card(row.vendorPrice("totalMinor") + " · " + billingState(row.getString("status")),
                listOfNotNull(if (matching != null) "Plata verificată" else null, name,
                    row.planString("completedAt")?.take(10) ?: row.planString("billedAt")?.take(10),
                    row.planString("invoiceNumber")?.let { "Factura $it" }, "Taxe · " + row.vendorPrice("taxMinor"),
                    "Reducere · " + row.vendorPrice("discountMinor")).joinToString("\n"))
        }
        button("Actualizează istoricul", false) { read(null, false, history = true) }
    }

    private fun product(result: JSONObject, selection: Selection): JSONObject? =
        result.planItems(if (selection.pack) "messageCreditPacks" else "plans")
            .singleOrNull { it.planString("key") == selection.key }

    private fun choose(current: WorkspaceSummary, result: JSONObject, selection: Selection, abandoned: Boolean = false): Unit = with(flow) {
        val choice = product(result, selection)
        if (choice == null) {
            overview(current, result)
            message("Pachetul ales nu mai este disponibil.")
            return@with
        }
        val pack = selection.pack
        val name = choice.getString("name")
        val price = choice.vendorPrice("amountMinor") + if (pack) " · plată unică" else " pe lună"
        val active = result.getJSONObject("subscription")
        val enabled = !pack && active.planString("plan") == selection.key && active.planString("status") == "ACTIVE"
        val allowed = current.manage() && (if (pack) choice else result).optBoolean("checkoutAvailable")
        sectionPage(if (abandoned) "Plată anulată" else "Pachet ales", ::read)
        retain(BillingDraft(fromStudio, selection, abandoned))
        if (abandoned) {
            billingMark(cancelled = true)
            add(ui.text("Ai renunțat la plată", 43, 760, true).apply { isAccessibilityHeading = true })
            ui.add(android.view.View(activity).apply {
                setBackgroundColor(if (ui.dark) 0xffff987f.toInt() else 0xffbc4027.toInt())
            }, ui.gap(82), ui.gap(5), ui.gap(18))
            val previous = lastCheck?.takeIf { it.recent() && it.choice == selection }
            if (previous == null) text("Pentru această alegere nu am deschis pagina de plată.").gravity = Gravity.CENTER
            else {
                text("Ai renunțat la această încercare. Plata anterioară poate fi încă în curs.")
                button("Verifică plata anterioară", false) { checkout = previous; read() }
            }
            showCover()
            add(ui.text("$name · $price", 25, 690))
            add(ui.text(current.title, 22), 6)
            ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(1, 0, 1f))
            if (allowed && !enabled && previous == null) button("Reia plata") { read(selection, false) }
            else button("Vezi pachetul ales", false) { read(selection, false) }
            if (fromStudio && current.editorAccess() && event.editorAccess() &&
                active.optJSONObject("entitlements")?.optBoolean("INVITATION_STUDIO") == true)
                button("Continuă manual", false) { returnToEditor() }
            button("Înapoi la abonament", false, ::read)
            return@with
        }
        showCover()
        add(ui.text("Confirmă pachetul", 42, 760, true).apply { isAccessibilityHeading = true })
        ui.add(ui.text(name, 29, 730, true, if (ui.dark) 0xffc7eec7.toInt() else 0xff205126.toInt()).apply {
            background = ui.box(if (ui.dark) 0xff243f30.toInt() else 0xffd9ebd8.toInt(), radius = 30)
            minWidth = ui.px(105)
            maxWidth = ui.px(444)
            setPadding(ui.gap(18), ui.gap(5), ui.gap(18), ui.gap(5))
            minimumHeight = ui.gap(44)
        }, -2, top = ui.gap(12))
        add(ui.text(price, 26, 650).apply { setPadding(0, 0, 0, ui.gap(12)) })
        directoryDivider()
        fun eventLine(value: String) {
            val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
            row.addView(ui.text("✓", 21, 700, explicitColor = android.graphics.Color.WHITE).apply {
                ui.glyph(this, 21)
                background = ui.box(0xff427a36.toInt(), radius = 20)
                importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }, ui.gap(30), ui.gap(30))
            row.addView(ui.text(value, 23, 540).apply {
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                minimumHeight = ui.gap(34)
                setPadding(ui.gap(26),0,0,0)
            }, LinearLayout.LayoutParams(0,-2,1f))
            add(row, 12)
        }
        eventLine(current.title)
        current.eventDate?.let { eventLine(java.time.LocalDate.parse(it.take(10)).format(entryDateFormat)) }
        current.location?.let { eventLine(it) }
        result.getJSONObject("usage").optJSONObject("MAX_GUESTS")?.let { eventLine("Participanți · " + it.getLong("used")) }
        text(choice.getString("description"))
        val previous = lastCheck?.takeIf { it.recent() && it.choice == selection && !it.portal }
        previous?.let {
            text(when {
                it.browserFailed -> "Pagina de plată nu s-a deschis. Verifică starea înainte de a reîncerca."
                it.reconciling -> "Nu am putut confirma rezultatul cererii anterioare. Verifică înainte să continui."
                else -> "Ai mai deschis plata pentru acest pachet. Verifică rezultatul înainte să continui."
            }, true)
            button("Verifică plata anterioară", false) { checkout = previous; read() }
        }
        if (fromStudio) text("Generarea grafică nu este disponibilă în acest atelier, inclusiv cu Pro.")
        if (result.optString("paddleEnvironment") == "sandbox") text("Mediu de test. Nu folosi date reale de plată.", true)
        val portal = !pack && result.optBoolean("portalAvailable")
        directoryDivider()
        if (allowed && !enabled) {
            linkRow("Date de facturare", R.drawable.workspace_budget) {
                message("Verifică numele, adresa, datele fiscale și totalul în pagina securizată Paddle înainte de a confirma plata.")
            }
            directoryDivider()
        }
        linkRow("Termeni", R.drawable.document_folder) { activity.openPolicy("termeni") }
        directoryDivider()
        linkRow("Rambursări", R.drawable.document_folder) { activity.openPolicy("rambursari") }
        directoryDivider()
        when {
            enabled -> text("Pachetul ales este deja activ.", true)
            !current.manage() -> text("Administratorul evenimentului poate gestiona abonamentul.")
            !allowed -> text("Plățile online nu sunt disponibile acum.").apply {
                gravity = Gravity.CENTER
                minimumHeight = ui.gap(36)
            }
            else -> {
                text(if (portal) "Ai deja un abonament. Verifică schimbarea planului și prețul final în portalul Paddle."
                    else "Verifică datele de facturare și prețul final la Paddle înainte de a plăti.")
                button(if (portal) "Gestionează abonamentul" else "Continuă la plată") {
                    val warning = if (previous != null && !portal)
                        "\n\nDacă ai confirmat deja plata în browser, revino la verificare. O nouă plată poate fi taxată separat." else ""
                    confirm("Continui la furnizorul de plată?", "${current.title}\n$name · $price$warning", "Continuă") {
                        if (portal) start("/portal", body("plan" to selection.key), result)
                        else if (pack) start("/message-credits/checkout", body("pack" to selection.key), result)
                        else start("/checkout", body("plan" to selection.key), result)
                    }
                }
            }
        }
        if (!enabled && current.manage()) button("Renunță", false) { choose(current, result, selection, true) }
        if (!pack) benefits(choice)
        button("Înapoi la abonament", false, ::read)
    }

    private fun start(route: String, data: JSONObject, offer: JSONObject? = null): Unit = with(flow) {
        val selection = data.planString("plan")?.let { Selection(it, false) }
            ?: data.planString("pack")?.let { Selection(it, true) }
        val intent = if (route == "/portal") null else EventEntryIntent(activity, access.identity.userId, endpoint + route, data)
        // The activity can be stopped before the POST finishes. Restoration must
        // only read billing state, even if the response never reaches this screen.
        val unknown = BillingCheck(selection, null, false, reconciling = true,
            purchasedBefore = if (selection?.pack == true) offer?.getJSONObject("messageCredits")?.getInt("purchased") else null)
        if (intent != null) retain(BillingDraft(fromStudio, checkout = unknown))
        var submitted = false
        request(call = {
            if (!accessNow().manage()) throw ApiError("", 403)
            val fresh = fetch(endpoint) as JSONObject
            if (fresh.planString("provider") != "paddle" || route == "/portal" && !fresh.optBoolean("portalAvailable"))
                throw ApiError("BILLING_CHANGED", 409)
            if (selection != null && offer != null) {
                val quoted = product(offer, selection) ?: throw ApiError("BILLING_CHANGED", 409)
                val latest = product(fresh, selection)
                val subscription = fresh.getJSONObject("subscription")
                val active = !selection.pack && subscription.planString("plan") == selection.key &&
                    subscription.planString("status") == "ACTIVE"
                val portal = !selection.pack && fresh.optBoolean("portalAvailable")
                // A receipt or credit purchase can arrive while the user is
                // looking at the confirmation dialog. Require a fresh decision.
                val changed = if (selection.pack)
                    fresh.getJSONObject("messageCredits").getInt("purchased") != unknown.purchasedBefore
                else fresh.planItems("transactions").map { it.getString("id") } !=
                    offer.planItems("transactions").map { it.getString("id") }
                if (latest == null || active || changed || portal != (route == "/portal") ||
                    !(if (selection.pack) latest else fresh).optBoolean("checkoutAvailable") ||
                    listOf("amountMinor", "currency", "interval", "credits", "name").any { latest.opt(it) != quoted.opt(it) })
                    throw ApiError("BILLING_CHANGED", 409)
            }
            val response = try {
                val key = intent?.key()
                submitted = key != null
                fetch(endpoint + route, "POST", if (route == "/portal") JSONObject() else data, key = key) as JSONObject
            } catch (error: ApiError) {
                if (error.status == 410 || error.code in setOf("CHECKOUT_ALREADY_STARTED", "IDEMPOTENCY_KEY_REUSED"))
                    intent?.complete()
                throw error
            }
            val address = Uri.parse(response.getString("url"))
            require(address.scheme == "https" && address.userInfo == null && !address.host.isNullOrEmpty())
            val portal = route == "/portal" || response.optString("mode") == "portal"
            val transaction = response.planString("transactionId")
            require(portal || selection != null && transaction != null)
            val pending = BillingCheck(selection, transaction, portal,
                purchasedBefore = if (selection?.pack == true) fresh.getJSONObject("messageCredits").getInt("purchased") else null)
            address to pending
        }, failure = { error ->
            retain(BillingDraft(fromStudio, selection))
            when {
                error is ApiError && error.status == 403 -> read()
                error is ApiError && error.code == "BILLING_CHANGED" -> {
                    confirm("Oferta sau abonamentul s-a schimbat", "Verifică din nou pachetul înainte de plată.", "Vezi pachetul") {
                        read(selection, false)
                    }
                }
                submitted && (error !is ApiError || error.status >= 500 || error.status in setOf(408,409,410)) -> {
                    // A conflict may refer to another purchase or team member.
                    // Keep the requested product, never assign a prior receipt to it.
                    checkout = unknown
                    read()
                }
                else -> message((error as? ApiError)?.explanation ?: "Nu am putut deschide plata. Verifică abonamentul înainte de a reîncerca.")
            }
        }) { (address, pending) ->
            if (ui.scroll.windowVisibility != android.view.View.VISIBLE) {
                // Do not open a browser from a background activity.
                retain(BillingDraft(fromStudio, checkout = pending.copy(browserFailed = true)))
                return@request
            }
            val launched = runCatching { activity.startActivity(Intent(Intent.ACTION_VIEW, address).addCategory(Intent.CATEGORY_BROWSABLE)) }
            if (launched.isFailure) {
                checkout = pending.copy(browserFailed = true)
                read()
                return@request
            }
            intent?.complete()
            checkout = pending
            sectionPage("Verificare plată", ::read)
            text("După revenirea din browser, verifică modificările înregistrate pentru " + event.title + ".")
            button("Verifică starea plății") { read() }
            val draft = BillingDraft(fromStudio, checkout = pending)
            retain(draft)
            billingReturn = BillingReturn(access.identity.userId, eventId, draft)
        }
    }

    private fun billingMark(cancelled: Boolean) = with(flow) {
        val size = ui.gap(88)
        val color = if (ui.dark) 0xffff987f.toInt() else 0xffbc4027.toInt()
        val mark: android.view.View = if (cancelled) ui.text("×", 61, 530, true, color).apply {
            ui.glyph(this, 49)
            background = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.OVAL
                setStroke(ui.gap(5).coerceAtLeast(1), color)
            }
        } else ProgressBar(activity).apply {
            isIndeterminate = true
            indeterminateTintList = android.content.res.ColorStateList.valueOf(color)
        }
        mark.importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
        ui.add(mark, size, size, ui.gap(54))
        mark
    }

    private fun verification(current: WorkspaceSummary, result: JSONObject): Unit = with(flow) {
        val pending = checkout ?: return@with
        val active = result.getJSONObject("subscription")
        val selection = pending.choice
        val choice = selection?.let { product(result, it) }
        val statusOnly = selection == null && !pending.portal && !pending.reconciling
        val transaction = pending.transaction?.let { id ->
            result.planItems("transactions").singleOrNull {
                it.planString("providerTransactionId") == id && selection != null && !selection.pack &&
                    it.planString("plan") == selection.key
            }
        }
        val state = transaction?.planString("status")?.uppercase()
        val cancelled = state in listOf("CANCELED", "CANCELLED")
        val paid = state in listOf("COMPLETED", "PAID")
        val enabled = selection != null && !selection.pack && selection.key == active.planString("plan") &&
            active.planString("status") == "ACTIVE"
        val unsuccessful = cancelled || state == "FAILED"
        val interrupted = !unsuccessful && !paid && !enabled && pending.interrupted
        val delayed = !pending.portal && !pending.browserFailed && !pending.interrupted &&
            pending.transaction != null && selection?.pack == false && !unsuccessful && !(paid && enabled)
        val auto = delayed && pending.automaticReads < 2 && pending.recent()
        val resume = active.optJSONObject("entitlements")?.optBoolean("INVITATION_STUDIO") == true &&
            current.editorAccess() && event.editorAccess()
        if (pending.reconciling || selection != null && !pending.portal) lastCheck = pending.takeIf { it.recent() }
        fun close() { checkout = null; read() }
        sectionPage(if (cancelled) "Plată anulată" else "Verificare plată", ::close)
        retain(BillingDraft(fromStudio, checkout = pending))
        val mark = when {
            unsuccessful || pending.browserFailed && !paid || interrupted -> billingMark(cancelled = true)
            auto && android.animation.ValueAnimator.areAnimatorsEnabled() -> billingMark(cancelled = false)
            else -> null
        }
        val headline = when {
            cancelled -> "Plata a fost anulată"
            state == "FAILED" -> "Plata nu a reușit"
            pending.browserFailed && !paid -> "Pagina nu s-a deschis"
            interrupted -> "Plată întreruptă"
            enabled -> "Pachetul este activ"
            pending.portal || statusOnly -> "Starea abonamentului"
            paid -> "Plată înregistrată"
            selection?.pack == true -> "Soldul creditelor"
            auto -> "Verificăm plata"
            else -> "Plată neconfirmată"
        }
        val heading = ui.text(headline, 44, 760, true).apply {
            isAccessibilityHeading = true
            accessibilityLiveRegion = android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        add(heading, 28)
        if (!statusOnly && !pending.portal) {
            val accent = if (ui.dark) 0xffff987f.toInt() else 0xffbc4027.toInt()
            ui.add(android.view.View(activity).apply {
                setBackgroundColor(accent)
                importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
            },ui.gap(62),ui.gap(5),ui.gap(18))
        }
        if (choice != null) {
            add(ui.text(choice.getString("name"), 25, 680))
            add(ui.text(current.title, 22), 4)
        } else text(current.title).gravity = Gravity.CENTER
        text(when {
            cancelled -> "Furnizorul a confirmat anularea tranzacției."
            state == "FAILED" -> "Verifică istoricul înainte de a încerca din nou."
            paid && enabled -> "Plata și activarea pachetului sunt confirmate."
            paid -> "Plata este confirmată. Pachetul ales nu este activ acum. Verifică starea abonamentului înainte de orice altă plată."
            pending.browserFailed -> "Nu am putut deschide pagina Paddle. Verifică dacă ai un browser disponibil și consultă istoricul înainte să reîncerci."
            interrupted -> "Ai închis pagina de plată. Nu avem confirmarea anulării. Verifică din nou înainte de a porni altă plată."
            (pending.portal || statusOnly) && active.optBoolean("cancelAtPeriodEnd") ->
                "Abonamentul se va încheia la sfârșitul perioadei curente."
            (pending.portal || statusOnly) && active.planString("status") == "CANCELED" -> "Abonamentul a fost anulat."
            statusOnly -> "Datele sunt cele înregistrate pentru acest eveniment. O plată recentă poate apărea mai târziu."
            pending.portal -> "Verifică planul și perioada înregistrate după revenirea din portal."
            pending.reconciling -> "Nu am putut stabili rezultatul cererii pentru acest pachet. Verifică abonamentul și soldul înainte de a încerca din nou."
            enabled -> "Ai acces la pachet. Confirmarea tranzacției nu apare încă în istoric."
            selection?.pack == true -> "Soldul actual este disponibil. Achiziția de credite nu poate fi confirmată separat aici."
            else -> "Nu avem încă o confirmare. Închiderea paginii de plată nu confirmă anularea. Verifică din nou înainte de a plăti."
        }).gravity = Gravity.CENTER
        if (auto) {
            val progress = text("Reverificăm automat cât timp rămâi pe această pagină.")
            heading.postDelayed({
                if (heading.isAttachedToWindow && heading.isShown && heading.hasWindowFocus() &&
                    checkout == pending && pending.recent() && hasEvent && event.id == eventId &&
                    !activity.isFinishing && !activity.isDestroyed) {
                    checkout = pending.copy(automaticReads = pending.automaticReads + 1)
                    read()
                } else if (heading.isAttachedToWindow && checkout == pending) {
                    mark?.visibility = android.view.View.INVISIBLE
                    if (!paid && !enabled) heading.text = "Plată neconfirmată"
                    progress.text = "Verificarea automată s-a oprit. Poți verifica din nou manual."
                }
            }, if (pending.automaticReads == 0) 5_000L else 12_000L)
        } else if (delayed || pending.reconciling || interrupted || selection?.pack == true) {
            text("Actualizarea poate dura. Poți verifica din nou manual.")
        }
        if (fromStudio && resume && !statusOnly) {
            if (!auto) showCover()
            button(if (unsuccessful || interrupted || pending.browserFailed) "Continuă manual" else "Înapoi în editor",
                false) { returnToEditor() }
        }
        if (!statusOnly && !unsuccessful && !(paid && enabled)) button("Verifică din nou") { read() }
        if (transaction != null) card(billingState(transaction.getString("status")) + " · " + transaction.vendorPrice("totalMinor"),
            listOfNotNull(transaction.planString("invoiceNumber")?.let { "Factura $it" },
                transaction.planAt("completedAt")?.officeDate()).joinToString(" · "))
        fun summary(title: String, detail: String) {
            add(ui.text(title, 24, 680, true).apply { minimumHeight = ui.gap(34) }, 18)
            add(ui.text(detail, 21).apply { setPadding(0, 0, 0, ui.gap(14)) }, 6)
            directoryDivider()
        }
        val actual = result.planItems("plans").firstOrNull { it.planString("key") == active.planString("plan") }
        summary("Pachetul actual · " + (actual?.planString("name") ?: active.getString("plan")),
            listOfNotNull(billingState(active.getString("status")),
                active.planAt("currentPeriodEnd")?.let { "Sfârșitul perioadei · " + it.officeDate() }).joinToString("\n"))
        val credits = result.getJSONObject("messageCredits")
        summary("Credite disponibile · " + credits.getInt("available"), "Cumpărate · " + credits.getInt("purchased"))
        pending.purchasedBefore?.let { before ->
            text("Credite cumpărate înainte de deschiderea plății · $before")
            text("Soldul poate include alte achiziții sau consumul de credite al echipei.")
        }
        if (!unsuccessful && !paid && !enabled && !pending.interrupted && !pending.browserFailed &&
            !pending.portal && pending.transaction != null) {
            button("Am închis pagina de plată", false) {
                checkout = pending.copy(interrupted = true)
                read()
            }
        }
        if ((unsuccessful || pending.browserFailed) && !paid && selection != null && current.manage() && !enabled && choice != null)
            button(if (pending.portal) "Vezi pachetul ales" else "Reia plata") { checkout = null; read(selection, false) }
        if ((interrupted || pending.reconciling) && selection != null && choice != null && !enabled && !paid && current.manage())
            button("Vezi pachetul ales", false) { checkout = null; read(selection, false) }
        if (statusOnly) {
            if (fromStudio && resume) showCover(size = 184)
            ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(1, 0, 1f))
            button("Verifică din nou") { read() }
        }
        if ((!fromStudio || statusOnly) && resume) button("Înapoi în editor", false) { returnToEditor() }
        button("Istoricul plăților", false) { read(null, false, history = true) }
        button("Înapoi la abonament", false, ::close)
    }
}
