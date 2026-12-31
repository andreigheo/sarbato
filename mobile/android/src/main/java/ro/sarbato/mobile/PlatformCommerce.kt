package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.RadioButton
import android.widget.RadioGroup
import org.json.JSONObject

internal fun WorkspaceFlow.platformSectionTitle(label: String) {
    add(ui.text(label,45,770,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    },23)
}

internal fun WorkspaceFlow.platformProduct(item: JSONObject,open: (() -> Unit)? = null) {
    val name = ui.text(item.platformLabel("subscription-products"),if (open == null) 39 else 32,760,true).apply {
        background = ui.box(ui.directoryTint,radius=18)
        setPadding(ui.gap(19),ui.gap(18),ui.gap(19),ui.gap(18))
        minimumHeight = ui.controlHeight(if (open == null) 142 else 108)
        setCompoundDrawablesRelative(ui.setupIcon("aiLevel",if (open == null) 54 else 42),null,
            if (open != null) ui.setupIcon("chevron",28) else null,null)
        compoundDrawablePadding = ui.gap(14)
        if (open == null) isAccessibilityHeading = true else {
            isFocusable = true
            setOnClickListener { open() }
        }
    }
    add(name,19)
    platformFact("Stare",item.state().platformStatus(),R.drawable.document_folder)
}

private val entitlements = linkedMapOf(
    "MARKETPLACE_PROFILE" to "Profil în catalog", "PROFILE_PUBLICATION" to "Publicare profil",
    "MAX_ACTIVE_SERVICES" to "Servicii active", "MAX_ACTIVE_PACKAGES" to "Pachete active",
    "MAX_PORTFOLIO_ASSETS" to "Materiale în portofoliu", "TEAM_MEMBER_LIMIT" to "Membri în echipă",
    "SIGNATURE_INTEGRATION" to "Semnătură electronică", "ADVANCED_ANALYTICS" to "Statistici avansate",
    "PRIORITY_SUPPORT" to "Suport prioritar"
)

internal fun PlatformDesk.productOptions(item: JSONObject,reload: () -> Unit) {
    val id = item.planId()
    val title = item.platformLabel("subscription-products")
    fun SarbatoApi.checkProduct() {
        val product = (fetch("/platform/subscription-products") as JSONObject).platformRows().singleOrNull { it.planId() == id }
        if (product?.planVersion() != item.planVersion()) throw ApiError("VERSION_CONFLICT",412)
    }
    with(flow) {
        button("Vezi tarifele",false) {
            authorized("subscription.read", {
                checkProduct()
                (fetch("/platform/subscription-prices") as JSONObject).platformRows().filter { it.planString("productId") == id }
            }) { prices ->
                platformPage("Tarife",reload)
                text(title,true)
                if (prices.isEmpty()) text("Fără tarife pentru acest produs.")
                prices.forEach { price ->
                    val count = price.getInt("billingIntervalCount")
                    val interval = when (price.optString("billingInterval")) {
                        "MONTH" -> if (count == 1) "lună" else "luni"
                        "YEAR" -> if (count == 1) "an" else "ani"
                        else -> price.optString("billingInterval").platformStatus()
                    }
                    card(price.contractAmount(),"$count $interval · " + if (price.optBoolean("active")) "Activ" else "Inactiv")
                    val days = price.optInt("trialDays")
                    if (days > 0) text("Perioadă de probă · $days " + if (days == 1) "zi" else "zile")
                    if (price.planString("provider") == "fake") text("Tarif de test")
                }
            }
        }
        // Public plans are grouped by product. The price collection belongs to
        // the product, so it must never be shown as the price of an individual plan.
        fun readPlans() {
            authorized("subscription.read", {
                checkProduct()
                (fetch("/vendor-subscription-plans") as JSONObject).platformRows()
                    .filter { it.planString("productId") == id && it.state() == "ACTIVE" }
            }) { plans ->
                platformPage("Planuri active",reload)
                text(title,true)
                if (plans.isEmpty()) text("Acest produs nu are planuri active pentru furnizori.")
                for (plan in plans) {
                    val label = plan.getString("name").maskedText()
                    linkRow(label,R.drawable.vendor_plan,plan.planString("description")?.maskedText()) {
                        platformPage("Inclus în pachet",::readPlans)
                        platformSectionTitle(label)
                        val values = plan.optJSONObject("entitlements")
                        val benefits = entitlements.filterKeys { values != null && !values.isNull(it) }
                        if (benefits.isEmpty()) text("Nu sunt afișate beneficii pentru acest plan.")
                        for ((key,name) in benefits) {
                            val detail = when (val benefit = values?.opt(key)) {
                                true -> "Da"
                                false -> "Nu"
                                else -> benefit.toString().maskedText()
                            }
                            text("$name · $detail")
                            directoryDivider()
                        }
                    }
                }
            }
        }
        button("Planuri active",click=::readPlans)
    }
}

