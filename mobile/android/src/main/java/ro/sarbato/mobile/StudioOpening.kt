package ro.sarbato.mobile

import android.animation.ValueAnimator
import android.graphics.Canvas
import android.graphics.Paint
import android.view.View
import android.text.Editable
import android.text.InputType
import android.text.TextWatcher
import android.view.Gravity
import android.widget.*
import org.json.JSONObject

private val stocks = linkedMapOf(
    "paper" to "Asortată modelului", "smooth" to "Netedă", "cotton" to "Bumbac presat", "laid" to "Hârtie vărgată",
    "kraft" to "Kraft natural", "petal" to "Hârtie cu petale", "linen" to "In țesut", "silk" to "Mătase",
    "velvet" to "Catifea", "brocade" to "Brocart", "denim" to "Denim", "tweed" to "Stofă în spic",
    "gingham" to "Pânză în carouri", "leather" to "Piele granulată", "cork" to "Plută", "oak" to "Stejar",
    "bamboo" to "Bambus", "marble" to "Marmură", "pearl" to "Sidef", "glass" to "Sticlă mată", "slate" to "Ardezie",
    "metal" to "Metal periat", "carbon" to "Fibră de carbon", "confetti" to "Confeti", "foil" to "Foiță de aur",
    "blueprint" to "Hârtie milimetrică", "terra" to "Teracotă", "canvas" to "Pânză de pictură",
    "scales" to "Solzi irizați", "lace" to "Dantelă"
)
private val seals = linkedMapOf("monogram" to "Monogramă", "botanical" to "Botanic", "sunburst" to "Soare", "knot" to "Nod")
private val modes = linkedMapOf("matched" to "Plic asortat", "panels" to "Panouri", "direct" to "Direct", "model" to "Model")

private fun openingGauge(ui: EntryUi, speed: Int): android.graphics.drawable.Drawable {
    val size = ui.px(42)
    val image = android.graphics.Bitmap.createBitmap(size,size,android.graphics.Bitmap.Config.ARGB_8888)
    val canvas = Canvas(image)
    val edge = ui.iconPx(42)
    val inset = (size - edge) / 2f
    canvas.translate(inset, inset)
    canvas.scale(edge / 42f, edge / 42f)
    val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = ui.ink
        style = Paint.Style.STROKE
        strokeWidth = 2.6f
        strokeCap = Paint.Cap.ROUND
    }
    canvas.drawArc(3f,5f,39f,41f,153f,234f,false,ink)
    canvas.translate(21f,23f)
    for (angle in -100..100 step 50) {
        canvas.save()
        canvas.rotate(angle.toFloat())
        canvas.drawLine(0f,-18f,0f,-15f,ink)
        canvas.restore()
    }
    canvas.rotate((speed-1)*58f)
    canvas.drawLine(0f,4f,0f,-11f,ink)
    ink.style = Paint.Style.FILL
    canvas.drawCircle(0f,0f,3.2f,ink)
    return android.graphics.drawable.BitmapDrawable(ui.activity.resources,image).apply { setBounds(0,0,size,size) }
}

/** All edits, including preview, use a detached snapshot until the final explicit action. */
internal class StudioOpening(private val studio: Studio) {
    private val flow = studio.flow
    private val snapshot = studio.draft.studioCopy()
    private val config = snapshot.getJSONObject("settings")
    private val design = config.optJSONObject("editorStyle") ?: (studio.current
        ?: studio.models.first { it.id == "classic" }).design.studioCopy()
    private val colors = config.optJSONObject("colors") ?: JSONObject()
    private val exp = config.optJSONObject("experience") ?: JSONObject()
    private val stockDefault = openingStock(config.optString("template"))
    private var reduced = !ValueAnimator.areAnimatorsEnabled()
    private var tab = 0

    init {
        val mode = exp.planString("opening")?.takeIf { it in modes } ?: when {
            !exp.optBoolean("enabled",true) -> "direct"
            exp.optString("style") == "split_panels" -> "panels"
            flow.ui.stationery(config) != null -> "model"
            else -> "matched"
        }
        chooseMode(mode)
        val defaults = body("panelColor" to colors.optString("accent",design.optString("accent","#3B183F")),
            "accentColor" to "#F06449", "backgroundColor" to "#F7F7F3", "durationMs" to 2300,
            "texture" to "paper", "replay" to "first_visit", "sealStyle" to "monogram")
        defaults.keys().forEach { if (exp.isNull(it)) exp.put(it,defaults.get(it)) }
        config.put("experience",exp)
    }

