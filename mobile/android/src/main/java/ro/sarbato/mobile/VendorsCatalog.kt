package ro.sarbato.mobile

import android.net.Uri
import android.text.InputFilter
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.*
import org.json.JSONObject

private val sortOptions = linkedMapOf("RELEVANCE" to "Relevanță", "NEWEST" to "Cei mai noi",
    "STARTING_PRICE_ASC" to "Preț crescător", "STARTING_PRICE_DESC" to "Preț descrescător", "RESPONSE_TIME" to "Timp de răspuns")

internal fun JSONObject.vendorSubtitle(): String {
    val region = optJSONArray("serviceRegions")?.optJSONObject(0)
    return listOfNotNull(planString("customCategoryLabel") ?: vendorCategories[vendorCategory()],
        region?.planString("city") ?: region?.planString("region")).joinToString(" · ")
}

private fun JSONObject.favoriteChanges(): List<String> {
    val before = optJSONObject("snapshot") ?: return emptyList()
    val previous = before.planString("price")?.toLongOrNull()
    val current = moneyValue("startingPriceMinor")
    val savedDay = before.planString("eventDate")?.take(10)
    val day = planString("eventDate")?.take(10)
    return buildList {
        if (previous != null && current != null &&
            (previous != current || before.planString("currency") != planString("currency"))) {
            add("La salvare · de la " + before.vendorPrice("price"))
        } else if (previous != null && current == null) add("Prețul de pornire nu mai este afișat.")
        if (day != null && savedDay == day && before.planString("availability") != planString("availabilityStatus")) {
            add("Disponibilitatea s-a schimbat pentru " + java.time.LocalDate.parse(day).planDate() + ".")
        }
    }
}

internal fun WorkspaceFlow.venueSearch() {
    if ("marketplace.read" !in event.capabilities) {
        message("Nu ai acces la catalog în acest eveniment.")
        return
    }
    VendorCatalog(this, fromVenueSearch = true).show()
}

