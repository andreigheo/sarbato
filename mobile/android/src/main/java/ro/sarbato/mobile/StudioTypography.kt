package ro.sarbato.mobile

import android.graphics.Color
import android.graphics.Typeface
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.TextView
import org.json.JSONObject

internal val studioHex = Regex("#[a-fA-F0-9]{6}")

internal fun JSONObject.studioObject(key: String) = optJSONObject(key) ?: JSONObject().also { put(key, it) }

internal fun JSONObject.studioInk(key: String, fallback: Int): Int {
    val model = optJSONObject("editorStyle")?.optString(key)?.studioColor(fallback) ?: fallback
    return optJSONObject("colors")?.optString(key)?.studioColor(model) ?: model
}

internal fun Int.studioHexCode() = "#%06X".format(this and 0xffffff)

internal fun studioContrast(first: Int, second: Int): Double {
    val a = Color.luminance(first).toDouble()
    val b = Color.luminance(second).toDouble()
    return (maxOf(a, b) + 0.05) / (minOf(a, b) + 0.05)
}

// Same preferred ink and neutral fallbacks as invitation-experience.ts.
internal fun readableStudioInk(surface: Int, requested: Int, minimum: Double = 4.5): Int {
    if (studioContrast(surface, requested) >= minimum) return requested
    val preferred = listOf(0xff19151d.toInt(), 0xfffff9ff.toInt()).maxBy { studioContrast(surface, it) }
    if (studioContrast(surface, preferred) >= minimum) return preferred
    return listOf(Color.BLACK, Color.WHITE).maxBy { studioContrast(surface, it) }
}

internal fun EntryUi.studioSurface(design: JSONObject, content: JSONObject): Int {
    val section = content.optJSONObject("sectionStyle")
    val surface = design.studioInk("surface", Color.WHITE)
    val accent = design.studioInk("accent", PLUM)
    val tone = section?.optString("tone")
    if (tone == "soft" && section.optString("backgroundMode") != "gradient") {
        fun blend(a: Int, b: Int) = (a * .08 + b * .92 + .5).toInt()
        return Color.rgb(blend(Color.red(accent), Color.red(surface)), blend(Color.green(accent), Color.green(surface)),
            blend(Color.blue(accent), Color.blue(surface)))
    }
    return when {
        section?.optString("backgroundMode") == "gradient" -> section.optString("gradientFrom").studioColor(surface)
        tone == "accent" -> accent
        tone == "dark" -> design.studioInk("text", INK)
        tone == "custom" || tone.isNullOrEmpty() && section?.has("backgroundColor") == true ->
            section.optString("backgroundColor").studioColor(surface)
        design.optString("template") == "nocturne" -> design.studioInk("background", surface)
        else -> surface
    }
}

internal fun JSONObject.studioFont() =
    if (optJSONObject("typography")?.optString("heading") == "sans" ||
        optJSONObject("editorStyle")?.optString("headingFont") == "sans") "sans" else "display"

// Only invitation artwork uses Fraunces. Both subsets share the same variable weight axis.
private var invitationFace: Typeface? = null

@Synchronized
internal fun invitationTypeface(resources: android.content.res.Resources): Typeface {
    invitationFace?.let { return it }
    fun subset(id: Int): android.graphics.fonts.FontFamily {
        fun weight(value: Int) = android.graphics.fonts.Font.Builder(resources, id)
            .setFontVariationSettings("'wght' $value").setWeight(value).build()
        return android.graphics.fonts.FontFamily.Builder(weight(600)).addFont(weight(700)).addFont(weight(450)).build()
    }
    return Typeface.CustomFallbackBuilder(subset(R.font.fraunces_latin))
        .addCustomFallback(subset(R.font.fraunces_ext)).setSystemFallback("serif")
        .setStyle(android.graphics.fonts.FontStyle(600, android.graphics.fonts.FontStyle.FONT_SLANT_UPRIGHT))
        .build().also { invitationFace = it }
}

internal fun EntryUi.studioTitleFace(font: String): Typeface =
    if (font == "sans") activity.resources.getFont(R.font.inter) else invitationTypeface(activity.resources)

