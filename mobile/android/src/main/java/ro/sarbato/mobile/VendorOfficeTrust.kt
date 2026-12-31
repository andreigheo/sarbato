package ro.sarbato.mobile

import android.content.Intent
import android.net.Uri
import org.json.JSONObject

private fun JSONObject.publishedReview() = if (optString("status") in setOf("PUBLISHED", "UNDER_REVIEW"))
    peopleItems("versions").firstOrNull { it.planString("id") == planString("publishedVersionId") } else null

private fun JSONObject.replyLabel() = when (optJSONObject("reply")?.planString("status")) {
    "PUBLISHED" -> "Răspuns public"
    "DRAFT" -> "Răspuns în schiță"
    "HIDDEN" -> "Răspuns ascuns"
    "WITHDRAWN" -> "Răspuns retras"
    null -> "Fără răspuns"
    else -> "Răspuns indisponibil"
}

private fun JSONObject.disputeLabel() = when (planString("status")) {
    "OPEN" -> "Contestație depusă"
    "EVIDENCE_REQUESTED" -> "Dovezi solicitate"
    "UNDER_REVIEW" -> "În verificare"
    "UPHELD" -> "Contestație admisă"
    "REJECTED" -> "Contestație respinsă"
    "WITHDRAWN" -> "Contestație retrasă"
    else -> "Contestație"
}

internal fun VendorOffice.reviews(awaiting: Boolean = false) {
    rows("/reviews") { records ->
        with(flow) {
            screen("Recenzii") { menu() }
            val visible = records.mapNotNull { item -> item.publishedReview()?.let { item to it } }
            if (visible.isEmpty()) text("Nu ai recenzii publicate.")
            val pending = visible.filter { it.first.optJSONObject("reply")?.planString("status") in listOf(null, "DRAFT") }
            if (visible.isNotEmpty()) button(if (awaiting) "Toate recenziile" else "De răspuns (${pending.size})", false) { reviews(!awaiting) }
            if (awaiting && pending.isEmpty() && visible.isNotEmpty()) text("Nu ai recenzii care așteaptă un răspuns.")
            for ((row, version) in (if (awaiting) pending else visible)) card("${version.getInt("overallRating")}/5 · ${version.getString("title")}",
                row.replyLabel() + "\n" + version.getString("body")) { officeReview(row.planId()) }
            button("Contestații", false) {
                rows("/review-disputes") { list ->
                    screen("Contestații") { reviews() }
                    if (list.isEmpty()) text("Nu ai contestații.")
                    for (record in list) card(record.disputeLabel() + " · " + record.getString("reason"),
                        listOfNotNull(record.planAt("openedAt")?.officeDate(), record.planString("statementPrivate")).joinToString("\n"))
                }
            }
        }
    }
}

