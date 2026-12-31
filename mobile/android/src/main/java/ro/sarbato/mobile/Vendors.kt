package ro.sarbato.mobile

import android.net.Uri
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONObject
import java.math.BigDecimal

internal val vendorCategories = linkedMapOf(
    "VENUE" to "Locație", "PHOTOGRAPHY" to "Fotografie", "VIDEOGRAPHY" to "Video",
    "CATERING" to "Catering", "ENTERTAINMENT" to "Divertisment", "MUSIC" to "Muzică",
    "DECOR" to "Decor", "FLOWERS" to "Flori", "PLANNING" to "Organizare", "ATTIRE" to "Ținute",
    "BEAUTY" to "Înfrumusețare", "TRANSPORT" to "Transport", "ACCOMMODATION" to "Cazare",
    "INVITATIONS" to "Invitații", "CAKE" to "Tort", "RENTALS" to "Închirieri", "LIGHTING" to "Lumini",
    "CEREMONY" to "Ceremonie", "OTHER" to "Altele"
)

internal fun JSONObject.vendorPrice(key: String, currency: String = optString("currency")) =
    moneyValue(key)?.let { BigDecimal.valueOf(it, 2).toPlainString().replace('.', ',') + " " + currency } ?: "Nespecificat"

internal fun JSONObject.vendorLabel(): String = planString("headline")
    ?: optJSONObject("vendor")?.planString("headline") ?: "Profil indisponibil"
internal val JSONObject.vendorId: String get() = planId("vendorOrganizationId")
internal fun JSONObject.vendorCategory() = optJSONArray("categories")?.optString(0)?.takeIf { it in vendorCategories } ?: "OTHER"
internal fun JSONObject.vendorInfo() = listOfNotNull(vendorCategories[vendorCategory()],
    if (!isNull("startingPriceMinor")) "De la " + vendorPrice("startingPriceMinor") else null,
    when (optString("availabilityStatus")) {
        "AVAILABLE" -> "Disponibil"
        "TENTATIVE" -> "În discuție"
        "BOOKED", "UNAVAILABLE" -> "Indisponibil"
        else -> "Disponibilitate neconfirmată"
    }).joinToString(" · ")

internal fun WorkspaceFlow.vendors() {
    if ("marketplace.read" in event.capabilities) VendorCatalog(this).show()
    else vendorTasks()
}

internal fun WorkspaceFlow.vendorTasks() {
    val grants = event.capabilities
    sectionPage("Furnizori", { if ("marketplace.read" in grants) vendors() else more() })
    text(event.title)
    if ("rfq.read" in grants) card("Cereri de ofertă") { quoteRequests() }
    if ("offer.read" in grants) card("Oferte primite") { receivedOffers() }
    if ("booking.read" in grants) card("Rezervări") { bookings() }
    if (grants.none { it in listOf("marketplace.read", "rfq.read", "offer.read", "booking.read") })
        text("Nu ai acces la furnizorii acestui eveniment.")
}

internal fun WorkspaceFlow.changeRecipients(rfq: JSONObject, recipients: List<JSONObject>) {
    val selected = recipients.associateByTo(linkedMapOf()) { it.vendorId }
    VendorCatalog(this, rfq, selected).show()
}

internal fun JSONObject.vendorSearchId(type: String): String? {
    if (planString("type") != type) return null
    val raw = planString("id") ?: return null
    return runCatching { java.util.UUID.fromString(raw).toString() }.getOrNull()?.takeIf { it == raw }
}

internal fun WorkspaceFlow.vendorFromSearch(result: JSONObject, back: () -> Unit) {
    val id = result.vendorSearchId("vendor") ?: return message("Furnizorul nu mai este disponibil.")
    // Search carries the organization ID. The public profile endpoint only accepts a slug.
    val href = result.planString("href").orEmpty()
    val slug = href.removePrefix("/marketplace/")
    if (slug == href || slug.length !in 3..120 || !slug.matches(Regex("[a-z0-9]+(?:-[a-z0-9]+)*"))) {
        return message("Profilul furnizorului nu mai este disponibil.")
    }
    planning {
        if (requireAccess("planning.read") && requireAccess("marketplace.read")) {
            vendorProfile(body("vendorOrganizationId" to id, "slug" to slug), back)
        }
    }
}