internal fun JSONObject.moderationSource() = when (optString("sourceType")) {
    "REPORT" -> "Recenzie raportată"
    "DISPUTE" -> "Contestația furnizorului"
    else -> "Sesizare despre o recenzie"
}

internal fun JSONObject.validateModeration() {
    val review = getJSONObject("review")
    val id = planId("reviewId")
    require(review.planId() == id && review.planId("vendorOrganizationId") == planId("vendorOrganizationId"))
    require(review.platformRows("versions").all { it.planId("reviewId") == id })
    require(platformRows("decisions").all { it.planId("caseId") == planId() && it.planId("reviewId") == id })
    if (planString("sourceType") == "DISPUTE") review.getJSONObject("dispute").let {
        require(it.planId() == planId("sourceId") && it.planId("reviewId") == id &&
            it.planId("vendorOrganizationId") == planId("vendorOrganizationId"))
    }
}

internal fun WorkspaceFlow.moderationDetails(item: JSONObject) {
    val review = item.getJSONObject("review")
    val publication = review.planString("publishedVersionId")
    val versions = review.platformRows("versions")
    val current = if (publication == null) versions.maxByOrNull { it.optInt("versionNumber") }
        else versions.singleOrNull { it.planId() == publication }
    if (current != null) {
        val heading = if (publication == null) "Ultima versiune" else "Versiunea asociată publicării"
        text("$heading · " + current.getInt("versionNumber"),true)
        card(current.planString("title")?.maskedText() ?: "Recenzie",current.planString("body")?.maskedText().orEmpty())
    } else text("Conținutul recenziei nu este disponibil.")
    text("Starea recenziei · " + review.state().platformStatus())
    if (item.planString("sourceType") == "DISPUTE") {
        review.optJSONObject("dispute")?.planString("reason")?.let { card("Motivul contestației",it.maskedText()) }
    }
    for (row in item.platformRows("decisions")) {
        val name = moderationChoices[row.optString("decision")] ?: "Decizie anterioară"
        card(name,listOfNotNull(row.platformDate("createdAt"),row.planString("reason")?.maskedText()).joinToString("\n"))
    }
}

internal val moderationChoices = linkedMapOf(
    "NO_ACTION" to "Fără intervenție", "HIDE_CONTENT" to "Ascunde conținutul",
    "RESTORE_CONTENT" to "Restabilește conținutul", "REJECT_REVIEW" to "Respinge recenzia",
    "SUSPEND_REVIEW" to "Suspendă recenzia", "REVOKE_VERIFICATION" to "Revocă verificarea"
)

internal fun WorkspaceFlow.moderationSelection(choices: Map<String,String>): () -> String {
    text("Decizie",true)
    val list = RadioGroup(activity)
    val keys = mutableMapOf<Int,String>()
    for ((key,name) in choices) {
        val option = RadioButton(activity).apply {
            id = View.generateViewId()
            ui.style(this,24,520,false,INK)
            text = name
            buttonTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            setPadding(ui.gap(12),ui.gap(7),ui.gap(5),ui.gap(7))
            minHeight = ui.controlHeight(61)
        }
        keys[option.id] = key
        list.addView(option,RadioGroup.LayoutParams(-1,-2))
    }
    add(list,4)
    return { keys[list.checkedRadioButtonId].orEmpty() }
}
