package ro.sarbato.mobile

import android.text.InputType
import android.widget.EditText
import org.json.JSONObject
import java.math.BigDecimal

internal fun WorkspaceFlow.vendorOffice(id: String, startProfile: Boolean = false) {
    request(call = {
        val org = fetch("/vendor-organizations/$id") as JSONObject
        if (org.planId() != id || org.optString("status") != "ACTIVE") throw ApiError("", 403)
        VendorOffice(this@vendorOffice, org)
    }, failure = { officeFailure(it) }) { office ->
        if (startProfile && office.can("profile.read")) office.profile() else office.dashboard()
    }
}

private fun WorkspaceFlow.officeFailure(error: Throwable) {
    when {
        error is ApiError && error.status in listOf(403, 404) -> {
            page("Acces indisponibil", back = { organizations() })
            text("Organizația sau secțiunea nu mai este disponibilă pentru acest cont.")
            button("Verifică organizațiile") { organizations() }
        }
        error is ApiError && error.status in listOf(409, 412) ->
            message("Verifică ultima versiune și eventualele suprapuneri. Revino la listă pentru a reîncărca datele.")
        error is ApiError && error.status == 413 -> message("Fișierul depășește limita acceptată.")
        error is ApiError && error.status == 402 -> message("Verifică funcțiile și limitele abonamentului organizației.")
        error is ApiError -> message(error.explanation)
        else -> message("Nu am putut confirma rezultatul. Verifică datele înainte de a încerca din nou.")
    }
}

internal fun JSONObject.officeStrings(key: String) = optJSONArray(key)?.let { a ->
    List(a.length()) { a.getString(it) }
}.orEmpty()

internal fun WorkspaceFlow.officeOptions(label: String, options: Map<String, String>, initial: String?): () -> String {
    val keys = options.keys.toList()
    val control = peopleChoice(label, options.values.toList(), keys.indexOf(initial).coerceAtLeast(0))
    return { keys[control.selectedItemPosition] }
}

internal fun WorkspaceFlow.officeMoney(label: String, row: JSONObject, field: String, fallback: String = "") =
    decimalField(label, row.moneyValue(field)?.let { BigDecimal.valueOf(it, 2).toPlainString() } ?: fallback)

internal fun EditText.optionalMoney(): Any? = if (clean().isEmpty()) JSONObject.NULL else minor()
internal fun EditText.officeNullable(): Any = clean().ifEmpty { null } ?: JSONObject.NULL
internal fun WorkspaceFlow.officeNote(label: String, value: String = "", limit: Int = 3000) =
    input(label, value, InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE, limit)

internal class VendorOffice(val flow: WorkspaceFlow, val org: JSONObject) {
    val id = org.planId()
    val base = "/vendor-organizations/$id"
    val name = org.getString("displayName")
    private val grants = org.officeStrings("capabilities").toSet()
    fun can(cap: String) = "vendor.$cap" in grants
    fun documentAccess(cap: String) = "document.$cap" in grants
    fun home() = flow.vendorOffice(id)
    fun screen(label: String, back: () -> Unit = ::home) = flow.page(label, back, "Furnizor · $name")
    fun <T> load(call: SarbatoApi.() -> T, done: (T) -> Unit) =
        flow.request(call, { flow.officeFailure(it) }, done)
    fun rows(route: String, done: (List<JSONObject>) -> Unit) {
        load({
            (fetch(base + route) as JSONObject).peopleItems().also { items ->
                require(items.all { it.isNull("vendorOrganizationId") || it.vendorId == id })
            }
        }, done)
    }
    fun get(route: String, done: (JSONObject) -> Unit) {
        load({
            (fetch(base + route) as JSONObject).also {
                require(it.isNull("vendorOrganizationId") || it.vendorId == id)
            }
        }, done)
    }
    fun save(route: String, data: JSONObject? = JSONObject(), row: JSONObject? = null,
             method: String = "POST", keyed: Boolean = method == "POST", done: (Any) -> Unit) {
        val version = row?.recordVersion
        val intent = if (keyed) EventEntryIntent(flow.activity, flow.access.identity.userId,
            "$method$base$route:$version", data ?: JSONObject()) else null
        load({ fetch(base + route, method, data, version, intent?.key()) }) {
            intent?.complete()
            done(it)
        }
    }