private fun VendorOffice.officeReview(key: String) {
    val route = "/reviews/$key"
    get(route) { review ->
        val version = review.publishedReview() ?: return@get reviews()
        if (review.vendorId != id || review.planId() != key || version.planId("reviewId") != key) return@get home()
        val reply = review.optJSONObject("reply")
        if (reply != null && (reply.vendorId != id || reply.planId("reviewId") != key)) return@get home()
        fun checked(action: () -> Unit) {
            get(route) { fresh ->
                val latest = fresh.optJSONObject("reply")
                if (fresh.planId() == key && fresh.vendorId == id && fresh.recordVersion == review.recordVersion &&
                    fresh.planString("status") == review.planString("status") && fresh.publishedReview()?.planId() == version.planId() &&
                    latest?.planId() == reply?.planId() && latest?.recordVersion == reply?.recordVersion &&
                    latest?.planString("status") == reply?.planString("status")) action()
                else flow.confirm("Recenzia s-a schimbat", "Verifică ultima versiune înainte de a răspunde.", "Reîncarcă") { officeReview(key) }
            }
        }
        val published = reply?.optString("status") == "PUBLISHED"
        with(flow) {
            sectionPage("Răspuns la recenzie",{ reviews() })
            reviewPanel(review,version)
            val moderated = review.planString("status") == "UNDER_REVIEW"
            val changed = reply != null && reply.planString("reviewVersionId") != version.planId()
            if (reply != null) {
                card(review.replyLabel(), reply.getString("body"))
                reply.planAt("publishedAt")?.let { text("Răspuns publicat · " + it.officeDate()) }
                reply.planAt("editedAt")?.let { text("Modificat · " + it.officeDate()) }
            }
            if (changed) text("Răspunsul a fost scris pentru o versiune anterioară. Verifică textul recenziei actuale.",true)
            if (can("review.reply") && (reply == null || published || reply.planString("status") == "DRAFT")) {
                val field = officeNote("Răspuns", reply?.planString("body").orEmpty(), 2000).apply {
                    minLines = 4
                    minimumHeight = maxOf(ui.minTouch,minOf(ui.gap(188),ui.height / 5))
                    gravity = android.view.Gravity.TOP or android.view.Gravity.START
                    setPadding(ui.gap(21),ui.gap(18),ui.gap(21),ui.gap(18))
                }
                text(when {
                    moderated -> "Recenzia este în verificare. Vizibilitatea răspunsului depinde de moderare."
                    published -> "Modificările confirmate apar imediat pe profilul public."
                    else -> "Schița rămâne în organizație până când confirmi publicarea."
                })
                text("Evită datele personale, informațiile de contact și detaliile private ale evenimentului.")
                button(if (published) "Actualizează răspunsul public" else "Salvează schița") {
                    val payload = body("body" to (field.requiredText() ?: return@button))
                    fun submit() = checked { save("$route/reply", payload, reply, "PUT") { officeReview(key) } }
                    if (published) confirm("Actualizezi răspunsul public?", field.clean(), "Actualizează") { submit() }
                    else submit()
                }
                if (reply != null && !published) button("Publică răspunsul", false) {
                    if (field.clean() != reply.getString("body")) return@button message("Salvează întâi modificările.")
                    val context = listOfNotNull(name,version.planString("title"),field.clean(),
                        if (changed) "Recenzia a fost actualizată după redactarea răspunsului." else null,
                        if (moderated) "Răspunsul poate deveni vizibil după moderare." else null).joinToString("\n")
                    confirm("Publici răspunsul?", context, "Publică") {
                        checked { save("$route/reply/publish", row = reply) { officeReview(key) } }
                    }
                }
            }
            reviewCriteria(review,version)
            val dispute = review.optJSONObject("dispute")
            if (dispute != null) card(dispute.disputeLabel(), dispute.getString("reason"))
            else if (can("review.dispute")) {
                val reason = officeNote("Motivul contestației", limit = 1000)
                val statement = officeNote("Explicație privată pentru moderator", limit = 4000)
                button("Contestă recenzia", false) {
                    val payload = body("reason" to (reason.requiredText() ?: return@button),
                        "statementPrivate" to (statement.requiredText(10) ?: return@button))
                    confirm("Trimiți contestația?", reason.clean() + "\n\nExplicație privată\n" + statement.clean(), "Trimite") {
                        checked { save("$route/disputes", payload, review) { officeReview(key) } }
                    }
                }
            }
        }
    }
}

private val subscriptionLimits = mapOf("MAX_ACTIVE_SERVICES" to "Servicii active",
    "MAX_ACTIVE_PACKAGES" to "Pachete active", "MAX_PORTFOLIO_ASSETS" to "Materiale în portofoliu",
    "TEAM_MEMBER_LIMIT" to "Membri în echipă", "PROFILE_PUBLICATION" to "Publicare profil")

