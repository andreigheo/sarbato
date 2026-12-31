package ro.sarbato.mobile

import android.net.Uri
import android.widget.EditText
import org.json.JSONObject
import java.net.URI

internal fun WorkspaceFlow.officeCurrency(field: EditText): String? {
    val value = field.clean().uppercase()
    if (value.matches(Regex("[A-Z]{3}"))) return value
    activity.editError(field, "Introdu codul monedei din trei litere, de exemplu RON.")
    return null
}

internal fun validProfileImage(value: String): Boolean {
    if (value.matches(Regex("/api/v1/marketplace/portfolio-assets/[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"))) return true
    val uri = runCatching { URI(value) }.getOrNull() ?: return false
    return uri.scheme?.lowercase() in setOf("https", "http") && !uri.host.isNullOrBlank() && uri.userInfo == null
}

internal fun JSONObject.packageDetails(): String = listOfNotNull(
    vendorPrice("basePriceMinor"), planString("description"),
    officeStrings("includedItems").takeIf { it.isNotEmpty() }?.joinToString(", ", prefix = "Inclus · "),
    officeStrings("excludedItems").takeIf { it.isNotEmpty() }?.joinToString(", ", prefix = "Exclus · "),
    moneyValue("durationMinutes")?.let { "Durată · $it minute" },
    moneyValue("guestLimit")?.let { "Cel mult $it participanți" }
).joinToString("\n")

private class ProfileData(val row: JSONObject, val services: List<JSONObject>,
                          val packages: List<JSONObject>, val photos: List<JSONObject>)

// Published previews use the marketplace response, never a customer's workspace.
internal fun VendorOffice.profilePreview(current: JSONObject, published: Boolean) {
    load({
        val data = if (published) {
            val row = fetch("/marketplace/vendors/" + Uri.encode(current.getString("slug"))) as JSONObject
            check(row.planString("publicationStatus") == "PUBLISHED")
            ProfileData(row, row.planItems("services"), row.planItems("packages"), row.planItems("portfolio"))
        } else {
            val row = fetch("$base/profile") as JSONObject
            val services = if (can("services.read")) (fetch("$base/services") as JSONObject).planItems() else emptyList()
            val packages = services.flatMap { it.planItems("packages") }.filter { it.optBoolean("active") }
            val images = if (documentAccess("read")) (fetch("$base/portfolio-assets") as JSONObject).planItems()
                .filter { it.optBoolean("published") && it.assetReady() } else emptyList()
            ProfileData(row, services.filter { it.optBoolean("active") }, packages.sortedBy { it.optInt("position") }, images)
        }
        check(data.row.vendorId == id && data.row.planId() == current.planId())
        check((data.services + data.packages + data.photos).all { it.vendorId == id })
        data
    }) { data ->
        with(flow) {
            val row = data.row
            screen(if (published) "Profil în catalog" else "Previzualizare profil") { profile() }
            if (!published) text("Previzualizare privată a datelor salvate. Imaginile publice se încarcă după publicarea profilului.")
            if (published) row.vendorCover()?.let {
                ui.add(vendorPicture(row.vendorLabel(), it), ui.gap(450), ui.gap(255), ui.px(16))
            }
            card(row.vendorLabel(), row.getString("shortDescription"))
            text(row.officeStrings("categories").mapNotNull { key ->
                if (key == "OTHER") row.planString("customCategoryLabel") ?: vendorCategories[key] else vendorCategories[key]
            }.joinToString(" · "), true)
            text(row.getString("description"))
            text("Limbi · " + row.officeStrings("languages").joinToString(", "))
            row.moneyValue("yearsExperience")?.let { text("Experiență · $it ani") }
            row.planString("responseTimeLabel")?.let { text("Timp de răspuns · $it") }
            when (row.planString("pricingVisibility")) {
                "REQUEST_QUOTE" -> text("Preț la cerere", true)
                "STARTING_FROM", "RANGE" -> if (!row.isNull("startingPriceMinor"))
                    text("De la " + row.vendorPrice("startingPriceMinor"), true)
            }
            row.planString("publicEmail")?.let { text("Email · $it") }
            row.planString("publicPhone")?.let { text("Telefon · $it") }
            if (data.services.isNotEmpty()) text("Servicii", true)
            for (service in data.services) card(service.operationName,
                service.vendorPrice("startingPriceMinor") + "\n" + service.getString("description"))
            if (data.packages.isNotEmpty()) text("Pachete", true)
            for (item in data.packages) card(item.operationName, item.packageDetails())
            if (data.photos.isNotEmpty()) text("Portofoliu", true)
            for (photo in data.photos) {
                val url = photo.planString("url")
                val alt = photo.getString("altText")
                if (published && url == "/api/v1/marketplace/portfolio-assets/" + photo.planId("artifactId"))
                    ui.add(vendorPicture(alt, url), ui.gap(444), ui.gap(245), ui.px(16))
                card(photo.getString("title"), alt)
            }
            button("Înapoi la profil", false) { profile() }
        }
    }
}
