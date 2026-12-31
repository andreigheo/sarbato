package ro.sarbato.mobile

import android.view.Gravity
import android.view.inputmethod.InputMethodManager
import android.widget.EditText
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.LinearLayout
import java.text.Collator
import java.util.Locale

private val countries by lazy {
    val ro = Locale.forLanguageTag("ro")
    val order = Collator.getInstance(ro)
    val familiar = listOf("România", "Republica Moldova", "Italia", "Grecia", "Portugalia")
    familiar + Locale.getISOCountries().filterNot { it in setOf("RO","MD","IT","GR","PT") }
        .map { Locale.Builder().setRegion(it).build().getDisplayCountry(ro) }
        .filter(String::isNotBlank).distinct().sortedWith(order)
}

// Optional shortcuts. A locality need not be listed to be saved.
private fun towns(country: String) = when (country.trim().lowercase(Locale.ROOT)) {
    "", "românia", "romania", "ro" -> listOf("București","Brașov","Cluj-Napoca","Iași","Timișoara",
        "Constanța","Craiova","Galați","Oradea","Ploiești","Sibiu","Suceava","Târgu Mureș")
    "republica moldova", "moldova", "md" -> listOf("Chișinău","Bălți","Cahul","Orhei","Ungheni")
    "italia", "it" -> listOf("Roma","Milano","Florența","Veneția","Torino","Napoli")
    "grecia", "gr" -> listOf("Atena","Salonic","Patras","Heraklion")
    "portugalia", "pt" -> listOf("Lisabona","Porto","Braga","Faro")
    else -> emptyList()
}

internal fun WorkspaceFlow.setupPlaceField(label: String, initial: String, country: EditText? = null,
                                            resume: Boolean, onPicker: (String?) -> Unit): EditText {
    val isCountry = country == null
    val title = if (isCountry) "Alege țara" else "Alege orașul"
    val wedding = event.eventType == "wedding"
    val caption = text(label, bold = true)
    if (wedding) {
        caption.setPadding(ui.px(6),0,0,0)
        caption.setTextColor(ui.brandColor)
        (caption.layoutParams as LinearLayout.LayoutParams).topMargin = ui.px(if (isCountry) 18 else 16)
    }
    val field = formInput(caption, initial, android.text.InputType.TYPE_CLASS_TEXT, if (isCountry) 100 else 160)
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        background = ui.formOutline()
        setAddStatesFromChildren(true)
        setPadding(0,0,0,0)
    }
    field.background = null
    field.compoundDrawablePadding = ui.px(24)
    if (wedding) {
        field.setPadding(ui.px(24),ui.px(9),ui.px(8),ui.px(9))
        field.fontVariationSettings = "'wght' 520"
        row.minimumHeight = ui.controlHeight(60)
    }
    val tint = if (wedding) ui.ink else ui.brandColor
    val icon = if (isCountry) ui.setupIcon("country",34,tint) else ui.setupIcon("venue",36,tint)
    field.setCompoundDrawablesRelative(icon,null,null,null)
    row.addView(field, LinearLayout.LayoutParams(0,-2,1f))
    fun typeManually() {
        field.requestFocus()
        field.setSelection(field.length())
        field.post { activity.getSystemService(InputMethodManager::class.java)?.showSoftInput(field,0) }
    }
    val arrow = ImageButton(activity).apply {
        contentDescription = title
        scaleType = ImageView.ScaleType.FIT_CENTER
        val inset = (ui.minTouch - ui.iconPx(28)).coerceAtLeast(0) / 2
        setPadding(inset,inset,inset,inset)
        setImageDrawable(ui.setupIcon("chevron",28,tint))
        val backgroundAttr = android.util.TypedValue()
        if (context.theme.resolveAttribute(android.R.attr.selectableItemBackground,backgroundAttr,true))
            setBackgroundResource(backgroundAttr.resourceId)
        setOnClickListener {
            val choices = if (country == null) countries else towns(country.text.toString())
            if (choices.isEmpty()) return@setOnClickListener typeManually()
            val checked = choices.indexOfFirst { it.equals(field.text.toString().trim(),true) }
            onPicker(label)
            selectPlace(title, choices, checked) { index ->
                onPicker(null)
                when {
                    index == null -> Unit
                    index < 0 -> typeManually()
                    else -> {
                        field.setText(choices[index])
                        field.setSelection(field.length())
                    }
                }
            }
        }
    }
    row.addView(arrow,ui.minTouch,ui.minTouch)
    if (country != null) {
        fun update() {
            arrow.visibility = if (towns(country.text.toString()).isEmpty()) android.view.View.GONE
                else android.view.View.VISIBLE
        }
        country.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: android.text.Editable?) = update()
        })
        update()
    }
    if (wedding) ui.add(row,ui.px(448),top = ui.px(10)) else add(row,8)
    if (resume && arrow.visibility == android.view.View.VISIBLE) arrow.performClick()
    return field
}
