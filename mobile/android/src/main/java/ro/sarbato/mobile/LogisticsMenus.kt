package ro.sarbato.mobile

import android.net.Uri
import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONObject

internal data class MenuOverview(val menus: List<JSONObject>, val choices: List<JSONObject>,
                                 val missing: Int, val openIssues: Int?, val confirmed: Map<String,String>?,
                                 val reported: Map<String, Set<String>>)

private fun SarbatoApi.menuOverview(base: String, workspace: String, grants: Set<String>): MenuOverview {
    val menus = (fetch("$base/menus") as JSONObject).peopleItems()
    require(menus.all { it.planId("workspaceId") == workspace })
    fun pages(route: String, consume: (JSONObject,Boolean) -> Unit) {
        val seen = mutableSetOf<String>()
        var cursor: String? = null
        do {
            val suffix = cursor?.let { (if ('?' in route) "&" else "?") + "cursor=" + Uri.encode(it) }.orEmpty()
            val result = fetch(base + route + suffix) as JSONObject
            consume(result,cursor == null)
            cursor = result.planString("nextCursor")
            check(cursor == null || seen.add(cursor))
        } while (cursor != null)
    }
    val selections = mutableListOf<JSONObject>()
    var missing = 0
    pages("/guest-menu-selections") { page, first ->
        if (first) missing = page.getInt("missingMenus")
        selections.addAll(page.peopleItems())
    }
    require(selections.distinctBy { it.planId("guestId") }.size == selections.size)
    val reported = mutableMapOf<String, MutableSet<String>>()
    val issues = if ("menu.read_allergies" in grants) {
        var count = 0
        pages("/allergy-issues") { page,_ ->
            for (issue in page.peopleItems()) {
                if (issue.planString("status") in setOf("unreviewed","reviewing")) count++
                reported.getOrPut(issue.planId("guestId")) { linkedSetOf() }.add(issue.getString("allergy"))
            }
        }
        count
    } else null
    val confirmed = if ("rsvp.read" in grants) {
        val names = linkedMapOf<String,String>()
        pages("/rsvp-dashboard?limit=50") { page,_ ->
            for (household in page.peopleItems()) for (member in household.peopleItems("members"))
                if (member.peopleItems("responses").any { it.optString("attendance") == "confirmed" })
                    names[member.planId("guestId")] = member.getString("name")
        }
        names
    } else null
    return MenuOverview(menus,selections,missing,issues,confirmed,reported)
}

internal fun WorkspaceFlow.logisticsMenus() {
    if (!hasEvent || "menu.read" !in event.capabilities) return restricted()
    request(call = { menuOverview(path(""),event.id,event.capabilities) }) { data -> menuPage(data) }
}

