package ro.sarbato.mobile

import android.app.DatePickerDialog
import android.app.TimePickerDialog
import android.text.InputType
import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private val pricingModels = linkedMapOf("FIXED" to "Fix", "PER_GUEST" to "Per participant",
    "PER_HOUR" to "Pe oră", "PER_DAY" to "Pe zi", "CUSTOM" to "Personalizat")

internal fun VendorOffice.catalog() {
    rows("/services") { services ->
        with(flow) {
            sectionPage("Servicii", { this@catalog.home() })
            text(name)
            if (services.isEmpty()) text("Nu ai servicii în catalog.")
            else text("Servicii active · ${services.count { it.optBoolean("active") }} din ${services.size}", true)
            if (can("availability.read")) officeLink("Calendar disponibilitate", R.drawable.calendar) { availability() }
            if (can("services.write")) showAddIcon(button("Adaugă serviciu") { editCatalog(null) })
            for (service in services) {
                val category = service.planString("category")
                val detail = listOfNotNull(if (category == "OTHER") service.planString("customCategoryLabel") ?: vendorCategories[category]
                    else vendorCategories[category], pricingModels[service.planString("pricingModel")],
                    if (service.optBoolean("active")) "Activ" else "Inactiv")
                catalogHeading(service, "startingPriceMinor", detail.joinToString(" · "))
                if (can("services.write")) {
                    button("Editează serviciul", false) { editCatalog(service) }
                    button("Adaugă pachet", false) { editCatalog(null, service) }
                    changeVisibility(service, null)
                }
                for (item in service.peopleItems("packages").sortedBy { it.optInt("position") }) {
                    if (item.vendorId != this@catalog.id || item.planId("serviceId") != service.planId()) continue
                    val state = if (item.optBoolean("active")) "Activ" else "Inactiv"
                    catalogHeading(item, "basePriceMinor", "$state · Poziția ${item.getInt("position")}")
                    item.moneyValue("durationMinutes")?.let { minutes ->
                        val time = listOfNotNull(
                            (minutes / 60).takeIf { it > 0 }?.let { if (it == 1L) "1 oră" else "$it ore" },
                            (minutes % 60).takeIf { it > 0 }?.let { "$it min" }
                        ).joinToString(" ")
                        packageLine("Durată", time)
                    }
                    item.moneyValue("guestLimit")?.let { packageLine("Participanți", "Maxim $it") }
                    for (included in item.officeStrings("includedItems")) packageLine(included, "✓ Inclus", true)
                    for (excluded in item.officeStrings("excludedItems")) packageLine(excluded, "Exclus")
                    if (can("services.write")) {
                        button("Editează pachetul", false) { editCatalog(item, service) }
                        changeVisibility(item, service)
                        button("Copiază pachetul", false) { editCatalog(null, service, item) }
                            .contentDescription = "Copiază pachetul · ${item.operationName}"
                    }
                }
            }
        }
    }
}

private fun WorkspaceFlow.catalogHeading(item: JSONObject, field: String, detail: String) {
    officeRule()
    val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val showIcon = activity.resources.configuration.fontScale <= 1.3f
    if (showIcon) {
        val width = ui.gap(110)
        val height = width * 105 / 95
        line.addView(ui.art(R.drawable.studio_layers).apply {
            setColorFilter(ui.brandColor)
            background = ui.box(if (ui.dark) 0xff402f42.toInt() else 0xffecdfeb.toInt(), radius = 18)
            ui.fitIcon(this, 66, width, height)
            importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, width, height)
    }
    val labels = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(ui.text(item.getString("name"), 32, 740, true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        }, -1, -2)
        val amount = if (item.isNull(field)) "Preț nespecificat" else item.vendorPrice(field)
        addView(ui.text(amount, if (amount.length > 13) 30 else 44, 750, true).apply {
            gravity = Gravity.START
        }, -1, -2)
    }
    line.addView(labels, LinearLayout.LayoutParams(0, -2, 1f).apply { if (showIcon) marginStart = ui.gap(27) })
    add(line, 22)
    text(detail)
    text(item.getString("description"))
}

private fun WorkspaceFlow.packageLine(label: String, value: String, included: Boolean = false) {
    val stacked = activity.resources.configuration.fontScale > 1.3f
    val row = LinearLayout(activity).apply {
        orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(94)
    }
    if (!stacked && label in setOf("Durată","Participanți")) {
        row.addView(ui.art(if (label == "Durată") R.drawable.reset_clock else R.drawable.workspace_people).apply {
            setColorFilter(ui.brandColor)
            ui.fitIcon(this, 34, ui.px(34))
        },LinearLayout.LayoutParams(ui.px(34),ui.px(34)).apply { marginEnd = ui.gap(30) })
    }
    row.addView(ui.text(label, 24, 570).apply { gravity = Gravity.START },
        if (stacked) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1.35f))
    row.addView(ui.text(value, 24, 680).apply {
        gravity = if (stacked) Gravity.START else Gravity.END
        if (included) setTextColor(if (ui.dark) 0xffb0e8a9.toInt() else 0xff326e29.toInt())
    }, if (stacked) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
    add(row, 6)
    officeRule()
}