internal fun WorkspaceFlow.vendorProfile(row: JSONObject, back: () -> Unit) {
    if ("marketplace.read" !in event.capabilities) return restricted()
    val workspace = event.id
    val slug = row.planString("slug") ?: return message("Profilul nu mai este public.")
    request(call = {
        val profile = fetch("/marketplace/vendors/" + Uri.encode(slug)) as JSONObject
        check(profile.vendorId == row.vendorId && profile.planString("slug") == slug &&
            profile.planString("publicationStatus") == "PUBLISHED")
        for (key in listOf("services","packages","serviceRegions","portfolio")) {
            check(profile.peopleItems(key).all { it.vendorId == profile.vendorId })
        }
        val favorites = (fetch(path("/vendor-favorites")) as JSONObject).peopleItems()
        profile to favorites.any { it.vendorId == profile.vendorId }
    }, failure = { error ->
        when ((error as? ApiError)?.status) {
            403 -> message("Nu ai acces la profilul acestui furnizor.")
            404 -> message("Profilul nu mai este public.")
            else -> message("Nu am putut deschide profilul. Încearcă din nou.")
        }
    }) { (profile, favorite) ->
        if (event.id != workspace || "marketplace.read" !in event.capabilities) return@request restricted()
        fun reload() = vendorProfile(row, back)
        sectionPage("Furnizor", back)
        val images = profile.peopleItems("portfolio").filter {
            val artifact = it.planString("artifactId")
            it.optBoolean("published") && artifact != null &&
                it.planString("url") == "/api/v1/marketplace/portfolio-assets/$artifact"
        }
        profileHero(profile,images,favorite,::reload)
        if (images.isNotEmpty()) vendorPortfolio(images,::reload)
        val packages = profile.peopleItems("packages")
        val services = profile.peopleItems("services")
        val canQuote = peopleCan("rfq.write") && "rfq.read" in event.capabilities
        val publicPrices = profile.optString("pricingVisibility") in setOf("STARTING_FROM","RANGE")
        val featured = packages.firstOrNull() ?: services.firstOrNull()
        if (featured != null) {
            val amount = if (packages.isEmpty()) "startingPriceMinor" else "basePriceMinor"
            val price = if (publicPrices) featured.profilePrice(amount) else null
            profileLine(featured.operationName,R.drawable.studio_layers,price) {
                sectionPage(if (packages.isEmpty()) "Serviciu" else "Pachet",::reload)
                text(profile.vendorLabel())
                text(featured.operationName,true)
                price?.let { text(it,true) }
                text(featured.profileDetails())
                val service = if (packages.isEmpty()) featured else services.singleOrNull {
                    it.planId() == featured.planId("serviceId")
                }
                if (service != null && canQuote) button("Cere ofertă pentru " + service.operationName) {
                    newQuote(listOf(profile),::reload,service)
                }
            }
        }
        val rating = profile.optJSONObject("ratingSummary")?.takeIf { it.vendorId == profile.vendorId }
        val score = rating?.takeIf { it.optInt("publishedReviewCount") > 0 }
            ?.moneyValue("overallAverageScaled")?.takeIf { it in 100L..500L }
            ?.let { BigDecimal.valueOf(it,2).stripTrailingZeros().toPlainString().replace('.',',') + "/5" }
        profileLine("Recenzii",R.drawable.vendor_review,score) { vendorFeedback(slug,profile.vendorId,::reload) }
        if (canQuote) button("Cere ofertă") {
            newQuote(listOf(profile), ::reload)
        }.apply { minimumHeight = ui.controlHeight(69) }
        if (peopleCan("marketplace.shortlist")) button("Liste scurte", false) { shortlists(profile, ::reload) }
        profile.planString("verificationLabel")?.let { text(it,true) }
        text(when (row.planString("availabilityStatus")) {
            "AVAILABLE" -> "Disponibil conform selecției din catalog"
            "TENTATIVE" -> "Disponibilitate în discuție"
            "BOOKED", "UNAVAILABLE" -> "Indisponibil conform selecției din catalog"
            else -> "Disponibilitate neconfirmată"
        })
        (profile.planString("description") ?: profile.planString("shortDescription"))?.let { text(it) }
        if (publicPrices) profile.profilePrice("startingPriceMinor")?.let { text(it,true) }
        profile.planString("responseTimeLabel")?.let { text("Răspuns · $it") }
        profile.moneyValue("yearsExperience")?.takeIf { it > 0 }?.let {
            text(if (it == 1L) "Un an de experiență" else "$it ani de experiență")
        }
        val regions = profile.peopleItems("serviceRegions").mapNotNull { region ->
            listOfNotNull(region.planString("city"),region.planString("region"),region.planString("country"))
                .distinct().joinToString(", ").takeIf { it.isNotBlank() }?.let { name ->
                    region.moneyValue("radiusKm")?.let { "$name · $it km" } ?: name
                }
        }
        if (regions.isNotEmpty()) card("Zone deservite",regions.distinct().joinToString("\n"))
        profile.planString("publicEmail")?.let { text(it).setTextIsSelectable(true) }
        profile.planString("publicPhone")?.let { text(it).setTextIsSelectable(true) }
        for (key in listOf("services", "packages")) {
            val rows = if (key == "services") services else packages
            if (rows.isNotEmpty()) text(if (key == "services") "Servicii" else "Pachete", true)
            val amount = if (key == "services") "startingPriceMinor" else "basePriceMinor"
            rows.forEach { item ->
                val price = if (publicPrices) item.profilePrice(amount) else null
                card(item.operationName,listOfNotNull(price,item.profileDetails()).joinToString("\n"))
                if (key == "services" && !item.isNull("id") && canQuote)
                    button("Cere ofertă pentru " + item.operationName, false) {
                        newQuote(listOf(profile), ::reload, item)
                    }
            }
        }
    }
}

