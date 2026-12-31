package ro.sarbato.mobile

import android.text.InputType
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate

private val offerUnits = linkedMapOf("FIXED" to "Fix", "GUEST" to "Participant", "HOUR" to "Oră",
    "DAY" to "Zi", "ITEM" to "Bucată", "PERCENT" to "Procent", "CUSTOM" to "Altă unitate")

// Mirrors calculateOfferTotals. The saved version and final amounts always come from Nest.
private fun JSONObject.offerSummary(preview: Boolean = false): String? {
    val ceiling = 9007199254740991L
    var subtotal = 0L
    var excluded = 0
    for (line in planItems("lineItems")) {
        val quantity = line.getLong("quantity")
        val price = line.getLong("unitPriceMinor")
        if (quantity <= 0 || price > ceiling / quantity) return null
        if (line.getBoolean("optional") && !line.getBoolean("selected")) {
            excluded++
            continue
        }
        subtotal += quantity * price
        if (subtotal > ceiling) return null
    }
    val discount = minOf(subtotal, getLong("discountMinor"))
    val base = subtotal - discount
    val rate = getLong("taxRateBasisPoints")
    if (rate > 0 && base > ceiling / rate) return null
    val tax = (base * rate + 5000) / 10000
    val total = base + tax
    if (total > ceiling) return null
    fun amount(value: Long) = java.math.BigDecimal.valueOf(value, 2).toPlainString().replace('.', ',') +
        " " + getString("currency")
    if (preview) return listOfNotNull(amount(total),
        moneyValue("depositMinor")?.let { "Avans · " + amount(it) },
        if (excluded > 0) "Poziții opționale neincluse · $excluded" else null,
        if (discount < getLong("discountMinor")) "Reducerea se limitează la subtotal." else null,
        if ((moneyValue("depositMinor") ?: 0L) > total) "Avansul depășește totalul." else null
    ).joinToString("\n")
    return listOfNotNull("Subtotal · " + amount(subtotal), "Reducere · " + amount(discount),
        "Taxă · " + amount(tax), "Total · " + amount(total),
        moneyValue("depositMinor")?.let { "Avans · " + amount(it) },
        if (excluded > 0) "Poziții opționale neincluse · $excluded" else null,
        if (discount < getLong("discountMinor")) "Reducerea se limitează la subtotal." else null,
        if ((moneyValue("depositMinor") ?: 0L) > total) "Verifică avansul. Depășește totalul." else null,
        "Schița rămâne privată până la trimitere.").joinToString("\n")
}

private fun android.widget.EditText.watchOffer(redraw: () -> Unit) {
    addTextChangedListener(object : android.text.TextWatcher {
        override fun beforeTextChanged(s: CharSequence, start: Int, count: Int, after: Int) {}
        override fun onTextChanged(s: CharSequence, start: Int, before: Int, count: Int) {}
        override fun afterTextChanged(s: android.text.Editable) = redraw()
    })
}

private fun WorkspaceFlow.lineEditor(row: JSONObject, currency: String, redraw: () -> Unit): (Boolean) -> JSONObject? {
    val name = input("Denumire serviciu", row.planString("name").orEmpty(), limit = 180)
    val description = officeNote("Descriere", row.planString("description").orEmpty(), 2000)
    val count = input("Cantitate", row.optInt("quantity", 1).toString(), InputType.TYPE_CLASS_NUMBER, 7)
    val unit = officeOptions("Unitate", offerUnits, row.planString("unit"))
    val price = officeMoney("Preț unitar ($currency)", row, "unitPriceMinor")
    val optional = check("Opțional", row.optBoolean("optional"))
    val selected = check("Include în total", row.optBoolean("selected", true))
    val toggles = listOf(optional, selected)
    val widths = toggles.map {
        maxOf(ui.minTouch, kotlin.math.ceil(it.paint.measureText(it.text.toString())).toInt() +
            it.compoundPaddingLeft + it.compoundPaddingRight + ui.gap(18))
    }
    if (widths.sum() <= ui.px(444)) {
        val line = android.widget.LinearLayout(activity).apply { gravity = android.view.Gravity.CENTER_VERTICAL }
        toggles.forEachIndexed { index, toggle ->
            ui.content.removeView(toggle)
            line.addView(toggle, android.widget.LinearLayout.LayoutParams(widths[index], -2, 1f))
        }
        add(line, 6)
    }
    selected.isEnabled = optional.isChecked
    optional.setOnCheckedChangeListener { _, checked ->
        selected.isEnabled = checked
        if (!checked) selected.isChecked = true
        redraw()
    }
    selected.setOnCheckedChangeListener { _, _ -> redraw() }
    price.watchOffer(redraw)
    count.watchOffer(redraw)
    return read@ { preview ->
        val quantity = count.clean().toIntOrNull()
        if (quantity == null || quantity !in 1..1000000) {
            if (!preview) activity.editError(count, "Cantitatea trebuie să fie între 1 și 1.000.000.")
            return@read null
        }
        if (preview) return@read body("quantity" to quantity,
            "unitPriceMinor" to (price.minorOrNull() ?: return@read null),
            "optional" to optional.isChecked, "selected" to (!optional.isChecked || selected.isChecked))
        body("type" to (row.planString("type") ?: "SERVICE"), "name" to (name.requiredText(1) ?: return@read null),
            "description" to description.clean(), "quantity" to quantity, "unit" to unit(),
            "unitPriceMinor" to (price.minor() ?: return@read null), "optional" to optional.isChecked,
            "selected" to (!optional.isChecked || selected.isChecked))
    }
}