private fun VendorOffice.changeVisibility(row: JSONObject, service: JSONObject?) {
    val active = row.getBoolean("active")
    val resource = if (service == null) "services" else "packages"
    val label = (if (active) "Dezactivează " else "Activează ") + if (service == null) "serviciul" else "pachetul"
    flow.button(label, false) {
        val note = if (service == null && active && row.planItems("packages").any { it.optBoolean("active") })
            "\nPachetele active se gestionează separat și pot rămâne vizibile." else ""
        flow.confirm(label, row.operationName + note, "Confirmă") {
            save("/$resource/${row.planId()}", body("active" to !active), row, "PATCH") { catalog() }
        }
    }.contentDescription = "$label · ${row.operationName}"
}

private fun VendorOffice.editCatalog(current: JSONObject?, service: JSONObject? = null, copy: JSONObject? = null) {
    with(flow) {
        val row = current ?: copy ?: JSONObject()
        val path = when {
            service == null -> "/services" + (current?.let { "/${it.planId()}" } ?: "")
            current == null -> "/services/${service.planId()}/packages"
            else -> "/packages/${row.planId()}"
        }
        screen(service?.let { "Pachet · ${it.getString("name")}" } ?: "Serviciu") { catalog() }
        if (copy != null) text("Copia este inactivă. Verifică numele, prețul și conținutul înainte de salvare.")
        val title = input("Nume", if (copy == null) row.planString("name").orEmpty()
            else "Copie · " + copy.getString("name").take(172), limit = 180)
        val description = officeNote("Descriere", row.planString("description").orEmpty())
        val key = if (service == null) "startingPriceMinor" else "basePriceMinor"
        val price = officeMoney(if (service == null) "Preț de pornire" else "Preț de bază", row, key)
        val currency = input("Monedă", row.planString("currency") ?: service?.planString("currency") ?: "RON", limit = 3)
        val enabled = check("Activ", copy == null && row.optBoolean("active", true))
        val fields: (JSONObject) -> Boolean
        if (service == null) {
            val category = officeOptions("Categorie", vendorCategories, row.planString("category"))
            val custom = input("Altă categorie", row.planString("customCategoryLabel").orEmpty(), limit = 100)
            val model = officeOptions("Tarif", pricingModels, row.planString("pricingModel"))
            fields = {
                it.put("category", category()).put("customCategoryLabel", custom.officeNullable()).put("pricingModel", model())
                true
            }
        } else {
            val next = ((service.planItems("packages").maxOfOrNull { it.getLong("position") } ?: -1L) + 1)
                .coerceAtMost(Int.MAX_VALUE.toLong())
            val position = input("Poziție în catalog", (current?.moneyValue("position") ?: next).toString(),
                InputType.TYPE_CLASS_NUMBER, 10)
            val included = officeNote("Inclus · un element pe rând", row.officeStrings("includedItems").joinToString("\n"), 50100)
            val excluded = officeNote("Exclus · un element pe rând", row.officeStrings("excludedItems").joinToString("\n"), 50100)
            val values = listOf("guestLimit" to "Număr maxim de participanți", "durationMinutes" to "Durată în minute").map { (key, label) ->
                key to input(label, row.moneyValue(key)?.toString().orEmpty(), InputType.TYPE_CLASS_NUMBER, 9)
            }
            fields = collect@{ data ->
                val order = position.clean().toIntOrNull()
                if (order == null || order < 0) {
                    activity.editError(position, "Introdu o poziție între 0 și 2.147.483.647.")
                    return@collect false
                }
                data.put("position", order)
                for ((key, field) in values) {
                    if (field.clean().isNotEmpty() && (field.clean().toIntOrNull() ?: 0) <= 0) {
                        activity.editError(field, "Introdu un număr pozitiv.")
                        return@collect false
                    }
                    data.put(key, field.clean().toIntOrNull() ?: JSONObject.NULL)
                }
                for ((key, field) in listOf("includedItems" to included, "excludedItems" to excluded)) {
                    val lines = field.clean().lines().map { it.trim() }.filter { it.isNotBlank() }
                    if (lines.size > 100 || lines.any { it.length > 500 }) {
                        activity.editError(field, "Cel mult 100 de elemente a câte 500 de caractere.")
                        return@collect false
                    }
                    data.put(key, JSONArray(lines))
                }
                true
            }
        }
        button("Salvează") {
            val payload = body("name" to (title.requiredText() ?: return@button),
                "description" to (description.requiredText() ?: return@button), key to (price.optionalMoney() ?: return@button),
                "currency" to (officeCurrency(currency) ?: return@button), "active" to enabled.isChecked)
            if (!fields(payload)) return@button
            fun submit() = save(path, payload, current, if (current == null) "POST" else "PATCH") { catalog() }
            if (enabled.isChecked || row.optBoolean("active") && current != null) {
                load({
                    val organization = fetch(base) as JSONObject
                    require(organization.planId() == this@editCatalog.id && organization.getString("status") == "ACTIVE")
                    if ("vendor.services.write" !in organization.officeStrings("capabilities")) throw ApiError("", 403)
                    organization.optJSONObject("profile")?.planString("publicationStatus") == "PUBLISHED"
                }) { published ->
                    if (published) confirm("Actualizezi catalogul public?",
                        "Modificarea pentru ${title.clean()} poate fi vizibilă imediat în profilul organizației $name.", "Salvează") { submit() }
                    else submit()
                }
            } else submit()
        }
        if (current != null && service == null && current.planItems("packages").isNotEmpty())
            text("Pentru a șterge serviciul, șterge mai întâi pachetele asociate.")
        else if (current != null) removeItem(path, current, current.getString("name")) { catalog() }
    }
}

