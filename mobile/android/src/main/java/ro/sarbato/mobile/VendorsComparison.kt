package ro.sarbato.mobile

import android.content.res.ColorStateList
import android.view.Gravity
import android.view.View
import android.widget.*
import org.json.JSONObject

/** All columns share the same row heights, even with large text or long service names. */
internal fun WorkspaceFlow.vendorComparison(rows: List<JSONObject>, offers: Boolean,
                                            remove: ((JSONObject) -> Unit)? = null,
                                            focus: String? = null, onFocus: (String) -> Unit = {},
                                            questions: List<JSONObject> = emptyList(),
                                            open: (JSONObject) -> Unit) {
    val table = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    val width = ui.px(228)
    fun columnName(item: JSONObject): String {
        val label = item.vendorLabel()
        return if (offers && label == "Profil indisponibil") "Oferta ${rows.indexOf(item) + 1}" else label
    }
    fun line(create: (JSONObject) -> View) {
        val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        rows.forEach { item ->
            val cell = FrameLayout(activity).apply { setPadding(ui.px(5), ui.gap(7), ui.px(5), ui.gap(7)) }
            cell.addView(create(item), -1, -2)
            row.addView(cell, width, -2)
        }
        table.addView(row, -1, -2)
    }
    fun detail(title: String, read: (JSONObject) -> String?) {
        if (rows.none { read(it) != null }) return
        table.addView(View(activity).apply { setBackgroundColor(ui.directoryRule) }, -1, maxOf(1, ui.px(1)))
        // A short answer fits on the same line as the question. Keep the two
        // original columns for long terms, large type or horizontal scrolling.
        if (offers && rows.size == 2) {
            val labelWidth = ui.px(132)
            val answerWidth = (2 * width - labelWidth) / 2
            val inset = ui.gap(8)
            val label = ui.text(title, 21, 650).apply {
                gravity = Gravity.START
                setPaddingRelative(inset, 0, inset, 0)
            }
            val answers = rows.map { item ->
                ui.text(read(item) ?: "Nespecificat", 21).apply {
                    contentDescription = "${columnName(item)} · $title · $text"
                }
            }
            fun TextView.fits(space: Int) = '\n' !in text && paint.measureText(text.toString()) <= space - 2 * inset
            if (label.fits(labelWidth) && answers.all { it.fits(answerWidth) }) {
                val compact = LinearLayout(activity).apply {
                    gravity = Gravity.CENTER_VERTICAL
                    minimumHeight = ui.gap(58)
                    setPadding(0, inset, 0, inset)
                    addView(label, labelWidth, -2)
                    answers.forEach { addView(it, answerWidth, -2) }
                }
                table.addView(compact, -1, -2)
                return
            }
        }
        line { item ->
            LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                addView(ui.text(title, 19, 650, true))
                addView(ui.text(read(item) ?: "Nespecificat", 21))
            }
        }
    }
    var selected = rows.firstOrNull { (if (offers) it.operationId else it.vendorId) == focus } ?: rows.first()
    val controls = mutableListOf<RadioButton>()
    val pictures = rows.map { (it.optJSONObject("vendor") ?: it).vendorCover() }
    val hasPhoto = pictures.any { it?.logo == false }
    if (!offers || pictures.any { it != null }) line { item ->
        val profile = item.optJSONObject("vendor") ?: item
        val pictureSize = minOf(width - ui.px(10), ui.gap(if (hasPhoto) 210 else 98))
        FrameLayout(activity).apply {
            addView(vendorPicture(columnName(item), profile.vendorCover(), compact = true, initialsLimit = pictureSize),
                FrameLayout.LayoutParams(pictureSize, pictureSize, Gravity.CENTER))
        }
    }
    line { item ->
        RadioButton(activity).apply {
            ui.style(this, 24, 710, true, PLUM)
            text = columnName(item)
            val position = controls.size + 1
            contentDescription = if (offers)
                "Oferta $position din ${rows.size} · ${item.vendorLabel()} · ${item.vendorPrice("totalMinor")}"
            else "Furnizorul $position din ${rows.size} · $text"
            buttonTintList = ColorStateList.valueOf(ui.brandColor)
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = ui.minTouch
            isChecked = item === selected
            controls.add(this)
            setOnClickListener {
                selected = item
                onFocus(if (offers) item.operationId else item.vendorId)
                controls.forEach { button -> button.isChecked = button === this }
            }
        }
    }
    line { item ->
        val price = when {
            offers -> item.vendorPrice("totalMinor")
            item.isNull("startingPriceMinor") -> "La cerere"
            else -> "De la " + item.vendorPrice("startingPriceMinor")
        }
        ui.text(price, 30, 770, true)
    }
    if (offers) {
        detail("Stare") { it.commercialStatus() }
        for (question in questions) {
            detail(question.getString("question")) { item ->
                val answer = item.peopleItems("answers").firstOrNull { it.planString("questionId") == question.operationId }
                answer?.let { answerText(it.opt("value")) }
            }
        }
        detail("Avans") { it.vendorPrice("depositMinor") }
        detail("Reducere") { if (it.optLong("discountMinor") > 0) it.vendorPrice("discountMinor") else null }
        detail("Taxe") { if (it.optLong("taxMinor") > 0) it.vendorPrice("taxMinor") else null }
        detail("Valabilă până la") { item -> item.planAt("validUntil")?.let {
            it.officeDate() + if (it <= java.time.Instant.now()) " · Expirată" else ""
        } }
        detail("Disponibilitate") { it.optJSONObject("currentVersion")?.planString("availabilityConfirmation") }
        detail("Livrare") { it.optJSONObject("currentVersion")?.planString("deliveryTimeline") }
        detail("Servicii incluse") { offer -> offer.peopleItems("lineItems").filter {
            !it.optBoolean("optional") || it.optBoolean("selected")
        }.joinToString("\n") { it.operationName + " · " + it.optString("quantity") + " " + it.planString("unit").orEmpty() }.ifBlank { null } }
        detail("Opționale neincluse") { offer -> offer.peopleItems("lineItems").filter {
            it.optBoolean("optional") && !it.optBoolean("selected")
        }.joinToString("\n") { it.operationName }.ifBlank { null } }
        detail("Anulare") { it.optJSONObject("currentVersion")?.planString("cancellationTerms") }
    } else {
        detail("Categorie și zonă") { it.vendorSubtitle() }
        event.eventDate?.let { day ->
            detail("Disponibilitate · " + java.time.LocalDate.parse(day.take(10)).planDate()) {
                if (it.optString("availabilityStatus") == "AVAILABLE") "Disponibil" else "De confirmat"
            }
        }
        detail("Verificare") { it.planString("verificationLabel") }
        detail("Răspuns") { it.planString("responseTimeLabel") }
        detail("Servicii") { it.peopleItems("services").joinToString("\n") { service -> service.operationName }.ifBlank { null } }
    }
    if (remove != null) line { item ->
        ui.action("Elimină", false) { remove(item) }.apply { contentDescription = "Elimină din selecție · " + item.vendorLabel() }
    }
    val scroller = HorizontalScrollView(activity).apply {
        isHorizontalScrollBarEnabled = true
        addView(table, -2, -2)
    }
    ui.add(scroller, ui.px(456), top = ui.gap(15))
    val index = rows.indexOf(selected)
    if (index > 0) scroller.post { scroller.scrollTo(index * width, 0) }
    if (rows.size > 2) text("Glisează lateral pentru toate cele ${rows.size} coloane.")
    button(if (offers) "Vezi oferta aleasă" else "Vezi profilul ales") { open(selected) }
}

internal fun WorkspaceFlow.compareVendors(selected: MutableMap<String, JSONObject>, back: () -> Unit,
                                         focus: String? = null, submit: (List<JSONObject>) -> Unit) {
    if (selected.isEmpty()) return message("Selectează cel puțin un furnizor.")
    request(call = { publicVendors(selected.keys.toList(), event.eventDate).associateBy { it.vendorId } }) { vendors ->
        sectionPage("Compară furnizori", back)
        val available = selected.keys.mapNotNull { vendors[it] }
        var current = focus
        fun refresh() { if (selected.isEmpty()) back() else compareVendors(selected, back, current, submit) }
        for (missing in selected.keys.filterNot { it in vendors }) {
            button("Elimină profilul indisponibil", false) { selected.remove(missing); refresh() }
        }
        if (available.isEmpty()) return@request
        vendorComparison(available, false, { selected.remove(it.vendorId); refresh() }, current,
            { current = it }) { vendorProfile(it, ::refresh) }
        if (peopleCan("rfq.write") && "rfq.read" in event.capabilities && available.size == selected.size)
            button("Continuă cu selecția · ${available.size}") { submit(available) }
    }
}