private fun WorkspaceFlow.menuPage(data: MenuOverview, offset: Int = 0) {
    val canWrite = peopleCan("menu.write")
    val canAssign = canWrite && "guest.read" in event.capabilities
    val choices = data.choices
    val confirmed = data.confirmed
    val counts = choices.groupingBy { it.planId("menuId") }.eachCount()
    val shown = data.menus.drop(offset).take(4)
    sectionPage("Meniuri", { if (offset > 0) menuPage(data) else logistics() },
        edit = if (canWrite) ({ menuForm() }) else null)
    val summary = confirmed?.size?.let { when (it) {
        1 -> "O persoană confirmată"
        in 2..19 -> "$it persoane confirmate"
        0 -> "Nicio persoană confirmată"
        else -> if (it % 100 in 1..19) "$it persoane confirmate" else "$it de persoane confirmate"
    } } ?: "${choices.size} selecții"
    ui.add(ui.text(summary,37,750,true).apply { gravity = Gravity.START },ui.px(444),top=ui.gap(19))
    ui.add(ui.text(event.title,20,540).apply { gravity = Gravity.START },ui.px(444),top=ui.gap(5))
    ui.add(ui.text("Selecții · ${choices.size}   Confirmări fără meniu · ${data.missing}",20,520).apply {
        gravity = Gravity.START
    },ui.px(444),top=ui.gap(4))
    if (canAssign) pairedActions("Adaugă meniu", { menuForm() },
        "Repartizează meniuri", { assignMenus(data) })
    else if (canWrite) button("Adaugă meniu", false) { menuForm() }
    if (shown.isEmpty()) text("Nu ai încă meniuri.")
    for (menu in shown) {
        val name = menu.operationName
        val count = counts[menu.planId()] ?: 0
        val state = when (menu.planString("status")) {
            "active" -> when (menu.planString("audience")) {
                "child" -> "Copii"
                "adult" -> "Adulți"
                else -> "Toate vârstele"
            }
            "inactive" -> "Inactiv"
            else -> "Schiță"
        }
        val row = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = ui.controlHeight(119)
            isFocusable = true
            setOnClickListener { menuDetails(data,menu,offset,state) }
        }
        ui.add(android.view.View(activity).apply { setBackgroundColor(if (ui.dark) 0xff514751.toInt() else 0xffdfd8dc.toInt()) },
            ui.px(448),ui.px(2),ui.px(6))
        row.addView(ui.art(R.drawable.people_directory_meal).apply {
            setColorFilter(ui.brandColor)
            background = ui.box(ui.directoryTint,radius=50)
            ui.fitIcon(this, 44, ui.gap(92))
        },ui.gap(92),ui.gap(92))
        val labels = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            addView(ui.text(name,31,750,true).apply { gravity = Gravity.START },-1,-2)
            addView(ui.text(state,19,500).apply { gravity = Gravity.START },-1,-2)
        }
        row.addView(labels,LinearLayout.LayoutParams(0,-2,1f).apply {
            marginStart = ui.gap(21)
            marginEnd = ui.gap(8)
        })
        row.addView(ui.text(count.toString(),38,770,true).apply { contentDescription = "Selecții · $count" },-2,-2)
        row.addView(ui.art(R.drawable.people_directory_next).apply {
            setColorFilter(ui.brandColor)
            ui.fitIcon(this, 24, ui.px(24))
        },
            LinearLayout.LayoutParams(ui.px(24),ui.px(24)).apply { marginStart = ui.gap(17) })
        ui.add(row,ui.px(448))
    }
    data.openIssues?.let { count ->
        val alert = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = ui.controlHeight(65)
            setPaddingRelative(ui.gap(19), ui.gap(6), ui.gap(8), ui.gap(6))
            background = ui.box(if (count == 0) ui.directoryTint else if (ui.dark) 0xff50351b.toInt() else 0xffffebc9.toInt(),radius=17)
            isFocusable = true
            setOnClickListener { allergies() }
        }
        if (count > 0) alert.addView(ui.art(R.drawable.login_warning),
            LinearLayout.LayoutParams(ui.iconPx(34),ui.iconPx(34)).apply { marginEnd = ui.gap(16) })
        val label = ui.text("Alergii",24,680).apply { gravity = Gravity.START }
        val status = ui.text(if (count == 0) "Nimic de verificat" else "$count de verificat",22,520).apply {
            gravity = Gravity.START
        }
        val available = ui.px(454) - alert.paddingStart - alert.paddingEnd - ui.px(38) -
            (if (count > 0) ui.iconPx(34) + ui.gap(16) else 0)
        val inline = label.paint.measureText(label.text.toString()) + status.paint.measureText(status.text.toString()) +
            ui.gap(14) <= available
        alert.addView(LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            if (!inline) orientation = LinearLayout.VERTICAL
            addView(label, -2, -2)
            addView(status, LinearLayout.LayoutParams(-2,-2).apply { if (inline) marginStart = ui.gap(14) })
        }, LinearLayout.LayoutParams(0,-2,1f))
        alert.addView(ui.art(R.drawable.people_directory_next).apply {
            setColorFilter(ui.brandColor)
            ui.fitIcon(this, 25, ui.px(38), ui.px(25))
        },ui.px(38),ui.px(25))
        ui.add(alert,ui.px(454),top=ui.gap(13))
    }
    if (offset > 0) button("Meniuri anterioare",false) { menuPage(data,offset-4) }
    if (offset + 4 < data.menus.size) button("Alte meniuri",false) { menuPage(data,offset+4) }
    if (choices.isNotEmpty()) {
        text("PREFERINȚE",true)
        for (choice in choices.take(2)) {
            val label = choice.getString("guestName") + " · " + (choice.planString("menuName") ?: "Meniu indisponibil")
            if (canAssign) linkRow(label,R.drawable.plan_task_assignee) { assignMenus(data,choice.planId("guestId")) }
            else text(label)
        }
    }
    button("Actualizează",false) { logisticsMenus() }
    peopleStretch()
    button("Vezi lista pentru bucătărie") { kitchenMenus(data) }
}

