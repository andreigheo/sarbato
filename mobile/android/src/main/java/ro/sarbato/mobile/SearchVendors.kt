package ro.sarbato.mobile

import org.json.JSONException
import org.json.JSONObject
import java.io.IOException

internal data class SearchVendor(val subtitle: String, val cover: VendorCover?)

private val vendorSearchPath = Regex("/marketplace/[a-z0-9]+(?:-[a-z0-9]+)*")

/** Enrich only the vendor results authorized by the current workspace search.
 * A missing entry leaves the original category and initials intact. */
internal fun SarbatoApi.searchVendors(rows: List<JSONObject>): Map<String, SearchVendor> {
    // Both endpoints cap a page at 50. Never expand one search into multiple catalog requests.
    if (rows.isEmpty() || rows.size > 50) return emptyMap()
    val candidates = rows.groupBy { it.vendorSearchId("vendor") }.mapNotNull { (id, matches) ->
        val row = matches.singleOrNull() ?: return@mapNotNull null
        val href = row.planString("href") ?: return@mapNotNull null
        if (id == null || row.planString("title") == null ||
            href.removePrefix("/marketplace/").length !in 3..120 ||
            !vendorSearchPath.matches(href)) return@mapNotNull null
        id to row
    }.toMap()
    if (candidates.isEmpty()) return emptyMap()
    val profiles = try {
        // A date filter would drop published vendors whose availability is unknown.
        publicVendors(candidates.keys.toList(), null)
    } catch (error: IOException) {
        if (error is ApiError && error.status in setOf(401, 403, 423)) throw error
        return emptyMap()
    } catch (_: JSONException) {
        return emptyMap()
    } catch (_: IllegalArgumentException) {
        return emptyMap()
    } catch (_: ClassCastException) {
        return emptyMap()
    }
    val byOrganization = profiles.groupBy { it.planString("vendorOrganizationId") }
    return buildMap {
        for ((id, row) in candidates) {
            val profile = byOrganization[id]?.singleOrNull() ?: continue
            val slug = profile.planString("slug") ?: continue
            if (profile.planString("publicationStatus") != "PUBLISHED" ||
                row.planString("href") != "/marketplace/$slug" ||
                row.planString("title") != profile.planString("headline")) continue
            val regions = profile.optJSONArray("serviceRegions") ?: continue
            if ((0 until regions.length()).any {
                    regions.optJSONObject(it)?.planString("vendorOrganizationId") != id
                }) continue
            put(id, SearchVendor(profile.vendorSubtitle(), profile.vendorCover()))
        }
    }
}