internal fun JSONObject.textFormat(key: String, scope: String): JSONObject {
    val entry = optJSONObject("textStyles")?.optJSONObject(key) ?: return JSONObject()
    val result = JSONObject()
    // The CSS mobile container inherits tablet values before the global defaults.
    val scopes = if (scope == "mobile") listOf("all", "tablet", "mobile") else listOf("all", scope).distinct()
    for (device in scopes) {
        val style = entry.optJSONObject(device) ?: continue
        for (field in style.keys()) result.put(field, style.get(field))
    }
    return result
}

internal fun EntryUi.studioTextInk(design: JSONObject, content: JSONObject): Int {
    val section = content.optJSONObject("sectionStyle")
    val base = design.studioInk("text", INK)
    val mode = section?.planString("backgroundMode")
    val custom = section?.planString("textColor")
    if (mode == "image" && (content.planString("backgroundMediaId") != null || content.planString("mediaId") != null))
        return custom?.studioColor(Color.WHITE) ?: Color.WHITE
    val requested = when {
        mode == "gradient" -> custom?.studioColor(base) ?: base
        section?.planString("tone") == "accent" -> Color.WHITE
        section?.planString("tone") == "dark" -> design.studioInk("surface", Color.WHITE)
        section?.planString("tone") == "custom" -> custom?.studioColor(base) ?: base
        section?.planString("tone") == "soft" -> base
        design.optString("template") == "nocturne" -> design.studioInk("surface", Color.WHITE)
        else -> custom?.studioColor(base) ?: base
    }
    val start = studioSurface(design, content)
    if (mode == "gradient") {
        val end = section.planString("gradientTo")?.studioColor(start) ?: start
        return listOf(requested, readableStudioInk(start, requested), Color.BLACK, Color.WHITE)
            .firstOrNull { studioContrast(it, start) >= 4.5 && studioContrast(it, end) >= 4.5 }
            ?: listOf(Color.BLACK, Color.WHITE).maxBy { minOf(studioContrast(it, start), studioContrast(it, end)) }
    }
    return readableStudioInk(start, requested)
}

internal fun EntryUi.applyStudioText(
    label: TextView, design: JSONObject, content: JSONObject, key: String, heading: Boolean, device: String = "mobile"
) {
    val section = content.optJSONObject("sectionStyle")
    val format = content.textFormat(key, device)
    label.translationZ = format.optInt("zIndex", 10).coerceIn(0, 60).toFloat()
    label.visibility = if (format.optBoolean("hidden")) View.GONE else View.VISIBLE
    label.setTextColor(studioTextInk(design, content))
    if (heading) label.typeface = Typeface.create(studioTitleFace(design.studioFont()), 600, false)
    if (format.has("fontSize"))
        label.setTextSize(TypedValue.COMPLEX_UNIT_SP, format.optInt("fontSize", 21).coerceIn(8,160) * unit / density)
    if (format.has("letterSpacing"))
        label.letterSpacing = format.optDouble("letterSpacing", 0.0).coerceIn(-8.0,20.0).toFloat() * unit / label.textSize
    if (format.has("lineHeight")) {
        val line = format.optDouble("lineHeight", 1.2).coerceIn(.7,2.5).toFloat() * label.textSize
        label.setLineSpacing(line - label.paint.fontSpacing, 1f)
    }
    label.gravity = when (format.planString("align") ?: section?.planString("align")) {
        "left" -> Gravity.START
        "right" -> Gravity.END
        else -> Gravity.CENTER_HORIZONTAL
    }
    label.translationX = format.optInt("offsetX").coerceIn(-240,240) * unit
    label.translationY = format.optInt("offsetY").coerceIn(-200,200) * unit
    val width = format.optInt("width",100).coerceIn(30,100)
    if (width < 100) label.addOnLayoutChangeListener { view, _, _, _, _, _, _, _, _ ->
        val container = view.parent as? View ?: return@addOnLayoutChangeListener
        val available = container.width - container.paddingLeft - container.paddingRight
        val size = available * width / 100
        if (size > 0 && view.layoutParams.width != size) view.post {
            if (view.isAttachedToWindow) view.layoutParams = view.layoutParams.apply { this.width = size }
        }
    }
}
