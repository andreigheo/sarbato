package ro.sarbato.mobile

import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

internal fun JSONArray.maxOrnamentZ() = (0 until length()).maxOfOrNull {
    optJSONObject(it)?.optInt("zIndex", it + 1)?.coerceIn(0, 60) ?: 0
} ?: 0

internal fun JSONObject.revealOrnament(device: String) {
    put("hidden", false)
    val visible = optJSONArray("visibleOn") ?: return
    if (visible.length() > 0 && (0 until visible.length()).none { visible.optString(it) == device }) visible.put(device)
}

/**
 * The web renderer uses source order to break ties. Keep every other layer's
 * effective z-index, including layers whose index was only implicit.
 */
internal fun JSONArray.moveOrnament(layer: JSONObject, position: Int) {
    if (layer.optBoolean("locked")) return
    val ordered = orderedLayers().asReversed().toMutableList()
    val was = ordered.indexOf(layer)
    if (was < 0 || position !in ordered.indices || was == position) return
    val slots = (0 until length()).filter { optJSONObject(it)?.planString("id") != null }
    val levels = slots.associate { slot ->
        val entry = getJSONObject(slot)
        entry to entry.optInt("zIndex", slot + 1).coerceIn(0, 60)
    }
    val destination = levels.getValue(ordered[position])
    ordered.removeAt(was)
    ordered.add(position, layer)
    ordered.asReversed().forEachIndexed { index, entry ->
        val slot = slots[index]
        val z = if (entry === layer) destination else levels.getValue(entry)
        if (entry.optInt("zIndex", slot + 1) != z) entry.put("zIndex", z)
        put(slot, entry)
    }
}

private data class TextLayer(val key: String, val label: String, val text: String)

private fun JSONObject.textLayerEntries(): List<TextLayer> = buildList {
    fun read(row: JSONObject, index: Int?) {
        val fields = if (index == null) listOf("eyebrow", "names", "title", "date", "hour", "venue", "subtitle",
            "body", "details", "text", "message", "description", "quote", "name", "phone", "deadline",
            "ornament", "label", "caption", "buttonLabel")
        else listOf("time", "title", "name", "address", "question", "answer", "caption", "detail")
        for (field in fields) {
            val value = row.planString(field) ?: continue
            val key = if (index == null) field else "items.$index.$field"
            val label = when (field) {
                "names" -> "Nume"
                "message" -> "Mesaj"
                "description" -> "Descriere"
                else -> studioFields[field] ?: "Text"
            }
            add(TextLayer(key, if (index == null) label else "${index+1} · $label", value))
        }
    }
    read(this@textLayerEntries, null)
    val items = optJSONArray("items") ?: return@buildList
    for (i in 0 until items.length()) items.optJSONObject(i)?.let { read(it, i) }
}

internal fun Studio.textLayerPanel(content: JSONObject, device: String, refresh: () -> Unit,
                                   mutate: (() -> Unit) -> Unit): Unit = with(flow) {
    val entries = content.textLayerEntries().sortedByDescending { content.textFormat(it.key, device).optInt("zIndex", 10) }
    if (entries.isEmpty()) return@with
    text("Texte · ${entries.size}", true)
    fun style(key: String, scope: String) = content.studioObject("textStyles").studioObject(key).studioObject(scope)
    fun groupId(entry: TextLayer) = content.textFormat(entry.key, device).planString("groupId")
    val groups = entries.mapNotNull { groupId(it) }.distinct()
    if (entries.size > 1) button("Grupează texte", false) {
        sectionPage("Grupează texte", refresh)
        text("Gruparea se salvează pentru toate ecranele. Textul și poziția fiecărui element se păstrează.")
        val choices = entries.associateWith { entry ->
            val toggle = check("${entry.label} · ${entry.text.take(60)}")
            toggle.isEnabled = groupId(entry) == null && !content.textFormat(entry.key, device).optBoolean("locked")
            toggle
        }
        button("Creează grupul") create@{
            val keys = choices.filterValues { it.isChecked }.keys
            if (keys.size < 2) return@create message("Alege cel puțin două texte fără grup și deblocate.")
            val id = "text-group-" + UUID.randomUUID()
            mutate { keys.forEach { style(it.key, "all").put("groupId", id) } }
            refresh()
        }
    }
    for (entry in entries) {
        val current = content.textFormat(entry.key, device)
        val locked = current.optBoolean("locked")
        val hidden = current.optBoolean("hidden")
        val rank = current.optInt("zIndex", 10).coerceIn(0,60)
        val group = groupId(entry)
        val state = listOfNotNull("Strat $rank", if (hidden) "Ascuns" else "Vizibil", if (locked) "Blocat" else null,
            group?.let { "Grupul ${groups.indexOf(it) + 1}" }).joinToString(" · ")
        card(entry.label, "$state\n${entry.text.take(100)}")
        val row = LinearLayout(activity)
        fun action(icon: String, label: String, enabled: Boolean, key: String, value: Any) {
            val toggle = ui.action(icon, false) {
                mutate { style(entry.key, device).put(key, value) }
                refresh()
            }
            ui.glyph(toggle, 25)
            toggle.contentDescription = "$label · ${entry.label}"
            toggle.isEnabled = enabled
            toggle.alpha = if (enabled) 1f else .4f
            row.addView(toggle, LinearLayout.LayoutParams(0,-2,1f).apply {
                if (row.childCount > 0) marginStart = ui.px(7)
            })
        }
        action(if (hidden) "○" else "●", if (hidden) "Arată textul" else "Ascunde textul", true, "hidden", !hidden)
        action(if (locked) "🔒" else "🔓", if (locked) "Deblochează textul" else "Blochează textul", true, "locked", !locked)
        action("↑", "Mută textul înainte", !locked && rank < 60, "zIndex", rank + 1)
        action("↓", "Mută textul înapoi", !locked && rank > 0, "zIndex", rank - 1)
        add(row, 6)
        if (group != null && entries.first { groupId(it) == group } == entry) {
            val members = entries.filter { groupId(it) == group }
            val groupNumber = groups.indexOf(group) + 1
            button("Ajustează grupul $groupNumber", false) {
                sectionPage("Grupul $groupNumber", refresh)
                for (member in members) text("${member.label} · ${member.text.take(60)}")
                val active = members.map { content.textFormat(it.key, device) }
                val allLocked = active.all { it.optBoolean("locked") }
                val allHidden = active.all { it.optBoolean("hidden") }
                fun change(property: String, value: Boolean) {
                    mutate { members.forEach { style(it.key, device).put(property, value) } }
                    refresh()
                }
                button(if (allLocked) "Deblochează grupul" else "Blochează grupul", false) { change("locked", !allLocked) }
                button(if (allHidden) "Arată grupul" else "Ascunde grupul", false) { change("hidden", !allHidden) }
                button("Separă textele", false) {
                    confirm("Separi grupul?", "Textele rămân pe pozițiile actuale.", "Separă") {
                        mutate {
                            for (member in members) {
                                val scopes = content.studioObject("textStyles").studioObject(member.key)
                                for (scope in listOf("all", "mobile", "tablet", "desktop")) {
                                    val data = scopes.optJSONObject(scope) ?: continue
                                    if (data.planString("groupId") == group) data.remove("groupId")
                                }
                            }
                        }
                        refresh()
                    }
                }
            }
        }
    }
}