private fun WorkspaceFlow.menuDetails(data: MenuOverview, menu: JSONObject, offset: Int, state: String, first: Int = 0) {
    val selected = data.choices.filter { it.planId("menuId") == menu.planId() }
    sectionPage(menu.operationName,{ menuPage(data,offset) })
    add(ui.text(event.title, 37, 740, true).apply { gravity = Gravity.START })
    listOfNotNull(event.eventDate?.let { runCatching { java.time.LocalDate.parse(it).planDate() }.getOrNull() },
        event.location?.takeIf { it.isNotBlank() }).joinToString(" · ").takeIf { it.isNotEmpty() }?.let { text(it) }
    directoryDivider()
    val summary = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        val pad = ui.gap(16)
        val iconSize = ui.gap(52)
        setPadding(pad,pad,pad,pad)
        background = ui.box(ui.directoryTint,radius=18)
        addView(ui.art(R.drawable.people_directory_meal).apply {
            setColorFilter(ui.brandColor)
            ui.fitIcon(this, 52, iconSize)
        }, iconSize,iconSize)
        addView(ui.text("$state · Selecții · ${selected.size}",28,720,true).apply { gravity = Gravity.START },
            LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(18) })
    }
    add(summary)
    menu.planString("description")?.let { text(it) }
    menu.planString("vendorNameSnapshot")?.let { text("Furnizor · $it") }
    if (!menu.isNull("priceMinor") && !menu.isNull("currency")) {
        add(ui.text("Preț · " + menu.vendorPrice("priceMinor"),32,740,true).apply { gravity = Gravity.START })
        directoryDivider()
    }
    if ("menu.read_allergies" in event.capabilities) {
        val totals = selected.flatMap { data.reported[it.planId("guestId")].orEmpty() }.groupingBy { it }.eachCount()
        if (totals.isNotEmpty()) {
            val warning = LinearLayout(activity).apply {
                gravity = Gravity.CENTER_VERTICAL
                background = ui.box(if (ui.dark) 0xff50351b.toInt() else 0xffffebc9.toInt(),radius=17)
                minimumHeight = ui.controlHeight(68)
                setPaddingRelative(ui.gap(8),ui.gap(5),ui.gap(6),ui.gap(5))
                addView(ui.art(R.drawable.login_warning).apply {
                    ui.fitIcon(this, 34, ui.gap(46), ui.gap(34))
                },ui.gap(46),ui.gap(34))
                addView(ui.text("Alergii raportate",25,700).apply { gravity = Gravity.START },
                    LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(12) })
                addView(ui.art(R.drawable.people_directory_next).apply {
                    setColorFilter(ui.brandColor)
                    ui.fitIcon(this, 26, ui.gap(42), ui.gap(26))
                }, ui.gap(42),ui.gap(26))
                isFocusable = true
                contentDescription = "Alergii raportate. Verifică toate raportările evenimentului"
                setOnClickListener { allergies() }
            }
            add(warning)
            for ((label,count) in totals) text("$label · " + when {
                count == 1 -> "o persoană"
                count % 100 in 1..19 -> "$count persoane"
                else -> "$count de persoane"
            })
            directoryDivider()
        }
    }
    val tags = menu.peopleItems("dietaryTags").mapNotNull { it.planString("label") }
    if (tags.isNotEmpty()) text(tags.joinToString(" · "))
    for (course in menu.peopleItems("courses")) card(course.operationName,
        listOfNotNull(course.planString("courseType"),course.planString("description")).joinToString(" · "))
    if (selected.isNotEmpty()) text("Persoane",true)
    for (choice in selected.drop(first).take(50)) {
        val label = choice.getString("guestName")
        if (peopleCan("menu.write") && "guest.read" in event.capabilities)
            linkRow(label,R.drawable.plan_task_assignee) { assignMenus(data,choice.planId("guestId")) }
        else text(label)
    }
    if (selected.size > 50) {
        text("Persoanele ${first+1}–${minOf(first+50, selected.size)} din ${selected.size}")
        if (first > 0) button("Persoanele anterioare",false) { menuDetails(data,menu,offset,state,first-50) }
        if (first+50 < selected.size) button("Următoarele persoane",false) { menuDetails(data,menu,offset,state,first+50) }
    }
    peopleStretch()
    button("Vezi lista pentru bucătărie",false) { kitchenMenus(data) }
    if (peopleCan("menu.write")) button("Editează meniul") { menuForm(menu) }
}

