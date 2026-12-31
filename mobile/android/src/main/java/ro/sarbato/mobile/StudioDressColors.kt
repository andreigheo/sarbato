package ro.sarbato.mobile

import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject

internal fun EntryUi.dressSwatches(parent: LinearLayout, content: JSONObject, outline: Int) {
    val colors = content.optJSONArray("colors")?.hexValues().orEmpty()
    for (group in colors.chunked(5)) {
        val strip = LinearLayout(activity).apply {
            gravity = Gravity.CENTER
            contentDescription = "Culori recomandate · " + group.joinToString(", ")
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
        }
        for (color in group) {
            val dot = View(activity).apply {
                background = GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    setColor(Color.parseColor(color))
                    setStroke(maxOf(1,px(1)), outline)
                }
            }
            strip.addView(dot,LinearLayout.LayoutParams(px(35),px(35)).apply { setMargins(px(4),px(5),px(4),px(5)) })
        }
        parent.addView(strip,-1,-2)
    }
}

internal fun Studio.dressColors(content: JSONObject, redraw: () -> Unit) = with(flow) {
    val value = colorInput("Culori recomandate", "")
    val chosen = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    fun display() {
        chosen.removeAllViews()
        val colors = content.optJSONArray("colors") ?: return
        val controls = mutableListOf<View>()
        for (index in 0 until colors.length()) {
            val code = colors.optString(index)
            val remove = ui.action("Elimină $code", false) {
                colors.remove(index)
                display()
                redraw()
            }
            ui.style(remove, 19, 600, false, ui.brandColor)
            remove.setPadding(ui.gap(8),ui.gap(6),ui.gap(8),ui.gap(6))
            remove.compoundDrawablePadding = ui.gap(6)
            if (studioHex.matches(code)) {
                val swatch = GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    setColor(Color.parseColor(code))
                    setStroke(maxOf(1,ui.px(1)),ui.ink)
                    setBounds(0, 0, ui.iconPx(34), ui.iconPx(34))
                }
                remove.setCompoundDrawablesRelative(swatch,null,null,null)
            }
            controls.add(remove)
        }
        val gap = ui.gap(8)
        val columns = if (activity.resources.configuration.fontScale <= 1.15f &&
            ui.px(444) - gap >= 6 * ui.minTouch) 2 else 1
        for (pair in controls.chunked(columns)) {
            val row = LinearLayout(activity)
            pair.forEachIndexed { index, control ->
                row.addView(control, LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = index * gap })
            }
            chosen.addView(row, LinearLayout.LayoutParams(-1,-2).apply { topMargin = gap })
        }
    }
    button("Adaugă culoarea", false) {
        val code = value.studioHexInput() ?: return@button
        val colors = content.optJSONArray("colors") ?: JSONArray()
        if (code in colors.hexValues()) return@button activity.editError(value,"Culoarea este deja în listă.")
        content.put("colors", colors.put(code))
        value.setText("")
        display()
        redraw()
    }
    add(chosen)
    display()
}
