package ro.sarbato.mobile

import android.net.Uri
import android.text.InputType
import android.view.View
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import org.json.JSONArray
import org.json.JSONObject

private const val SEARCH = "https://www.google.com/maps/search/?api=1&query="
private const val ROUTE = "https://www.google.com/maps/dir/?api=1&destination="

// Persist only the existing name/address/url contract. Do not silently rewrite custom map links.
private data class InvitationPin(val lat: String, val lon: String) {
    val query get() = "$lat,$lon"
}

private fun coordinate(raw: String, maximum: Int): String? {
    val value = raw.trim().replace(',','.')
    if (!value.matches(Regex("""[+-]?\d{1,3}(\.\d{1,10})?"""))) return null
    val number = value.toBigDecimalOrNull() ?: return null
    if (number.abs() > maximum.toBigDecimal()) return null
    return number.stripTrailingZeros().toPlainString()
}

private fun readPin(query: String): InvitationPin? {
    val parts = query.split(',')
    if (parts.size != 2) return null
    return InvitationPin(coordinate(parts[0],90) ?: return null, coordinate(parts[1],180) ?: return null)
}

internal fun WorkspaceFlow.locationFields(items: JSONArray, design: JSONObject, content: JSONObject,
                                          cover: JSONObject?, reopen: () -> Unit, collect: () -> Boolean) {
    fun open(index: Int) {
        if (!collect()) return
        val row = items.optJSONObject(index)?.studioCopy() ?: JSONObject()
        val previous = row.planString("url").orEmpty()
        val prefix = listOf(SEARCH,ROUTE).firstOrNull { previous.startsWith(it) }
        val destination = if (prefix == null) "" else Uri.decode(previous.removePrefix(prefix))
        var pin = readPin(destination)
        var useOriginal = previous.isNotBlank() && (prefix == null || previous != prefix + Uri.encode(destination) ||
            pin == null && destination != row.planString("address"))
        val initialPin = pin
        sectionPage("Hartă", reopen)
        val paper = programPaper(design,content,cover,content.planString("title") ?: "Locație",map = true)
        val surface = ui.studioSurface(design,content)
        val ink = readableStudioInk(surface,ui.studioTextInk(design,content))
        val accent = readableStudioInk(surface,design.studioInk("accent",PLUM),3.0)
        paper.addView(object : View(activity) {
            private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
            private val shape = Path().apply {
                moveTo(32f,76f)
                cubicTo(24f,66f,4f,46f,4f,31f)
                cubicTo(4f,-6f,60f,-6f,60f,31f)
                cubicTo(60f,46f,40f,66f,32f,76f)
                close()
            }
            override fun onDraw(canvas: Canvas) {
                canvas.scale(width/64f,height/80f)
                paint.color = accent
                canvas.drawPath(shape,paint)
                paint.color = surface
                canvas.drawCircle(32f,30f,11f,paint)
            }
        },ui.px(46),ui.px(58))
        val label = ui.text("",31,660,true,ink).apply { typeface = ui.studioTitleFace(design.studioFont()) }
        paper.addView(label,-1,-2)
        val point = ui.text("", 22,590,explicitColor = ink).apply {
            minHeight = ui.px(72)
            setPadding(ui.px(10),ui.gap(8),ui.px(10),ui.gap(8))
        }
        paper.addView(point,-1,-2)
        endProgramPaper(paper,design,content)
        val name = momentInput("Nume",row.planString("name").orEmpty(),240)
        val address = momentInput("Adresă",row.planString("address").orEmpty(),maxOf(240,row.optString("address").length))
        val move = button("Mută pinul", false) {}
        val start = ui.content.childCount
        fun field(title: String) = input(title,limit=16).apply {
            keyListener = android.text.method.DigitsKeyListener.getInstance("0123456789-.,+")
            setRawInputType(InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL or InputType.TYPE_NUMBER_FLAG_SIGNED)
        }
        val lat = field("Latitudine")
        val lon = field("Longitudine")
        val applyPin = button("Aplică pinul") {}
        val closePin = button("Renunță la mutare",false) {}
        val fields = (start until ui.content.childCount).map { requireNotNull(ui.content.getChildAt(it)) }
        val route = check("Arată traseul",previous.startsWith(ROUTE))
        val source = text("")
        val replace = button("Înlocuiește linkul cu adresa",false) {}
        val clear = formButton("Folosește adresa în locul pinului", false) {}
        fun display() {
            label.text = name.clean().ifBlank { "Locație" }
            point.text = listOfNotNull(address.clean().takeIf { it.isNotBlank() },
                pin?.takeUnless { useOriginal }?.let { "Pin · ${it.lat} / ${it.lon}" }).joinToString("\n")
            clear.visibility = if (pin != null && !useOriginal) View.VISIBLE else View.GONE
            replace.visibility = if (useOriginal) View.VISIBLE else View.GONE
            route.isEnabled = !useOriginal
            source.text = when {
                useOriginal -> "Se păstrează linkul din invitație. Verifică dacă acesta corespunde adresei."
                route.isChecked -> "Linkul deschide indicațiile de orientare în Google Maps."
                pin != null -> "Linkul deschide coordonatele în Google Maps."
                previous.isNotBlank() -> "Linkul caută adresa în Google Maps."
                else -> "Locația va folosi adresa. Nu am verificat-o pe hartă."
            }
        }
        fun toggle(opened: Boolean) {
            fields.forEach { it.visibility = if (opened) View.VISIBLE else View.GONE }
            move.isEnabled = !opened
            if (opened) {
                lat.setText(pin?.lat.orEmpty())
                lon.setText(pin?.lon.orEmpty())
                lat.requestFocus()
            }
        }
        move.setOnClickListener { toggle(true) }
        closePin.setOnClickListener { toggle(false) }
        applyPin.setOnClickListener {
            val x = coordinate(lat.clean(),90)
            val y = coordinate(lon.clean(),180)
            when {
                x == null -> activity.editError(lat,"Introdu latitudinea între −90 și 90.")
                y == null -> activity.editError(lon,"Introdu longitudinea între −180 și 180.")
                else -> {
                    pin = InvitationPin(x,y)
                    useOriginal = false
                    toggle(false)
                    display()
                }
            }
        }
        replace.setOnClickListener { useOriginal = false; pin = null; display() }
        clear.setOnClickListener { pin = null; display() }
        route.setOnCheckedChangeListener { _, _ -> display() }
        name.typographyWatch(::display)
        address.typographyWatch(::display)
        toggle(false)
        display()
        button("Gata") {
            if (lat.visibility == View.VISIBLE) return@button message("Aplică pinul sau renunță la mutare.")
            val title = name.requiredText(1) ?: return@button
            val place = address.clean()
            val query = pin?.query ?: place
            if (!useOriginal && query.isEmpty()) return@button activity.editError(address,"Introdu o adresă sau alege un pin.")
            val next = when {
                useOriginal -> previous
                route.isChecked -> ROUTE + Uri.encode(query)
                pin != null || prefix != null || previous.isNotBlank() -> SEARCH + Uri.encode(query)
                else -> ""
            }
            if (next.length > 2048) return@button activity.editError(address,"Scurtează adresa sau alege un pin.")
            fun save() {
                row.put("name",title).put("address",place)
                if (next.isNotBlank() || row.has("url")) row.put("url",next)
                items.put(index,row)
                reopen()
            }
            when {
                previous.isNotEmpty() && previous != next ->
                    confirm("Înlocuiești linkul hărții?", "Se modifică numai destinația din invitație.", "Înlocuiește", ::save)
                place != row.planString("address").orEmpty() && previous.isNotEmpty() &&
                    (useOriginal || pin != null && pin == initialPin) ->
                    confirm("Păstrezi destinația?", "Adresa s-a schimbat, dar destinația de pe hartă este aceeași.", "Păstrează", ::save)
                else -> save()
            }
        }
        // Keep the custom-link warning above confirmation. Pin removal is a separate action.
        add(clear,6)
        text("Modifici doar invitația. Invitații pot vedea adresa și pinul după publicare. Google Maps primește destinația când deschid linkul.")
        if (index < items.length()) button("Elimină locația",false) {
            confirm("Elimini locația?", "Locația din plan rămâne neschimbată.", "Elimină") {
                content.removeProgramItem(items,index)
                reopen()
            }
        }
    }
    for (index in 0 until items.length()) {
        val row = items.optJSONObject(index) ?: continue
        button("Hartă · " + (row.planString("name") ?: "Locația ${index+1}"),false) { open(index) }
    }
    button("Adaugă locație",false) { open(items.length()) }
}

