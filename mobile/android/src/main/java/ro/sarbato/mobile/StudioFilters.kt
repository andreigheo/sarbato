package ro.sarbato.mobile

import android.content.Context
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import org.json.JSONObject

internal object CatalogClassification {
    @Volatile private var source: JSONObject? = null
    fun load(context: Context) {
        if (source == null) source = context.assets.open("catalog-tags.json").bufferedReader().use { JSONObject(it.readText()) }
    }
    val data get() = requireNotNull(source)
}

internal data class StudioFilters(val category: String = "", val style: String = "", val color: String = "") {
    fun matches(id: String): Boolean {
        val tags = CatalogClassification.data.getJSONObject("tags").getJSONObject(id)
        return (category.isEmpty() || category == tags.getString("category")) &&
            (style.isEmpty() || style in tags.officeStrings("styles")) &&
            (color.isEmpty() || color in tags.officeStrings("colors"))
    }
}

internal fun Studio.editFilters(previous: CatalogReturn): Unit = with(flow) {
    val data = CatalogClassification.data
    val styles = data.getJSONObject("styleLabels")
    val colors = data.getJSONObject("coverColors")
    val categories = data.getJSONObject("subcategories")
    val kinds = mapOf("all" to "Toate evenimentele") + WorkspaceSummary.eventTypes
    val type = previous.editingType
    val initial = previous.editing ?: previous.filters
    sectionPage("Filtre", { previous.copy(editing = null).open(this@editFilters) })
    protectPrivateForm(blockCapture = false)
    val eventChoice = peopleChoice("Eveniment", kinds.values.toList(), kinds.keys.indexOf(type))
    val sub = peopleChoice("Temă", listOf("Toate temele"))
    var keys = listOf<String>()
    fun resetThemes(kind: String, category: String) {
        keys = categories.keys().asSequence().filter {
            val parent = categories.getJSONArray(it).getString(0)
            kind == "all" || parent == "plain" || parent == kind
        }.toList()
        val names = listOf("Toate temele") + keys.map { categories.getJSONArray(it).getString(1) }
        sub.adapter = ui.choiceAdapter(names)
        sub.setSelection(keys.indexOf(category) + 1)
    }
    resetThemes(type, initial.category)
    eventChoice.onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
        private var last = type
        override fun onItemSelected(parent: android.widget.AdapterView<*>?, view: View?, index: Int, id: Long) {
            val next = kinds.keys.elementAt(index)
            if (next != last) {
                last = next
                resetThemes(next, keys.getOrNull(sub.selectedItemPosition - 1).orEmpty())
            }
        }
        override fun onNothingSelected(parent: android.widget.AdapterView<*>?) {}
    }
    val styleKeys = styles.keys().asSequence().toList()
    val styleChoice = peopleChoice("Stil", listOf("Toate stilurile") + styleKeys.map(styles::getString),
        styleKeys.indexOf(initial.style) + 1)
    var selected = initial.color
    val caption = text("Culoare", true)
    val swatches = mutableListOf<Pair<String, android.widget.Button>>()
    val size = maxOf(ui.minTouch, ui.px(58))
    val inset = (size - ui.px(58)) / 2
    fun update() {
        caption.text = "Culoare · " + (colors.optJSONArray(selected)?.getString(0) ?: "Toate")
        for ((key, chip) in swatches) {
            val fill = colors.getJSONArray(key).getString(1).studioColor()
            chip.isSelected = selected == key
            chip.text = if (chip.isSelected) "✓" else ""
            chip.setTextColor(if (android.graphics.Color.luminance(fill) < .18f)
                android.graphics.Color.WHITE else android.graphics.Color.BLACK)
            val swatch = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.OVAL
                setColor(fill)
                setStroke(if (chip.isSelected) ui.px(4) else 1, ui.ink)
            }
            chip.background = android.graphics.drawable.InsetDrawable(swatch, inset)
        }
    }
    val perRow = (ui.px(444) / (size + ui.px(7))).coerceAtLeast(1)
    colors.keys().asSequence().toList().chunked(perRow).forEach { group ->
        val row = LinearLayout(activity).apply { gravity = Gravity.START }
        for (key in group) {
            val chip = android.widget.Button(activity).apply {
                ui.glyph(this, 25)
                contentDescription = colors.getJSONArray(key).getString(0)
                setPadding(0,0,0,0)
                setOnClickListener { selected = if (selected == key) "" else key; update() }
            }
            row.addView(chip, LinearLayout.LayoutParams(size, size).apply { marginEnd = ui.px(7) })
            swatches.add(key to chip)
        }
        add(row, 10)
    }
    update()
    fun selection() = StudioFilters(keys.getOrNull(sub.selectedItemPosition - 1).orEmpty(),
        styleKeys.getOrNull(styleChoice.selectedItemPosition - 1).orEmpty(), selected)
    saveForm = {
        previous.copy(editing = selection(), editingType = kinds.keys.elementAt(eventChoice.selectedItemPosition))
    }
    button("Aplică filtrele") {
        filters = selection()
        catalog(previous.typed.trim(), kinds.keys.elementAt(eventChoice.selectedItemPosition), previous.favorites)
    }
    button("Resetează",false) {
        filters = StudioFilters()
        catalog("", "all", previous.favorites)
    }
    Unit
}
