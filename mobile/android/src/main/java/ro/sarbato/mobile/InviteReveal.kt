package ro.sarbato.mobile

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.*
import android.view.View
import android.widget.FrameLayout
import org.json.JSONObject

internal fun InviteActivity.reveal(data: JSONObject, replay: Boolean = false, done: () -> Unit) {
    val experience = data.getJSONObject("invitation").optJSONObject("experience")
    fun finishOpening(source: String) {
        if (link?.markedOpen == true && !replay) return done()
        request({ target ->
            val delivered = recordGuestInteraction {
                publicLink("/guest/invitation-open", "POST", body("token" to target.token,
                    "source" to source, "idempotencyKey" to if (replay) java.util.UUID.randomUUID().toString() else target.openKey))
            }
            if (delivered) target.markedOpen = true
            data
        }) { done() }
    }
    if (experience == null || !experience.optBoolean("enabled") || experience.optString("opening") == "direct" ||
        (!replay && (!data.getJSONObject("interaction").optBoolean("shouldPlayReveal") || !ValueAnimator.areAnimatorsEnabled()))) {
        finishOpening("direct")
        return
    }
    if (experience.optString("opening") == "panels" ||
        experience.planString("opening") == null && experience.optString("style") == "split_panels") {
        guestPanels(experience, data.getJSONObject("invitation"), if (replay) done else ({ finish() })) {
            finishOpening(if (replay) "replay" else it)
        }
        return
    }
    guestEnvelope(experience, data.getJSONObject("invitation"),
        "Pentru " + data.getJSONObject("household").getString("name"),
        if (replay) done else ({ finish() })) { source ->
        finishOpening(if (replay) "replay" else source)
    }
}

private fun JSONObject.openingHero() = optJSONObject("document")?.planItems("sections")
    ?.firstOrNull { it.optBoolean("visible",true) && it.studioKind() == "hero" }?.optJSONObject("content")

internal fun JSONObject.openingHue() = openingHero()?.stationeryHue() ?: 0

internal fun JSONObject.openingInitials(): String {
    val name = openingHero()?.planString("names") ?: return "✧"
    return name.trim().split(Regex("\\s+(?:&|și)\\s+",RegexOption.IGNORE_CASE)).take(2)
        .joinToString("") { part -> if (part.isEmpty()) "" else part.substring(0,Character.offsetByCodePoints(part,0,1)) }
        .uppercase(java.util.Locale.forLanguageTag("ro")).ifBlank { "✧" }
}

