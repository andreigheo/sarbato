package ro.sarbato.mobile

import org.json.JSONObject

/** Match invitation-resolution.ts: merge objects recursively, replace arrays as units. */
private fun JSONObject.mergeFields(changes: JSONObject?) {
    if (changes == null) return
    for (key in changes.keys()) {
        val existing = optJSONObject(key)
        val next = changes.optJSONObject(key)
        if (existing != null && next != null) existing.mergeFields(next)
        else put(key, changes.get(key))
    }
}

internal fun JSONObject.forAudience(overrides: JSONObject?): JSONObject {
    val result = studioCopy()
    val edits = overrides?.optJSONObject("document")?.optJSONArray("sections")
    if (edits != null) {
        val byId = List(edits.length()) { edits.getJSONObject(it) }.associateBy { it.getString("id") }
        for (row in result.getJSONObject("document").planItems("sections")) {
            val change = byId[row.getString("id")] ?: continue
            for (key in listOf("visible", "title")) if (change.has(key)) row.put(key,change.get(key))
            row.getJSONObject("content").mergeFields(change.optJSONObject("content"))
        }
    }
    result.getJSONObject("settings").mergeFields(overrides?.optJSONObject("settings"))
    return result
}

internal fun Studio.audience(cursor: String? = null, back: () -> Unit = { editor() }): Unit = with(flow) {
    if ("invitation.manage_recipients" !in event.capabilities) return@with restricted()
    val root = path("/invitation-recipients")
    request(call = {
        val rows = fetch(root.distributionCursor(cursor)) as JSONObject
        val variants = (fetch("$endpoint/variants") as JSONObject).planItems()
            .filter { it.planId("workspaceId") == event.id && it.optString("status") == "active" }
            .associateBy { it.planId() }
        rows to variants
    }) { (rows, variants) ->
        page("Previzualizare pentru grup", back, event.title)
        text("Vezi schița curentă cu varianta destinatarului. Nu se deschide linkul și nu se înregistrează un răspuns.")
        val recipients = rows.planItems().filter { it.planId("invitationSiteId") == site?.planId() }
        if (recipients.isEmpty()) text("Nu există destinatari pe această pagină.")
        for (recipient in recipients) {
            val label = recipient.planString("householdName") ?: recipient.planString("guestName") ?: "Destinatar"
            val id = recipient.planString("invitationVariantId")
            val variant = variants[id]
            val revision = variant?.optJSONObject("draft") ?: variant?.optJSONObject("published")
            if (id != null && revision == null) {
                card(label,"Varianta atribuită nu este disponibilă.")
                continue
            }
            val name = variant?.getString("name") ?: "Invitația principală"
            card(label, name) {
                val snapshot = draft.forAudience(revision?.optJSONObject("overrides"))
                preview(snapshot, { audience(cursor,back) }, recipientLabel = label)
            }
        }
        rows.planString("nextCursor")?.let { next -> button("Pagina următoare") { audience(next,back) } }
        if (cursor != null) button("Prima pagină",false) { audience(null,back) }
    }
}