    private fun chooseMode(mode: String) {
        exp.put("opening",mode).put("enabled",mode != "direct")
            .put("style",if (mode == "panels") "split_panels" else "envelope")
    }

    // Only the visible sections of this detached invitation may contribute a cover.
    // The guest resolver signs coverMediaId separately; never copy a temporary URL.
    private fun photos(): Map<String, String> = buildMap {
        for (section in snapshot.getJSONObject("document").planItems("sections")) {
            if (!section.optBoolean("visible", true)) continue
            val content = section.optJSONObject("content") ?: continue
            val heading = section.planString("title") ?: "Secțiune"
            fun collect(item: JSONObject, field: String, description: String) {
                val id = runCatching { item.planId(field) }.getOrNull() ?: return
                putIfAbsent(id, item.planString("alt") ?: item.planString("caption") ?: description)
            }
            collect(content,"mediaId",heading)
            collect(content,"backgroundMediaId","Fundal · $heading")
            for (key in listOf("decorations","items")) {
                val items = content.optJSONArray(key) ?: continue
                for (i in 0 until items.length()) {
                    val item = items.optJSONObject(i) ?: continue
                    if (item.optBoolean("visible", true)) collect(item,"mediaId","$heading · ${i + 1}")
                }
            }
        }
    }

    private fun chooseCover(items: List<Map.Entry<String, String>>, index: Int = 0): Unit = with(flow) {
        val item = items[index]
        sectionPage("Fotografie de copertă", { show() })
        text("Fotografia ${index + 1} din ${items.size}",true)
        val selected = StudioPhotoView(studio,item.key).apply { contentDescription = item.value }
        ui.add(selected,ui.px(450),ui.px(346),ui.px(14))
        text(item.value)
        text("Această fotografie va fi vizibilă la deschiderea invitației, inclusiv după eliminarea ei din secțiunea inițială.")
        if (index > 0) button("Fotografia anterioară",false) { chooseCover(items,index-1) }
        if (index + 1 < items.size) button("Fotografia următoare",false) { chooseCover(items,index+1) }
        button("Folosește pe copertă") {
            if (selected.bitmap == null) return@button message("Așteaptă încărcarea imaginii sau alege altă fotografie.")
            exp.put("coverImageUrl",JSONObject.NULL).put("coverMediaId",item.key)
            show()
        }
        button("Renunță",false) { show() }
    }

    private fun preview(): Unit = with(flow) {
        fun document() {
            sectionPage("Previzualizare", { show() })
            button("Repetă",false) { preview() }
            ui.invitationDocument(snapshot,ui.px(460),studio)
        }
        if (!exp.getBoolean("enabled") || reduced || !ValueAnimator.areAnimatorsEnabled()) document()
        else {
            sectionPage("Deschiderea invitației", { show() })
            ui.openingPanels(exp,ui.px(440),snapshot,studio,autoPlay = true) { document() }
        }
    }

    private fun commit(): Unit = with(flow) {
        fun accept() {
            studio.edit { studio.draft.put("settings",config.studioCopy()) }
            studio.editor()
        }
        val ink = config.studioInk("text",design.optString("text").studioColor())
        val paper = config.studioInk("surface",design.optString("surface").studioColor(PAPER))
        if (studioContrast(ink,paper) < 4.5) confirm("Contrast scăzut",
            "Textul poate fi greu de citit pe fundalul ales.","Păstrează",::accept) else accept()
    }

