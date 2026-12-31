package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

/** Reindex the item styles together with the rows, without changing linked event IDs. */
internal fun JSONObject.moveProgramItem(items: JSONArray, from: Int, to: Int) {
    val item = items.get(from)
    items.put(from,items.get(to))
    items.put(to,item)
    val formats = optJSONObject("textStyles") ?: return
    val left = "items.$from."
    val right = "items.$to."
    val suffixes = formats.keys().asSequence().filter { it.startsWith(left) || it.startsWith(right) }
        .map { it.substringAfter('.').substringAfter('.') }.toSet()
    for (field in suffixes) {
        val old = formats.remove(left + field)
        formats.put(left + field,formats.remove(right + field))
        formats.put(right + field,old)
    }
}

internal fun JSONObject.removeProgramItem(items: JSONArray, index: Int) {
    for (i in index until items.length()-1) moveProgramItem(items, i, i+1)
    items.remove(items.length()-1)
    val formats = optJSONObject("textStyles") ?: return
    val prefix = "items.${items.length()}."
    formats.keys().asSequence().filter { it.startsWith(prefix) }.toList().forEach { formats.remove(it) }
}

private fun EntryUi.programSurface(design: JSONObject, content: JSONObject): Int {
    val section = content.optJSONObject("sectionStyle")
    val plain = section?.planString("tone") in listOf(null,"plain") && section?.planString("backgroundMode") == null &&
        section?.planString("backgroundColor") == null && !design.has("editorStyle")
    return if (design.optString("template") == "bujor" && plain)
        stationery(design)?.optString("surface")?.studioColor(PAPER) ?: PAPER
    else studioSurface(design,content)
}

internal fun WorkspaceFlow.momentSheet(label: String) {
    val strip = View(activity).apply {
        background = ui.box(if (ui.dark) 0xff897984.toInt() else 0xffcdc6cb.toInt(),radius = 5)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    ui.add(strip,ui.px(54),ui.px(6),ui.px(19))
    add(ui.text(label,31,740,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    },11)
}

internal fun WorkspaceFlow.programPaper(design: JSONObject, content: JSONObject, cover: JSONObject?,
                                        heading: String, map: Boolean = false): LinearLayout {
    val floral = design.optString("template") == "bujor"
    val surface = if (map) ui.studioSurface(design,content) else ui.programSurface(design,content)
    val color = if (floral && !map && !design.has("editorStyle"))
        ui.stationery(design)?.optString("accent")?.studioColor(PLUM) ?: PLUM else ui.studioTextInk(design,content)
    val panel = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        background = ui.box(surface, radius = 16)
        clipToOutline = true
        setPadding(ui.px(10),ui.px(9),ui.px(10),ui.px(11))
    }
    if (floral) panel.addView(ui.embroideredBand(content, top = map, blossom = !map), -1, ui.px(if (map) 66 else 159))
    val names = cover?.planString("names") ?: cover?.planString("title")
    if (cover != null && names != null && !cover.textFormat(if (cover.has("names")) "names" else "title","mobile").optBoolean("hidden")) {
        val line = ui.text(names, if (floral) 50 else 35, 620, true,
            readableStudioInk(surface,color))
        line.typeface = android.graphics.Typeface.create(ui.studioTitleFace(design.studioFont()),600,
            floral && design.studioFont() == "display")
        line.includeFontPadding = true
        panel.addView(line, -1, -2)
    }
    val title = ui.paperHeading(design,content).apply {
        tag = "program-title"
        text = heading
        setTextColor(readableStudioInk(surface,currentTextColor))
        if (floral && content.textFormat("title","mobile").length() == 0) {
            letterSpacing = .13f
            isAllCaps = true
        }
        setPadding(ui.px(5),ui.px(12),ui.px(5),ui.px(14))
    }
    panel.addView(title,-1,-2)
    add(panel, 9)
    return panel
}

internal fun WorkspaceFlow.endProgramPaper(panel: LinearLayout, design: JSONObject, content: JSONObject) {
    if (design.optString("template") == "bujor") panel.addView(ui.embroideredBand(content,top=false), -1,ui.px(76))
}