internal fun WorkspaceFlow.assignMenus(data: MenuOverview, guest: String? = null) {
    if (!peopleCan("menu.write") || "guest.read" !in event.capabilities) return restricted()
    val menus = data.menus
    val selections = data.choices
    request(call = { activeParticipants(path("/guests")) }) { guests ->
        val byPerson = selections.associateBy { it.getString("guestId") }
        fun show(chunk: Int, selected: String? = null) {
            page("Repartizează meniuri", back = { logisticsMenus() })
            if (guests.isEmpty()) text("Nu există persoane active.")
            guests.drop(chunk).take(50).forEach { person ->
                val current = byPerson[person.operationId]
                fun pick() {
                    page(person.personName(), back = { show(chunk) })
                    fun choose(id: String?) {
                        val payload = body("menuId" to (id ?: JSONObject.NULL),
                            "selectionVersion" to (current?.recordVersion ?: JSONObject.NULL))
                        operationWrite("/guest-menu-selections/" + person.operationId, payload,
                            "PUT", replayable = false) { logisticsMenus() }
                    }
                    val audience = if (person.optBoolean("isChild")) "child" else "adult"
                    val active = menus.filter { it.optString("status") == "active" &&
                        it.optString("audience").lowercase() in listOf("all", audience) }
                    if (active.isEmpty()) text("Nu există meniuri active potrivite.")
                    for (menu in active) button(menu.operationName, false) { choose(menu.operationId) }
                    if (current != null) button("Elimină selecția", false) {
                        confirm("Elimină selecția", person.personName(), "Elimină") { choose(null) }
                    }
                }
                if (selected == person.operationId) return pick()
                card(person.personName(), current?.planString("menuName") ?: "Fără meniu") { pick() }
            }
            if (chunk > 0) button("Pagina anterioară", false) { show(chunk - 50) }
            if (chunk + 50 < guests.size) button("Pagina următoare", false) { show(chunk + 50) }
        }
        val index = guests.indexOfFirst { it.planId() == guest }
        show(if (index < 0) 0 else index / 50 * 50,guest)
    }
}

