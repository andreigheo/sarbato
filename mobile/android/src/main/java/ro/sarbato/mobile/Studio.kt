package ro.sarbato.mobile

import android.content.Context
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.*
import org.json.JSONArray
import org.json.JSONObject
import java.text.Normalizer
import java.util.ArrayDeque
import java.util.UUID

internal data class StudioTemplate(val id: String, val name: String, val detail: String,
    val type: String, val art: Boolean, val design: JSONObject)

// For portrait artwork, keep the focal point in the frame when filling a shorter tile.
private val featuredCovers = linkedMapOf("bujor" to 0f, "amalfi" to 0f, "livada" to .2f, "perla" to .24f)

internal object TemplateLibrary {
    @Volatile private var cache: List<StudioTemplate>? = null
    fun load(context: Context): List<StudioTemplate> = cache ?: run {
        CatalogClassification.load(context)
        val array = JSONArray(context.assets.open("catalog.json").bufferedReader().use { it.readText() })
        List(array.length()) { i ->
            val t = array.getJSONObject(i)
            StudioTemplate(t.getString("id"), t.getString("name"), t.getString("description"),
                t.getString("event"), t.getBoolean("art"), t.getJSONObject("design"))
        }.also { cache = it }
    }
}

private fun WorkspaceFlow.catalogLoading() {
    val gutter = ui.px(12)
    val tileWidth = (ui.px(456) - gutter) / 2
    val tileHeight = tileWidth * 96 / 100
    val tint = if (ui.dark) ui.directoryTint else 0xffe6e1e4.toInt()
    repeat(2) { line ->
        val row = LinearLayout(activity).apply {
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        }
        repeat(2) { index ->
            val cell = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.START
            }
            val placeholder = ImageView(activity).apply {
                background = ui.box(tint, radius = 18)
                setImageResource(R.drawable.studio_photo)
                setColorFilter(ui.brandColor)
                imageAlpha = 84
                ui.fitIcon(this, 105, tileWidth, tileHeight)
            }
            cell.addView(placeholder, tileWidth, tileHeight)
            cell.addView(View(activity).apply { background = ui.box(tint, radius = 10) },
                LinearLayout.LayoutParams(tileWidth * 70 / 100, ui.px(17)).apply { topMargin = ui.px(12) })
            row.addView(cell, LinearLayout.LayoutParams(tileWidth, -2).apply { if (index == 1) marginStart = gutter })
        }
        ui.add(row, ui.px(456), top = ui.gap(if (line == 0 && roomyPortrait) 72 else 37))
    }
    if (android.animation.ValueAnimator.areAnimatorsEnabled()) {
        ui.add(ProgressBar(activity).apply {
            indeterminateTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, ui.px(54), ui.px(54), ui.gap(55))
    }
    text("Se încarcă modelele…", true).apply {
        gravity = Gravity.CENTER
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    }
}

internal fun WorkspaceFlow.studio(fromPlan: Boolean = false, catalogReturn: CatalogReturn? = null) {
    val endpoint = path("/invitation-site")
    val context = activity.applicationContext
    val recovery = StudioRecovery(this)
    val retry: ((Throwable) -> Unit)? = if (catalogReturn == null) null else { error ->
        if (error is ApiError && error.status in setOf(403, 404)) restricted()
        else {
            sectionPage("Biblioteca de modele", { home() })
            saveForm = { catalogReturn }
            text("Nu am putut verifica accesul la bibliotecă.")
            button("Încearcă din nou") { catalogReturn.restore(this) }
        }
    }
    request(failure = retry, call = {
        val site = fetch(endpoint)
        require(site === JSONObject.NULL || site is JSONObject && site.getString("workspaceId") == event.id)
        Triple(TemplateLibrary.load(context), site as? JSONObject, if ("invitation.write" in event.capabilities && event.status == "active") recovery.read() else null)
    }) { (models, site, local) ->
        if (fromPlan && (site?.planString("status") != "draft" || site.optJSONObject("draft") == null)) {
            plan()
            return@request
        }
        val session = Studio(this, models, site, fromPlan)
        session.start(local, catalogReturn)
    }
}

internal fun JSONObject.studioCopy() = JSONObject(toString())
internal fun String.studioColor(default: Int = PLUM): Int =
    if (matches(Regex("#[0-9a-fA-F]{6}"))) Color.parseColor(this) else default