private fun JSONObject.profilePrice(key: String): String? {
    val value = moneyValue(key) ?: return null
    val unit = planString("currency") ?: return null
    val formatter = java.text.NumberFormat.getNumberInstance(planRo).apply {
        minimumFractionDigits = if (value % 100L == 0L) 0 else 2
        maximumFractionDigits = 2
    }
    val prefix = if (key == "startingPriceMinor") "De la " else ""
    return prefix + formatter.format(BigDecimal.valueOf(value,2)) + " " + if (unit == "RON") "lei" else unit
}

private fun JSONObject.profileDetails() = listOfNotNull(
    planString("description"),
    moneyValue("guestLimit")?.let { "Participanți · cel mult $it" },
    moneyValue("durationMinutes")?.let { "Durată · $it min" },
    officeStrings("includedItems").takeIf { it.isNotEmpty() }?.joinToString(", ",prefix = "Inclus · "),
    officeStrings("excludedItems").takeIf { it.isNotEmpty() }?.joinToString(", ",prefix = "Neinclus · ")
).joinToString("\n")

private fun WorkspaceFlow.profileRule(top: Int = 0) {
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) },ui.px(450),maxOf(1,ui.px(2)),ui.gap(top))
}

private fun WorkspaceFlow.profileHero(profile: JSONObject, images: List<JSONObject>, favorite: Boolean, reload: () -> Unit) {
    val name = profile.vendorLabel()
    val cover = profile.vendorCover()
    val item = images.firstOrNull { it.planString("url") == cover?.url } ?: images.firstOrNull()
    val address = item?.planString("url") ?: cover?.url
    val hero = FrameLayout(activity)
    val compact = ui.height < ui.px(940) || activity.resources.configuration.fontScale > 1.15f
    val coverHeight = when {
        address.isNullOrBlank() -> ui.gap(if (compact) 136 else 178)
        compact -> ui.gap(232)
        else -> ui.gap(297)
    }
    val picture = vendorPicture(item?.planString("altText") ?: name, address,
        logo = cover?.logo == true && address == cover.url, initialsLimit = coverHeight)
    if (item != null) picture.setOnClickListener { portfolioItem(item,reload) }
    hero.addView(picture,-1,-1)
    if (peopleCan("marketplace.favorite")) {
        val mark = ImageButton(activity).apply {
            setImageResource(if (favorite) R.drawable.vendors_saved else R.drawable.vendors_bookmark)
            setColorFilter(ui.ink)
            background = android.graphics.drawable.InsetDrawable(ui.box(PAPER, radius = 14),
                ((ui.minTouch - ui.gap(64)) / 2).coerceAtLeast(0))
            ui.fitIcon(this, 36)
            contentDescription = (if (favorite) "Elimină din favorite" else "Adaugă la favorite") + " · " + name
            setOnClickListener { toggleFavorite(profile.vendorId,favorite,reload) }
        }
        hero.addView(mark,FrameLayout.LayoutParams(ui.minTouch,ui.minTouch,Gravity.TOP or Gravity.END).apply {
            topMargin = ui.gap(8)
            marginEnd = ui.gap(8)
        })
    }
    ui.add(hero,ui.gap(458),coverHeight,ui.gap(22))
    ui.add(ui.text(name,if (compact) 46 else 51,780,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    },ui.px(450),top = ui.gap(17))
    ui.add(ui.text(profile.vendorSubtitle(),26,590,false,ui.directoryMuted).apply {
        gravity = Gravity.START
    },ui.px(446),top = ui.px(2))
    profileRule(23)
}