    fun show(pageIndex: Int = tab): Unit = with(flow) {
        tab = pageIndex
        beginPage("Aspect și deschidere") { studio.editor() }
        val checks = mutableListOf<() -> Boolean>()
        fun valid() = checks.all { it() }
        fun done() = button(if (tab == 3) "Aplică aspectul" else "Gata") { if (valid()) commit() }
        val bar = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        fun icon(res: Int, label: String, click: () -> Unit) {
            bar.addView(ImageButton(activity).apply {
                setImageResource(res)
                contentDescription = label
                val play = res == R.drawable.studio_play
                background = if (play) android.graphics.drawable.InsetDrawable(
                    ui.box(PLUM,radius=13), (ui.minTouch - ui.gap(77)).coerceAtLeast(0) / 2
                ) else null
                ui.fitIcon(this, 36)
                setColorFilter(if (play) ui.paper else ui.brandColor)
                setOnClickListener { click() }
            },ui.minTouch,ui.minTouch)
        }
        icon(R.drawable.back,"Înapoi fără aplicare") { studio.editor() }
        if (activity.resources.configuration.fontScale <= 1.12f) bar.addView(View(activity),ui.minTouch,1)
        bar.addView(ui.text("Invitația mea",32,750,true).apply { isAccessibilityHeading = true },
            LinearLayout.LayoutParams(0,-2,1f))
        icon(R.drawable.studio_undo,"Revino la aspectul salvat în editor") { studio.appearance() }
        icon(R.drawable.studio_play,"Previzualizează deschiderea") { if (valid()) preview() }
        ui.add(bar,ui.px(460),top=ui.gap(13))
        val mode = exp.getString("opening")
        val zoom = tab == 1
        val cover = CoverPanels(activity,exp,zoom,snapshot.openingInitials(),stockDefault)
        val previewHeight = minOf(ui.px(390),ui.height*37/100)
        val frame = FrameLayout(activity).apply {
            background = ui.box(PAPER,radius=17)
            clipToOutline = true
        }
        val model = mode == "model" && ui.stationery(config) != null && exp.planString("coverMediaId") == null
        if (model) {
            frame.contentDescription = "Coperta ilustrată a modelului"
            frame.addView(StationeryImage(activity,config.getString("template"),0,snapshot.openingHue(),true),
                FrameLayout.LayoutParams(ui.px(172),-1,Gravity.CENTER))
        } else if (mode == "direct") {
            frame.contentDescription = "Deschidere directă în invitație"
            val first = snapshot.getJSONObject("document").planItems("sections").firstOrNull { it.optBoolean("visible",true) }
            if (first == null) frame.addView(ui.text("Invitația se deschide direct, fără animație.",26,620,true),-1,-1)
            else frame.addView(ui.invitationSection(first,config,ui.px(462),studio,thumbnail=true),-1,-2)
        } else {
            exp.planString("coverMediaId")?.let {
                frame.addView(StudioPhotoView(studio,it).apply { contentDescription = "Coperta invitației" },-1,-1)
                cover.alpha = .85f
            }
            // Shift the zoomed envelope crop, keeping the seal's radius and the frame unchanged.
            val lift = if (zoom && mode == "matched" && previewHeight >= ui.px(385)) ui.px(26) else 0
            frame.addView(cover,FrameLayout.LayoutParams(-1,previewHeight + 2 * lift,Gravity.BOTTOM))
        }
        ui.add(frame,ui.px(462),previewHeight,ui.px(19))
        val presets = mutableListOf<Pair<Button,ImageView>>()
        val miniatures = mutableListOf<Pair<JSONObject,CoverPanels>>()
        fun tick() = ImageView(activity).apply {
            setImageDrawable(ui.setupIcon("tick",21,ui.paper))
            background = ui.box(PLUM,PAPER,25)
            scaleType = ImageView.ScaleType.CENTER
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            isClickable = false
        }
        fun FrameLayout.mark(selected: Boolean): ImageView {
            val badge = tick().apply { visibility = if (selected) View.VISIBLE else View.INVISIBLE }
            addView(badge,FrameLayout.LayoutParams(ui.gap(46),ui.gap(46),Gravity.TOP or Gravity.END))
            return badge
        }
        fun speed(control: Button,badge: ImageView,selected: Boolean) {
            control.isSelected = selected
            control.background = ui.box(if (selected) ui.directoryTint else PAPER,
                if (selected) PLUM else ui.directoryRule,16)
            badge.visibility = if (selected) View.VISIBLE else View.INVISIBLE
        }
        fun row(options: List<String>, index: Int, replaceDuration: Boolean = false, select: (Int) -> Unit) {
            val strip = LinearLayout(activity)
            val styles = options == modes.values.toList()
            val large = activity.resources.configuration.fontScale > 1.18f
            if (large) strip.orientation = LinearLayout.VERTICAL
            options.forEachIndexed { i, label ->
                val selected = index == i
                val option = ui.action(label,selected) { if (replaceDuration || valid()) select(i) }.apply {
                    isSelected = selected
                    ui.style(this,if (replaceDuration) 23 else 21,650,true,if (selected && !replaceDuration) PLUM else INK)
                    background = if (selected) ui.box(ui.directoryTint,radius=14) else null
                    setPadding(ui.px(3),ui.px(4),ui.px(3),ui.px(4))
                    minimumWidth = 0
                    minWidth = 0
                    minimumHeight = ui.minTouch
                    minHeight = ui.minTouch
                }
                val cell = if (replaceDuration) {
                    option.setCompoundDrawablesRelative(null,openingGauge(ui,i),null,null)
                    option.compoundDrawablePadding = ui.px(8)
                    option.minHeight = ui.controlHeight(117)
                    FrameLayout(activity).apply {
                        addView(option,FrameLayout.LayoutParams(-1,-2).apply { topMargin = ui.px(8) })
                        val badge = mark(selected)
                        speed(option,badge,selected)
                        presets.add(option to badge)
                    }
                } else if (styles) {
                    val key = modes.keys.elementAt(i)
                    val miniature = exp.studioCopy().put("opening",key)
                        .put("style",if (key == "panels") "split_panels" else "envelope")
                    val art = if (key == "model" && ui.stationery(config) != null)
                        StationeryImage(activity,config.getString("template"),0,snapshot.openingHue(),true)
                    else CoverPanels(activity,miniature,fallback=snapshot.openingInitials(),stockDefault=stockDefault)
                    if (art is CoverPanels) miniatures.add(miniature to art)
                    art.contentDescription = null
                    art.importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
                    art.setOnClickListener { option.performClick() }
                    art.isFocusable = false
                    val panel = LinearLayout(activity).apply {
                        orientation = if (large) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
                        gravity = Gravity.CENTER_VERTICAL
                        background = ui.box(PAPER,if (selected) PLUM else ui.directoryRule,15)
                        setPadding(ui.px(6),ui.px(12),ui.px(6),ui.px(6))
                        addView(art,if (large) ui.px(118) else -1,maxOf(ui.minTouch,ui.gap(108)))
                        if (large) addView(option,LinearLayout.LayoutParams(0,-2,1f)) else addView(option,-1,-2)
                    }
                    FrameLayout(activity).apply {
                        addView(panel,FrameLayout.LayoutParams(-1,-2).apply { topMargin = ui.px(8) })
                        mark(selected)
                    }
                } else option
                val layout = if (large) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f)
                if (i > 0) {
                    if (large) layout.topMargin = ui.px(5)
                    else layout.marginStart = ui.px(if (replaceDuration) 14 else 6)
                }
                strip.addView(cell,layout)
            }
            ui.add(strip,ui.px(if (replaceDuration) 452 else 464),top=ui.gap(16))
        }
        val tabs = listOf("Deschidere","Sigiliu","Animație","Aspect")
        row(tabs,tab) { show(it) }
        directoryDivider()
        add(ui.text(tabs[tab],36,760,true).apply { gravity = Gravity.START; isAccessibilityHeading = true },10)
        val samples = mutableListOf<Triple<String,JSONObject,View>>()
        val surfaces = mutableMapOf<String,View>()
        fun redraw() {
            cover.refreshLabel()
            cover.invalidate()
            for ((miniature,view) in miniatures) {
                for (key in listOf("texture","panelColor","backgroundColor")) miniature.put(key,exp.opt(key))
                view.invalidate()
            }
            for ((kind,view) in surfaces) {
                view.isSelected = exp.optString("texture") == kind
                view.invalidate()
            }
            for ((hex, sample, view) in samples) {
                for (key in listOf("monogram","sealStyle","texture")) sample.put(key,exp.opt(key))
                view.isSelected = exp.optString("accentColor").equals(hex,true)
                view.invalidate()
            }
        }
        fun change(field: EditText, update: (String) -> Unit) {
            field.addTextChangedListener(object: TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
                override fun afterTextChanged(s: Editable?) {
                    update(s?.toString()?.trim().orEmpty())
                    redraw()
                }
            })
        }
        fun color(label: String, key: String, target: JSONObject = exp): EditText {
            val field = input(label,target.optString(key,design.optString(key)),limit=7)
            fun store(hex: String): Boolean {
                if (!hex.matches(Regex("#[0-9a-fA-F]{6}"))) return false
                target.put(key,hex)
                if (target === colors) design.put(key,hex)
                return true
            }
            change(field) { store(it) }
            checks.add {
                val ok = store(field.entryValue)
                if (!ok) activity.editError(field,"Folosește formatul #RRGGBB.")
                ok
            }
            return field
        }
        fun choice(title: String, entries: Map<String,String>, key: String, target: JSONObject = exp) {
            val spinner = peopleChoice(title,entries.values.toList(),entries.keys.indexOf(target.optString(key)))
            if (key == "texture") {
                val strip = LinearLayout(activity)
                for (kind in listOf("paper","cotton","petal","laid")) {
                    val sample = exp.studioCopy().put("texture",kind)
                    val paper = CoverPanels(activity,sample,stockDefault=stockDefault)
                    val chip = object : View(activity) {
                        private val ink = Paint(Paint.ANTI_ALIAS_FLAG)
                        private val tick = ui.setupIcon("tick",19,ui.paper)
                        override fun onDraw(canvas: Canvas) {
                            val x = width/2f
                            val y = height/2f
                            val radius = minOf(x,y)*.82f
                            ink.shader = null
                            ink.color = exp.optString("backgroundColor").studioColor(PAPER)
                            canvas.drawCircle(x,y,radius,ink)
                            paper.guestTexture()?.let {
                                ink.shader = it
                                canvas.drawCircle(x,y,radius,ink)
                                ink.shader = null
                            }
                            ink.style = Paint.Style.STROKE
                            ink.strokeWidth = ui.px(if (isSelected) 3 else 1).toFloat()
                            ink.color = if (isSelected) ui.brandColor else ui.directoryRule
                            canvas.drawCircle(x,y,radius + ui.px(3),ink)
                            ink.style = Paint.Style.FILL
                            if (isSelected) {
                                canvas.save()
                                canvas.translate(x+radius*.70f,y-radius*.70f)
                                canvas.drawCircle(0f,0f,ui.px(15).toFloat(),ink)
                                canvas.translate(-tick.bounds.exactCenterX(), -tick.bounds.exactCenterY())
                                tick.draw(canvas)
                                canvas.restore()
                            }
                        }
                    }.apply {
                        contentDescription = "Textură · " + stocks.getValue(kind)
                        isFocusable = true
                        isSelected = exp.optString(key) == kind
                        setOnClickListener {
                            spinner.setSelection(entries.keys.indexOf(kind))
                            target.put(key,kind)
                            redraw()
                        }
                    }
                    surfaces[kind] = chip
                    strip.addView(chip,LinearLayout.LayoutParams(0,maxOf(ui.minTouch,ui.px(94)),1f))
                }
                add(strip,8)
            }
            val material = if (key == "texture") text("") else null
            fun set() {
                val selection = entries.keys.elementAt(spinner.selectedItemPosition.coerceAtLeast(0))
                target.put(key,selection)
                if (material != null) {
                    material.text = "Materialul modelului · " + stocks.getValue(stockDefault)
                    material.visibility = if (selection == "paper") android.view.View.VISIBLE else android.view.View.GONE
                }
                redraw()
            }
            spinner.onItemSelectedListener = object: AdapterView.OnItemSelectedListener {
                override fun onNothingSelected(parent: AdapterView<*>) = Unit
                override fun onItemSelected(parent: AdapterView<*>, view: android.view.View?, position: Int, id: Long) = set()
            }
            checks.add { set(); true }
        }
        when (tab) {
            0 -> {
                row(modes.values.toList(),modes.keys.indexOf(mode)) { chooseMode(modes.keys.elementAt(it)); show() }
                if (mode == "direct") text("Le poți arăta invitaților conținutul fără plic sau panouri.")
                else if (model) text("Modelul folosește coperta ilustrată. Pentru un sigiliu personalizat, alege Plic asortat.")
                else choice("Textură",stocks,"texture")
                done()
                if (mode != "direct" && !model) {
                    color("Hârtie","panelColor")
                    color("Fundalul deschiderii","backgroundColor")
                }
                if (mode != "direct") {
                    change(input("Mesaj pe copertă",exp.planString("frontMessage").orEmpty(),limit=160)) {
                        exp.put("frontMessage",it.ifBlank { null } ?: JSONObject.NULL)
                    }
                    val items = photos().entries.toList()
                    val photo = exp.planString("coverMediaId")
                    val external = exp.planString("coverImageUrl") != null
                    if (external && photo == null) text("Coperta folosește un link extern. Previzualizarea Android afișează doar imaginile încărcate în invitație.")
                    if (photo != null) text("Fotografie de copertă · " + (items.firstOrNull { it.key == photo }?.value ?: "Imagine atașată"))
                    if (items.isNotEmpty()) button(if (photo == null && !external) "Adaugă copertă" else "Înlocuiește coperta",false) {
                        if (valid()) chooseCover(items)
                    } else text("Pentru o copertă personalizată, adaugă mai întâi o fotografie într-o secțiune vizibilă.")
                    if (photo != null || external) button("Elimină imaginea de copertă",false) {
                        if (valid()) {
                            exp.put("coverMediaId",JSONObject.NULL).put("coverImageUrl",JSONObject.NULL)
                            show()
                        }
                    }
                }
            }
            1 -> {
                if (mode != "matched" && mode != "panels") {
                    text("Pentru personalizarea sigiliului, folosește un plic asortat sau panouri.")
                    button("Alege plicul asortat",false) { chooseMode("matched"); show() }
                    done()
                } else {
                    val letters = input("Monogramă",exp.planString("monogram").orEmpty(),limit=12)
                    change(letters) { exp.put("monogram",it.ifBlank { null } ?: JSONObject.NULL) }
                    val shades = listOf("#B78136","#941C28","#545A1E")
                    text("Culoare",true)
                    val swatches = LinearLayout(activity)
                    val names = listOf("Auriu","Roșu","Verde")
                    lateinit var colorField: EditText
                    shades.forEachIndexed { index, hex ->
                        val sample = exp.studioCopy().put("accentColor",hex)
                        val seal = CoverPanels(activity,sample,true,snapshot.openingInitials(),stockDefault)
                        val swatch = object : View(activity) {
                            private val badge = ui.setupIcon("tick",20,ui.paper)
                            private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = ui.brandColor }
                            private val outline = ui.box(PAPER,ui.directoryRule,16)
                            private val active = ui.box(PAPER,PLUM,16)
                            override fun onDraw(canvas: Canvas) {
                                val border = if (isSelected) active else outline
                                border.setBounds(0,ui.px(7),width,height)
                                border.draw(canvas)
                                seal.guestSeal(canvas,width/2f,height*.52f,minOf(height,width)*.36f)
                                if (isSelected) {
                                    canvas.save()
                                    canvas.translate(width-ui.px(19).toFloat(),ui.px(17).toFloat())
                                    canvas.drawCircle(0f,0f,ui.px(16).toFloat(),paint)
                                    canvas.translate(-badge.bounds.exactCenterX(), -badge.bounds.exactCenterY())
                                    badge.draw(canvas)
                                    canvas.restore()
                                }
                            }
                        }.apply {
                            isFocusable = true
                            contentDescription = "Sigiliu " + names[index].lowercase()
                            isSelected = exp.optString("accentColor").equals(hex,true)
                            setOnClickListener { colorField.setText(hex) }
                        }
                        samples += Triple(hex,sample,swatch)
                        swatches.addView(swatch,LinearLayout.LayoutParams(0,ui.px(131),1f).apply {
                            if (index > 0) marginStart = ui.px(12)
                        })
                    }
                    add(swatches,9)
                    done()
                    colorField = color("Culoarea sigiliului","accentColor")
                    choice("Stilul sigiliului",seals,"sealStyle")
                    button("Folosește inițialele automate · " + snapshot.openingInitials(),false) { letters.setText("") }
                }
            }
            2 -> {
                if (mode == "direct") text("Deschiderea directă sare peste animație. Viteza se aplică unui plic sau panourilor.")
                val rates = listOf(2800,1800,1000)
                row(listOf("Lent","Normal","Rapid"),rates.indexOf(exp.getInt("durationMs")), replaceDuration=true) {
                    exp.put("durationMs",rates[it]); show()
                }
                val caption = text("Durată în milisecunde",true)
                val time = formInput(caption,exp.getInt("durationMs").toString(),InputType.TYPE_CLASS_NUMBER,4)
                val fieldWidth = maxOf(ui.minTouch * 2,
                    kotlin.math.ceil(time.paint.measureText("8888")).toInt() + ui.gap(52))
                if (caption.paint.measureText(caption.text.toString()) + ui.gap(18) + fieldWidth <= ui.px(444)) {
                    ui.content.removeView(caption)
                    add(LinearLayout(activity).apply {
                        gravity = Gravity.CENTER_VERTICAL
                        addView(caption,LinearLayout.LayoutParams(0,-2,1f))
                        addView(time,fieldWidth,-2)
                    },10)
                } else add(time,8)
                change(time) { value ->
                    val duration = value.toIntOrNull()?.takeIf { it in 700..3200 }
                    if (duration != null) exp.put("durationMs",duration)
                    presets.forEachIndexed { index, (control,badge) ->
                        speed(control,badge,duration == rates[index])
                    }
                }
                checks.add {
                    val ok = (time.entryValue.toIntOrNull() ?: 0) in 700..3200
                    if (!ok) activity.editError(time,"Alege între 700 și 3200.")
                    ok
                }
                val animations = ValueAnimator.areAnimatorsEnabled()
                val motion = Switch(activity).apply {
                    ui.style(this,22,520,false,INK)
                    text = "Redu mișcarea"
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    minHeight = ui.controlHeight(69)
                    switchPadding = ui.px(12)
                    isChecked = reduced || !animations
                    isEnabled = animations
                    thumbTintList = android.content.res.ColorStateList.valueOf(android.graphics.Color.WHITE)
                    trackTintList = android.content.res.ColorStateList(
                        arrayOf(intArrayOf(android.R.attr.state_checked),intArrayOf()),
                        intArrayOf(if (ui.dark) 0xff478361.toInt() else 0xff437957.toInt(),ui.directoryMuted))
                    setOnCheckedChangeListener { _, checked -> reduced = checked }
                }
                add(motion,8)
                directoryDivider()
                button("Repetă",false) { if (valid()) preview() }.apply {
                    val play = requireNotNull(activity.getDrawable(R.drawable.studio_play)).mutate()
                    play.setTint(ui.brandColor)
                    play.setBounds(0, 0, ui.iconPx(29), ui.iconPx(29))
                    centerIcon(this,play)
                }
                text(if (!animations) "Telefonul a oprit animațiile. Previzualizarea trece direct la invitație."
                    else "Doar pentru previzualizare. Invitații folosesc setările de mișcare de pe telefonul lor.")
                done()
            }
            else -> {
                mapOf("background" to "Fundal","surface" to "Suprafață","accent" to "Accent","text" to "Text")
                    .forEach { (key,label) -> color(label,key,colors) }
                choice("Font titlu",linkedMapOf("display" to "Expresiv","sans" to "Simplu"),"headingFont",design)
                if (config.isNull("spacing")) config.put("spacing",design.optString("spacing","comfortable"))
                choice("Spațiere",linkedMapOf("compact" to "Compactă","comfortable" to "Normală","airy" to "Aerisită"),"spacing",config)
                checks.add {
                    config.put("colors",colors).put("editorStyle",design.put("spacing",config.getString("spacing")))
                        .put("typography",(config.optJSONObject("typography") ?: JSONObject()).put("heading",design.getString("headingFont")))
                    true
                }
                done()
            }
        }
    }
}