internal class Studio(val flow: WorkspaceFlow, val models: List<StudioTemplate>, val site: JSONObject?,
                      val fromPlan: Boolean = false) {
    private fun returnToOrganizer() { if (fromPlan) flow.plan() else flow.home() }

    val event = flow.event
    val endpoint = flow.path("/invitation-site")
    val canWrite = "invitation.write" in event.capabilities && event.status == "active"
    private val source = site?.optJSONObject("draft") ?: site?.optJSONObject("published")
    val version = site?.planVersion()
    private val undo = ArrayDeque<String>()
    private val redo = ArrayDeque<String>()
    var draft = body("slug" to (site?.getString("slug") ?: "eveniment-${event.id}"),
        "defaultLanguage" to (site?.getString("defaultLanguage") ?: "ro"),
        "availableLanguages" to (site?.getJSONArray("availableLanguages") ?: JSONArray().put("ro")),
        "accessPolicy" to (site?.getString("accessPolicy")?.uppercase() ?: "TOKEN_ONLY"),
        "document" to (source?.getJSONObject("document") ?: body("sections" to JSONArray().put(
            body("id" to "hero", "type" to "hero", "title" to "Copertă", "visible" to true,
                "content" to body("names" to event.title, "date" to event.eventDate.orEmpty(),
                    "venue" to event.location.orEmpty(),
                    "eyebrow" to (if (event.eventType == "wedding") "Ne căsătorim" else event.eventTypeLabel)))))),
        "settings" to (source?.getJSONObject("settings") ?: body("template" to "classic"))).studioCopy()
        private set
    private val initial = draft.toString()
    val modified get() = draft.toString() != initial
    val settings get() = draft.getJSONObject("settings")
    val sections get() = draft.getJSONObject("document").getJSONArray("sections")
    val current get() = models.firstOrNull { it.id == settings.optString("template") }
    private val pref = flow.activity.getSharedPreferences("catalog", Context.MODE_PRIVATE)
    private val scope = flow.access.identity.userId
    private val legacy get() = pref.getStringSet(scope, emptySet()).orEmpty().filter { id -> models.any { it.id == id } }.toSet()
    private var synced: Set<String>? = null
    internal var filters = StudioFilters()
    private var unavailable = false
    private val saved get() = synced ?: pref.getStringSet("synced-$scope", emptySet()).orEmpty() + legacy

    private fun favorites(ids: Set<String> = emptySet(), add: Boolean = true,
                          onUnconfirmed: (() -> Unit)? = null, done: () -> Unit) {
        if (ids.isNotEmpty()) flow.checkpointEditor()
        flow.request(inlineProgress = ids.isEmpty(), call = {
            val route = "/me/invitation-favorites"
            fun parse(response: Any): Set<String> {
                val data = response as JSONObject
                check(data.getString("userId") == scope)
                return data.officeStrings("templateIds").toSet()
            }
            if (ids.isNotEmpty()) {
                val payload = body("expectedUserId" to scope, "favorite" to add, "templateIds" to JSONArray(ids.toList()))
                parse(fetch(route, "PATCH", payload))
            }
            parse(fetch(route)).also { list -> check(ids.all { (it in list) == add }) }
        }, failure = {
            unavailable = true
            if (ids.isEmpty()) done() else {
                onUnconfirmed?.invoke()
                flow.message("Modificarea nu a putut fi confirmată. Reîncarcă modelele salvate.")
            }
        }) { list ->
            unavailable = false
            synced = list
            pref.edit().putStringSet("synced-$scope", list)
                .putStringSet(scope, legacy - list - ids).apply()
            done()
        }
    }

    val recovery = StudioRecovery(flow)

    fun start(local: Result<JSONObject?>?, catalogReturn: CatalogReturn? = null): Unit = with(flow) {
        val copy = local?.getOrNull()
        val previous = copy?.optJSONObject("draft")
        if (previous == null || sameStudioValue(previous, draft)) {
            if (previous != null) recovery.clear()
            if (catalogReturn != null && local?.isFailure != true) catalogReturn.open(this@Studio)
            else if (site == null) catalog() else editor()
            if (local?.isFailure == true) message("Copia locală nu poate fi deschisă.")
            return@with
        }
        val same = copy.optInt("version") == (version ?: 0)
        val conflict = !same && site != null
        sectionPage(if (conflict) "Două versiuni" else "Schiță nesalvată", { returnToOrganizer() },
            titleSize = if (conflict) 51 else 32)
        if (conflict) {
            val pair = LinearLayout(activity).apply { gravity = Gravity.CENTER_HORIZONTAL }
            for ((snapshot,label) in listOf(previous to "Pe telefon",draft to "Pe server")) {
                val column = LinearLayout(activity).apply {
                    orientation = LinearLayout.VERTICAL
                    gravity = Gravity.CENTER_HORIZONTAL
                    // Keep the entire version visible, including the edges of the original paper.
                    val side = if (ui.stationery(snapshot.getJSONObject("settings")) == null) 211 else 179
                    addView(coverSample(snapshot, side), ui.px(side), -2)
                    addView(ui.text(label, 32, 650).apply { minHeight = ui.minTouch })
                    contentDescription = "Previzualizare · $label"
                    isFocusable = true
                    setOnClickListener { preview(snapshot,{ start(local) }) }
                }
                pair.addView(column,LinearLayout.LayoutParams(0,-2,1f))
            }
            add(pair,62)
            text("Atinge o copertă pentru a vedea versiunea completă.")
            ui.add(ui.text("Ambele versiuni sunt păstrate.", 32, 650).apply {
                background = ui.box(if (ui.dark) 0xff233a2a.toInt() else 0xffe6efdf.toInt(), radius = 16)
                setTextColor(if (ui.dark) 0xffc7efce.toInt() else 0xff20492a.toInt())
                minimumHeight = ui.gap(112)
                setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.rsvp_checked, 51), null, null, null)
                compoundDrawablePadding = ui.gap(13)
                setPadding(ui.gap(32), ui.gap(13), ui.gap(32), ui.gap(13))
            }, ui.px(460), top = ui.gap(23))
            peopleStretch()
            button("Păstrează ambele") { returnToOrganizer() }
            button("Compară și combină", false) { reconcile(previous, { start(local) }) }
        } else {
            text(event.title)
            button("Vezi copia locală", false) { preview(previous, { start(local) }) }
            if (site != null) button("Vezi versiunea de pe server", false) { preview(draft, { start(local) }) }
            if (!same) {
                text("Versiunea de pe server nu mai este disponibilă.")
                button("Păstrează copia locală") { returnToOrganizer() }
            }
        }
        if (same) button("Continuă editarea") {
            draft = previous.studioCopy()
            editor()
        }
        button("Renunță la copia locală", false) {
            confirm("Ștergi copia locală?", "Modificările nesalvate se pierd.", "Șterge") {
                recovery.clear()
                if (site == null) catalog() else editor()
            }
        }
    }

    internal class CanvasHistory(val undo: List<String>, val redo: List<String>)

    internal fun canvasHistory() = CanvasHistory(undo.toList(), redo.toList())

    internal fun resumeCanvas(base: JSONObject, index: Int, history: CanvasHistory) {
        undo.clear()
        redo.clear()
        undo.addAll(history.undo)
        redo.addAll(history.redo)
        draft = base.studioCopy()
        activeSection = index
    }

    internal fun checkpoint() { if (modified) recovery.save(draft,version) else recovery.clear() }

    fun edit(block: () -> Unit) {
        if (!canWrite) return
        val before = draft.toString()
        block()
        if (before == draft.toString()) return
        if (undo.size == 24) undo.removeFirst()
        undo.addLast(before)
        redo.clear()
        checkpoint()
    }

    private fun restore(from: ArrayDeque<String>, to: ArrayDeque<String>) {
        if (from.isEmpty()) return
        to.addLast(draft.toString())
        draft = JSONObject(from.removeLast())
        checkpoint()
        editor()
    }

    fun exit() = with(flow) {
        if (!modified) returnToOrganizer()
        else {
            page("Închizi invitația?", { editor() })
            button("Păstrează pe acest dispozitiv") { checkpoint(); returnToOrganizer() }
            button("Salvează pe server", false) { save() }
            button("Renunță la modificări", false) { confirm("Renunți la editări?", "Copia locală va fi ștearsă.", "Șterge") { recovery.clear(); returnToOrganizer() } }
        }
    }

    fun illustration(model: StudioTemplate, large: Boolean, tileRatio: Float? = null, catalogTile: Boolean = false,
                     decoded: ((Boolean) -> Unit)? = null) = with(flow) {
        val tile = tileRatio != null
        val height = ui.gap(if (large) 480 else 205)
        val view = ImageView(activity).apply {
            contentDescription = model.name
            scaleType = ImageView.ScaleType.CENTER_CROP
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(model.design.getString("background").studioColor(),
                    model.design.getString("accent").studioColor())).apply { cornerRadius = ui.px(18).toFloat() }
            clipToOutline = true
        }
        if (!tile) ui.add(view, ui.gap(444), height, ui.gap(19))
        if (model.art) {
            if (tile) {
                view.background = ui.box(ui.directoryTint, radius = 18)
                view.addOnLayoutChangeListener { image, left, top, right, bottom, _, _, _, _ ->
                    if (image === view && view.scaleType == ImageView.ScaleType.FIT_CENTER)
                        ui.fitIcon(view, 67, right - left, bottom - top)
                }
                view.scaleType = ImageView.ScaleType.FIT_CENTER
                view.setImageDrawable(activity.getDrawable(R.drawable.studio_photo)?.mutate()?.apply {
                    setTint(ui.brandColor)
                    alpha = 84
                })
            }
            val assets = activity.assets
            studioImages.execute {
                val bitmap = runCatching {
                    val focus = featuredCovers[model.id]
                    if (tileRatio != null && focus != null) {
                        val cover = assets.open("catalog-covers/${model.id}.webp").use {
                            BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = 2 })
                        } ?: return@runCatching null
                        val visible = (cover.width * tileRatio).toInt().coerceIn(1, cover.height)
                        // The Amalfi sill sits 69% down the portrait. Keep it and the lemons
                        // inside both catalog row heights without stretching the window.
                        val top = if (catalogTile && model.id == "amalfi")
                            (cover.height * 69 / 100 - visible).coerceAtLeast(0)
                        else ((cover.height - visible) * focus).toInt()
                        return@runCatching android.graphics.Bitmap.createBitmap(cover, 0, top, cover.width, visible)
                    }
                    val sheet = assets.open("catalog/${model.id}.webp").use {
                        BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply {
                            inSampleSize = if (large || tile && model.id != "nocturne") 1 else 2
                        })
                    } ?: return@runCatching null
                    // Catalog sheets contain three panels. Only the open cover belongs in the grid.
                    // Single portraits (Nocturne) and the larger detail preview keep their framing.
                    if (tile && sheet.width * 2 == sheet.height * 3) {
                        val panel = sheet.width / 3
                        android.graphics.Bitmap.createBitmap(sheet, panel, 0, panel, sheet.height)
                    } else sheet
                }.getOrNull()
                view.post {
                    if (!view.isAttachedToWindow) return@post
                    if (bitmap != null) {
                        view.setPadding(0, 0, 0, 0)
                        view.scaleType = ImageView.ScaleType.CENTER_CROP
                        view.setImageBitmap(bitmap)
                    } else view.contentDescription = "Previzualizare indisponibilă · ${model.name}"
                    decoded?.invoke(bitmap != null)
                }
            }
        }
        view
    }

    fun catalog(query: String = "", type: String = event.eventType, favorites: Boolean = false,
                offset: Int = 0, typed: String = query, anchor: String? = null): Unit = with(flow) {
        beginPage("Biblioteca de modele") { if (site == null && !modified) returnToOrganizer() else editor() }
        protectPrivateForm(blockCapture = false)
        val header = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        val caption = ui.text("Caută un model", 21, 620).apply { gravity = Gravity.START }
        val field = formInput(caption, typed, android.text.InputType.TYPE_CLASS_TEXT, 80).apply {
            isSingleLine = true
            setPaddingRelative(ui.gap(30), ui.gap(10), ui.gap(10), ui.gap(10))
            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.people_directory_search, 42).apply {
                setTint(ui.ink)
            }, null, null, null)
            compoundDrawablePadding = ui.gap(12)
        }
        val rows = linkedMapOf<String, View>()
        var currentPage = offset
        fun position(): CatalogReturn {
            val first = if (rows.isEmpty()) anchor else rows.entries.firstOrNull {
                it.value.top <= ui.scroll.scrollY && it.value.bottom > ui.scroll.scrollY
            }?.key
            return CatalogReturn(fromPlan, query, field.text.toString(), type, favorites, currentPage, filters, first)
        }
        saveForm = { position() }
        fun headerIcon(drawable: Int, label: String, onClick: () -> Unit) =
            ImageButton(activity).apply {
                contentDescription = label
                background = null
                setImageResource(drawable)
                setColorFilter(ui.brandColor)
                ui.fitIcon(this, 36)
                setOnClickListener { onClick() }
            }
        header.addView(headerIcon(R.drawable.back,"Înapoi") { back() },ui.minTouch,ui.minTouch)
        header.addView(ui.text("Biblioteca de modele",31,740,true).apply {
            isAccessibilityHeading = true
        },LinearLayout.LayoutParams(0,-2,1f))
        val bookmark = headerIcon(R.drawable.catalog_bookmark,if (favorites) "Arată toate modelele" else "Doar modele salvate") {
            catalog(query, type, !favorites, typed = field.text.toString())
        }
        bookmark.isSelected = favorites
        if (favorites) {
            bookmark.background = android.graphics.drawable.InsetDrawable(
                ui.box(ui.brandColor, radius = 14),
                ((ui.minTouch - ui.gap(60)) / 2).coerceAtLeast(0))
            ui.fitIcon(bookmark, 36)
            bookmark.setColorFilter(ui.paper)
        }
        header.addView(bookmark,ui.minTouch,ui.minTouch)
        ui.content.addView(header,0,LinearLayout.LayoutParams(ui.px(462),-2).apply { topMargin = ui.gap(11) })
        ui.add(caption, ui.px(456), top = ui.gap(2))
        val types = mapOf("all" to "Toate evenimentele") + WorkspaceSummary.eventTypes
        if (synced == null && !unavailable) {
            field.isEnabled = false
            ui.add(field, ui.px(456), top = ui.gap(6))
            bookmark.isEnabled = false
            text(types[type] ?: types.getValue("all"), true)
            if (favorites) text("Modele salvate",true)
            catalogLoading()
            this@Studio.favorites { catalog(query, type, favorites, offset, typed, anchor) }
            return@with
        }
        fun apply() = catalog(field.text.toString().trim(),type,favorites)
        field.imeOptions = android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH
        field.setOnEditorActionListener { _,action,_ ->
            if (action == android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH) { apply(); true } else false
        }
        val filter = ui.action(types[type] ?: types.getValue("all"),false) {
            val names = types.values.toTypedArray()
            android.app.AlertDialog.Builder(activity).setTitle("Tipul evenimentului")
                .setSingleChoiceItems(names, types.keys.indexOf(type)) { dialog,index ->
                    dialog.dismiss()
                    val next = types.keys.elementAt(index)
                    if (next != type) {
                        val parent = CatalogClassification.data.getJSONObject("subcategories")
                            .optJSONArray(filters.category)?.optString(0)
                        if (next != "all" && parent != "plain" && parent != next)
                            filters = filters.copy(category = "")
                        catalog(query, next, favorites, typed = field.text.toString())
                    }
                }.show()
        }
        val submit = ui.action("Aplică filtrele", false) { apply() }
        val advanced = ui.action("Temă, stil și culoare", false) {
            editFilters(position())
        }
        val stacked = activity.resources.configuration.fontScale > 1.15f || ui.px(456) < ui.minTouch * 6
        listOf(filter, submit, advanced).forEach { control ->
            ui.style(control, if (control === filter) 25 else 21, 670, false, PLUM)
            control.setPadding(ui.gap(9), ui.gap(7), ui.gap(9), ui.gap(7))
            control.background = ui.box(if (control === filter) ui.paper else ui.directoryTint, radius = 16)
        }
        filter.gravity = Gravity.START or Gravity.CENTER_VERTICAL
        filter.setCompoundDrawablesRelative(null, null, ui.inlineIcon(R.drawable.people_directory_next, 27).apply {
            setTint(ui.brandColor)
        }, null)
        filter.compoundDrawablePadding = ui.gap(7)
        fun controls(first: View, second: Button, share: Float) {
            val row = LinearLayout(activity).apply {
                isBaselineAligned = false
                gravity = Gravity.CENTER_VERTICAL
                if (stacked) orientation = LinearLayout.VERTICAL
            }
            row.addView(first, if (stacked) LinearLayout.LayoutParams(-1, -2) else LinearLayout.LayoutParams(0, -2, share))
            val params = if (stacked) LinearLayout.LayoutParams(-1, -2) else LinearLayout.LayoutParams(0, -2, 1f)
            if (stacked) params.topMargin = ui.gap(8) else params.marginStart = ui.px(10)
            row.addView(second, params)
            ui.add(row, ui.px(456), top = ui.gap(8))
        }
        controls(field, submit, 2f)
        controls(filter, advanced, 1.08f)
        if (favorites) text("Modele salvate",true)
        if (unavailable) {
            text("Modelele salvate nu au putut fi actualizate. Lista poate fi incompletă.")
            button("Reîncarcă modelele salvate", false) {
                synced = null
                unavailable = false
                position().open(this@Studio)
            }
        } else if (favorites && legacy.isNotEmpty()) {
            button("Adaugă în cont modelele salvate pe telefon", false) {
                val here = position()
                this@Studio.favorites(legacy, onUnconfirmed = { here.open(this@Studio) }) { here.open(this@Studio) }
            }
        }
        fun normalize(value: String) = Normalizer.normalize(value.lowercase(), Normalizer.Form.NFD)
            .replace(Regex("\\p{M}+"), "")
        val terms = normalize(query).split(' ')
        val matches = models.filter { item ->
            (type == "all" || item.type == type || item.type == "all") && (!favorites || item.id in saved) && filters.matches(item.id) &&
                terms.all { normalize(item.name + " " + item.detail).contains(it) }
        }.sortedWith(compareByDescending<StudioTemplate> { it.type == type }.thenBy {
            featuredCovers.keys.indexOf(it.id).takeIf { n -> n >= 0 } ?: featuredCovers.size
        })
        val resultLabel = when (matches.size) {
            0 -> "Nu am găsit modele pentru aceste filtre."
            1 -> "Un model"
            else -> if (matches.size % 100 in 1..19) "${matches.size} modele" else "${matches.size} de modele"
        }
        val start = minOf(offset, (matches.lastIndex.coerceAtLeast(0) / 8) * 8)
        currentPage = start
        val visible = matches.drop(start).take(8)
        var waiting = visible.count { it.art }
        var failed = false
        if (matches.isEmpty()) {
            val tags = CatalogClassification.data
            val applied = mutableListOf<Pair<String,StudioFilters>>()
            filters.style.takeIf { it.isNotBlank() }?.let {
                applied += tags.getJSONObject("styleLabels").getString(it) to filters.copy(style = "")
            }
            filters.color.takeIf { it.isNotBlank() }?.let {
                applied += tags.getJSONObject("coverColors").getJSONArray(it).getString(0) to filters.copy(color = "")
            }
            filters.category.takeIf { it.isNotBlank() }?.let {
                applied += tags.getJSONObject("subcategories").getJSONArray(it).getString(1) to filters.copy(category = "")
            }
            if (applied.isNotEmpty()) {
                val area = ui.px(456)
                val gap = ui.gap(10)
                var row = LinearLayout(activity)
                var used = 0
                for ((name,remaining) in applied) {
                    val chip = ui.action("$name  ×") {
                        filters = remaining
                        catalog(field.clean(),type,favorites)
                    }
                    chip.contentDescription = "Elimină filtrul $name"
                    ui.style(chip, 22, 620, false, PAPER)
                    chip.setPadding(ui.gap(14), ui.gap(7), ui.gap(14), ui.gap(7))
                    val width = (kotlin.math.ceil(chip.paint.measureText(chip.text.toString())).toInt() +
                        chip.paddingStart + chip.paddingEnd + ui.gap(6)).coerceAtLeast(ui.minTouch).coerceAtMost(area)
                    if (used > 0 && used + gap + width > area) {
                        row = LinearLayout(activity)
                        used = 0
                    }
                    if (used == 0) ui.add(row, area, top = ui.gap(9))
                    row.addView(chip, LinearLayout.LayoutParams(width, -2).apply { if (used > 0) marginStart = gap })
                    used += width + if (used == 0) 0 else gap
                }
            }
            val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
            val span = ui.gap(if (roomy) 324 else 230)
            val art = FrameLayout(activity).apply {
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
                addView(ui.art(R.drawable.people_directory_search).apply {
                    setColorFilter(ui.brandColor)
                    alpha = .6f
                },FrameLayout.LayoutParams(span * 70 / 100, span * 70 / 100, Gravity.CENTER))
                addView(ui.art(R.drawable.rsvp_flower).apply { setColorFilter(ui.brandColor) },
                    FrameLayout.LayoutParams(span * 56 / 100, span / 5, Gravity.BOTTOM or Gravity.START))
            }
            ui.add(art, span, span * 91 / 100, ui.gap(if (roomy) 65 else 17))
            ui.add(ui.text(resultLabel, 54, 740, true).apply {
                accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
            }, ui.px(448), top = ui.gap(if (roomy) 44 else 18))
            val reset = formButton("Șterge filtrele", true) { filters = StudioFilters(); catalog("", "all", favorites) }
            ui.add(reset, ui.px(456), top = ui.gap(if (roomy) 37 else 15))
            return@with
        }
        val result = ui.text(if (waiting == 0) resultLabel else "Se încarcă modelele…",
            22, 590, explicitColor = ui.directoryMuted).apply {
            gravity = Gravity.START
            setPaddingRelative(ui.gap(9), 0, 0, 0)
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        ui.add(result, ui.px(456), top = ui.gap(5))
        val tileWidth = (ui.px(456) - ui.px(10)) / 2
        var lastY = 0
        val again = {
            catalog(query, type, favorites, start, field.text.toString())
            ui.scroll.post { if (ui.scroll.accessibilityPaneTitle == "Biblioteca de modele") ui.scroll.scrollTo(0,lastY) }
            Unit
        }
        for ((rowIndex, pair) in visible.chunked(2).withIndex()) {
            val row = LinearLayout(activity)
            val tileHeight = tileWidth * (if (rowIndex == 0) 290 else 270) / 223
            rows[pair.first().id] = row
            pair.forEachIndexed { index, model ->
                val cell = LinearLayout(activity).apply {
                    orientation = LinearLayout.VERTICAL
                    isFocusable = true
                    setOnClickListener { lastY = ui.scroll.scrollY; detail(model,again) }
                }
                val photo = FrameLayout(activity)
                photo.addView(illustration(model, false, tileHeight.toFloat() / tileWidth, catalogTile = true) { loaded ->
                    failed = failed || !loaded
                    if (--waiting == 0) {
                        result.text = resultLabel
                        if (failed) {
                            text("Unele previzualizări nu au putut fi încărcate. Poți deschide în continuare modelele.")
                            button("Reîncarcă previzualizările", false) { lastY = ui.scroll.scrollY; again() }
                        }
                    }
                }.apply { contentDescription = null },-1,-1)
                val star = ImageButton(activity).apply {
                    setImageResource(R.drawable.catalog_bookmark)
                    fun update() {
                        isSelected = model.id in saved
                        // Keep the full touch area while matching the smaller bookmark on the cover.
                        background = android.graphics.drawable.InsetDrawable(
                            ui.box(if (isSelected) ui.brandColor else ui.paper, radius = 14),
                            ((ui.minTouch - ui.gap(54)) / 2).coerceAtLeast(0))
                        ui.fitIcon(this, 36)
                        setColorFilter(if (isSelected) ui.paper else ui.brandColor)
                        contentDescription = if (isSelected) "Elimină ${model.name} din salvate" else "Salvează ${model.name}"
                    }
                    setOnClickListener {
                        lastY = ui.scroll.scrollY
                        this@Studio.favorites(setOf(model.id), model.id !in saved, onUnconfirmed = again) {
                            again()
                        }
                    }
                    update()
                }
                photo.addView(star, FrameLayout.LayoutParams(ui.minTouch, ui.minTouch,Gravity.TOP or Gravity.END).apply {
                    topMargin = ui.gap(8); marginEnd = ui.gap(8)
                })
                cell.addView(photo, LinearLayout.LayoutParams(tileWidth, tileHeight).apply {
                    gravity = Gravity.CENTER_HORIZONTAL
                })
                cell.addView(ui.text(model.name,23,690).apply {
                    gravity = Gravity.START
                    setPadding(ui.px(3),ui.gap(12),0,ui.gap(5))
                }, LinearLayout.LayoutParams(tileWidth, -2).apply {
                    gravity = Gravity.CENTER_HORIZONTAL
                })
                row.addView(cell,LinearLayout.LayoutParams(0,-2,1f).apply { if (index == 1) marginStart = ui.px(10) })
            }
            if (pair.size == 1) row.addView(android.view.View(activity),LinearLayout.LayoutParams(0,1,1f))
            val rowGap = when {
                favorites && rowIndex == 0 -> 12
                favorites -> 20
                rowIndex == 0 -> 29
                else -> 30
            }
            ui.add(row, ui.px(456), top = ui.gap(rowGap))
            if (canWrite && start == 0 && rowIndex == 1 && !favorites && query.isEmpty() && filters == StudioFilters()) {
                val workshop = formButton("Atelier de invitații · Pro", false) {
                    val here = position()
                    creative { here.open(this@Studio) }
                }.apply {
                    background = ui.box(ui.directoryTint, radius = 20)
                    minimumHeight = maxOf(ui.minTouch, ui.px(70))
                    setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.studio_spark, 44).apply {
                        setTint(ui.brandColor)
                    }, null, null, null)
                    compoundDrawablePadding = ui.gap(9)
                }
                ui.add(workshop, ui.px(456), top = ui.gap(43))
            }
        }
        if (start > 0) button("Anterioarele", false) { catalog(query, type, favorites, start - 8, field.text.toString()) }
        if (start + 8 < matches.size) button("Următoarele") { catalog(query, type, favorites, start + 8, field.text.toString()) }
        anchor?.let { rows[it] }?.let { target ->
            target.post { if (target.isAttachedToWindow) ui.scroll.scrollTo(0, target.top) }
        }
    }

    private fun detail(model: StudioTemplate, back: () -> Unit): Unit = with(flow) {
        val existing = current?.takeIf { (site != null || modified) && it.id != model.id }
        sectionPage(model.name, back, titleSize = if (existing == null) 32 else 46)
        val example = draft.studioCopy()
        val next = example.getJSONObject("settings")
        val design = model.design.studioCopy()
        val colors = next.optJSONObject("colors") ?: JSONObject()
        for (key in listOf("accent", "background", "surface", "text")) colors.put(key, design.getString(key))
        next.put("colors", colors).put("template", model.id).put("editorStyle", design)
            .put("spacing", design.getString("spacing")).put("typography",
                (next.optJSONObject("typography") ?: JSONObject()).put("heading", design.getString("headingFont")))
        // Scale the sample as a whole on short screens, keeping the design at its native width.
        val sampleWidth = if (ui.stationery(next) != null) 287 else 400
        val size = (sampleWidth * (ui.height.toFloat() / ui.px(960)).coerceIn(.75f, 1f)).toInt()
        if (existing != null) modelPair(existing, model, example)
        else ui.add(coverSample(example, size), ui.px(size), top = ui.gap(18))
        text(model.detail)
        button("Vezi invitația cu acest model",false) { preview(example, { detail(model,back) }) }
        text("Se schimbă culorile, fontul titlurilor și spațierea. Conținutul și ordinea secțiunilor se păstrează. Poți anula schimbarea.")
        if (canWrite) button("Compară și alege elementele", false) { compareTemplate(model, { detail(model,back) }) }
        if (canWrite) button("Folosește acest model") {
            edit { draft.put("settings", next) }
            editor()
        }
        button(if (model.id in saved) "Elimină din salvate" else "Salvează modelul", false) {
            favorites(setOf(model.id), model.id !in saved) { detail(model, back) }
        }
    }

    var activeSection = 0
    fun editor(): Unit = with(flow) {
        beginPage("Invitația mea", { exit() })
        val bar = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        fun tool(icon: Int, description: String, primary: Boolean = false, go: () -> Unit) {
            val command = android.widget.ImageButton(activity).apply {
                setImageResource(icon)
                setColorFilter(if (primary) ui.paper else ui.brandColor)
                setOnClickListener { go() }
                background = if (primary) ui.box(ui.brandColor,radius=15) else null
                contentDescription = description
                ui.fitIcon(this, 36)
            }
            bar.addView(command,ui.minTouch,ui.minTouch)
        }
        tool(R.drawable.back,"Înapoi") { exit() }
        if (canWrite && activity.resources.configuration.fontScale <= 1.12f) {
            val extra = (if (undo.isNotEmpty()) 1 else 0) + (if (redo.isNotEmpty()) 1 else 0)
            if (extra == 1) bar.addView(android.view.View(activity),ui.minTouch,1)
        }
        val heading = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            addView(ui.text("Invitația mea",31,740,true).apply { isAccessibilityHeading = true },-1,-2)
            addView(ui.text(if (modified) "Modificări nesalvate" else if (site == null) "Invitație nouă" else "Schiță salvată",17,510),-1,-2)
        }
        bar.addView(heading,LinearLayout.LayoutParams(0,-2,1f))
        if (canWrite && undo.isNotEmpty()) tool(R.drawable.studio_undo,"Anulează modificarea") { restore(undo,redo) }
        if (canWrite && redo.isNotEmpty()) tool(R.drawable.studio_redo,"Refă modificarea") { restore(redo,undo) }
        tool(R.drawable.studio_play,"Previzualizează",true) { preview(draft,{ editor() }) }
        ui.add(bar,ui.px(462),top=ui.gap(12))
        if (canWrite && sections.length() > 0) {
            activeSection = activeSection.coerceIn(0, sections.length() - 1)
            canvas(activeSection)
        }
        current?.let { model ->
            if (!canWrite) illustration(model, false)
            card(model.name, "Schimbă modelul") { catalog() }
        } ?: button("Alege un model", false) { catalog() }
        button("Previzualizează") { preview(draft, { editor() }) }
        if (canWrite) {
            if (undo.isNotEmpty()) button("Anulează modificarea", false) { restore(undo, redo) }
            if (redo.isNotEmpty()) button("Refă modificarea", false) { restore(redo, undo) }
            button("Culori și deschidere", false) { appearance() }
            button("Atelier de invitații", false) { creative() }
        }
        text("Secțiuni", true)
        for (i in 0 until sections.length()) {
            val section = sections.getJSONObject(i)
            val title = section.planString("title") ?: "Secțiunea ${i+1}"
            val status = if (section.optBoolean("visible", true)) "Vizibilă" else "Ascunsă"
            if (canWrite) card(title, status) { sectionEditor(i) } else card(title, status)
        }
        if (canWrite) {
            if (sections.length() < 50) button("Adaugă o secțiune", false) { addSection() }
            if (modified || site == null) button("Salvează schița") { save() }
        }
        if (site != null) {
            if ("invitation.manage_recipients" in event.capabilities)
                button("Previzualizare pentru grup", false) { audience() }
            button("Variante pentru destinatari", false) { variants() }
            button("Istoricul versiunilor", false) { versions() }
            site.optJSONObject("published")?.let { published ->
                button("Vezi versiunea publicată", false) { preview(published, { editor() }) }
            }
            if (!modified && canWrite) button("Sincronizează datele evenimentului", false) { sync() }
            if (!modified && "invitation.publish" in event.capabilities) button("Verifică înainte de publicare") { preflight() }
        }
    }

    companion object {
        private val studioImages = java.util.concurrent.Executors.newSingleThreadExecutor()
    }
}