internal class VendorCatalog(
    private val flow: WorkspaceFlow, private val rfq: JSONObject? = null,
    private val selected: MutableMap<String, JSONObject> = linkedMapOf(),
    private val fromVenueSearch: Boolean = false
) {
    private val catalogFilters = linkedMapOf<String, String>().apply {
        if (fromVenueSearch) put("category", "VENUE")
        rfq?.planString("category")?.let { put("category", it) }
    }
    private val savedFilters = linkedMapOf<String, String>()
    private val filters get() = if (favorites) savedFilters else catalogFilters
    private var catalogTerm = ""
    private var savedTerm = ""
    private var term: String
        get() = if (favorites) savedTerm else catalogTerm
        set(value) {
            if (favorites) savedTerm = value else catalogTerm = value
        }
    private var cursor: String? = null
    private var favorites = false
    private var searchFavorites = false
    private var picking = rfq != null
    private var offset = 0
    private val choices = VendorListChoices { profiles ->
        if ((selected.keys + profiles.map { it.vendorId }).size > 50) {
            flow.message("Selecția ar depăși 50 de furnizori. Deselectează câteva profiluri.")
        } else {
            profiles.forEach { selected[it.vendorId] = it }
            picking = true
            offset = 0
            show()
        }
    }
    private val canQuote get() = flow.peopleCan("rfq.write") && "rfq.read" in flow.event.capabilities

    fun show(): Unit = with(flow) {
        val query = Uri.Builder().path("/marketplace/vendors")
        if (term.isNotBlank()) query.appendQueryParameter("search", term)
        for ((key, value) in filters) query.appendQueryParameter(key, value)
        if (!favorites) cursor?.let { query.appendQueryParameter("cursor", it) }
        val url = query.build().toString()
        request(call = {
            val saved = (fetch(path("/vendor-favorites")) as JSONObject).peopleItems()
            val lists = if (favorites) vendorLists(path(""), event.id) else emptyList()
            if (!favorites) Triple(saved, fetch(url) as JSONObject, lists)
            else if (term.isEmpty() && filters.isEmpty()) Triple(saved, null, lists)
            else {
                val matches = saved.filterNot { it.optBoolean("unavailable") }.chunked(50).flatMap { batch ->
                    val endpoint = Uri.parse(url).buildUpon().appendQueryParameter("limit", "50")
                        .appendQueryParameter("ids", batch.joinToString(",") { it.vendorId }).build()
                    (fetch(endpoint.toString()) as JSONObject).peopleItems()
                }.associateBy { it.vendorId }
                Triple(saved.mapNotNull { favorite ->
                    matches[favorite.vendorId]?.apply {
                        put("snapshot", favorite.optJSONObject("snapshot"))
                        if ("date" !in filters) {
                            put("eventDate", favorite.planString("eventDate"))
                            put("availabilityStatus", favorite.planString("availabilityStatus"))
                        }
                    }
                }, null, lists)
            }
        }, failure = { error ->
            if (error is ApiError && error.status == 403) {
                sectionPage("Furnizori", { if (fromVenueSearch) home() else more() })
                text("Nu mai ai acces la catalog în acest eveniment.")
                button("Actualizează accesul") { refreshEvents() }
            } else message((error as? ApiError)?.explanation ?: "Catalogul nu a putut fi încărcat.")
        }) { (saved, result, lists) ->
            header(saved.isNotEmpty())
            if (picking) selectionActions()
            val rows = result?.peopleItems() ?: saved
            val ids = saved.mapTo(mutableSetOf()) { it.vendorId }
            if (rows.isEmpty()) {
                val emptySaved = favorites && term.isBlank() && filters.isEmpty()
                text(if (emptySaved) "Nu ai adăugat furnizori la favorite." else "Nu am găsit furnizori.")
                if (emptySaved) button("Caută furnizori") { switch(false) }
                else if (term.isNotEmpty() || filters.isNotEmpty()) button("Șterge filtrele", false) { reset() }
                else if (rfq == null) {
                    if ("rfq.read" in event.capabilities) card("Cereri de ofertă") { quoteRequests() }
                    if ("offer.read" in event.capabilities) card("Oferte primite") { receivedOffers() }
                    if ("booking.read" in event.capabilities) card("Rezervări") { bookings() }
                }
            }
            for (row in rows) {
                val id = row.vendorId
                val unavailable = row.optBoolean("unavailable")
                vendorTile(row, id in ids, favorites, {
                    offset = ui.scroll.scrollY
                    toggleFavorite(id, id in ids, ::show)
                }) {
                    offset = ui.scroll.scrollY
                    vendorProfile(row, ::show)
                }
                if (picking && !unavailable) {
                    check("Selectează " + row.vendorLabel(), id in selected).setOnCheckedChangeListener { control, checked ->
                        if (!checked) selected.remove(id)
                        else if (selected.size < 50) selected[id] = row
                        else {
                            control.isChecked = false
                            message("Poți include cel mult 50 de destinatari.")
                        }
                        count?.text = selectionLabel()
                    }
                }
            }
            result?.planString("nextCursor")?.let { next ->
                button("Pagina următoare", false) { cursor = next; offset = 0; show() }
            }
            if (!favorites && cursor != null) button("Prima pagină", false) { cursor = null; offset = 0; show() }
            fun compare() { picking = true; offset = 0; show() }
            if (!picking && rows.isNotEmpty() && !favorites) button("Selectează pentru comparație", false, ::compare)
            if (favorites) {
                if (lists.isNotEmpty()) {
                    add(ui.text("Listele mele", 38, 760, true).apply {
                        gravity = Gravity.START
                        isAccessibilityHeading = true
                    }, 22)
                    for (list in lists) {
                        val size = list.peopleItems("vendors").size
                        val subtitle = if (size == 1) "1 furnizor" else "$size furnizori"
                        linkRow(list.operationName, R.drawable.role_service, subtitle) {
                            offset = ui.scroll.scrollY
                            openVendorList(list.operationId, choices, ::show)
                        }
                    }
                }
                if (!picking && rows.isNotEmpty()) button("Selectează pentru comparație", false, ::compare)
                if (peopleCan("marketplace.shortlist")) button("Creează o listă") {
                    shortlists(returnTo = ::show, choices = choices)
                }
            }
            if (offset > 0) {
                val anchor = ui.content.getChildAt(0)
                anchor.post { if (anchor.isAttachedToWindow) ui.scroll.scrollTo(0, offset) }
            }
        }
    }

    private var count: Button? = null
    private fun selectionLabel() = "Vezi selecția · ${selected.size}"

    private fun selectionActions(): Unit = with(flow) {
        count = button(selectionLabel()) {
            offset = ui.scroll.scrollY
            compareVendors(selected, ::show) { profiles ->
                if (rfq == null) newQuote(profiles, ::show)
                else replaceRecipients(rfq, profiles.map { it.vendorId })
            }
        }
        if (rfq == null) button("Închide selecția", false) { picking = false; offset = 0; show() }
    }

    private fun switch(saved: Boolean) { favorites = saved; offset = 0; show() }
    private fun reset() { filters.clear(); term = ""; if (!favorites) cursor = null else searchFavorites = false; switch(favorites) }

    private fun header(hasSaved: Boolean): Unit = with(flow) {
        val title = if (favorites) "Favorite" else "Furnizori"
        beginPage(title) {
            when {
                favorites && searchFavorites && term.isBlank() && filters.isEmpty() -> {
                    searchFavorites = false
                    switch(true)
                }
                favorites -> { searchFavorites = false; switch(false) }
                rfq != null -> quoteRequest(rfq.operationId)
                fromVenueSearch -> home()
                else -> more()
            }
        }
        val size = ui.minTouch
        fun icon(res: Int, label: String, click: () -> Unit) = ImageButton(activity).apply {
            setImageResource(res)
            setColorFilter(ui.brandColor)
            contentDescription = label
            background = if (res == R.drawable.people_directory_filter)
                ui.box(if (ui.dark) 0xff422639.toInt() else 0xffefe3ed.toInt(),
                    if (filters.isEmpty()) 0 else ui.brandColor) else null
            ui.fitIcon(this, 36, size)
            setOnClickListener { click() }
        }
        val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        line.addView(icon(R.drawable.back, "Înapoi", ::back), size, size)
        line.addView(ui.text(title, 32, 760, true).apply { isAccessibilityHeading = true }, LinearLayout.LayoutParams(0,-2,1f))
        val options = icon(R.drawable.people_directory_more, "Acțiuni pentru furnizori") {
            sectionPage("Acțiuni", ::show)
            text(event.title)
            button("Compară furnizori") { picking = true; offset = 0; show() }
            if (canQuote) button("Cere ofertă", false) { picking = true; offset = 0; show() }
            if ("rfq.read" in event.capabilities) card("Cereri de ofertă") { quoteRequests() }
            if ("offer.read" in event.capabilities) card("Oferte primite") { receivedOffers() }
            if ("booking.read" in event.capabilities) card("Rezervări") { bookings() }
        }
        val simple = favorites && hasSaved && !picking && term.isBlank() && filters.isEmpty() && !searchFavorites
        if (simple) line.addView(icon(R.drawable.people_directory_search, "Caută în favorite") {
            searchFavorites = true
            offset = 0
            show()
        }, size, size)
        else line.addView(options, size, size)
        ui.add(line, ui.px(462), top = ui.gap(13))
        if (simple) return@with
        val bar = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        val searchBox = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            background = ui.formOutline()
        }
        val search = EditText(activity).apply {
            ui.style(this, 22, 490, false, INK)
            gravity = Gravity.CENTER_VERTICAL
            isSaveEnabled = false
            isSingleLine = true
            imeOptions = EditorInfo.IME_ACTION_SEARCH
            hint = "Caută furnizori"
            setHintTextColor(if (ui.dark) 0xffcbbac7.toInt() else 0xff73616f.toInt())
            background = null
            minimumHeight = ui.minTouch
            setPaddingRelative(0, ui.gap(6), ui.gap(10), ui.gap(6))
            setText(term)
            this.filters = arrayOf(InputFilter.LengthFilter(120))
        }
        fun submit() { term = search.clean(); if (!favorites) cursor = null; offset = 0; show() }
        search.setOnEditorActionListener { _, action, _ ->
            if (action == EditorInfo.IME_ACTION_SEARCH) { submit(); true } else false
        }
        searchBox.addView(icon(R.drawable.people_directory_search, "Caută", ::submit), size, size)
        searchBox.addView(search, LinearLayout.LayoutParams(0,-2,1f))
        bar.addView(searchBox, LinearLayout.LayoutParams(0, -2, 1f))
        bar.addView(View(activity), ui.gap(14), 1)
        val filterButton = icon(R.drawable.people_directory_filter, "Filtre · " + filters.size) {
            if (!favorites && search.clean() != term) cursor = null
            term = search.clean()
            filterPage()
        }
        bar.addView(filterButton, size, size)
        ui.add(bar, ui.px(452), top = ui.gap(19))
        val tabs = LinearLayout(activity)
        listOf("Descoperă", "Favorite", "Liste").forEachIndexed { index, label ->
            val active = index == (if (favorites) 1 else 0)
            val column = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
            val tab = ui.action(label, false) {
                when (index) {
                    0, 1 -> if (active) submit() else switch(index == 1)
                    else -> shortlists(returnTo = ::show, choices = choices)
                }
            }.apply {
                ui.style(this, 24, if (active) 740 else 560, true, PLUM)
                background = null
                isSelected = active
                minWidth = 0
                minimumWidth = 0
                setPaddingRelative(ui.gap(4), 0, ui.gap(4), 0)
                minHeight = ui.minTouch
                minimumHeight = ui.minTouch
            }
            column.addView(tab, -1, -2)
            column.addView(View(activity).apply { setBackgroundColor(if (active) 0xffdf765f.toInt() else 0x338d7e87) },
                -1, ui.px(if (active) 4 else 2))
            tabs.addView(column, LinearLayout.LayoutParams(0, -2, 1f))
        }
        ui.add(tabs, ui.px(454), top = ui.gap(10))
        if (fromVenueSearch && !favorites) {
            filters["category"]?.let { vendorCategories[it] }?.let { label ->
                text("Categorie · $label", true)
            }
        }
    }

    private fun filterPage(): Unit = with(flow) {
        sectionPage("Filtre", ::show)
        val categories = listOf("") + vendorCategories.keys
        val choice = peopleChoice("Categorie", listOf("Toate") + vendorCategories.values, categories.indexOf(filters["category"]))
        val country = input("Țară", filters["country"].orEmpty(), limit = 80)
        val city = input("Oraș", filters["city"].orEmpty())
        val region = input("Județ sau regiune", filters["region"].orEmpty())
        val service = input("Serviciu", filters["service"].orEmpty())
        val price = decimalField("Preț de pornire maxim", filters["priceMax"]?.toLongOrNull()?.let {
            java.math.BigDecimal.valueOf(it, 2).toPlainString().replace('.', ',')
        }.orEmpty())
        val currency = input("Monedă", filters["currency"] ?: "RON", limit = 3)
        val language = input("Cod limbă, de exemplu ro", filters["language"].orEmpty(), limit = 16)
        val sort = if (favorites) null else peopleChoice("Ordine", sortOptions.values.toList(), sortOptions.keys.indexOf(filters["sort"]))
        val verified = check("Doar furnizori verificați", "verified" in filters)
        val reviewed = check("Cu recenzii", "reviewed" in filters)
        val fast = check("Răspuns rapid", "fast" in filters)
        var serviceDate = filters["date"]?.let(java.time.LocalDate::parse)
        val eventDay = event.eventDate?.take(10)?.let(java.time.LocalDate::parse)
        val available = button(serviceDate?.let { "Disponibili la " + it.planDate() } ?: "Alege data disponibilității", false) {}
        fun changeDate(day: java.time.LocalDate?) {
            serviceDate = day
            available.text = day?.let { "Disponibili la " + it.planDate() } ?: "Alege data disponibilității"
        }
        available.setOnClickListener {
            val seed = serviceDate ?: eventDay ?: java.time.LocalDate.now()
            android.app.DatePickerDialog(activity, { _, y, m, d -> changeDate(java.time.LocalDate.of(y, m + 1, d)) },
                seed.year, seed.monthValue - 1, seed.dayOfMonth).show()
        }
        if (eventDay != null) button("Disponibili la data de $eventDay", false) { changeDate(eventDay) }
        button("Fără filtru de dată", false) { changeDate(null) }
        button("Aplică filtrele") {
            val maximum = if (price.clean().isEmpty()) null else price.minor() ?: return@button
            val code = currency.clean().uppercase()
            if (maximum != null && !code.matches(Regex("[A-Z]{3}")))
                return@button activity.editError(currency, "Scrie codul monedei cu trei litere.")
            val countryCode = country.clean()
            if (countryCode.length == 1)
                return@button activity.editError(country, "Scrie țara sau codul țării.")
            filters.clear()
            if (countryCode.isNotEmpty()) filters["country"] = countryCode
            for ((key, value) in listOf("category" to categories[choice.selectedItemPosition], "city" to city.clean(),
                "region" to region.clean(), "service" to service.clean(), "language" to language.clean()))
                if (value.isNotEmpty()) filters[key] = value
            if (sort != null && sort.selectedItemPosition > 0) filters["sort"] = sortOptions.keys.elementAt(sort.selectedItemPosition)
            if (maximum != null) {
                filters["priceMax"] = maximum.toString()
                filters["currency"] = code
            }
            if (verified.isChecked) filters["verified"] = "true"
            if (fast.isChecked) filters["fast"] = "true"
            if (reviewed.isChecked) filters["reviewed"] = "true"
            serviceDate?.let { filters["date"] = it.toString() }
            if (!favorites) cursor = null
            offset = 0
            show()
        }
        button("Șterge filtrele", false) { reset() }
    }
}

