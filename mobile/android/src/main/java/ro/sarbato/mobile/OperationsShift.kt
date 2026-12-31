package ro.sarbato.mobile

import android.text.InputType
import org.json.JSONObject
import java.time.temporal.ChronoUnit

internal fun JSONObject.shiftEligible() = state() in setOf("NOT_STARTED","READY","DELAYED") &&
    isNull("actualStartAt") && isNull("actualEndAt")

internal fun PlanSession.shiftDay(plan: String, rows: List<JSONObject>, localZone: java.time.ZoneId, selected: String? = null) {
    if (!requireAccess("wedding_day.write")) return
    val eligible = rows.filter { it.shiftEligible() }
        .sortedBy { it.planAt("plannedStartAt") }
    if (eligible.isEmpty()) return flow.message("Nu mai sunt momente de decalat.")
    fun select(index: Int) {
        val start = eligible[index]
        with(flow) {
            sectionPage("Decalează programul", { schedule(plan) })
            text(start.getString("title"), true)
            text(requireNotNull(start.planAt("plannedStartAt")).dayTime(localZone) + " · $localZone")
            val field = input("Întârziere în minute", "15", InputType.TYPE_CLASS_NUMBER, 4)
            val rest = check("Include toate momentele următoare care nu au început")
            if (index == eligible.lastIndex) {
                rest.visibility = android.view.View.GONE
                text("Doar acest moment mai poate fi decalat.")
            } else text("Alte momente eligibile · ${eligible.lastIndex - index}")
            text("Orele se salvează separat pentru fiecare moment. Dacă apare o eroare, se păstrează schimbările deja confirmate.")
            peopleStretch()
            button("Verifică orele") {
                val minutes = field.clean().toLongOrNull()
                if (minutes == null || minutes !in 1L..1440L) {
                    field.error = "Introdu între 1 și 1440 de minute."
                    return@button
                }
                val items = if (rest.isChecked) eligible.drop(index) else listOf(start)
                val changes = items.map { item ->
                    val before = requireNotNull(item.planAt("plannedStartAt"))
                    val after = before.plus(minutes, ChronoUnit.MINUTES)
                    val data = body("plannedStartAt" to after.toString())
                    item.planAt("plannedEndAt")?.let { data.put("plannedEndAt", it.plus(minutes, ChronoUnit.MINUTES).toString()) }
                    item to data
                }
                sectionPage("Ore propuse", { schedule(plan) })
                text(if (changes.size == 1) "Doar acest moment" else "Momente decalate · ${changes.size}",true)
                val moving = items.map { it.planId() }.toSet()
                val fixed = rows.filter { row -> row.state() !in setOf("CANCELLED","SKIPPED") &&
                    row.planId() !in moving }
                directoryDivider()
                changes.forEach { (item, proposed) ->
                    val visibility = if (item.optBoolean("isGuestVisible")) "\nVizibil participanților" else ""
                    val before = requireNotNull(item.planAt("plannedStartAt"))
                    val from = requireNotNull(proposed.planAt("plannedStartAt"))
                    val until = proposed.planAt("plannedEndAt") ?: from
                    val times = buildString {
                        append(before.dayTime(localZone)).append(" → ").append(from.dayTime(localZone))
                        if (until != from) append("\nSfârșit · ").append(until.dayTime(localZone))
                        append(visibility)
                    }
                    val clock = ui.inlineIcon(R.drawable.reset_clock, 32).apply { setTint(ui.brandColor) }
                    val indent = clock.bounds.width() + ui.gap(14)
                    add(ui.text(item.getString("title"), 26, 680, true).apply {
                        gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
                        setCompoundDrawablesRelative(clock, null, null, null)
                        compoundDrawablePadding = ui.gap(14)
                    }, 16)
                    add(ui.text(times, 21).apply {
                        gravity = android.view.Gravity.START
                        setPaddingRelative(indent, 0, 0, ui.gap(12))
                    }, 6)
                    val conflicts = fixed.filter { entry ->
                        val startAt = requireNotNull(entry.planAt("plannedStartAt"))
                        val endAt = entry.planAt("plannedEndAt") ?: startAt
                        startAt == from || startAt < until && endAt > from
                    }
                    if (conflicts.isNotEmpty()) text("Posibilă suprapunere · " +
                        conflicts.joinToString(", ") { it.getString("title") })
                    directoryDivider()
                }
                peopleStretch()
                text("Verifică eventualele suprapuneri. Nu se trimite un anunț.")
                button("Actualizează") {
                    confirm("Decalezi programul?", "Momente selectate · ${changes.size}\nÎntârziere · $minutes minute", "Confirmă") {
                        val base = path("")
                        var verified = 0
                        request(call = {
                            fun live() = readDayPlan(base,workspaceId,plan).also {
                                require(it.editableDay() && it.dayZone(zone) == localZone)
                            }.planItems("runOfShow").associateBy { it.planId() }
                            val snapshot = live()
                            // A new or moved neighbouring item invalidates the overlap preview.
                            require(snapshot.size == rows.size && rows.all { old ->
                                snapshot[old.planId()]?.planVersion() == old.planVersion()
                            })
                            require(changes.all { (item, _) ->
                                val latest = snapshot[item.planId()]
                                latest != null && latest.shiftEligible() && latest.planVersion() == item.planVersion()
                            })
                            for ((item, payload) in changes) {
                                if (verified > 0) require((fetch(base + DAY_PLANS) as JSONObject).planItems().any {
                                    it.planId("workspaceId") == workspaceId && it.planId() == plan && it.editableDay()
                                })
                                val response = fetch("$base/event-day/run-of-show/items/${item.planId()}",
                                    "PATCH", payload, item.planVersion()) as JSONObject
                                require(response.planString("workspaceId") == workspaceId && response.planId() == item.planId() && response.planString("planId") == plan &&
                                    response.planVersion() == item.planVersion() + 1 &&
                                    response.planAt("plannedStartAt") == payload.planAt("plannedStartAt") &&
                                    response.planAt("plannedEndAt") == payload.planAt("plannedEndAt"))
                                verified++
                            }
                            val saved = live()
                            require(changes.all { (row, data) ->
                                val item = saved[row.planId()]
                                item != null && item.planAt("plannedStartAt") == data.planAt("plannedStartAt") &&
                                    item.planAt("plannedEndAt") == data.planAt("plannedEndAt")
                            })
                        }, failure = { error ->
                            if (error is ApiError && error.status == 403) restricted()
                            else {
                                sectionPage("Verifică programul", { schedule(plan) })
                                text("Actualizări confirmate de serviciu · $verified din ${changes.size}. Verifică orele curente înainte de o nouă modificare.")
                                button("Reîncarcă programul") { schedule(plan) }
                            }
                        }) { schedule(plan) }
                    }
                }
            }
        }
    }
    if (selected == null) choose("Începând cu",eligible.map {
        requireNotNull(it.planAt("plannedStartAt")).dayTime(localZone) + " · " + it.getString("title")
    },::select)
    else {
        val index = eligible.indexOfFirst { it.planId() == selected }
        if (index < 0) schedule(plan) else select(index)
    }
}