private fun WorkspaceFlow.profileLine(label: String, symbol: Int, detail: String?, activate: () -> Unit) {
    val line = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(79)
        setPadding(0,ui.gap(10),0,ui.gap(10))
        setOnClickListener { activate() }
        isFocusable = true
        contentDescription = listOfNotNull(label,detail).joinToString(" · ")
    }
    line.addView(ImageView(activity).apply {
        setImageResource(symbol)
        setColorFilter(ui.ink)
        ui.fitIcon(this, 40, ui.gap(40))
    },ui.gap(40),ui.gap(40))
    val large = activity.resources.configuration.fontScale > 1.15f
    val labels = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        orientation = if (large) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
    }
    val title = ui.text(label,25,550).apply { gravity = Gravity.START }
    if (large) labels.addView(title,-1,-2) else labels.addView(title,LinearLayout.LayoutParams(0,-2,1f))
    if (detail != null) labels.addView(ui.text(detail,31,760,true).apply {
        gravity = if (large) Gravity.START else Gravity.END
        maxWidth = ui.px(if (large) 320 else 185)
    })
    line.addView(labels,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(23) })
    if (symbol == R.drawable.vendor_review || detail == null) {
        line.addView(ImageView(activity).apply {
            setImageDrawable(ui.setupIcon("chevron",28,ui.ink))
            rotation = -90f
            ui.fitIcon(this, 28, ui.gap(34))
        },ui.gap(34),ui.gap(34))
    }
    ui.add(line,ui.px(444))
    profileRule()
}

private fun WorkspaceFlow.portfolioItem(item: JSONObject, back: () -> Unit) {
    val label = item.planString("altText") ?: item.getString("title")
    sectionPage(item.getString("title"),back)
    ui.add(vendorPicture(label,item.planString("url"),full = true),ui.px(454),ui.gap(485),ui.gap(20))
    text(label)
}

private fun WorkspaceFlow.vendorPortfolio(images: List<JSONObject>, back: () -> Unit) {
    ui.add(ui.text("Portofoliu",38,750,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    },ui.px(450),top = ui.px(15))
    val strip = LinearLayout(activity)
    for ((index,item) in images.withIndex()) {
        val label = item.planString("altText") ?: item.getString("title")
        val image = vendorPicture(label,item.planString("url"),compact = true)
        image.contentDescription = "Fotografia ${index + 1} din ${images.size} · $label"
        image.setOnClickListener { portfolioItem(item,back) }
        val width = when (images.size) { 1 -> 454; 2 -> 223; else -> 146 }
        strip.addView(image,LinearLayout.LayoutParams(ui.controlHeight(width),ui.controlHeight(126)).apply {
            if (index < images.lastIndex) marginEnd = ui.px(8)
        })
    }
    ui.add(android.widget.HorizontalScrollView(activity).apply { addView(strip) },ui.px(454),top = ui.px(18))
    profileRule(23)
}

