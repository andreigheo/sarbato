package ro.sarbato.mobile

import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

internal fun Studio.variants(): Unit = with(flow) {
    request(call = { (fetch("$endpoint/variants") as JSONObject).planItems() }) { items ->
        page("Variante", { editor() }, "Alege secțiunile afișate pentru fiecare grup de destinatari.")
        if (canWrite && !modified) button("Creează o variantă") { variantForm(null) }
        if (items.isEmpty()) text("Toți destinatarii folosesc invitația principală.")
        for (item in items) {
            val active = item.optString("status") == "active"
            val state = when {
                !active -> "Arhivată"
                item.optJSONObject("published") == null -> "Schiță"
                else -> "Publicată"
            }
            card(item.getString("name"), "$state · ${item.getInt("assignedRecipients")} destinatari")
            val revision = item.optJSONObject("draft") ?: item.optJSONObject("published")
            if (active && revision != null) {
                button("Vezi „${item.getString("name")}” pe schița curentă", false) {
                    preview(draft.forAudience(revision.optJSONObject("overrides")), { variants() })
                }
            }
            if (canWrite && active && !modified) {
                button("Editează " + item.getString("name"), false) { variantForm(item) }
                if (item.getInt("assignedRecipients") == 0) button("Arhivează",false) {
                    confirm("Arhivezi varianta?",item.getString("name"),"Arhivează") {
                        request(call = { fetch("$endpoint/variants/${item.planId()}","DELETE",version = item.planVersion()) }) { variants() }
                    }
                }
            }
        }
        if (modified) text("Salvează invitația înainte de a edita variantele.")
    }
}

private fun Studio.variantForm(item: JSONObject?): Unit = with(flow) {
    page(item?.getString("name") ?: "Variantă nouă", { variants() }, "Modificările rămân în schiță până la publicare.")
    val name = input("Nume",item?.getString("name").orEmpty(),limit = 120)
    val code = if (item == null) input("Cod cu litere mici, cifre și cratime",limit = 80) else null
    val overrides = (item?.optJSONObject("draft") ?: item?.optJSONObject("published"))
        ?.getJSONObject("overrides")?.studioCopy() ?: JSONObject()
    val changes = overrides.optJSONObject("document")?.takeIf { it.has("sections") }?.planItems("sections").orEmpty()
        .associateBy { it.getString("id") }.toMutableMap()
    val inputs = draft.getJSONObject("document").planItems("sections").associate { section ->
        val id = section.getString("id")
        val change = changes[id]
        val title = section.planString("title") ?: id
        val show = check("Afișează · $title", change?.optBoolean("visible",section.optBoolean("visible",true)) ?: section.optBoolean("visible",true))
        val label = input("Titlu pentru această variantă",change?.planString("title").orEmpty(),limit = 240)
        id to {
            val update = changes[id] ?: body("id" to id)
            if (show.isChecked == section.optBoolean("visible",true)) update.remove("visible") else update.put("visible",show.isChecked)
            if (label.text.isBlank()) update.remove("title") else update.put("title",label.text.trim().toString())
            if (update.length() > 1) changes[id] = update else changes.remove(id)
        }
    }
    val keys = mutableMapOf<String,String>()
    button("Salvează varianta") {
        if (name.text.isBlank()) return@button message("Completează numele.")
        if (code != null && !code.text.matches(Regex("[a-z0-9]+(-[a-z0-9]+)*"))) return@button message("Verifică formatul codului.")
        inputs.values.forEach { it() }
        overrides.put("document",body("sections" to JSONArray(changes.values.toList())))
        val data = body("name" to name.text.trim().toString(),"overrides" to overrides)
        if (code != null) data.put("code",code.text.toString())
        val key = keys.getOrPut(data.toString()) { UUID.randomUUID().toString() }
        request(call = {
            if (item == null) fetch("$endpoint/variants","POST",data,key = key)
            else fetch("$endpoint/variants/${item.planId()}/draft","PUT",data,item.planVersion())
        }) { variants() }
    }
}
