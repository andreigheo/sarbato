package ro.sarbato.mobile

import org.json.JSONObject

private val issueLabels = linkedMapOf("open" to "De verificat","acknowledged" to "În analiză",
    "resolved" to "Rezolvată","ignored_with_reason" to "Ignorată cu motiv")

internal fun WorkspaceFlow.seatingProblems(plan: JSONObject) {
    val endpoint = "/seating-plans/${plan.operationId}/issues"
    request(call = {
        val result = fetch(path(endpoint)) as JSONObject
        result.peopleItems().onEach {
            check(it.planString("workspaceId") == event.id && it.planString("seatingPlanId") == plan.operationId)
        }
    }) { issues ->
        fun list(includeClosed: Boolean) {
            sectionPage("Verificarea așezării", { tables(plan.operationId) })
            val active = issues.filter { it.planString("status") in setOf("open","acknowledged") }
            text("De verificat · ${active.size}",true)
            if (issues.size > active.size) button(if (includeClosed) "Doar probleme active" else "Arată și istoricul", false) {
                list(!includeClosed)
            }
            if (active.isEmpty() && !includeClosed) text("Nu sunt probleme active în planul meselor.")
            for (issue in if (includeClosed) issues else active) {
                val status = issue.getString("status")
                val label = issueLabels[status] ?: "Verifică starea"
                val table = plan.peopleItems("tables").firstOrNull { it.operationId == issue.planString("tableId") }
                val detail = issue.planString("detailsRedacted") ?: "Verifică repartizarea."
                val title = listOfNotNull(label,table?.operationName).joinToString(" · ")
                card(title,detail) {
                    sectionPage("Detalii problemă", { list(includeClosed) })
                    text(title,true)
                    text(detail)
                    issue.planString("resolutionNote")?.let { text(it) }
                    if (peopleCan("seating.write") && issue in active) {
                        val choices = issueLabels.filterKeys { it != "open" && it != status }
                        val state = peopleChoice("Stare nouă",choices.values.toList())
                        val reason = input("Motiv",limit=1000)
                        text("Modificarea stării nu mută participanții. Dacă problema persistă, ea poate reapărea la verificare.")
                        button("Salvează decizia") {
                            if (reason.entryValue.length < 3) {
                                activity.editError(reason,"Scrie un motiv de cel puțin trei caractere.")
                                return@button
                            }
                            val next = choices.keys.elementAt(state.selectedItemPosition)
                            val data = body("status" to next,"reason" to reason.entryValue)
                            confirm("Actualizezi problema?",choices.getValue(next) + " · " + reason.entryValue,"Confirmă") {
                                operationWrite("$endpoint/${issue.operationId}",data,"PATCH",issue.recordVersion) {
                                    tables(plan.operationId)
                                }
                            }
                        }
                    }
                }
            }
        }
        list(false)
    }
}