private fun WorkspaceFlow.vendorFeedback(slug: String, vendor: String, back: () -> Unit, oldest: Boolean = false) {
    val endpoint = "/marketplace/vendors/" + Uri.encode(slug) + "/reviews?limit=50&sort=" + if (oldest) "oldest" else "newest"
    request(call = {
        val page = fetch(endpoint) as JSONObject
        val summary = page.getJSONObject("summary")
        check(summary.vendorId == vendor)
        page.peopleItems() to summary
    }) { (reviews,summary) ->
        sectionPage("Recenzii", back)
        if (reviews.isEmpty()) text("Nu există încă recenzii publicate.")
        else {
            val count = summary.getInt("publishedReviewCount")
            text("Publicate · $count    Verificate · " + summary.getInt("verifiedReviewCount"),true)
            if (count > reviews.size) {
                val order = if (oldest) "vechi" else "noi"
                text("Vezi cele mai $order ${reviews.size} recenzii din $count.")
            }
            button(if (oldest) "Cele mai noi" else "Cele mai vechi", false) {
                vendorFeedback(slug,vendor,back,!oldest)
            }
        }
        for (review in reviews) {
            val name = review.getString("publicDisplayName") + " · " + review.getInt("overallRating") + "/5"
            card(name, listOfNotNull(if (review.optBoolean("verified")) "Rezervare verificată" else null,
                review.planString("title"), review.planString("body")).joinToString("\n"))
            review.optJSONObject("reply")?.planString("body")?.let { text("Răspunsul furnizorului\n$it") }
        }
    }
}

internal fun WorkspaceFlow.toggleFavorite(id: String, favorite: Boolean, done: () -> Unit) {
    if (!peopleCan("marketplace.favorite")) return restricted()
    request(call = {
        val result = fetch(path("/vendor-favorites/$id"), if (favorite) "DELETE" else "PUT") as JSONObject
        require(result.vendorId == id && result.getBoolean("favorite") == !favorite)
    }) { done() }
}

// A dated marketplace query omits every result except AVAILABLE. Keep the undated
// profiles so that an unconfirmed date never silently removes a recipient.
internal fun SarbatoApi.publicVendors(ids: List<String>, day: String?) = ids.distinct().chunked(50).flatMap { batch ->
    val route = "/marketplace/vendors?limit=50&ids=" + batch.joinToString(",")
    val profiles = (fetch(route) as JSONObject).peopleItems().filter { it.vendorId in batch }
    if (day == null || profiles.isEmpty()) profiles else {
        val available = (fetch(route + "&date=" + Uri.encode(day.take(10))) as JSONObject).peopleItems()
            .filter { it.optString("availabilityStatus") == "AVAILABLE" }.map { it.vendorId }.toSet()
        profiles.onEach { if (it.vendorId in available) it.put("availabilityStatus", "AVAILABLE") }
    }
}

internal fun SarbatoApi.vendorLists(base: String, workspace: String) =
    (fetch(base + "/vendor-shortlists") as JSONObject).peopleItems().onEach { list ->
        require(list.planId("workspaceId") == workspace)
        require(list.peopleItems("vendors").all { it.planId("shortlistId") == list.operationId && it.planId("workspaceId") == workspace })
    }

// Each list keeps its own choices only for the lifetime of this catalog.
internal class VendorListChoices(val collect: ((List<JSONObject>) -> Unit)? = null) {
    val byList = mutableMapOf<String, MutableMap<String, JSONObject>>()
}

internal fun WorkspaceFlow.openVendorList(id: String, choices: VendorListChoices, back: () -> Unit) {
    val initial = id !in choices.byList
    shortlist(id, choices.byList.getOrPut(id) { linkedMapOf() }, initial, choices, back)
}