private fun WorkspaceFlow.answerEditor(question: JSONObject, initial: Any?): () -> Any? {
    val title = question.getString("question") + if (question.optBoolean("required")) " *" else ""
    val kind = question.getString("responseType")
    when (kind) {
        "BOOLEAN", "CHOICE" -> {
            val options = if (kind == "BOOLEAN") listOf("Da", "Nu") else question.officeStrings("options")
            val index = if (kind == "BOOLEAN") when (initial) { true -> 1; false -> 2; else -> 0 }
                else options.indexOf(initial?.toString()) + 1
            val choice = peopleChoice(title, listOf("Fără răspuns") + options, index)
            return {
                val pos = choice.selectedItemPosition
                if (pos == 0) null else if (kind == "BOOLEAN") pos == 1 else options[pos - 1]
            }
        }
        "MULTI_CHOICE" -> {
            text(title, true)
            val selected = initial as? JSONArray
            val options = question.officeStrings("options").associateWith { option ->
                check(option, selected != null && (0 until selected.length()).any { selected.optString(it) == option })
            }
            return { options.filterValues { it.isChecked }.keys.takeIf { it.isNotEmpty() }?.let { JSONArray(it) } }
        }
        else -> {
            val field = officeNote(title + if (kind == "DATE") " (AAAA-LL-ZZ)" else "", initial?.toString().orEmpty())
            return {
                val value = field.clean()
                when {
                    value.isEmpty() -> null
                    kind == "NUMBER" -> value.replace(',', '.').toDoubleOrNull()?.takeIf { it.isFinite() } ?: JSONObject.NULL
                    kind == "DATE" -> runCatching { LocalDate.parse(value).toString() }.getOrNull() ?: JSONObject.NULL
                    else -> value
                }
            }
        }
    }
}

