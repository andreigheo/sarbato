package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject

internal val extraSetupStyles = linkedMapOf(
    "classic" to "Clasic", "romantic" to "Romantic", "rustic" to "Rustic", "luxury" to "Lux",
    "boho" to "Boem", "destination" to "Destinație", "mountain" to "La munte", "custom" to "Personalizat"
)

internal class SetupOptionFields(
    val expanded: () -> Boolean,
    val checkpoint: () -> Boolean,
    val validate: () -> Boolean
)

internal fun WorkspaceFlow.setupOptions(budget: JSONObject, style: JSONObject, selected: MutableSet<String>, header: LinearLayout, expanded: Boolean): SetupOptionFields {
    val wedding = event.eventType == "wedding"
    lateinit var more: Button
    var fields = emptyList<View>()
    more = ui.action("Mai multe opțiuni", false, true) {
        val expand = fields.first().visibility != View.VISIBLE
        fields.forEach { it.visibility = if (expand) View.VISIBLE else View.GONE }
        more.text = if (expand) "Mai puține opțiuni" else "Mai multe opțiuni"
        more.post {
            ui.scroll.smoothScrollTo(0,if (expand) fields.first().top - ui.px(18) else 0)
        }
    }
    ui.style(more,20,600,false,PLUM)
    header.addView(more,if (header.orientation == LinearLayout.VERTICAL) -1 else ui.px(196),-2)
    val start = ui.content.childCount
    text("Alte stiluri",true).isAccessibilityHeading = true
    for ((id,label) in extraSetupStyles) {
        check(label,id in selected).setOnCheckedChangeListener { _, checked ->
            if (checked) selected.add(id) else selected.remove(id)
        }
    }
    fun option(label: String, data: JSONObject, key: String, values: Map<String,String>) {
        val choices = listOf("Fără preferință") + values.values
        val keys = listOf("") + values.keys
        fun caption() = "$label · " + (values[data.planString(key)] ?: data.planString(key) ?: choices.first())
        val item = button(caption(),false) {}
        item.setOnClickListener {
            selectOption(label,choices) { i ->
                if (i == 0) data.remove(key) else data.put(key,keys[i])
                item.text = caption()
            }
        }
        item.gravity = Gravity.CENTER
    }
    option("Formalitate",style,"formality",linkedMapOf("casual" to "Relaxat","semi-formal" to "Semi-formal","formal" to "Formal"))
    val colors = input("Culori preferate",style.planString("colors").orEmpty(),limit=maxOf(240,style.optString("colors").length))
    val avoid = input("Stiluri de evitat",style.planString("avoid").orEmpty(),limit=maxOf(240,style.optString("avoid").length))
    text("Preferințe de buget",true).isAccessibilityHeading = true
    option("Buget",budget,"flexibility",linkedMapOf("strict" to "Strict","moderat" to "Moderat (+5–10%)","flexibil" to "Flexibil"))
    if (wedding) option("Cine contribuie?",budget,"contributors",
        linkedMapOf("noi" to "Doar noi doi","familii" to "Noi și familiile","families" to "Mai ales familiile"))
    text("Alege cel mult trei priorități de cheltuieli.",true)
    val stored = budget.optJSONArray("priorities") ?: JSONArray()
    val priorities = (0 until stored.length()).mapNotNull { stored.opt(it) as? String }.toMutableSet()
    val initialPriorities = priorities.toSet()
    val options = listOf("Locația","Mâncarea","Muzica","Fotografia","Decorul","Experiența invitaților","Ținutele","Cazarea")
    val controls = mutableListOf<CheckBox>()
    fun sync() {
        controls.forEach {
            it.isEnabled = it.isChecked || priorities.size < 3
            it.alpha = if (it.isEnabled) 1f else .62f
        }
    }
    for (name in (options + priorities).distinct()) {
        val control = check(name,name in priorities)
        controls.add(control)
        control.setOnCheckedChangeListener { _, checked ->
            if (checked) priorities.add(name) else priorities.remove(name)
            sync()
        }
    }
    sync()
    fields = (start until ui.content.childCount).map { ui.content.getChildAt(it) }
    fields.forEach { it.visibility = if (expanded) View.VISIBLE else View.GONE }
    if (expanded) more.text = "Mai puține opțiuni"
    fun update(trim: Boolean) {
        if (priorities != initialPriorities || budget.optJSONArray("priorities") != null) {
            val values = JSONArray()
            for (i in 0 until stored.length()) {
                val entry = stored.get(i)
                if (entry !is String || entry in priorities) values.put(entry)
            }
            priorities.filterNot { it in initialPriorities }.forEach { values.put(it) }
            budget.put("priorities", values)
        }
        for ((key, input) in listOf("colors" to colors, "avoid" to avoid)) {
            val value = input.text.toString()
            // Older drafts may contain lists here. Preserve them on unrelated edits.
            if (value.isNotEmpty() || style.opt(key) is String)
                style.put(key, if (trim) value.trim() else value)
        }
    }
    return SetupOptionFields(expanded = { fields.first().visibility == View.VISIBLE }, checkpoint = {
        update(false)
        fields.first().visibility == View.VISIBLE
    }, validate = {
        if (priorities.size > 3) {
            message("Păstrează cel mult trei priorități de cheltuieli.")
            false
        } else {
            update(true)
            true
        }
    })
}