    fun dashboard() {
        with(flow) {
            beginPage(name) { organizations() }
            ui.accessHeader({ back() })
            val line = card(name) { organizations() }
            line.background = null
            line.orientation = android.widget.LinearLayout.HORIZONTAL
            line.gravity = android.view.Gravity.CENTER_VERTICAL
            line.setPadding(0, ui.gap(15), 0, ui.gap(19))
            line.getChildAt(0).layoutParams = android.widget.LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(26) }
            line.addView(ui.text("Furnizor", 23, 650).apply {
                background = ui.box(if (ui.dark) 0xff402f42.toInt() else 0xffecdfeb.toInt(), radius = 16)
                minimumHeight = ui.gap(58)
                setPadding(ui.gap(10), ui.gap(5), ui.gap(10), ui.gap(5))
            }, 0, android.widget.LinearLayout.LayoutParams(ui.px(122), -2))
            line.addView(ui.art(R.drawable.chevron).apply {
                rotation = -90f
                setColorFilter(ui.brandColor)
                ui.fitIcon(this, 27, ui.px(27))
            }, ui.px(27), ui.px(27))
            officeRule()
        }
        flow.request(call = {
            val requests = if (can("rfq.read")) (fetch("$base/rfqs") as JSONObject).peopleItems().count {
                val recipient = it.getJSONObject("recipient")
                require(recipient.vendorId == id)
                recipient.optString("status") == "SENT"
            } else null
            val pending = if (can("offer.read")) {
                var count = 0
                var path = "$base/offers"
                val seen = mutableSetOf<String>()
                do {
                    val response = fetch(path) as JSONObject
                    count += response.peopleItems().count { it.optString("status") in setOf("SUBMITTED", "UNDER_REVIEW") }
                    if (response.isNull("nextCursor")) break
                    val cursor = response.planId("nextCursor")
                    check(seen.add(cursor))
                    path = "$base/offers?cursor=$cursor"
                } while (true)
                count
            } else null
            val now = java.time.Instant.now()
            val next = if (can("booking.read")) (fetch("$base/bookings") as JSONObject).peopleItems().filter {
                require(it.vendorId == id)
                it.optString("status") in setOf("PENDING_CONTRACT", "CONFIRMED") &&
                    it.planAt("serviceStartAt")?.isAfter(now) == true
            }.minByOrNull { it.planAt("serviceStartAt")!! } else null
            val agenda = if (can("availability.read")) {
                val upcoming = (fetch("$base/availability") as JSONObject).planItems().filter {
                    require(it.vendorId == id)
                    it.planAt("endAt")?.isAfter(now) == true
                }
                val current = upcoming.filter { it.planAt("startAt")?.isAfter(now) == false }
                fun label(item: JSONObject) = officeAvailability[item.planString("status")] ?: "Rezervat"
                when {
                    current.isNotEmpty() -> "Acum · " + current.map(::label).distinct().joinToString(" · ")
                    upcoming.isNotEmpty() -> upcoming.minBy { it.planAt("startAt")!! }.let { label(it) + " · " + it.planAt("startAt")!!.officeDate() }
                    else -> "Nu ai intervale curente sau viitoare."
                }
            } else ""
            Triple(requests, pending, next to agenda)
        }, failure = { error ->
            if (error is ApiError && error.status in listOf(403, 404)) flow.officeFailure(error)
            else {
                flow.text("Rezumatul zilei nu a putut fi încărcat.")
                flow.button("Încearcă din nou") { home() }
                navigation()
            }
        }) { (requests, pending, calendar) ->
            val (next, agenda) = calendar
            with(flow) {
                add(ui.text("Azi", 51, 770, true).apply {
                    isAccessibilityHeading = true
                    gravity = android.view.Gravity.START
                }, 23)
                if (requests != null) officeLink(if (requests == 1) "O cerere nouă" else "$requests cereri noi", R.drawable.studio_mail) { incoming(true) }
                if (pending != null) officeLink(if (pending == 1) "O ofertă în așteptare" else "$pending oferte în așteptare", R.drawable.reset_clock) { sentOffers() }
                if (can("booking.read")) {
                    text("Următoarea rezervare", true).apply {
                        isAccessibilityHeading = true
                        letterSpacing = .08f
                    }
                    if (next != null) nextBookingRow(next) {
                        officeBooking(next.planId(), false)
                    } else text("Nu ai rezervări viitoare cu dată stabilită.")
                }
                navigation(agenda)
            }
        }
    }

    private fun navigation(agenda: String = "") {
        with(flow) {
            val tabs = officeTabs()
            if (!tabs && can("rfq.read")) card("Cereri primite") { incoming() }
            if (!tabs && can("offer.read")) card("Ofertele mele") { sentOffers() }
            if (!tabs && can("booking.read")) card("Rezervări") { officeBookings() }
            if (can("availability.read")) card("Disponibilitate", agenda) { availability() }
            if (can("services.read")) card("Servicii și pachete") { catalog() }
            if (can("profile.read")) card("Profil public", org.optJSONObject("profile")?.vendorLabel().orEmpty()) { profile() }
            if (!tabs) button("Mai mult", false) { menu() }
        }
    }

    fun menu() {
        with(flow) {
            sectionPage("Meniu furnizor", { this@VendorOffice.home() })
            identityRow("Furnizor · $name")
            if (can("profile.read")) officeLink("Profil public", R.drawable.plan_task_assignee) { this@VendorOffice.profile() }
            if (can("services.read")) officeLink("Servicii", R.drawable.studio_layers) { catalog() }
            if (can("availability.read")) officeLink("Disponibilitate", R.drawable.calendar) { availability() }
            if (can("contract.read")) officeLink("Contracte", R.drawable.contract_sheet) { officeContracts() }
            if (can("booking.read")) officeLink("Plăți directe", R.drawable.workspace_budget) { officeBookings(direct = true) }
            if (can("review.read")) officeLink("Recenzii", R.drawable.vendor_review) { reviews() }
            if (can("subscription.read")) officeLink("Abonamentul organizației", R.drawable.vendor_plan) { officeSubscription() }
            officeLink("Schimbă rolul", R.drawable.workspace_people) { contexts() }
            if (can("organization.read")) officeLink("Datele organizației", R.drawable.workspace_edit) { contactPage() }
            if (can("members.read")) officeLink("Echipa organizației", R.drawable.workspace_people) { officeTeam() }
            if (can("rfq.read")) officeLink("Cereri primite", R.drawable.studio_mail) { incoming() }
            if (can("offer.read")) officeLink("Ofertele mele", R.drawable.studio_layers) { sentOffers() }
            if (can("booking.read")) officeLink("Rezervări", R.drawable.calendar) { officeBookings() }
            button("Schimbă organizația", false) { organizations() }
            button("Spațiile mele", false) { refreshEvents() }
            button("Deconectare", false) { logout() }
        }
    }
}
