package ro.sarbato.mobile

import android.app.DatePickerDialog
import android.graphics.Color
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONObject
import java.net.URI
import java.time.LocalDate

/** Live summary of the text being edited. Never opens a destination or changes the RSVP form. */
internal fun WorkspaceFlow.studioDetailPreview(
    type: String, design: JSONObject, content: JSONObject, entries: Map<String, EditText>,
    rows: List<Pair<Int, Map<String, EditText>>>, removed: Set<Int>, cover: JSONObject? = null, studio: Studio? = null
): (() -> Unit)? {
    val sectionName = when (type) {
        "rsvp" -> "Confirmare"
        "dress_code" -> "Ținută"
        "transport" -> "Transport"
        "accommodation" -> "Cazare"
        "faq" -> "Întrebări frecvente"
        "contact" -> "Contact"
        "registry" -> "Cadouri"
        else -> return null
    }
    val paper = StudioDetailPaper(ui,type,design,content,cover,studio)
    val panel = paper.stack
    fun zone() = DetailSelection(ui,paper.surface).also { panel.addView(it,-1,-2) }
    val titleZone = zone()
    val heading = ui.paperHeading(design,content).apply {
        translationX = 0f
        translationY = 0f
        setTextColor(paper.accent)
        if (!content.textFormat("title","mobile").has("fontSize"))
            setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,
                ui.px(22)*activity.resources.configuration.fontScale)
    }
    val bujor = design.optString("template") == "bujor" && !content.hidesOrnaments() &&
        content.optJSONObject("sectionStyle")?.planString("backgroundMode") in listOf(null,"solid")
    if (bujor && activity.resources.configuration.fontScale <= 1.15f) {
        val headline = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        fun rule() {
            headline.addView(View(activity).apply {
                setBackgroundColor(paper.accent)
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            },ui.px(42),maxOf(1,ui.px(1)))
        }
        rule()
        headline.addView(heading,LinearLayout.LayoutParams(0,-2,1f))
        rule()
        titleZone.addView(headline,-1,-2)
    } else titleZone.addView(heading,-1,-2)
    if (heading.visibility == View.GONE) titleZone.visibility = View.GONE
    val bodyZone = zone()
    fun label(size: Int, emphasis: Boolean = false): TextView =
        ui.text("",size,if (emphasis) 660 else 490,emphasis,if (emphasis) paper.accent else paper.ink).apply {
            gravity = Gravity.CENTER
            if (emphasis) typeface = ui.studioTitleFace(design.studioFont())
            setPadding(ui.px(7),ui.px(5),ui.px(7),ui.px(5))
            maxLines = 5
            ellipsize = android.text.TextUtils.TruncateAt.END
        }
    val sample = label(23,type == "transport" || type == "dress_code")
    bodyZone.addView(sample,-1,-2)
    val rowTitle = label(23,true)
    val chevron = if (type == "faq") requireNotNull(activity.getDrawable(R.drawable.chevron)).mutate().apply {
        setTint(paper.accent)
    } else null
    val rowDetail = label(if (type == "transport") 19 else 21)
    if (type == "transport") {
        // A route may cross dates and UTC offsets. Keep the complete local times and zone visible.
        for (line in listOf(sample, rowDetail)) {
            line.maxLines = Int.MAX_VALUE
            line.ellipsize = null
        }
    }
    bodyZone.addView(rowTitle,-1,-2)
    val answerRule = if (type == "faq") View(activity).apply {
        setBackgroundColor(paper.accent)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        bodyZone.addView(this,LinearLayout.LayoutParams(-1,maxOf(1,ui.px(1))).apply {
            marginStart = ui.px(7)
            marginEnd = ui.px(7)
        })
    } else null
    bodyZone.addView(rowDetail,-1,-2)
    val swatches = if (type == "dress_code") LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        bodyZone.addView(this,-1,-2)
    } else null
    val actionZone = zone()
    val action = label(25,true).apply {
        background = ui.box(Color.TRANSPARENT,paper.accent,radius = if (type == "rsvp") 14 else 32)
        if (bujor && type == "rsvp") {
            typeface = android.graphics.Typeface.create(typeface,600,true)
            val outside = ui.box(Color.TRANSPARENT,paper.accent,14)
            val inside = ui.box(Color.TRANSPARENT,radius = 10).apply {
                setStroke(maxOf(1,ui.px(2)),paper.accent,ui.px(4).toFloat().coerceAtLeast(1f),ui.px(4).toFloat().coerceAtLeast(1f))
            }
            val gap = ui.px(4)
            background = android.graphics.drawable.LayerDrawable(arrayOf(outside,inside)).apply {
                setLayerInset(1,gap,gap,gap,gap)
            }
        }
        setPadding(ui.px(20),ui.px(10),ui.px(20),ui.px(10))
        minimumHeight = ui.minTouch
    }
    actionZone.addView(action,LinearLayout.LayoutParams(-2,-2).apply { gravity = Gravity.CENTER })
    if (bujor && type == "contact") actionZone.addView(ui.art(R.drawable.rsvp_flower),ui.px(184),ui.px(46))
    val target = label(18)
    actionZone.addView(target,-1,-2)
    val choose = ui.action("",false) {}.apply {
        ui.style(this,19,580,false,paper.ink)
        background = ui.box(Color.TRANSPARENT,paper.ink,radius = 12)
        minimumHeight = ui.minTouch
    }
    panel.addView(choose,-1,-2)
    paper.finish()
    // Keep the summary immediately above the editable fields. Labels remain adjacent to their editors.
    val anchor = ui.content.indexOfChild(entries.values.first()) - 1
    add(paper.frame,12)
    if (anchor >= 0) {
        ui.content.removeView(paper.frame)
        ui.content.addView(paper.frame,anchor)
    }
    if (type == "rsvp") {
        val deadline = entries.getValue("deadline")
        button("Alege termenul din calendar", false) {
            val current = runCatching { LocalDate.parse(deadline.clean()) }.getOrNull()
                ?.takeIf { it.year in 1900..2100 } ?: LocalDate.now()
            DatePickerDialog(activity, { _, y, m, d ->
                deadline.setText(LocalDate.of(y, m + 1, d).toString())
                deadline.setSelection(deadline.length())
            }, current.year, current.monthValue - 1, current.dayOfMonth).show()
        }
        text("Data apare în invitație. Termenul pentru primirea răspunsurilor se stabilește în formular.")
    }
    if (type == "contact") text("Persoanele care pot deschide invitația vor vedea numărul afișat.")
    var focused: Int? = null
    var fieldKey = when (type) {
        "rsvp", "contact" -> "buttonLabel"
        "registry" -> "title"
        else -> "body"
    }
    var expanded = true
    val visibleRows = { rows.filterNot { it.first in removed } }
    fun show(label: TextView, value: String?) {
        label.text = value
        label.visibility = if (value.isNullOrBlank()) View.GONE else View.VISIBLE
    }
    fun focus(field: EditText?) {
        if (field == null) return
        field.requestFocus()
        field.setSelection(field.length())
        ui.revealEditor()
        field.post {
            if (field.hasFocus() && field.isAttachedToWindow)
                activity.getSystemService(android.view.inputmethod.InputMethodManager::class.java)
                    ?.showSoftInput(field,android.view.inputmethod.InputMethodManager.SHOW_IMPLICIT)
        }
    }
    if (entries.containsKey("title")) {
        heading.minimumHeight = ui.minTouch
        heading.setOnClickListener { focus(entries["title"]) }
    }
    fun update() {
        swatches?.let {
            it.removeAllViews()
            ui.dressSwatches(it,content,paper.ink)
        }
        fun visible(key: String) = !content.textFormat(key,"mobile").optBoolean("hidden")
        fun value(key: String) = entries[key]?.clean()?.takeIf { it.isNotBlank() && visible(key) }
        heading.text = value("title") ?: sectionName
        val available = visibleRows()
        val row = available.firstOrNull { it.first == focused } ?: available.firstOrNull()
        fun item(key: String): String? {
            val current = row ?: return null
            return current.second[key]?.clean()?.takeIf { it.isNotBlank() && visible("items.${current.first}.$key") }
        }
        val summaryKeys = if (type == "transport") listOf("body") else listOf("body","name","details","deadline")
        val parts = summaryKeys.mapNotNull { key ->
            val raw = value(key) ?: return@mapNotNull null
            if (key == "deadline") runCatching { LocalDate.parse(raw).planDate() }.getOrDefault(raw) else raw
        }
        show(sample,parts.joinToString("\n"))
        val bodyField = summaryKeys.firstOrNull { value(it) != null }
        if (bodyField != null) {
            sample.minimumHeight = ui.minTouch
            sample.setOnClickListener { focus(entries[bodyField]) }
        }
        val question = item("question")
        show(rowTitle,question ?: item("name"))
        if (question != null) {
            rowTitle.minimumHeight = ui.minTouch
            rowTitle.gravity = Gravity.START or Gravity.CENTER_VERTICAL
            val arrow = android.graphics.drawable.RotateDrawable().apply {
                drawable = chevron
                fromDegrees = if (expanded) 180f else 0f
                toDegrees = fromDegrees
                level = 10000
            }
            rowTitle.setCompoundDrawables(null,null,ui.studioControlIcon(arrow, 21),null)
            rowTitle.contentDescription = question + if (expanded) " · Ascunde răspunsul" else " · Arată răspunsul"
            rowTitle.setOnClickListener { expanded = !expanded; update() }
        } else if (item("name") != null) {
            rowTitle.minimumHeight = ui.minTouch
            rowTitle.setOnClickListener { focus(row?.second?.get("name")) }
        }
        show(rowDetail,when {
            type == "transport" -> value("details")
            question != null && !expanded -> null
            else -> item("answer") ?: item("detail")
        })
        if (type == "faq") {
            rowDetail.gravity = Gravity.START or Gravity.CENTER_VERTICAL
            answerRule?.visibility = if (question != null) rowDetail.visibility else View.GONE
        }
        if (rowDetail.visibility == View.VISIBLE) {
            rowDetail.minimumHeight = ui.minTouch
            rowDetail.setOnClickListener {
                focus(if (type == "transport") entries["details"] else row?.second?.get(if (type == "faq") "answer" else "detail"))
            }
        }
        bodyZone.visibility = if (parts.isEmpty() && rowTitle.visibility == View.GONE && rowDetail.visibility == View.GONE &&
            (swatches == null || swatches.childCount == 0)) View.GONE else View.VISIBLE
        val url = if (type == "accommodation") item("url") else value("url")
        val host = url?.let { runCatching { URI(it) }.getOrNull() }
            ?.takeIf { it.scheme == "https" && it.rawUserInfo == null }?.host?.takeIf { it.isNotBlank() }
        val phone = value("phone")
        val dialable = phone?.replace(Regex("[ ()-]"),"")?.matches(Regex("[+]?\\d{3,15}")) == true
        show(action,when {
            type == "rsvp" && visible("buttonLabel") -> value("buttonLabel") ?: "Confirmă prezența"
            type == "registry" && visible("buttonLabel") -> value("buttonLabel") ?: host?.let { "Deschide linkul" }
            type == "contact" && phone != null -> if (dialable) "Deschide numărul în telefon" else null
            type == "accommodation" && host != null -> "Detalii despre cazare"
            else -> null
        })
        show(target,when {
            phone != null && !dialable -> "Verifică numărul pentru apel."
            phone != null -> if (phone.length < 6) "•••" else "••• " + phone.takeLast(3)
            url != null && host == null -> "Verifică adresa HTTPS."
            type == "registry" && url == null && action.visibility == View.VISIBLE -> "Lipsește adresa HTTPS."
            else -> host
        })
        actionZone.visibility = if (action.visibility == View.VISIBLE || target.visibility == View.VISIBLE) View.VISIBLE else View.GONE
        val primary = when (fieldKey) {
            "title" -> titleZone
            "phone","url","buttonLabel" -> actionZone
            else -> bodyZone
        }
        val zones = listOf(titleZone,bodyZone,actionZone)
        val active = primary.takeIf { it.visibility == View.VISIBLE } ?: zones.firstOrNull { it.visibility == View.VISIBLE }
        zones.forEach { it.isActivated = it === active; it.invalidate() }
        val actionField = when (type) {
            "contact" -> entries["phone"]
            "accommodation" -> row?.second?.get("url")
            "registry" -> entries[if (host == null) "url" else "buttonLabel"]
            else -> entries["buttonLabel"]
        }
        action.contentDescription = "Editează · " + action.text
        action.setOnClickListener { focus(actionField) }
        choose.visibility = if (available.size > 1) View.VISIBLE else View.GONE
        if (available.size > 1) {
            val title = if (type == "faq") "Întrebarea" else "Cazarea"
            choose.text = "$title ${available.indexOfFirst { it.first == row?.first } + 1} din ${available.size} · Schimbă"
        }
    }
    choose.setOnClickListener {
        val available = visibleRows()
        val choices = available.mapIndexed { pos,(_,fields) ->
            val caption = (fields["question"] ?: fields["name"])?.clean().orEmpty()
            "${pos+1} · " + caption.ifBlank { sectionName }
        }
        selectOption("Alege pentru previzualizare",choices) {
            focused = available[it].first
            fieldKey = "body"
            expanded = true
            update()
        }
    }
    fun watch(key: String, field: EditText, index: Int?) {
        fun current() {
            if (index != null) focused = index
            fieldKey = key
            expanded = true
            update()
        }
        val prior = field.onFocusChangeListener
        field.onFocusChangeListener = View.OnFocusChangeListener { view, hasFocus ->
            prior?.onFocusChange(view,hasFocus)
            if (hasFocus) current()
        }
        field.typographyWatch(::current)
    }
    entries.forEach { (key,field) -> watch(key,field,null) }
    for ((index, fields) in rows) fields.forEach { (key,field) -> watch(key,field,index) }
    update()
    return ::update
}