internal fun VendorOffice.officeSubscription() {
    load({
        val subscription = fetch("$base/subscription") as JSONObject
        require(subscription.vendorId == id)
        val plans = (fetch("/vendor-subscription-plans") as JSONObject).peopleItems()
        val rights = (fetch("$base/entitlements") as JSONObject).getJSONObject("snapshot")
        require(rights.vendorId == id && (rights.isNull("subscriptionId") || rights.planId("subscriptionId") == subscription.planId()))
        val usage = if (can("subscription.view_usage")) (fetch("$base/usage") as JSONObject)
            .peopleItems("counters").associate {
                require(it.vendorId == id)
                it.getString("entitlementKey") to it.getLong("used")
            } else emptyMap()
        Triple(subscription, plans, rights to usage)
    }) { (subscription, plans, resources) ->
        val (snapshot, usage) = resources
        val rights = snapshot.getJSONObject("entitlements")
        val effective = plans.firstOrNull { it.planId() == snapshot.planId("planId") }
        val checkout = subscription.optJSONObject("lastCheckout")
        val activeCheckout = checkout?.planString("status") == "OPEN" &&
            checkout.planAt("expiresAt")?.isAfter(java.time.Instant.now()) == true
        val mode = subscription.planString("checkoutMode")
        val live = mode == "configured"
        val simulate = mode == "fake" && BuildConfig.BUILD_TYPE == "localQa"
        val status = subscription.getString("status")
        val current = plans.firstOrNull { it.planId() == subscription.planId("planId") }
        val state = when (status) {
            "TRIALING" -> "Perioadă de probă"
            "ACTIVE" -> "Activ"
            "PAST_DUE", "UNPAID" -> "Plată restantă"
            "GRACE_PERIOD" -> "Perioadă de grație"
            "PAUSED" -> "Suspendat"
            "CANCELLED" -> "Anulat"
            "EXPIRED" -> "Expirat"
            else -> "Incomplet"
        }
        with(flow) {
            sectionPage("Abonament furnizor", { menu() })
            identityRow(state)
            officeLink("Date de facturare",R.drawable.contract_sheet) { billingData() }
            val portal = can("subscription.portal") && live && !subscription.isNull("providerCustomerId")
            add(ui.text("Facturi",32,740,true).apply {
                gravity = android.view.Gravity.START
                isAccessibilityHeading = true
            },28)
            if (portal) {
                text("Verifică facturile disponibile în portalul de facturare al organizației.")
                officeLink("Portal de facturare",R.drawable.document_folder) {
                    save("/subscription-portal-sessions") { result -> billingLink((result as JSONObject).planString("url")) }
                }
            } else text("Portalul de facturare nu este disponibil pentru acest cont.")
            text(current?.planString("name") ?: "Plan curent", true)
            text("Abonamentul aparține organizației $name și se facturează separat de serviciile evenimentelor.")
            if (mode == "fake") text("Mediu de simulare. Nu se transferă bani.", true)
            else if (!live) text("Plata online este indisponibilă.")
            if (checkout != null) {
                val planName = plans.firstOrNull { it.planId() == checkout.planString("planId") }?.planString("name")
                val progress = when (checkout.planString("status")) {
                    "OPEN" -> if (activeCheckout) "Sesiune deschisă până la " + checkout.planAt("expiresAt")!!.officeDate()
                        else "Sesiunea de plată a expirat"
                    "COMPLETED" -> if (mode == "fake") "Simulare finalizată" else "Sesiune de plată finalizată"
                    "SUPERSEDED" -> "Sesiune înlocuită"
                    "EXPIRED" -> "Sesiune expirată"
                    "FAILED" -> "Sesiune nereușită"
                    "CANCELLED" -> "Sesiune anulată"
                    else -> "Verifică starea abonamentului"
                }
                card("Ultima sesiune",listOfNotNull(planName,progress).joinToString(" · "))
                if (activeCheckout) text("Dacă ai plătit deja, actualizează starea înainte de a alege din nou planul.")
            }
            button("Actualizează starea", false) { officeSubscription() }
            val options = button("Vezi opțiunile") {}
            if (status == "TRIALING") subscription.planAt("trialEndAt")?.let { text("Sfârșitul perioadei de probă · " + it.officeDate()) }
            if (status == "GRACE_PERIOD") subscription.planAt("gracePeriodEndAt")?.let { text("Sfârșitul perioadei de grație · " + it.officeDate()) }
            subscription.planAt("currentPeriodEnd")?.let { text("Sfârșitul perioadei · " + it.officeDate()) }
            if (subscription.optBoolean("cancelAtPeriodEnd")) text("Anulare programată la sfârșitul perioadei.", true)
            text("Drepturi active" + (effective?.planString("name")?.let { " · $it" } ?: ""),true)
            for ((key, label) in subscriptionLimits) if (!rights.isNull(key)) {
                val limit = when (val value = rights.get(key)) { true -> "Da"; false -> "Nu"; else -> value.toString() }
                text("$label · " + (usage[key]?.let { "$it / " } ?: "") + limit)
            }
            if (can("subscription.manage") && (live || simulate) && !subscription.isNull("providerSubscriptionId")) {
                val resume = subscription.optBoolean("cancelAtPeriodEnd") || status == "CANCELLED"
                val label = if (resume) "Reia abonamentul" else "Anulează la sfârșitul perioadei"
                button(label, false) {
                    confirm(label, "Organizația $name · ${current?.planString("name").orEmpty()}", "Confirm") {
                        save(if (resume) "/subscription/resume" else "/subscription/cancel", row = subscription) { officeSubscription() }
                    }
                }
            }
            val heading = text("Planuri disponibile", true).apply { isAccessibilityHeading = true }
            options.setOnClickListener {
                ui.scroll.smoothScrollTo(0,(heading.top-ui.px(18)).coerceAtLeast(0))
                heading.sendAccessibilityEvent(android.view.accessibility.AccessibilityEvent.TYPE_VIEW_FOCUSED)
            }
            if (plans.isEmpty()) text("Nu există planuri disponibile în acest moment.")
            for (plan in plans) {
                val title = plan.getString("name")
                val included = plan.optJSONObject("entitlements")
                val features = subscriptionLimits.mapNotNull { (key,label) ->
                    val value = included?.opt(key) ?: return@mapNotNull null
                    if (value == JSONObject.NULL) return@mapNotNull null
                    "$label · " + when (value) { true -> "Da"; false -> "Nu"; else -> value.toString() }
                }
                card(title, (listOf(plan.getString("description")) + features).joinToString("\n"))
                // The API attaches all product prices to every plan, including FREE.
                if (plan.planString("key") == "FREE") {
                    if (current?.planId() == plan.planId()) text("Planul tău actual", true)
                    continue
                }
                val prices = plan.peopleItems("prices").filter {
                    it.planString("provider") == mode && it.planString("productId") == plan.planId("productId")
                }
                if (prices.isEmpty()) text("Nu există un tarif disponibil pentru acest plan.")
                for (price in prices) {
                    val count = price.optInt("billingIntervalCount", 1)
                    val interval = if (price.optString("billingInterval") == "YEAR") if (count == 1) "an" else "$count ani"
                        else if (count == 1) "lună" else "$count luni"
                    val label = price.vendorPrice("amountMinor") + " / $interval"
                    val selected = plan.planId() == subscription.planString("planId") && price.planId() == subscription.planString("priceId")
                    text(if (selected) "Tarif curent · $label" else label,selected)
                    if (price.getInt("trialDays") > 0) text("Probă pentru conturile eligibile · ${price.getInt("trialDays")} zile")
                    if (can("subscription.checkout") && (live || simulate) && !selected)
                        button(if (simulate) "Simulează activarea" else "Alege planul", false) {
                            confirm(if (simulate) "Simulezi schimbarea planului?" else "Continui la plată?",
                                "$name · $title · $label" + if (activeCheckout) "\nSesiunea deschisă va fi înlocuită." else "", "Continuă") {
                                startPlan(subscription,plan,price,simulate)
                            }
                        }
                }
            }
        }
    }
}