internal fun WorkspaceFlow.vendorTile(row: JSONObject, saved: Boolean, compact: Boolean, save: (() -> Unit)?, selector: CheckBox? = null, open: (() -> Unit)?) {
    val label = row.vendorLabel()
    val asset = row.vendorCover()
    // Reserve a landscape panel only for an actual cover. Logos and initials
    // stay beside the name so they do not fill a whole catalog card.
    val thumbnail = compact || asset == null || asset.logo
    val smallMark = asset == null || asset.logo
    val imageWidth = maxOf(ui.minTouch, ui.gap(when {
        smallMark -> 96
        selector != null -> 155
        else -> 126
    }))
    val imageHeight = if (!smallMark && selector != null) maxOf(ui.minTouch, ui.gap(141)) else imageWidth
    val cover = vendorPicture(label, asset, thumbnail, initialsLimit = if (thumbnail) imageHeight else null)
    val panel = LinearLayout(activity).apply {
        orientation = if (thumbnail) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
        gravity = Gravity.CENTER_VERTICAL
    }
    val bookmark = ImageButton(activity).apply {
        setImageResource(if (saved) R.drawable.vendors_saved else R.drawable.vendors_bookmark)
        setColorFilter(ui.brandColor)
        background = ui.box(PAPER, radius = 35)
        ui.fitIcon(this, 36)
        contentDescription = (if (saved) "Elimină din favorite" else "Adaugă la favorite") + " · " + label
        setOnClickListener { save?.invoke() }
    }
    if (open != null && !row.optBoolean("unavailable")) {
        cover.setOnClickListener { open() }
        cover.contentDescription = "Vezi profilul · $label"
    }
    val details = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_VERTICAL
        setPaddingRelative(if (thumbnail) ui.gap(17) else 0, if (thumbnail) 0 else ui.gap(10), 0, 0)
        if (open != null && !row.optBoolean("unavailable")) {
            minimumHeight = ui.minTouch
            setOnClickListener { open() }
        }
        addView(ui.text(label, if (thumbnail) 28 else 31, 760, true).apply { gravity = Gravity.START })
        if (!row.optBoolean("unavailable")) {
            addView(ui.text(row.vendorSubtitle(), 22).apply { gravity = Gravity.START })
            if (open != null && !row.isNull("startingPriceMinor"))
                addView(ui.text("De la " + row.vendorPrice("startingPriceMinor"), 21).apply { gravity = Gravity.START })
            if (open != null) {
                val availability = when (row.optString("availabilityStatus")) {
                    "AVAILABLE" -> "Disponibil"
                    "BOOKED", "UNAVAILABLE" -> "Indisponibil"
                    "TENTATIVE" -> "În discuție"
                    else -> null
                }
                availability?.let { addView(ui.text(it, 21, 670).apply { gravity = Gravity.START }) }
                if (saved && compact) row.favoriteChanges().forEach {
                    addView(ui.text(it, 20, 530).apply { gravity = Gravity.START })
                }
            }
        }
    }
    val writable = save != null && peopleCan("marketplace.favorite")
    if (thumbnail) {
        panel.addView(cover, imageWidth, imageHeight)
        panel.addView(details, LinearLayout.LayoutParams(0,-2,1f))
        if (selector != null) panel.addView(selector, ui.minTouch, ui.minTouch)
        else if (writable) panel.addView(bookmark, ui.minTouch, ui.minTouch)
    } else {
        val hero = FrameLayout(activity)
        hero.addView(cover, -1, -1)
        if (writable) hero.addView(bookmark, FrameLayout.LayoutParams(ui.minTouch, ui.minTouch, Gravity.TOP or Gravity.END).apply {
            topMargin = ui.gap(14)
            marginEnd = ui.gap(14)
        })
        panel.addView(hero, -1, maxOf(ui.minTouch, ui.gap(293)))
        panel.addView(details, -1, -2)
    }
    ui.add(panel, ui.px(454), top = ui.gap(if (thumbnail) 16 else 27))
    if (thumbnail) ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) },
        ui.px(454), maxOf(1, ui.px(1)), ui.gap(14))
}