private fun WorkspaceFlow.menuForm(menu: JSONObject? = null) {
    page(if (menu == null) "Adaugă meniu" else "Editează meniul", back = { logisticsMenus() })
    val name = input("Nume", menu?.operationName.orEmpty(), limit = 180)
    val description = input("Descriere", menu?.opt("description") as? String ?: "", limit = 2000)
    val audiences = listOf("ALL", "ADULT", "CHILD")
    val audience = peopleChoice("Pentru cine", listOf("Toți", "Adulți", "Copii"),
        audiences.indexOf(menu?.optString("audience")?.uppercase()))
    val states = listOf("DRAFT", "ACTIVE", "INACTIVE")
    val state = peopleChoice("Stare", listOf("Schiță", "Activ", "Inactiv"), states.indexOf(menu?.optString("status")?.uppercase()))
    val original = menu?.moneyValue("priceMinor")?.let { java.math.BigDecimal.valueOf(it,2).toPlainString() }.orEmpty()
    val price = decimalField("Preț pe porție, opțional", original)
    val currency = input("Monedă", menu?.planString("currency") ?: "RON", limit = 3)
    val vendor = input("Furnizor, opțional",menu?.planString("vendorNameSnapshot").orEmpty(),limit = 180)
    val saveCourses = menuCourses(menu)
    button("Salvează") {
        if (validFields(name)) {
            val payload = body("name" to name.entryValue, "description" to description.entryValue,
                "audience" to audiences[audience.selectedItemPosition], "status" to states[state.selectedItemPosition])
            if (price.clean().isNotEmpty()) {
                val value = price.minor() ?: return@button
                if (value > Int.MAX_VALUE) {
                    price.error = "Prețul maxim este 21.474.836,47."
                    return@button
                }
                val code = currency.clean().uppercase()
                if (!code.matches(Regex("[A-Z]{3}"))) {
                    currency.error = "Introdu codul monedei din trei litere."
                    return@button
                }
                payload.put("priceMinor",value).put("currency",code)
            } else if (original.isNotEmpty()) payload.put("priceMinor",JSONObject.NULL).put("currency",JSONObject.NULL)
            if (vendor.clean() != menu?.planString("vendorNameSnapshot").orEmpty())
                payload.put("vendorNameSnapshot",vendor.clean().ifEmpty { null } ?: JSONObject.NULL)
            if (!saveCourses(payload)) return@button
            if (menu == null) operationWrite("/menus", payload) { logisticsMenus() }
            else operationWrite("/menus/" + menu.operationId, payload, "PATCH", menu.recordVersion) { logisticsMenus() }
        }
    }
}

internal fun WorkspaceFlow.allergies(cursor: String? = null) {
    if ("menu.read_allergies" !in event.capabilities) return restricted()
    val endpoint = path("/allergy-issues" + (cursor?.let { "?cursor=" + Uri.encode(it) } ?: ""))
    request(call = { fetch(endpoint) as JSONObject }) { result ->
        page("Alergii", back = { logisticsMenus() })
        val states = linkedMapOf("UNREVIEWED" to "Neverificat", "REVIEWING" to "În verificare",
            "CONFIRMED_WITH_CATERER" to "Confirmat cu furnizorul", "RESOLVED" to "Rezolvat")
        if (result.peopleItems().isEmpty()) text("Nu există alergii raportate.")
        result.peopleItems().forEach { item ->
            val status = item.getString("status").uppercase()
            val detail = listOfNotNull(item.getString("allergy"), states[status],
                if ("guest.read_sensitive" in event.capabilities) item.opt("details") as? String else null).joinToString("\n")
            card(item.getString("guestName"), detail)
            if (peopleCan("menu.resolve_allergies")) button("Actualizează starea", false) {
                page(item.getString("guestName"), back = { allergies(cursor) }, subtitle = detail)
                val choice = peopleChoice("Stare", states.values.toList(), states.keys.indexOf(status))
                val note = input("Notă de rezolvare", limit = 2000)
                button("Salvează") {
                    val payload = body("status" to states.keys.elementAt(choice.selectedItemPosition))
                    if (note.entryValue.isNotBlank()) payload.put("resolutionNote", note.entryValue)
                    operationWrite("/allergy-issues/" + item.operationId, payload, "PATCH", item.recordVersion) { allergies(cursor) }
                }
            }
        }
        (result.opt("nextCursor") as? String)?.let { next -> button("Pagina următoare", false) { allergies(next) } }
    }
}
