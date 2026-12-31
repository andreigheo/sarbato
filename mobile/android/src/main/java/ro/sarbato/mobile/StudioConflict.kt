package ro.sarbato.mobile

import org.json.JSONArray
import org.json.JSONObject

/** Rebase only explicit choices. Never copy the local publication policy or remove remote sections. */
internal fun Studio.reconcile(local: JSONObject, back: () -> Unit, selected: Set<String> = emptySet(),
                              includeDesign: Boolean = false, includeOrder: Boolean = false): Unit = with(flow) {
    if (!canWrite) return@with restricted()
    val remote = sections.planSections()
    val incoming = local.getJSONObject("document").getJSONArray("sections").planSections()
    val byId = remote.associateBy { it.getString("id") }
    val changed = incoming.filter { !sameStudioValue(it, byId[it.getString("id")]) }
    page("Combină schițele", back, event.title)
    text("Pornim de la versiunea de pe server. Alege ce preiei din copia locală. Secțiunile noi se adaugă la sfârșit.")
    val options = changed.associate { row ->
        val id = row.getString("id")
        val existing = byId[id]
        val title = row.planString("title") ?: "Secțiunea ${incoming.indexOf(row)+1}"
        val label = if (existing == null) "Adaugă „$title”" else
            "Înlocuiește „${existing.planString("title") ?: title}” cu „$title”"
        id to check(label, id in selected)
    }
    val style = if (!sameStudioValue(local.getJSONObject("settings"), settings))
        check("Preia toate setările de design din copia locală", includeDesign) else null
    val order = incoming.map { it.getString("id") }
    val sharedOrder = remote.map { it.getString("id") }.filter { it in order }
    val reorder = if (sharedOrder != order.filter { it in byId } || incoming.any { it.getString("id") !in byId })
        check("Preia ordinea locală pentru secțiunile comune și cele adăugate", includeOrder) else null
    if (remote.any { it.getString("id") !in order })
        text("Secțiunile existente doar pe server rămân pe pozițiile lor. Le poți elimina ulterior din editor.")
    if (style == null && changed.isEmpty() && reorder == null) {
        text("Secțiunile locale și designul sunt deja pe server.")
        return@with
    }
    button("Verifică rezultatul") {
        val ids = options.filterValues { it.isChecked }.keys
        val copyStyle = style?.isChecked == true
        val copyOrder = reorder?.isChecked == true
        if (ids.isEmpty() && !copyStyle && !copyOrder) return@button message("Alege o modificare.")
        val replacements = changed.filter { it.getString("id") in ids }.associateBy { it.getString("id") }
        val combined = remote.map { replacements[it.getString("id")] ?: it } + replacements.filterKeys { it !in byId }.values
        val merged = if (!copyOrder) combined else {
            val indexes = order.withIndex().associate { it.value to it.index }
            val chosen = combined.filter { it.getString("id") in indexes }
                .sortedBy { indexes.getValue(it.getString("id")) }.iterator()
            combined.map { if (it.getString("id") in indexes) chosen.next() else it }
        }
        if (ids.isEmpty() && !copyStyle && merged == remote)
            return@button message("Ordinea este deja aceeași. Alege și secțiunile noi pe care vrei să le adaugi.")
        if (merged.size > 50) return@button message("Poți păstra cel mult 50 de secțiuni.")
        val proposal = draft.studioCopy()
        proposal.getJSONObject("document").put("sections", JSONArray(merged))
        if (copyStyle) proposal.put("settings", local.getJSONObject("settings").studioCopy())
        page("Rezultatul selecției", { reconcile(local, back, ids, copyStyle, copyOrder) }, event.title)
        text("Copia locală va fi înlocuită cu această selecție. Salvarea pe server și publicarea se fac separat.")
        button("Continuă în editor") {
            confirm("Înlocuiești copia locală?", "Modificările nebifate nu vor fi păstrate.", "Continuă") {
                edit {
                    draft.put("document", proposal.getJSONObject("document"))
                    draft.put("settings", proposal.getJSONObject("settings"))
                }
                editor()
            }
        }
        ui.invitationDocument(proposal, ui.px(444), this@reconcile)
    }
}

private fun JSONArray.planSections() = List(length()) { getJSONObject(it) }

// JSON objects can be returned with reordered keys. Array order still defines the layout.
internal fun sameStudioValue(left: Any?, right: Any?): Boolean = when {
    left === right -> true
    left == null || right == null -> false
    left is JSONObject && right is JSONObject ->
        left.length() == right.length() && left.keys().asSequence().all { key ->
            right.has(key) && sameStudioValue(left.get(key), right.get(key))
        }
    left is JSONArray && right is JSONArray ->
        left.length() == right.length() && (0 until left.length()).all { sameStudioValue(left.get(it), right.get(it)) }
    left is Number && right is Number -> left.toString().toBigDecimal().compareTo(right.toString().toBigDecimal()) == 0
    else -> left == right
}