// Material column of src/lib/invitations/atelier.ts, keyed by template rather than gallery position.
// Resolve "paper" for rendering only so the saved selection follows later template changes.
internal fun openingStock(template: String) = when (template) {
    "arcasi", "broscuta", "delta", "dunare", "lotus", "puiet", "ramen",
    "retragere", "sauna", "sfintire", "sushi", "volei" -> "bamboo"
    "adunare", "avionas", "coaching", "ecuson", "magnet", "padel", "plan",
    "primazi", "santier", "solartech", "targu", "urbanism", "zmeie" -> "blueprint"
    "ateneu", "batic", "brosa", "candela", "colind", "confirmare", "decou",
    "gutui", "hora", "iftar", "nouazeci", "orgabiserica", "paun", "paunita",
    "puisor", "rodie", "scoarta", "terasaverde", "timp" -> "brocade"
    "atelier", "bibliobuz", "copilarie", "cort", "expo", "far", "jurasic",
    "kimono", "magarus", "mosor", "pensiune", "pictura", "rasarit", "regata",
    "safari", "saptezeci", "solar", "suvita", "tabara", "telecabina", "velier",
    "vernissage", "voluntari" -> "canvas"
    "angrenaj", "banda", "circuit", "gaming", "gantera", "incarcare", "motocicleta",
    "onlineconf", "paleta", "robot", "sprint", "tastatura", "velodrom" -> "carbon"
    "admitere", "benzi", "bunvenit", "carusel", "confetti", "gelato", "ghiozdan",
    "gogosi", "gradinita", "improv", "labute", "locjoaca", "miere", "morisca",
    "pinata", "secret" -> "confetti"
    "bere", "bufnita", "cafea", "melc", "pirat", "prajitorie", "prisaca",
    "strugurel", "struguri", "stup", "tinta", "turta", "veverita", "vie",
    "vinoteca" -> "cork"
    "carabina", "comedie", "constructii", "crampoane", "meserii", "optclase", "pedale",
    "podcastlive", "scoala", "sindicat", "tandem", "tatic", "titirez", "troc",
    "western" -> "denim"
    "arcade", "aur", "boboci", "bowling", "casetofon", "cincizeci", "clopotel",
    "cununa", "disco", "emisie", "firma", "jubileu", "karaoke", "majorat",
    "porumbel", "startup", "steluta", "vinil", "viniluri" -> "foil"
    "bistro", "brunch", "buburuza", "capsuni", "cirese", "ferma", "gospodari",
    "inghetata", "turtita", "vecini", "volan", "zmeurel" -> "gingham"
    "cristal15", "cristelnita", "diamant60", "forum", "glob", "laborator", "lentile",
    "oradea", "pescuit", "picatura", "ploaie", "polara", "prisma", "salina",
    "schi", "sediu", "spalatorie", "stiinta", "vitraliu" -> "glass"
    "binoclu", "bostan", "brutar", "busola", "busolaverde", "colac", "depozit",
    "insula", "linogravura", "maia", "pizza", "rulota", "tractor", "vulpisor" -> "kraft"
    "busuioc", "ceai", "cicoare", "clopotelmic", "corset", "domeniu", "frivolite",
    "lacramioare", "marama", "naframa", "nalba", "nasi", "padrini", "promisiuni",
    "punti", "trusou", "voal" -> "lace"
    "amintirea", "cartepostala", "cazanele", "condei", "doctorat", "editorial", "hartie",
    "hartiean", "herbar", "lauri", "maluri", "origami", "poezie", "presa",
    "timbre", "tipar", "tramvai", "zbor" -> "laid"
    "album", "alumni", "barbier", "baschet", "berlina", "butoni", "carte",
    "catalog", "corvin", "croaziera", "detectiv", "expres", "gol", "hipic",
    "intoarcere", "lesa", "manusa", "masina", "mentor", "mocanita", "opinci",
    "piele", "plosca", "potcoava", "rezident", "rock", "telefon" -> "leather"
    "altita", "bilant", "bujor", "cas", "cina", "ciocarlie", "clop",
    "cobza", "croitorie", "golf", "hram", "livada", "macheta", "masaindoi",
    "morarita", "mot", "oas", "ospat", "paste", "razboi", "reculegere",
    "spice", "steag", "verisori" -> "linen"
    "cetate", "fatada", "gambit", "muzeu", "receptie", "roata", "santorini" -> "marble"
    "argint", "ascensor", "capsula", "caseta", "casti", "cosmos", "deceniu",
    "domino", "douazeci", "fabrici", "fanfarista", "jazz", "lingurita", "maraton",
    "mitzvah", "mixolog", "orbita", "premii", "produs", "reparatii", "role",
    "spatiu", "traduceri" -> "metal"
    "afaceri", "baric", "cabanaalba", "calut", "castor", "casuta", "ciuperci",
    "inima", "lemnan", "maramures", "marioneta", "moara", "mobila", "moriscaapa",
    "nucuta", "padure", "radacini", "recital", "sahrapid", "stejar", "teasc",
    "violoncel", "zestre" -> "oak"
    "cosmetica", "faleza", "fluture", "inger", "mir", "nasibotez", "norisor",
    "patine", "perla", "portelan", "portelan20", "ratusca", "scoica", "spumant",
    "surpriza", "unicorn", "ursitoare" -> "pearl"
    "bratara", "dalii", "florarie", "garden", "ghiocei", "hortensii", "lalele",
    "lavanda", "mesteacan", "mure", "nuferi", "onomastica", "optmartie", "plante",
    "randunica", "salcam", "sanziene", "scara", "valentin", "vulpe" -> "petal"
    "abis", "balena", "caiac", "culoar", "delfin", "dinoatelier", "lumini",
    "pescarie", "piscina", "sirena", "submarin", "testoasa" -> "scales"
    "balerina", "balet", "cala", "evantai", "lampioane", "lebada", "libelula",
    "liliac", "moda", "pelican", "pulsar", "rasfat", "ritmica", "sakura",
    "salcie", "scalda", "tango", "unghii", "vidra" -> "silk"
    "atelierfoto", "creta", "dovleac", "eclipsa", "floaredecolt", "jar", "kintsugi",
    "lanterna", "negativ", "orologiu" -> "slate"
    "minimal" -> "smooth"
    "amalfi", "brancovenesc", "cerc", "cheie", "cocosel", "cucuteni", "lut",
    "lutars", "olarit", "patruzeci", "riad", "tenis", "ulcior", "ulei" -> "terra"
    "bunic", "bursuc", "cabana", "casmir", "martisor", "masti", "mioara",
    "mossecret", "motan", "nicolae", "saniuta", "taraf", "toamna" -> "tweed"
    "aplaud", "bal", "banchet", "basme", "biliard", "burlaci", "cacao",
    "carnaval", "catifea", "cerb", "cercei", "cinema", "clopot", "cor",
    "craciun", "croi", "cununi", "doistele", "gramofon", "intrebare", "iris",
    "lautari", "licitatie", "licurici", "magie", "magnolia", "nocturne", "opera",
    "parfum", "peles", "pian", "proiector", "rubin40", "safir", "salba",
    "stea", "teatru", "trufe", "verighete", "vioara" -> "velvet"
    else -> "cotton"
}