private fun VendorOffice.startPlan(subscription: JSONObject, plan: JSONObject, price: JSONObject, simulate: Boolean) {
    if (plan.planString("key") == "FREE" || price.planString("provider") != subscription.planString("checkoutMode") ||
        price.planString("productId") != plan.planId("productId")) return officeSubscription()
    get("/subscription") { fresh ->
        val previous = subscription.optJSONObject("lastCheckout")
        val latest = fresh.optJSONObject("lastCheckout")
        if (fresh.vendorId != id || fresh.planId() != subscription.planId() ||
            fresh.recordVersion != subscription.recordVersion ||
            fresh.planString("checkoutMode") != subscription.planString("checkoutMode") ||
            listOf("planId","status","expiresAt").any { previous?.planString(it) != latest?.planString(it) }) {
            flow.message("Abonamentul sau sesiunea s-a schimbat. Actualizează starea înainte de a continua.")
            return@get
        }
        save("/subscription-checkouts", body("planKey" to plan.getString("key"),
            "priceId" to price.planId(), "simulate" to simulate)) { response ->
            val session = (response as JSONObject).getJSONObject("checkout")
            if (session.vendorId != id || session.planId("priceId") != price.planId() ||
                session.planId("planId") != plan.planId() || simulate || session.planString("status") != "OPEN" ||
                session.planAt("expiresAt")?.isAfter(java.time.Instant.now()) != true) officeSubscription()
            else billingLink(session.planString("hostedUrl"))
        }
    }
}

