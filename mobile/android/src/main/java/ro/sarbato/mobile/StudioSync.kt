package ro.sarbato.mobile

import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject

private val syncLabels = mapOf("hero.names" to "Nume", "hero.date" to "Dată", "hero.venue" to "Loc",
    "schedule.items" to "Program", "locations.items" to "Adrese", "rsvp.deadline" to "Termen de răspuns",
    "accommodation.items" to "Cazare")

// The server supplies the local wall-clock time separately from the UTC timestamp.
private fun JSONObject.syncText(key: String): String {
    val items = optJSONArray(key) ?: return planString(key)?.takeIf { it.isNotBlank() } ?: "—"
    if (items.length() == 0) return "—"
    return (0 until items.length()).joinToString("\n\n") { i ->
        val item = items.optJSONObject(i) ?: return@joinToString items.optString(i,"—")
        val heading = listOfNotNull(item.planString("time"), item.planString("title") ?: item.planString("name"))
            .filter { it.isNotBlank() }.joinToString(" · ")
        val parts = listOfNotNull(heading, item.planString("detail"), item.planString("address"),
            item.planString("city"), item.planString("dressCode")?.let { "Ținută · $it" },
            item.planString("distanceKm")?.let { "$it km" }, item.planString("url"), item.planString("contactPhone"),
            item.planString("groupCode")?.let { "Cod grup · $it" }, item.planString("deadline")?.let { "Termen · $it" })
        parts.filter { it.isNotBlank() }.distinct().joinToString("\n").ifBlank { "Elementul ${i+1}" }
    }
}

internal fun Studio.sync(): Unit = with(flow) {
    if (!canWrite) return@with restricted()
    if (modified || site?.optJSONObject("draft") == null)
        return@with message("Salvează schița înainte de sincronizare.")
    request(call = { fetch("$endpoint/sync-preview") as JSONObject }) { result ->
        sectionPage("Sincronizare", { editor() }, titleSize = 51)
        val changes = result.planItems("differences")
        if (result.planId("draftVersionId") != site.getJSONObject("draft").planId() ||
            changes.any { it.planString("path") !in syncLabels } ||
            changes.distinctBy { it.getString("path") }.size != changes.size) {
            text("Schița s-a schimbat sau conține date pe care această versiune nu le poate sincroniza.")
            button("Reîncarcă invitația") { studio(fromPlan) }
            return@request
        }
        if (changes.isEmpty()) {
            text("Datele invitației sunt la zi.")
            button("Înapoi la invitație") { editor() }
            return@request
        }
        val schedule = changes.any { it.getString("path") == "schedule.items" }
        val warning = if (schedule) "Programul s-a schimbat. Alegerea lui înlocuiește lista completă a momentelor."
            else "Alege datele pe care vrei să le actualizezi în schiță."
        ui.add(ui.text(warning, 30, 650).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            background = ui.box(if (ui.dark) 0xff50351b.toInt() else 0xffffebc9.toInt(),radius=17)
            minimumHeight = ui.gap(114)
            setPadding(ui.gap(22), ui.gap(13), ui.gap(22), ui.gap(13))
            if (schedule) {
                val icon = ui.inlineIcon(R.drawable.login_warning, 58).apply {
                    setTint(if (ui.dark) 0xffffc193.toInt() else 0xffbd3f14.toInt())
                }
                setCompoundDrawablesRelative(icon, null, null, null)
                compoundDrawablePadding = ui.gap(18)
            }
        }, ui.px(460), top = ui.gap(35))
        val options = changes.map { row ->
            val key = row.getString("path")
            val option = check(syncLabels.getValue(key))
            for ((label,field) in listOf("În invitație" to "currentValue","În eveniment" to "sourceValue")) {
                val detail = row.syncText(field)
                val name = ui.text(label, 31, 660).apply { gravity = Gravity.START }
                val value = ui.text(detail, 29, 500)
                val pad = ui.gap(22)
                val space = ui.gap(14)
                val stacked = '\n' in detail || name.paint.measureText(label) + value.paint.measureText(detail) >
                    ui.px(460) - 2 * pad - space
                val line = LinearLayout(activity).apply {
                    background = ui.box(ui.paper, ui.directoryRule, 18)
                    orientation = if (stacked) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
                    gravity = Gravity.CENTER_VERTICAL
                    minimumHeight = ui.gap(111)
                    setPadding(pad, ui.gap(12), pad, ui.gap(12))
                    addView(name, if (stacked) -1 else -2, -2)
                    value.gravity = if (stacked) Gravity.START else Gravity.END
                    addView(value, if (stacked) LinearLayout.LayoutParams(-1, -2).apply {
                        topMargin = ui.gap(6)
                    } else LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = space })
                }
                ui.add(line, ui.px(460), top = ui.gap(13))
            }
            directoryDivider()
            row to option
        }
        peopleStretch()
        val apply = button("Actualizează invitația") {
            val chosen = options.filter { it.second.isChecked }.map { it.first }
            if (chosen.isEmpty()) return@button message("Alege cel puțin un câmp.")
            val list = chosen.joinToString(", ") { syncLabels.getValue(it.getString("path")) }
            confirm("Actualizezi schița?", "$list\nSe creează o versiune nouă. Invitația publicată rămâne neschimbată.",
                "Actualizează") { applySync(result.getString("sourceRevision"),chosen) }
        }
        apply.isEnabled = false
        options.forEach { (_,option) ->
            option.setOnCheckedChangeListener { _,_ -> apply.isEnabled = options.any { it.second.isChecked } }
        }
        button("Mai târziu",false) { editor() }
    }
}

private fun Studio.applySync(revision: String, chosen: List<JSONObject>): Unit = with(flow) {
    val route = "$endpoint/sync-apply"
    val payload = body("sourceRevision" to revision, "paths" to JSONArray(chosen.map { it.getString("path") }))
    val intent = EventEntryIntent(activity, access.identity.userId, route, body("version" to requireNotNull(version), "data" to payload))
    request(call = {
        val expected = draft.getJSONObject("document").studioCopy()
        val sections = expected.planItems("sections")
        for (row in chosen) {
            val section = sections.single { it.getString("id") == row.getString("sectionId") }
            val path = row.getString("path")
            check(section.getString("type") == path.substringBefore('.'))
            section.getJSONObject("content").put(path.substringAfter('.'), row.get("sourceValue"))
        }
        val result = fetch(route,"POST",payload,version,intent.key()) as JSONObject
        val read = fetch(endpoint) as JSONObject
        val saved = read.getJSONObject("draft")
        check(read.planId("workspaceId") == event.id && read.planVersion() == result.planVersion() &&
            saved.planId() == result.getJSONObject("draft").planId() &&
            saved.planId() != site?.getJSONObject("draft")?.planId() &&
            sameStudioValue(expected,saved.getJSONObject("document")) &&
            sameStudioValue(settings,saved.getJSONObject("settings")) &&
            read.optJSONObject("published")?.planId() == site?.optJSONObject("published")?.planId())
        intent.complete()
        read
    },failure = { error ->
        if (error is ApiError && error.status == 403) restricted()
        else confirm("Verifică ultima versiune", "Actualizarea nu a fost confirmată. Reîncarcă invitația înainte de o nouă selecție.",
            "Reîncarcă") { studio(fromPlan) }
    }) { saved -> Studio(flow, models, saved, fromPlan).editor() }
}