internal fun WorkspaceFlow.shortlists(profile: JSONObject? = null, returnTo: () -> Unit = { vendors() },
                                     choices: VendorListChoices = VendorListChoices()) {
    request(call = { vendorLists(path(""), event.id) }) { lists ->
        fun reload() = shortlists(profile, returnTo, choices)
        sectionPage("Liste scurte", returnTo)
        text(profile?.vendorLabel() ?: event.title)
        val edit = peopleCan("marketplace.shortlist")
        if (lists.isEmpty()) text("Nu ai liste scurte în acest eveniment.")
        if (edit) {
            val name = input("Numele listei noi", limit = 180)
            val category = peopleChoice("Categorie", listOf("Toate") + vendorCategories.values)
            button("Creează lista") {
                name.requiredText(2)?.let { title ->
                    operationWrite("/vendor-shortlists", body("name" to title,
                        "category" to (vendorCategories.keys.elementAtOrNull(category.selectedItemPosition - 1) ?: JSONObject.NULL))) { reload() }
                }
            }
        }
        for (list in lists) {
            val included = list.peopleItems("vendors").map { it.vendorId }
            card(list.operationName, listOfNotNull(vendorCategories[list.optString("category")],
                "Furnizori · " + included.size).joinToString(" · ")) {
                openVendorList(list.operationId, choices, ::reload)
            }
            if (edit && profile != null) {
                val member = profile.vendorId in included
                button(if (member) "Elimină din listă" else "Adaugă în listă", false) {
                    fun change() = shortlistMembership(list.operationId, profile.vendorId, member, ::reload)
                    if (member) confirm("Elimini furnizorul din listă?", profile.vendorLabel() + " · " + list.operationName, "Elimină", ::change)
                    else change()
                }
            }
        }
    }
}

private fun WorkspaceFlow.shortlistMembership(id: String, org: String, included: Boolean, done: () -> Unit) {
    if (!peopleCan("marketplace.shortlist")) return restricted()
    request(call = {
        val result = fetch(path("/vendor-shortlists/$id/vendors/$org"), if (included) "DELETE" else "PUT") as JSONObject
        require(result.planId("shortlistId") == id && result.vendorId == org && result.getBoolean("included") != included)
    }) { done() }
}

private fun WorkspaceFlow.shortlist(id: String, selected: MutableMap<String, JSONObject>, initial: Boolean,
                                    choices: VendorListChoices, back: () -> Unit) {
    request(call = {
        val list = vendorLists(path(""), event.id).firstOrNull { it.operationId == id }
        val ids = list?.peopleItems("vendors")?.map { it.vendorId }.orEmpty()
        Triple(list, ids, publicVendors(ids, event.eventDate).associateBy { it.vendorId })
    }) { (list, ids, vendors) ->
        if (list == null) {
            choices.byList.remove(id)
            return@request back()
        }
        fun reload() = shortlist(id, selected, false, choices, back)
        sectionPage("Lista mea", back)
        add(ui.text(list.operationName, 44, 760, true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        }, 16)
        directoryDivider()
        if (ids.isEmpty()) text("Adaugă furnizori din profilurile lor.")
        val keep = ids.filter { it in vendors && (initial || it in selected) }.take(50)
        val lost = selected.keys.count { it !in keep }
        selected.clear()
        keep.forEach { selected[it] = vendors.getValue(it) }
        if (lost > 0) text("Profiluri care nu mai sunt disponibile în listă · $lost")
        if (vendors.size > 50) text("Poți selecta cel mult 50 de furnizori pentru o cerere.")
        val edit = peopleCan("marketplace.shortlist")
        val addFavorite = if (edit) formButton("Adaugă din favorite", false) {
            request(call = {
                (fetch(path("/vendor-favorites")) as JSONObject).peopleItems()
                    .filterNot { it.optBoolean("unavailable") || it.vendorId in ids }
            }) { favorites ->
                sectionPage("Adaugă din favorite", ::reload)
                text(list.operationName, true)
                if (favorites.isEmpty()) text("Nu ai alte profiluri disponibile în favorite.")
                favorites.forEach { favorite ->
                    card(favorite.vendorLabel(), favorite.vendorSubtitle()) {
                        confirm("Adaugi furnizorul în listă?", favorite.vendorLabel() + " · " + list.operationName, "Adaugă") {
                            shortlistMembership(id, favorite.vendorId, false) {
                                if (selected.size < 50) selected[favorite.vendorId] = favorite
                                reload()
                            }
                        }
                    }
                }
            }
        } else null
        var updateCount: () -> Unit = {}
        for (org in ids) {
            val row = vendors[org]
            if (row == null) text("Profil indisponibil") else {
                val selector = android.widget.CheckBox(activity).apply {
                    isChecked = org in selected
                    isSaveEnabled = false
                    contentDescription = "Selectează " + row.vendorLabel()
                    buttonTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
                }
                vendorTile(row, false, true, null, selector) { vendorProfile(row, ::reload) }
                selector.setOnCheckedChangeListener { control, checked ->
                    if (!checked) selected.remove(org)
                    else if (selected.size < 50) selected[org] = row
                    else {
                        control.isChecked = false
                        message("Poți selecta cel mult 50 de furnizori.")
                    }
                    updateCount()
                }
            }
        }
        if (addFavorite != null) {
            val editList = formButton("Editează lista", false) {
                editShortlist(list, ids, vendors, ::reload, choices, back)
            }
            editList.setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.workspace_edit, 30).apply {
                setTint(ui.brandColor)
            }, null, null, null)
            editList.compoundDrawablePadding = ui.gap(8)
            vendorActions(listOf(addFavorite, editList))
        }
        if (vendors.isNotEmpty()) {
            val count = text("Selectați · ${selected.size} din ${vendors.size}", true)
            updateCount = { count.text = "Selectați · ${selected.size} din ${vendors.size}" }
            choices.collect?.let { append ->
                button("Adaugă la selecția din catalog", false) {
                    if (selected.isEmpty()) message("Selectează cel puțin un furnizor.")
                    else append(selected.values.toList())
                }
            }
            button("Compară selecția", false) {
                compareVendors(selected, ::reload) { newQuote(it, ::reload) }
            }
            if (peopleCan("rfq.write") && "rfq.read" in event.capabilities) button("Cere ofertă") {
                if (selected.isEmpty()) message("Selectează cel puțin un furnizor.")
                else newQuote(selected.values.toList(), ::reload)
            }
        }
    }
}