internal fun openingCoverAlpha(progress: Float) = 1f - ((progress - .08f) / .48f).coerceIn(0f, 1f)

internal fun EntryUi.openingPanels(experience: JSONObject, panelWidth: Int, snapshot: JSONObject,
    studio: Studio? = null, autoPlay: Boolean = false, finish: (String) -> Unit) {
    val design = snapshot.getJSONObject("settings")
    val template = design.optString("template")
    val hero = snapshot.getJSONObject("document").planItems("sections")
        .firstOrNull { it.optBoolean("visible", true) && it.studioKind() == "hero" }
    val cover = experience.planString("coverMediaId")?.let { id ->
        if (studio != null) StudioPhotoView(studio, id).apply {
            crop = StudioCrop()
            contentDescription = "Coperta invitației"
        } else (activity as? InviteActivity)?.guestArtwork(id, cover = true)
    }
    val opening = experience.planString("opening")
    val illustrated = cover == null && (opening == "model" ||
        opening == null && experience.optString("style") == "envelope") && stationery(design) != null
    val artwork: FrameLayout
    val update: (Float) -> Unit
    if (illustrated) {
        artwork = FrameLayout(activity)
        val hue = snapshot.openingHue()
        artwork.contentDescription = "Coperta ilustrată a invitației"
        val inside = StationeryImage(activity, template, 1, hue)
        val front = StationeryImage(activity, template, 0, hue)
        artwork.setBackgroundColor(design.studioInk("background", PLUM))
        artwork.addView(inside, -1, -1)
        artwork.addView(front, -1, -1)
        update = { progress ->
            front.alpha = openingCoverAlpha(progress)
        }
        val size = minOf(panelWidth, maxOf(px(210), height * 30 / 100))
        add(artwork, size, size * 204 / 100, px(26))
    } else {
        val split = opening == "panels" || opening == null && experience.optString("style") == "split_panels"
        val width = if (split) minOf(panelWidth, openingPaperWidth()) else panelWidth
        val paperWidth = if (split) width else width * 86 / 100
        val paper = cover ?: hero?.let {
            val card = if (split) null else envelopeCard(it, design, paperWidth)
            (card ?: invitationSection(it, design, paperWidth, studio)).also { page ->
                renderDecorations(page, it.getJSONObject("content"), design.studioInk("accent", PLUM), studio)
            }
        } ?: View(activity).apply { setBackgroundColor(this@openingPanels.paper) }
        paper.importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        val backgroundColor = experience.optString("backgroundColor").studioColor(this.paper)
        if (split) {
            val doors = CoverPanels(activity, experience, fallback = snapshot.openingInitials(),
                stockDefault = openingStock(template), portrait = true)
            artwork = FrameLayout(activity).apply {
                background = box(backgroundColor)
                clipToOutline = true
                addView(paper, FrameLayout.LayoutParams(-1, if (cover != null) -1 else -2, android.view.Gravity.CENTER))
                addView(doors, -1, -1)
            }
            update = { doors.progress = it }
            add(artwork, width, width * 204 / 100, px(26))
        } else {
            val scene = EnvelopeScene(activity, experience, snapshot, template)
            scene.setBackgroundColor(backgroundColor)
            scene.contentDescription = "Plicul invitației"
            scene.addView(paper, paperWidth, if (cover != null || hero == null) paperWidth * 137 / 100 else -2)
            artwork = scene
            update = { scene.progress = it }
            add(scene, width, (height - px(275) - 3 * minTouch).coerceIn(px(440), px(646)), px(26))
        }
    }
    experience.planString("frontMessage")?.let { add(text(it, 23, 460), panelWidth, top = px(15)) }
    var animation: ValueAnimator? = null
    var finished = false
    artwork.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
        override fun onViewAttachedToWindow(view: View) = Unit
        override fun onViewDetachedFromWindow(view: View) {
            animation?.cancel()
            animation = null
        }
    })
    fun complete(source: String) {
        if (!finished && !activity.isDestroyed && !activity.isFinishing && artwork.isAttachedToWindow) {
            finished = true
            animation?.cancel()
            finish(source)
        }
    }
    lateinit var open: android.widget.Button
    fun play() {
        open.isEnabled = false
        if (!ValueAnimator.areAnimatorsEnabled()) complete("skip")
        else animation = ValueAnimator.ofFloat(0f, 1f).apply {
            duration = experience.optLong("durationMs", 1800L).coerceIn(700L, 3200L)
            addUpdateListener {
                val progress = it.animatedValue as Float
                update(progress)
                if (progress >= 1f) complete("cover")
            }
            start()
        }
    }
    val openLabel = snapshot.openingHero()?.planString("openLabel") ?: "Deschide invitația"
    open = action(openLabel) { play() }
    if (autoPlay && studio != null) artwork.post {
        if (artwork.isAttachedToWindow && !finished) play()
    } else add(open, panelWidth, top = px(21))
    if (ValueAnimator.areAnimatorsEnabled()) add(action("Sari peste animație", false) { complete("skip") }, panelWidth, top = px(21))
}