private fun VendorOffice.billingLink(link: String?) {
    val uri = link?.let { runCatching { java.net.URI(it) }.getOrNull() }
    if (uri == null || uri.scheme != "https" || uri.host.isNullOrBlank() || uri.userInfo != null)
        return flow.message("Linkul de facturare este indisponibil. Actualizează starea abonamentului.")
    flow.confirm("Continuă în browser", "Deschizi ${uri.host} pentru $name. Revino apoi și actualizează starea abonamentului.", "Deschide") {
        runCatching { flow.activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(uri.toASCIIString())).addCategory(Intent.CATEGORY_BROWSABLE)) }
            .onFailure { flow.message("Browserul nu a putut fi deschis.") }
    }
}

private fun VendorOffice.billingData() {
    get("") { current ->
        if (current.planId() != id || current.optString("status") != "ACTIVE") return@get home()
        with(flow) {
            screen("Date de facturare") { officeSubscription() }
            if (!current.officeStrings("capabilities").contains("vendor.organization.write")) {
                card(current.getString("legalName"), current.getString("country"))
                return@with
            }
            val legal = input("Denumire legală", current.getString("legalName"), limit = 180)
            val country = input("Țară", current.getString("country"), limit = 80)
            text("Datele fiscale și emailul de facturare nu sunt afișate. Completează numai valorile pe care dorești să le înlocuiești.")
            val number = input("Număr de înregistrare nou", limit = 120)
            val tax = input("Cod fiscal nou", limit = 120)
            val email = input("Email de facturare nou", limit = 254)
            button("Salvează datele de facturare") {
                val data = body("legalName" to (legal.requiredText() ?: return@button),
                    "country" to (country.requiredText() ?: return@button))
                if (number.clean().isNotEmpty()) data.put("registrationNumber", number.clean())
                if (tax.clean().isNotEmpty()) data.put("taxId", tax.clean())
                if (email.clean().isNotEmpty()) {
                    if (!isRegistrationEmail(email.clean())) return@button activity.editError(email, "Verifică adresa de email.")
                    data.put("billingEmail", email.clean())
                }
                confirm("Actualizezi datele organizației?", name, "Salvează") {
                    save("", data, current, "PATCH") { this@billingData.home() }
                }
            }
        }
    }
}