// Keep secondary supplier actions together when both labels fit at the user's font scale.
internal fun WorkspaceFlow.vendorActions(actions: List<android.widget.Button>) {
    val space = ui.gap(12)
    val half = (ui.px(444) - space) / 2
    for (pair in actions.chunked(2)) {
        if (pair.size == 2 && half >= ui.minTouch && pair.all {
                it.paint.measureText(it.text.toString()) + it.compoundPaddingLeft + it.compoundPaddingRight <= half - 2
            }) {
            val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
            row.addView(pair[0], LinearLayout.LayoutParams(0, -2, 1f))
            row.addView(pair[1], LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = space })
            add(row, 10)
        } else pair.forEach { add(it, 10) }
    }
}

private fun WorkspaceFlow.editShortlist(list: JSONObject, ids: List<String>, vendors: Map<String, JSONObject>,
                                        reload: () -> Unit, choices: VendorListChoices, back: () -> Unit) {
    val id = list.operationId
    sectionPage("Editează lista", reload)
    val name = input("Numele listei", list.operationName, limit = 180)
    val category = peopleChoice("Categorie", listOf("Toate") + vendorCategories.values,
        vendorCategories.keys.indexOf(list.optString("category")) + 1)
    button("Redenumește", false) {
        name.requiredText(2)?.let { title ->
            operationWrite("/vendor-shortlists/$id", body("name" to title,
                "category" to (vendorCategories.keys.elementAtOrNull(category.selectedItemPosition - 1) ?: JSONObject.NULL)), "PATCH", list.recordVersion) { reload() }
        }
    }
    for (org in ids) {
        val label = vendors[org]?.vendorLabel() ?: "Profil indisponibil"
        button("Elimină din listă · $label", false) {
            confirm("Elimini furnizorul din listă?", label, "Elimină") {
                shortlistMembership(id, org, true, reload)
            }
        }
    }
    button("Șterge lista", false) {
        confirm("Șterge lista", list.operationName + " · Furnizorii rămân în catalog.", "Șterge") {
            request(call = { fetch(path("/vendor-shortlists/$id"), "DELETE", version = list.recordVersion) }) {
                choices.byList.remove(id)
                back()
            }
        }
    }
}
