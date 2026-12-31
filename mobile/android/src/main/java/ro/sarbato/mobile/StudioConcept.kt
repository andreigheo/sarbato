package ro.sarbato.mobile

import android.graphics.Color
import android.text.InputType
import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONObject

internal fun Studio.concept(): Unit = with(flow) {
    val route = path("/creative-state")
    request(call = {
        val state = fetch(route) as JSONObject
        require(state.planId("workspaceId") == event.id)
        state
    }) { state -> conceptForm(state) }
}

private fun Studio.conceptForm(state: JSONObject, localTitle: String = state.getString("conceptTitle"),
                               localDescription: String = state.getString("conceptDescription")): Unit = with(flow) {
    val route = path("/creative-state")
    sectionPage("Conceptul evenimentului", { creative() })
    ui.add(ui.text("Cum îți imaginezi invitația?",46,780,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
        if (resources.configuration.fontScale <= 1.15f) setLineSpacing(0f, .92f)
    },ui.px(436),top=ui.gap(34))
    val title = if (activity.resources.configuration.fontScale <= 1.15f && ui.px(444) >= 5 * ui.minTouch) {
        val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        val caption = ui.text("Titlu", 22, 680).apply { gravity = Gravity.START }
        row.addView(caption, -2, -2)
        formInput(caption, localTitle, InputType.TYPE_CLASS_TEXT, 180).also {
            row.addView(it, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = ui.gap(20) })
            add(row, 18)
        }
    } else input("Titlu", localTitle, limit = 180)
    val description = input("Descrie stilul, atmosfera și ce vrei să păstrezi",localDescription,
        InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES,4000)
    description.gravity = Gravity.TOP or Gravity.START
    description.setPadding(ui.gap(24), ui.gap(18), ui.gap(24), ui.gap(18))
    description.minLines = 4
    title.isEnabled = canWrite
    description.isEnabled = canWrite
    add(ui.text("Din eveniment", 19, 650, explicitColor = ui.directoryMuted).apply {
        isAccessibilityHeading = true
        isAllCaps = true
        letterSpacing = .09f
        gravity = Gravity.START
    }, 28)
    fun eventLine(value: String, icon: Int, prominent: Boolean) {
        add(ui.text(value, if (prominent) 24 else 22, if (prominent) 650 else 500).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            minimumHeight = ui.controlHeight(88)
            setCompoundDrawablesRelative(ui.inlineIcon(icon, 33).apply { setTint(ui.brandColor) }, null, null, null)
            compoundDrawablePadding = ui.gap(24)
            setPadding(ui.gap(8), ui.gap(6), ui.gap(8), ui.gap(6))
        }, 4)
        directoryDivider()
    }
    eventLine(event.title, R.drawable.studio_mail, true)
    val cover = draft.getJSONObject("document").planItems("sections").firstOrNull {
        it.studioKind() == "hero" && it.optBoolean("visible",true)
    }?.optJSONObject("content")
    val date = cover?.planString("date")?.let { raw ->
        runCatching { java.time.LocalDate.parse(raw).planDate() }.getOrNull()
    }
    val details = listOfNotNull(date,cover?.planString("venue")).joinToString(" · ")
    if (details.isNotBlank()) eventLine(details, if (date != null) R.drawable.calendar else R.drawable.event_entry_pin, false)
    add(ui.text("Echipa vede conceptul în panourile de inspirație. Salvarea păstrează invitația intactă și nu generează imagini.",
        21, 450).apply {
        gravity = Gravity.START
        setPadding(0, ui.gap(7), 0, ui.gap(10))
    }, 12)
    fun resumeForm() = conceptForm(state, title.text.toString(), description.text.toString())
    fun conflict() {
        request(call = {
            (fetch(route) as JSONObject).also { require(it.planId("workspaceId") == event.id) }
        }) { latest ->
            sectionPage("Concept actualizat", ::resumeForm)
            text("Echipa a salvat între timp. Alege ce text păstrezi în editor. Panourile și paleta rămân cele mai recente.")
            card("Versiunea echipei", listOf(latest.getString("conceptTitle"), latest.getString("conceptDescription")).joinToString("\n"))
            card("Ce ai scris", listOf(title.clean(), description.clean()).joinToString("\n"))
            button("Continuă cu textul meu") { conceptForm(latest, title.clean(), description.clean()) }
            button("Folosește textul echipei", false) { conceptForm(latest) }
        }
    }
    if (canWrite) button("Salvează conceptul") {
        val payload = body("conceptTitle" to title.clean(), "conceptDescription" to description.clean(),
            "palette" to state.getJSONArray("palette"),"boards" to state.getJSONArray("boards"))
        val version = state.getInt("version")
        confirm("Actualizezi conceptul echipei?", "Panourile și paleta rămân neschimbate.", "Salvează") {
            request(call = {
                val updated = fetch(route,"PUT",payload,version.takeIf { it > 0 }) as JSONObject
                val read = fetch(route) as JSONObject
                require(read.planId("workspaceId") == event.id && updated.planVersion() == read.planVersion()
                    && read.getString("conceptTitle") == payload.getString("conceptTitle")
                    && read.getString("conceptDescription") == payload.getString("conceptDescription"))
                read
            }, failure = { error ->
                when ((error as? ApiError)?.status) {
                    403 -> restricted()
                    409, 412 -> conflict()
                    else -> message("Nu am putut confirma salvarea. Textul este încă în editor.")
                }
            }) { confirmed ->
                for (key in listOf("version", "conceptTitle", "conceptDescription")) state.put(key, confirmed.get(key))
                message("Conceptul a fost salvat.")
            }
        }
    }
    val palette = state.planItems("palette")
    if (palette.isNotEmpty()) {
        text("Modele după culoare",true)
        text("Alege o culoare din paletă pentru a compara modelele cu accentul cel mai apropiat. La întoarcere, textul rămâne în editor.")
        palette.forEach { color ->
            val hex = color.getString("hex")
            card(color.getString("name"),hex) { similarTemplates(hex, ::resumeForm) }
        }
    }
    val boards = state.planItems("boards")
    if (boards.isEmpty()) text("Poți adăuga referințe în Panouri de inspirație, la Instrumente și coordonare.")
    boards.forEach { board ->
        val rows = board.planItems("items")
        card(board.getString("name"),"Referințe · ${rows.size}") {
            page(board.getString("name"),::resumeForm,event.title)
            rows.forEach { item ->
                val view = card(item.getString("label"), item.planString("note").orEmpty())
                if (item.planString("mediaId") != null) mediaPreview(view,item)
                item.planString("colorHex")?.let { hex ->
                    button("Modele apropiate de $hex",false) { similarTemplates(hex, ::resumeForm) }
                }
            }
        }
    }
}

private fun Studio.similarTemplates(hex: String, back: () -> Unit): Unit = with(flow) {
    page("Modele după culoare", back, "Cele mai apropiate accente din bibliotecă pentru $hex.")
    val color = Color.parseColor(hex)
    fun difference(left: Int, right: Int) = (left-right)*(left-right)
    val choices = models.sortedBy { model ->
        val accent = model.design.getString("accent").studioColor()
        difference(Color.red(accent),Color.red(color)) + difference(Color.green(accent),Color.green(color)) +
            difference(Color.blue(accent),Color.blue(color))
    }.distinctBy { it.design.getString("accent") }.take(6)
    for (model in choices) {
        illustration(model,false)
        card(model.name,model.design.getString("accent") + " · Compară") {
            compareTemplate(model,{ similarTemplates(hex, back) })
        }
    }
}