internal fun VendorOffice.composeOffer(rfq: JSONObject, offer: JSONObject?, firstLine: JSONObject? = null, back: () -> Unit) {
    with(flow) {
        sectionPage(if (offer == null) "Ofertă nouă" else "Editează oferta", back)
        val version = offer?.getJSONObject("currentVersion") ?: JSONObject()
        val currency = rfq.getString("currency")
        text("Cerere",true)
        requestHeading(rfq)
        text(rfq.getString("description"))
        if (offer == null) rfq.planAt("responseDeadline")?.let { text("Termen de răspuns · " + it.officeDate()) }
        val revision = offer?.planString("status") == "REVISION_REQUESTED"
        if (revision) text("Verifică toate modificările. După salvare, versiunea revizuită nu mai poate fi editată înainte de trimitere.", true)
        for (requirement in rfq.planItems("requirements")) card(requirement.getString("label"),
            listOfNotNull(if (requirement.optBoolean("required")) "Obligatoriu" else null,
                requirement.planString("description")).joinToString(" · "))
        if (rfq.planString("availabilityStatus") in setOf("BOOKED", "UNAVAILABLE"))
            text("Calendarul indică indisponibilitate. Verifică data înainte să confirmi serviciile.", true)
        val previous = offer?.peopleItems("answers").orEmpty().associateBy { it.planId("questionId") }
        val editors = rfq.peopleItems("questions").map { item ->
            item to answerEditor(item, previous[item.planId()]?.opt("value"))
        }
        val availability = officeNote("Disponibilitate", version.planString("availabilityConfirmation").orEmpty(), 1000)
        val delivery = officeNote("Termen de livrare", version.planString("deliveryTimeline").orEmpty(), 2000)
        val cancellation = officeNote("Condiții de anulare", version.planString("cancellationTerms").orEmpty())
        val notes = officeNote("Detalii de preț", version.planString("pricingNotes").orEmpty(), 10000)
        val valid = officeTime("Valabilă până la", version.planAt("validUntil"), optional = version.isNull("validUntil"))
        val discount = officeMoney("Reducere ($currency)", version, "discountMinor", "0")
        val tax = officeMoney("Cotă de taxare (%)", version, "taxRateBasisPoints", "0")
        val deposit = officeMoney("Avans ($currency)", version, "depositMinor")
        val lines = mutableListOf<Pair<android.widget.CheckBox, (Boolean) -> JSONObject?>>()
        val estimate = android.widget.LinearLayout(activity).apply {
            orientation = android.widget.LinearLayout.VERTICAL
            background = ui.box(ui.directoryTint,radius = 18)
            val pad = ui.gap(15)
            setPadding(pad,pad,pad,pad)
            addView(ui.text("Total estimat",22,630),-1,-2)
        }
        val value = ui.text("",46,760,true)
        val details = ui.text("",22,550)
        estimate.addView(value,-1,-2)
        estimate.addView(details,-1,-2)
        fun preview(): String? {
            val rows = JSONArray()
            for ((enabled, read) in lines) if (enabled.isChecked) rows.put(read(true) ?: return null)
            if (rows.length() == 0) return null
            val rate = tax.minorOrNull()?.takeIf { it <= 100000L } ?: return null
            val advance = if (deposit.clean().isBlank()) JSONObject.NULL else deposit.minorOrNull() ?: return null
            return body("currency" to currency,"lineItems" to rows,"discountMinor" to (discount.minorOrNull() ?: return null),
                "taxRateBasisPoints" to rate,"depositMinor" to advance).offerSummary(preview = true)
        }
        fun redraw() {
            val amount = preview()
            value.text = amount?.substringBefore('\n') ?: "—"
            details.text = amount?.substringAfter('\n',"") ?: "Verifică sumele și cantitățile pozițiilor incluse."
            details.visibility = if (details.text.isEmpty()) android.view.View.GONE else android.view.View.VISIBLE
        }
        listOf(discount,tax,deposit).forEach { it.watchOffer(::redraw) }
        fun addItem(row: JSONObject) {
            text("Poziția ${lines.size + 1}", true)
            val include = check("Păstrează în ofertă", true)
            lines.add(include to lineEditor(row, currency, ::redraw))
            include.setOnCheckedChangeListener { _, _ -> redraw() }
        }
        offer?.peopleItems("lineItems").orEmpty().ifEmpty { listOf(firstLine ?: JSONObject()) }.forEach { addItem(it) }
        val addButton = button("Adaugă poziție", false) {}
        showAddIcon(addButton)
        add(estimate,16)
        redraw()
        val saveButton = button("Salvează schița") {
            val items = JSONArray()
            for ((enabled, read) in lines) if (enabled.isChecked) {
                val item = read(false) ?: return@button
                items.put(item.put("position", items.length()))
            }
            if (items.length() == 0) return@button message("Completează cel puțin o poziție.")
            val answers = JSONArray()
            for ((question, read) in editors) {
                val value = read()
                if (value === JSONObject.NULL || value == null && question.optBoolean("required"))
                    return@button message("Verifică răspunsul la întrebarea „${question.getString("question")}”.")
                if (value != null) answers.put(body("questionId" to question.planId(), "value" to value))
            }
            val rate = tax.minor() ?: return@button
            if (rate > 100000L) return@button activity.editError(tax, "Cota maximă este 1000%.")
            val expires = valid()
            if (expires != null && expires <= Instant.now()) return@button message("Alege o dată de valabilitate în viitor.")
            val data = body("currency" to currency, "lineItems" to items, "answers" to answers,
                "availabilityConfirmation" to availability.clean(), "deliveryTimeline" to delivery.clean(),
                "cancellationTerms" to cancellation.clean(), "pricingNotes" to notes.clean(),
                "discountMinor" to (discount.minor() ?: return@button), "taxRateBasisPoints" to rate,
                "depositMinor" to (if (deposit.clean().isEmpty() && !version.isNull("depositMinor")) 0L else deposit.optionalMoney() ?: return@button),
                "validUntil" to (expires?.toString() ?: JSONObject.NULL))
            val route = if (offer == null) "/rfqs/${rfq.planId()}/offers" else "/offers/${offer.planId()}/draft"
            val summary = data.offerSummary() ?: return@button message("Suma este prea mare. Verifică prețurile, cantitățile și taxa.")
            if (offer == null && rfq.planAt("responseDeadline")?.isAfter(Instant.now()) != true)
                return@button message("Termenul de răspuns a trecut. Verifică cererea înainte de a continua.")
            val review = listOfNotNull(rfq.getString("title"), summary, expires?.let { "Valabilă până la " + it.officeDate() },
                if (revision) "Revizia se închide pentru editare. Trimiterea se confirmă separat." else "Trimiterea se confirmă separat.")
            confirm(if (revision) "Salvezi versiunea revizuită?" else "Salvezi schița?", review.joinToString("\n"), "Salvează") {
                save(route, data, offer, if (offer == null) "POST" else "PATCH") { saved ->
                    if (can("offer.read")) track((saved as JSONObject).planId()) else back()
                }
            }
        }
        addButton.setOnClickListener {
            if (lines.size == 200) return@setOnClickListener message("O ofertă poate avea cel mult 200 de poziții.")
            ui.content.removeView(addButton)
            ui.content.removeView(saveButton)
            ui.content.removeView(estimate)
            addItem(JSONObject())
            add(addButton, 20)
            add(estimate,16)
            redraw()
            add(saveButton, 20)
        }
    }
}