/** One shared, deterministic surface for the three editor tools and the guest reveal. */
internal class CoverPanels(context: Context, private val experience: JSONObject,
                           private val zoom: Boolean = false, private val fallback: String = "✧",
                           private val stockDefault: String = "cotton",
                           private val portrait: Boolean = false) : View(context) {
    init { importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_YES; refreshLabel() }
    fun refreshLabel() {
        val style = when (experience.optString("opening")) {
            "panels" -> "Două panouri"
            "direct" -> "Deschidere directă"
            else -> "Plic"
        }
        val stamp = when (experience.optString("sealStyle")) {
            "botanical" -> "botanic"
            "sunburst" -> "cu raze de soare"
            "knot" -> "cu nod"
            else -> "cu monogramă"
        }
        contentDescription = "$style, sigiliu $stamp, " + (experience.planString("monogram") ?: fallback)
    }
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val path = Path()
    private var material = ""
    private var grain: Shader? = null
    var progress = 0f
        set(value) { field = value; invalidate() }

    private fun tone(color: Int, amount: Float): Int {
        fun channel(value: Int) = (value + (if (amount > 0) 255 - value else value) * amount).toInt().coerceIn(0,255)
        return Color.rgb(channel(Color.red(color)), channel(Color.green(color)), channel(Color.blue(color)))
    }

    private fun stock(kind: String): Shader? {
        if (kind == material) return grain
        material = kind
        if (kind == "smooth") { grain = null; return null }
        val tile = Bitmap.createBitmap(96,96, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(tile)
        val random = java.util.Random(kind.hashCode().toLong())
        val pen = Paint(Paint.ANTI_ALIAS_FLAG)
        repeat(2100) {
            pen.color = if (random.nextBoolean()) 0x21ffffff else 0x19000000
            canvas.drawPoint(random.nextFloat()*96, random.nextFloat()*96, pen)
        }
        pen.color = 0x18ffffff
        val interval = when (kind) {
            "blueprint", "gingham", "brocade", "bamboo" -> 12
            "linen", "canvas", "cotton", "denim", "paper" -> 4
            else -> 6
        }
        for (i in 0 until 96 step interval) {
            val x = i.toFloat()
            when (kind) {
                "confetti", "foil", "petal", "cork", "leather", "terra" ->
                    random.nextFloat().times(90f).let { top -> canvas.drawOval(x, top, x+4, top+3, pen) }
                "marble", "oak", "silk", "pearl", "velvet", "glass", "slate" -> {
                    pen.style = Paint.Style.STROKE
                    path.reset()
                    path.moveTo(x, 0f)
                    path.cubicTo(x-9, 20f, x+9, 76f, x, 96f)
                    canvas.drawPath(path, pen)
                }
                "lace", "scales" -> for (j in 0 until 96 step 12) {
                    pen.style = Paint.Style.STROKE
                    canvas.drawCircle(x,j.toFloat(),5f,pen)
                }
                "carbon", "tweed", "denim" -> canvas.drawLine(0f, x, 96f, x + 96f, pen)
                else -> {
                    canvas.drawLine(0f,x,96f,x,pen)
                    if (kind !in setOf("laid","metal")) canvas.drawLine(x,0f,x,96f,pen)
                }
            }
        }
        grain = BitmapShader(tile, Shader.TileMode.REPEAT, Shader.TileMode.REPEAT)
        return grain
    }

    // Uneven edge and paired highlights follow the same contour at thumbnail and zoom scales.
    private val rim by lazy {
        Path().apply {
            for (step in 0 until 144) {
                val angle = step * Math.PI / 72
                val radius = 98 + 2.8 * kotlin.math.sin(7 * angle) + 1.8 * kotlin.math.cos(12 * angle)
                val x = (kotlin.math.cos(angle) * radius).toFloat()
                val y = (kotlin.math.sin(angle) * radius).toFloat()
                if (step == 0) moveTo(x,y) else lineTo(x,y)
            }
            close()
        }
    }

    internal fun guestTexture(): Shader? =
        stock(experience.optString("texture", "paper").let { if (it == "paper") stockDefault else it })

    internal fun guestSeal(canvas: Canvas, x: Float, y: Float, radius: Float) {
        paint.reset()
        paint.isAntiAlias = true
        seal(canvas, x, y, radius, experience.optString("accentColor").studioColor(0xfff06449.toInt()))
    }

    private fun seal(canvas: Canvas, x: Float, y: Float, radius: Float, wax: Int) {
        canvas.save()
        canvas.translate(x,y)
        canvas.scale(radius/100f,radius/100f)
        paint.style = Paint.Style.FILL
        canvas.save()
        canvas.translate(1f,6f)
        paint.color = 0x55000000
        canvas.drawPath(rim,paint)
        canvas.restore()
        paint.shader = LinearGradient(-75f,-82f,72f,88f,
            intArrayOf(tone(wax,.82f),wax,tone(wax,-.46f),tone(wax,.42f),tone(wax,-.56f)),
            null,Shader.TileMode.CLAMP)
        canvas.drawPath(rim,paint)
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = 2.5f
        paint.shader = null
        paint.color = tone(wax,-.36f)
        canvas.drawPath(rim,paint)
        paint.style = Paint.Style.FILL
        paint.shader = RadialGradient(0f,0f,93f,
            intArrayOf(tone(wax,.12f),wax,tone(wax,-.46f),tone(wax,.52f),tone(wax,-.29f),tone(wax,.21f)),
            floatArrayOf(0f,.65f,.76f,.81f,.86f,1f), Shader.TileMode.CLAMP)
        canvas.drawCircle(0f,0f,91f,paint)
        paint.shader = null
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = 2f
        paint.color = tone(wax,.76f)
        canvas.drawArc(-90f,-90f,90f,90f,181f,112f,false,paint)
        paint.color = tone(wax,-.47f)
        canvas.drawArc(-90f,-90f,90f,90f,7f,129f,false,paint)
        paint.color = readableStudioInk(wax, Color.WHITE)
        paint.strokeCap = Paint.Cap.ROUND
        when (experience.optString("sealStyle","monogram")) {
            "sunburst" -> repeat(24) {
                canvas.drawLine(0f,-70f,0f,if (it%2 == 0) -49f else -56f,paint)
                canvas.rotate(15f)
            }
            "knot" -> repeat(4) {
                canvas.drawOval(-40f,-72f,40f,12f,paint)
                canvas.rotate(90f)
            }
            else -> repeat(2) {
                canvas.drawArc(-62f,-59f,62f,59f,47f,86f,false,paint)
                if (experience.optString("sealStyle") == "botanical") {
                    canvas.save()
                    canvas.rotate(-32f)
                    repeat(5) {
                        paint.style = Paint.Style.FILL
                        canvas.drawOval(-4f,45f,3f,57f,paint)
                        canvas.drawOval(-4f,60f,3f,72f,paint)
                        canvas.rotate(16f)
                    }
                    paint.style = Paint.Style.STROKE
                    canvas.restore()
                }
                canvas.rotate(180f)
            }
        }
        val letters = experience.planString("monogram") ?: fallback
        paint.style = Paint.Style.FILL
        paint.textAlign = Paint.Align.CENTER
        paint.typeface = invitationTypeface(resources)
        paint.textSize = 64f
        paint.textSize *= minOf(1f, 124f/paint.measureText(letters).coerceAtLeast(1f))
        val baseline = -(paint.ascent()+paint.descent())/2
        val ink = paint.color
        paint.color = tone(wax,-.54f)
        canvas.drawText(letters,1.4f,baseline+2.8f,paint)
        paint.color = ink
        canvas.drawText(letters,0f,baseline,paint)
        canvas.restore()
    }

    override fun onDraw(canvas: Canvas) {
        val w = width.toFloat()
        val h = height.toFloat()
        val panel = experience.optString("panelColor").studioColor(PLUM)
        val wax = experience.optString("accentColor").studioColor(0xfff06449.toInt())
        val paper = experience.optString("backgroundColor").studioColor(PAPER)
        val texture = guestTexture()
        val envelope = experience.optString("opening") != "panels" && experience.optString("style") != "split_panels"
        val x = w/2
        val y = h/2
        val a = minOf(w*.40f,h*.48f)
        val b = a*.74f
        val t = progress
        paint.reset()
        paint.isAntiAlias = true
        if (portrait) {
            drawSplitDoors(canvas, w, h, panel, texture, t) { cx, cy, radius ->
                seal(canvas, cx, cy, radius, wax)
            }
            return
        }
        canvas.drawColor(paper)
        if (texture != null) {
            paint.shader = texture
            canvas.drawRect(0f,0f,w,h,paint)
            paint.shader = null
        }
        if (zoom) canvas.scale(1.95f,1.95f,x,y)
        canvas.save()
        path.reset()
        path.addRoundRect(x-a,y-b,x+a,y+b,a*.065f,a*.065f,Path.Direction.CW)
        canvas.clipPath(path)
        paint.shader = LinearGradient(x-a,y-b,x+a,y+b,tone(panel,.1f),tone(panel,-.28f),Shader.TileMode.CLAMP)
        canvas.drawRect(x-a,y-b,x+a,y+b,paint)
        paint.shader = null
        if (envelope) {
            paint.color = paper
            canvas.drawRect(x-a*.91f,y-b*.9f,x+a*.91f,y+b,paint)
            paint.color = panel
            path.reset()
            path.moveTo(x-a,y-b)
            path.lineTo(x,y+b*.51f)
            path.lineTo(x+a,y-b)
            path.lineTo(x+a,y+b)
            path.lineTo(x-a,y+b)
            path.close()
            canvas.drawPath(path,paint)
            paint.color = tone(panel,-.12f)
            path.reset()
            path.moveTo(x-a,y+b)
            path.lineTo(x,y-b*.18f)
            path.lineTo(x+a,y+b)
            canvas.drawPath(path,paint)
            path.reset()
            path.moveTo(x-a,y-b)
            val flap = kotlin.math.cos((t / .65f).coerceIn(0f,1f) * Math.PI / 2).toFloat()
            path.lineTo(x-a*.1f,y-b+1.31f*b*flap)
            path.quadTo(x,y-b+1.46f*b*flap,x+a*.1f,y-b+1.31f*b*flap)
            path.lineTo(x+a,y-b)
            path.close()
            canvas.save()
            canvas.translate(0f,b*.055f)
            paint.color = 0x55000000
            canvas.drawPath(path,paint)
            canvas.restore()
            // The shadow above uses reduced alpha. The folded paper is opaque.
            paint.alpha = 255
            paint.shader = LinearGradient(x,y-b,x,y+b*.5f,tone(panel,.09f),tone(panel,-.09f),Shader.TileMode.CLAMP)
            canvas.drawPath(path,paint)
            paint.shader = null
            paint.style = Paint.Style.STROKE
            paint.color = tone(panel,.32f)
            paint.strokeWidth = a*.006f
            canvas.drawPath(path,paint)
            paint.style = Paint.Style.FILL
        } else {
            paint.color = paper
            canvas.drawRect(x-a*t-1f,y-b,x+a*t+1f,y+b,paint)
        }
        paint.shader = texture
        if (texture != null) canvas.drawRect(x-a,y-b,x+a,y+b,paint)
        paint.shader = null
        canvas.restore()
        val scale = (1-3*t).coerceAtLeast(0f)
        if (scale > 0f && experience.optString("opening") != "direct")
            seal(canvas,x,y+if (envelope) b*(.18f-t) else 0f,a*(if (zoom) .38f else .31f)*scale,wax)
    }
}
