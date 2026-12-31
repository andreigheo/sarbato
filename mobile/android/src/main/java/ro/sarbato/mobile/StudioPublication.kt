package ro.sarbato.mobile

import android.view.Gravity
import org.json.JSONObject

internal fun Studio.publicationChanges(published: JSONObject, saved: JSONObject, allowPublish: Boolean,
                                       back: () -> Unit): Unit = with(flow) {
    val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
    sectionPage("Actualizare", back, titleSize = if (roomy) 62 else 32)
    val width = if (roomy) 350 else 300
    val cover = android.widget.FrameLayout(activity).apply {
        addView(coverSample(saved, width, compactPaper = true), ui.px(width), -2)
    }
    cover.contentDescription = "Previzualizează schița"
    cover.isFocusable = true
    cover.setOnClickListener { preview(saved, { publicationChanges(published, saved, allowPublish, back) }) }
    ui.add(cover,ui.px(width),top=ui.gap(14))
    add(ui.text("Modificări nepublicate",if (roomy) 42 else 24,680).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        background = ui.box(if (ui.dark) 0xff4b2824.toInt() else 0xfffce6d9.toInt(),radius=17)
        val accent = if (ui.dark) 0xffffb29e.toInt() else 0xffa02e13.toInt()
        setCompoundDrawablesRelative(ui.setupIcon("edit", if (roomy) 48 else 36, accent), null, null, null)
        compoundDrawablePadding = ui.gap(19)
        setPadding(ui.px(17),ui.gap(19),ui.px(17),ui.gap(19))
        isAccessibilityHeading = true
    }, if (roomy) 25 else 14)
    val old = published.getJSONObject("document").planItems("sections").associateBy { it.getString("id") }
    val next = saved.getJSONObject("document").planItems("sections").associateBy { it.getString("id") }
    val comparison = mutableListOf<String>()
    if (!sameStudioValue(published.opt("settings"),saved.opt("settings"))) comparison.add("Design modificat")
    if (old.keys.filter { it in next } != next.keys.filter { it in old }) comparison.add("Ordine modificată")
    for ((id,section) in next) {
        val prior = old[id]
        val name = section.planString("title") ?: when (section.planString("type")) {
            "hero" -> "Copertă"
            "schedule" -> "Program"
            else -> "Secțiune"
        }
        if (prior == null) comparison.add("Adăugată · $name")
        else if (!sameStudioValue(section,prior)) {
            comparison.add("Modificată · $name")
            if (section.planString("type") == "hero") {
                val before = prior.optJSONObject("content")
                val after = section.optJSONObject("content")
                for ((key, label) in listOf("names" to "Titlu", "subtitle" to "Subtitlu")) {
                    val previous = before?.planString(key)
                    val current = after?.planString(key)
                    if (previous != current)
                        comparison.add("$label · ${previous ?: "—"} → ${current ?: "—"}")
                }
            }
            if (section.planString("type") == "schedule") {
                val previous = prior.optJSONObject("content")?.optJSONArray("items")
                val current = section.optJSONObject("content")?.optJSONArray("items")
                if (previous != null && current != null) {
                    val moments = (0 until previous.length()).mapNotNull { previous.optJSONObject(it) }
                    for (i in 0 until current.length()) {
                        val item = current.optJSONObject(i) ?: continue
                        val key = item.planString("id")
                        val title = item.planString("title") ?: "Moment"
                        val before = moments.singleOrNull { if (key != null) it.planString("id") == key else it.planString("title") == title }
                            ?.planString("time") ?: continue
                        val after = item.planString("time") ?: continue
                        if (before != after) comparison.add("$title · $before → $after")
                    }
                }
            }
        }
    }
    for ((id,section) in old) if (id !in next)
        comparison.add("Eliminată · " + (section.planString("title") ?: "Secțiune"))
    text("Publicată · v${published.getInt("versionNumber")}    Schiță · v${saved.getInt("versionNumber")}",true)
    text(comparison.joinToString("\n").ifBlank { "Secțiunile și designul sunt identice." }).apply {
        if (roomy) setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(31))
        setLineSpacing(ui.gap(6).toFloat(), 1f)
        setPadding(0,0,0,ui.gap(14))
    }
    directoryDivider()
    text("Linkurile active vor deschide versiunea actualizată. Răspunsurile se păstrează. Publicarea nu trimite mesaje.").apply {
        setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info, 42).apply { setTint(ui.ink) }, null, null, null)
        compoundDrawablePadding = ui.gap(14)
        setPadding(0,ui.gap(6),0,ui.gap(10))
    }
    button("Compară cu versiunea publicată",false) {
        preview(published, { publicationChanges(published, saved, allowPublish, back) })
    }
    peopleStretch()
    if (allowPublish) button("Publică modificările") { preflight() }
    button("Mai târziu", false, back)
}