private fun VendorOffice.removeItem(path: String, current: JSONObject, label: String, done: () -> Unit) {
    flow.button("Șterge", false) {
        flow.confirm("Ștergi această înregistrare?", label, "Șterge") {
            save(path, null, current, "DELETE") { done() }
        }
    }
}

internal fun Instant.officeDate() = atZone(ZoneId.systemDefault()).format(DateTimeFormatter.ofPattern("dd.MM.yyyy HH:mm z"))

internal fun WorkspaceFlow.officeTime(label: String, initial: Instant?, optional: Boolean = false): () -> Instant? {
    var instant = initial
    fun title() = "$label · ${instant?.officeDate() ?: "Alege data și ora"}"
    lateinit var control: android.widget.Button
    control = button(title(), false) {
        val zone = ZoneId.systemDefault()
        val value = (instant ?: Instant.now()).atZone(zone)
        DatePickerDialog(activity, { _, y, m, d ->
            TimePickerDialog(activity, { _, h, minute ->
                val date = java.time.LocalDateTime.of(y, m + 1, d, h, minute)
                if (zone.rules.getValidOffsets(date).size != 1) message("Alege o oră în afara schimbării orei de vară.")
                else {
                    instant = date.atZone(zone).toInstant()
                    control.text = title()
                }
            }, value.hour, value.minute, true).show()
        }, value.year, value.monthValue - 1, value.dayOfMonth).show()
    }
    if (optional) button("Elimină data", false) { instant = null; control.text = title() }
    return { instant }
}

internal val officeAvailability = linkedMapOf("AVAILABLE" to "Disponibil", "TENTATIVE" to "În discuție", "UNAVAILABLE" to "Indisponibil")

internal fun VendorOffice.availability() {
    rows("/availability") { items ->
        with(flow) {
            screen("Disponibilitate")
            if (can("availability.write")) button("Adaugă interval") { editAvailability(null, items) }
            if (items.isEmpty()) text("Nu ai intervale în calendar.")
            for (item in items) {
                val state = officeAvailability[item.optString("status")]
                card(state ?: "Rezervat", listOfNotNull(item.planAt("startAt")?.officeDate(), item.planAt("endAt")?.officeDate(),
                    item.planString("notePrivate")).joinToString("\n"))
                if (state != null && item.optString("source") == "MANUAL" && item.isNull("bookingId") && can("availability.write"))
                    button("Editează intervalul", false) { editAvailability(item, items) }
            }
        }
    }
}

private fun VendorOffice.editAvailability(current: JSONObject?, items: List<JSONObject>) {
    with(flow) {
        screen("Interval") { availability() }
        val route = "/availability" + (current?.let { "/${it.planId()}" } ?: "")
        val status = officeOptions("Stare", officeAvailability, current?.planString("status"))
        val from = officeTime("Început", current?.planAt("startAt"))
        val to = officeTime("Sfârșit", current?.planAt("endAt"))
        val note = officeNote("Notă privată", current?.planString("notePrivate").orEmpty(), 1000)
        button("Salvează intervalul") {
            val start = from()
            val end = to()
            if (start == null || end == null || start >= end) return@button message("Alege începutul înaintea sfârșitului.")
            val conflict = items.firstOrNull { !it.isNull("bookingId") &&
                it.planAt("startAt")?.isBefore(end) == true && it.planAt("endAt")?.isAfter(start) == true }
            if (conflict != null) return@button message("Intervalul se suprapune rezervării din " +
                conflict.planAt("startAt")!!.officeDate() + ". Alege alt interval.")
            val payload = body("startAt" to start.toString(), "endAt" to end.toString(), "source" to "MANUAL",
                "status" to status(), "notePrivate" to note.officeNullable())
            save(route, payload, current, if (current == null) "POST" else "PATCH") { availability() }
        }
        if (current != null) removeItem(route, current, current.planAt("startAt")!!.officeDate()) { availability() }
    }
}