internal fun WorkspaceFlow.schedulePaper(design: JSONObject, content: JSONObject, cover: JSONObject?,
                                         items: JSONArray, title: EditText? = null, selected: Int? = null,
                                         onEdit: ((Int) -> Unit)? = null): Pair<TextView,TextView>? {
    if (items.length() == 0 && selected == null) return null
    val heading = content.planString("title") ?: "Programul zilei"
    val panel = programPaper(design,content,cover,heading)
    val header = requireNotNull(panel.findViewWithTag<TextView>("program-title"))
    title?.typographyWatch { header.text = title.clean().ifBlank { "Programul zilei" } }
    val surface = ui.programSurface(design,content)
    val ink = readableStudioInk(surface,ui.studioTextInk(design,content))
    val accent = readableStudioInk(surface, if (design.optString("template") == "bujor" && !design.has("editorStyle"))
        ui.stationery(design)?.optString("accent")?.studioColor(PLUM) ?: PLUM else design.studioInk("accent",PLUM),3.0)
    val count = maxOf(items.length(),(selected ?: -1)+1)
    // Keep the selected moment in view even with a long program.
    val start = ((selected ?: 0)-1).coerceIn(0, (count-3).coerceAtLeast(0))
    val end = minOf(count, start+3)
    var editing: Pair<TextView,TextView>? = null
    val hiddenRows = mutableListOf<View>()
    val inset = ui.px(if (activity.resources.configuration.fontScale > 1.15f) 12 else 41)
    for (i in 0 until count) {
        val record = items.optJSONObject(i)
        val row = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = ui.controlHeight(68)
            setPadding(ui.px(6),0,ui.px(6),0)
            isSelected = i == selected
            if (i !in start until end) {
                visibility = View.GONE
                hiddenRows.add(this)
            }
            if (onEdit != null) {
                isFocusable = true
                setOnClickListener { onEdit(i) }
            }
        }
        val point = object : View(activity) {
            val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = accent; strokeWidth = ui.px(4).toFloat() }
            override fun onDraw(canvas: Canvas) {
                val x = width / 2f
                val y = height / 2f
                val r = ui.px(8).toFloat()
                pen.style = Paint.Style.STROKE
                if (i > 0) canvas.drawLine(x,0f,x,y-r,pen)
                if (i < count-1) canvas.drawLine(x,y+r,x,height.toFloat(),pen)
                canvas.drawCircle(x,y,r,pen)
            }
        }
        row.addView(point,ui.px(46),-1)
        val stamp = ui.text(studioMomentTime(record?.planString("time").orEmpty()).ifBlank { "–:–" }, 24,650,true,ink)
        val name = ui.text(record?.planString("title") ?: "Moment nou", 24,600,true,ink).apply { gravity = Gravity.START }
        for ((key,label) in listOf("time" to stamp,"title" to name)) {
            label.typeface = ui.studioTitleFace(design.studioFont())
            val path = "items.$i.$key"
            if (content.textFormat(path,"mobile").length() > 0) {
                ui.applyStudioText(label,design,content,path,true)
                label.setTextColor(readableStudioInk(surface,label.currentTextColor))
            }
        }
        val stack = activity.resources.configuration.fontScale > 1.15f || stamp.textSize > ui.px(30)
        val labels = LinearLayout(activity).apply {
            orientation = if (stack) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            if (stack) stamp.gravity = Gravity.START
            addView(stamp, if (stack) -1 else ui.px(110), -2)
            addView(name, if (stack) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
        }
        row.addView(labels, LinearLayout.LayoutParams(0,-2,1f))
        val line = if (selected == i) DetailSelection(ui,surface).apply {
            isActivated = true
            setPadding(0,0,0,0)
            addView(row,-1,-2)
        } else row
        panel.addView(line,LinearLayout.LayoutParams(-1,-2).apply { marginStart = inset; marginEnd = inset })
        if (selected == i) editing = name to stamp
    }
    if (hiddenRows.isNotEmpty()) {
        val expand = "Vezi toate momentele ($count)"
        val toggle = android.widget.Button(activity).apply {
            ui.style(this,20,660,false,ink)
            isAllCaps = false
            background = ui.box(android.graphics.Color.TRANSPARENT,accent,14)
            minimumHeight = ui.minTouch
            text = expand
            setOnClickListener {
                val show = hiddenRows.first().visibility == View.GONE
                hiddenRows.forEach { it.visibility = if (show) View.VISIBLE else View.GONE }
                text = if (show) "Restrânge programul" else expand
                if (!show) ui.scroll.smoothScrollTo(0,0)
            }
        }
        panel.addView(toggle,-1,-2)
    }
    endProgramPaper(panel,design,content)
    return editing
}

internal fun WorkspaceFlow.momentInput(label: String, value: String, limit: Int): EditText {
    val field = input(label, value, limit = maxOf(limit,value.length))
    if (activity.resources.configuration.fontScale > 1.15f) return field
    val title = requireNotNull(ui.content.getChildAt(ui.content.indexOfChild(field)-1))
    ui.content.removeView(title)
    ui.content.removeView(field)
    val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    row.addView(title,ui.px(94),-2)
    row.addView(field,LinearLayout.LayoutParams(0,-2,1f))
    add(row, 10)
    return field
}
