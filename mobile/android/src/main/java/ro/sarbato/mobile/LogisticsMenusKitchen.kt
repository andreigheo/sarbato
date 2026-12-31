package ro.sarbato.mobile

import org.json.JSONObject

/** Confirmations and plans have different scopes. Use only one selected plan at a time. */
internal fun WorkspaceFlow.kitchenMenus(data: MenuOverview, plan: JSONObject? = null, offset: Int = 0,
                                         exceptions: Boolean = false) {
    if (!hasEvent || "menu.read" !in event.capabilities) return restricted()
    val choices = data.choices.associateBy { it.planId("guestId") }
    val menus = data.menus.associateBy { it.planId() }
    val active = menus.filterValues { it.planString("status") == "active" }.keys
    val tableNames = plan?.peopleItems("tables").orEmpty().associate { it.planId() to it.operationName }
    val seats = plan?.peopleItems("assignments").orEmpty().associate { it.planId("guestId") to it.planId("seatingTableId") }
    val occupants = plan?.peopleItems("guests").orEmpty().associateBy { it.planId() }
    val confirmed = if (plan != null) occupants.filterValues { it.optBoolean("eligible") }.keys else data.confirmed?.keys
    val people = (confirmed.orEmpty() + choices.keys + seats.keys).toList()
    fun name(id: String) = occupants[id]?.personName() ?: data.confirmed?.get(id)
        ?: choices[id]?.planString("guestName") ?: "Participant"
    fun issue(id: String) = choices[id]?.planString("menuId") !in active ||
        (confirmed != null && id !in confirmed) || (plan != null && seats[id] !in tableNames.keys)
    val rows = people.filter { !exceptions || issue(it) }
        .sortedWith(compareBy<String>({ tableNames[seats[it]].orEmpty() }, { name(it).lowercase(planRo) }))
    sectionPage("Lista pentru bucătărie", { logisticsMenus() })
    text(event.title, true)
    if (plan == null) {
        text("Toate selecțiile · ${choices.size}")
        confirmed?.let {
            text("Confirmări la cel puțin un moment · ${it.size}\nSelecții fără confirmare · ${(choices.keys - it).size}")
        }
        text("Confirmări fără meniu · ${data.missing}")
    } else {
        card(plan.operationName, if (plan.planString("status") == "published" && !plan.optBoolean("hasUnpublishedChanges"))
            "Plan publicat" else "Plan în lucru")
        val eligible = requireNotNull(confirmed)
        text("Persoane eligibile în plan · ${eligible.size}\nFără loc · ${(eligible - seats.keys).size}\n" +
            "Fără meniu · ${(eligible - choices.keys).size}\nLocuri atribuite în afara confirmărilor · ${(seats.keys - eligible).size}")
        button("Toate selecțiile evenimentului",false) { kitchenMenus(data) }
        button("Deschide planul meselor",false) { tables(plan.planId()) }
    }
    if ("seating.read" in event.capabilities) button(if (plan == null) "Compară cu locurile la mese" else "Schimbă planul",false) {
        request(call = { (fetch(path("/seating-plans")) as JSONObject).peopleItems() }) { plans ->
            if (plans.isEmpty()) return@request message("Nu există încă un plan de mese.")
            selectOption("Planul meselor",plans.map { it.operationName }) { index ->
                val key = plans[index].planId()
                request(call = {
                    (fetch(path("/seating-plans/$key")) as JSONObject).also {
                        require(it.planId() == key && it.planId("workspaceId") == event.id)
                    }
                }) { kitchenMenus(data,it) }
            }
        }
    }
    val serving = choices.filterKeys { confirmed == null || it in confirmed }.values.groupingBy { it.planId("menuId") }.eachCount()
    text(if (confirmed == null) "Selecții pe meniu" else if (plan != null) "Meniuri pentru persoanele eligibile" else "Meniuri pentru persoanele confirmate",true)
    for ((id,count) in serving) text((menus[id]?.operationName ?: "Meniu indisponibil") + " · $count" +
        if (id in active) "" else " · Verifică disponibilitatea")
    data.openIssues?.let { count ->
        button("Alergii de verificat în eveniment · $count", false) { allergies() }
    }
    if (peopleCan("menu.write") && "guest.read" in event.capabilities)
        button("Repartizează meniuri", false) { assignMenus(data) }
    if (plan == null && !exceptions && peopleCan("menu.export") && choices.isNotEmpty())
        button("Exportă selecțiile evenimentului") { cateringExport(data) }
    if (people.isNotEmpty()) button(if (exceptions) "Toate persoanele" else "Doar diferențe · ${people.count(::issue)}",false) {
        kitchenMenus(data,plan,exceptions=!exceptions)
    }
    if (rows.isEmpty()) text(if (exceptions) "Nu există diferențe pentru această selecție." else "Nu există selecții sau confirmări.")
    for (id in rows.drop(offset).take(50)) {
        val choice = choices[id]
        val detail = listOfNotNull(
            choice?.planString("menuName") ?: "Fără meniu",
            if (choice != null && choice.planString("menuId") !in active) "Meniu indisponibil" else null,
            if (plan != null) tableNames[seats[id]] ?: "Fără loc" else null,
            if (confirmed != null && id !in confirmed) if (plan == null) "Fără confirmare" else "În afara confirmărilor planului" else null
        ).joinToString(" · ")
        if (peopleCan("menu.write") && "guest.read" in event.capabilities)
            card(name(id),detail) { assignMenus(data,id) }
        else card(name(id),detail)
    }
    if (offset > 0) button("Pagina anterioară",false) { kitchenMenus(data,plan,offset-50,exceptions) }
    if (offset + 50 < rows.size) button("Pagina următoare",false) { kitchenMenus(data,plan,offset+50,exceptions) }
}