internal fun WorkspaceFlow.previewDestination(address: android.widget.EditText, url: android.widget.EditText,
                                              applyToDraft: () -> Boolean) {
    val endpoint = url.clean()
    val destination: Uri
    val recipient: String
    if (endpoint.isEmpty()) {
        val place = address.clean()
        if (place.isBlank()) return activity.editError(address,"Introdu o adresă sau alege un pin.")
        destination = Uri.parse("geo:0,0?q=" + Uri.encode(place))
        recipient = "Aplicația de hărți va primi adresa $place."
    } else {
        val link = runCatching { java.net.URI(endpoint) }.getOrNull()
        if (link == null || link.scheme != "https" || link.host.isNullOrBlank() || link.rawUserInfo != null) {
            activity.editError(url,"Introdu o adresă HTTPS validă.")
            return
        }
        destination = Uri.parse(link.toASCIIString())
        recipient = "Vei deschide linkul salvat către ${link.host}. Verifică dacă punctul corespunde adresei."
    }
    confirm("Verifici destinația?", "Modificările secțiunii se aplică în schița de pe telefon. $recipient", "Aplică și deschide") {
        if (!applyToDraft()) return@confirm
        val intent = android.content.Intent(android.content.Intent.ACTION_VIEW, destination)
        if (destination.scheme == "https") intent.addCategory(android.content.Intent.CATEGORY_BROWSABLE)
        try {
            activity.startActivity(intent)
        } catch (_: android.content.ActivityNotFoundException) {
            message("Nu există o aplicație compatibilă. Modificările au rămas în schiță.")
        } catch (_: SecurityException) {
            message("Dispozitivul nu permite deschiderea. Modificările au rămas în schiță.")
        }
    }
}
