package ro.sarbato.mobile

import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Color
import android.graphics.ImageDecoder
import android.net.Uri
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import android.view.Gravity
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

private const val CREATIVE = "/creative-state"

internal fun PlanSession.inspiration() = loadDesign(null)

private fun PlanSession.loadDesign(samples: PhotoPalette?) {
    readOperation(CREATIVE) { state ->
        if (state.planId("workspaceId") == workspaceId) design(state, samples)
    }
}

private fun PlanSession.design(state: JSONObject, samples: PhotoPalette?) = with(flow) {
    val editable = can("invitation.write")
    val palette = state.planItems("palette")
    val boards = state.planItems("boards")
    fun save(openInvitation: Boolean = false, update: JSONObject.() -> Unit) {
        val payload = body("conceptTitle" to state.getString("conceptTitle"),
            "conceptDescription" to state.getString("conceptDescription"),
            "boards" to JSONArray(state.getJSONArray("boards").toString()),
            "palette" to JSONArray(state.getJSONArray("palette").toString())).apply(update)
        saveOperation(CREATIVE, payload, state.getInt("version").takeIf { it > 0 }, false, "PUT") { saved ->
            if (openInvitation && saved.planId("workspaceId") == workspaceId &&
                saved.planItems("palette").map { it.getString("hex") } == payload.planItems("palette").map { it.getString("hex") })
                studio()
            else inspiration()
        }
    }
    fun swatch(hex: String) {
        ui.add(View(activity).apply {
            setBackgroundColor(Color.parseColor(hex))
            contentDescription = "Culoare $hex"
        }, ui.px(444), ui.px(34), ui.px(14))
    }
    fun paletteStrip() {
        if (palette.isEmpty()) return
        val row = LinearLayout(activity)
        for (shade in palette) {
            val value = shade.getString("hex")
            val circle = View(activity).apply {
                contentDescription = shade.getString("name") + " · " + value
                background = ui.box(Color.parseColor(value), if (ui.dark) 0xff635962.toInt() else 0xffe6dfe4.toInt(), 45)
            }
            val diameter = minOf(ui.px(78), ui.gap(97))
            row.addView(circle, LinearLayout.LayoutParams(diameter, diameter).apply { marginEnd = ui.px(12) })
        }
        add(android.widget.HorizontalScrollView(activity).apply { addView(row) })
    }
    fun photos(items: List<JSONObject>, count: Int, coverHeight: Int = 290) {
        if (!editable) return
        val shots = items.filter { it.planString("mediaId") != null }.take(count)
        fun tile(item: JSONObject) = StudioPhotoView(flow, item.getString("mediaId")).apply {
            contentDescription = item.getString("label")
            background = ui.box(ui.paper, radius = 16)
            clipToOutline = true
        }
        val mosaicSize = if (shots.size >= 3 && ui.height > ui.width &&
            (count == 6 || (count == 4 && shots.size == 3))) 3 else 0
        if (mosaicSize == 3) {
            val gutter = ui.gap(12)
            val mosaic = LinearLayout(activity)
            mosaic.addView(tile(shots.first()), LinearLayout.LayoutParams(0, -1, if (count == 6) 1f else 1.25f))
            val column = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
            column.addView(tile(shots[1]), LinearLayout.LayoutParams(-1, 0, 1f))
            column.addView(tile(shots[2]), LinearLayout.LayoutParams(-1, 0, 1f).apply { topMargin = gutter })
            mosaic.addView(column, LinearLayout.LayoutParams(0, -1, 1f).apply { marginStart = gutter })
            ui.add(mosaic, ui.px(444), minOf(ui.gap(365), ui.height / 3), ui.gap(12))
        }
        for (pair in shots.drop(mosaicSize).chunked(if (count == 1) 1 else 2)) {
            val row = LinearLayout(activity)
            pair.forEach { item ->
                val imageHeight = if (count == 1) minOf(ui.gap(coverHeight), ui.height / 3)
                    else minOf(ui.gap(if (mosaicSize > 0) 290 else 222), ui.height / 4)
                row.addView(tile(item), LinearLayout.LayoutParams(0, imageHeight, 1f).apply {
                    setMargins(ui.px(3), 0, ui.px(3), 0)
                })
            }
            add(row, 6)
        }
    }
    fun addColor(hex: String, existing: Int? = null) {
        sectionPage(if (existing == null) "Adaugă culoare" else "Editează culoarea", { inspiration() })
        val name = input("Nume", existing?.let { palette[it].getString("name") }.orEmpty(), limit = 80)
        val code = input("Cod hexazecimal", hex, limit = 7)
        button(if (existing == null) "Adaugă în paletă" else "Salvează culoarea") {
            val label = name.requiredText(1) ?: return@button
            val color = code.clean().uppercase()
            if (!Regex("#[0-9A-F]{6}").matches(color)) code.error = "Folosește formatul #RRGGBB."
            else save {
                val rows = getJSONArray("palette")
                val id = existing?.let { palette[it].planId() } ?: UUID.randomUUID().toString()
                rows.put(existing ?: rows.length(), body("id" to id, "name" to label, "hex" to color))
            }
        }
    }
    fun idea(index: Int, media: String? = null, photo: android.graphics.Bitmap? = null) {
        sectionPage("Idee nouă", { inspiration() })
        if (photo != null) {
            val view = ImageView(activity).apply {
                setImageBitmap(photo)
                scaleType = ImageView.ScaleType.FIT_CENTER
                contentDescription = "Fotografie din invitația evenimentului"
            }
            val width = ui.px(454)
            val height = (width * photo.height.toFloat() / photo.width).toInt()
            ui.add(view, width, minOf(height, ui.px(465), ui.height * 2 / 5), ui.gap(15))
        }
        val label = input("Titlu", limit = 240)
        var target = index
        val available = boards.indices.filter { boards[it].planItems().size < 200 }
        val destination = button(boards[index].getString("name"), false) {}
        destination.contentDescription = "Panou · ${destination.text}"
        destination.setOnClickListener {
            choose("Alege panoul", available.map { i ->
                val board = boards[i]
                "${i + 1}. ${board.getString("name")} · ${board.planItems().size}/200"
            }) { choice ->
                target = available[choice]
                destination.text = boards[target].getString("name")
                destination.contentDescription = "Panou · ${destination.text}"
            }
        }
        val category = input("Categorie", "Decor", limit = 80)
        val note = input("Notițe pentru echipă", limit = 1000)
        val link = if (media == null) input("Sursă HTTPS, opțional", limit = 2048) else null
        val color = if (media == null && palette.isNotEmpty())
            options("Culoare", mapOf("" to "Fără culoare") + palette.associate { it.getString("hex") to it.getString("name") }) else null
        peopleStretch()
        button("Salvează ideea") {
            val title = label.requiredText(1) ?: return@button
            val group = category.requiredText(1) ?: return@button
            val url = link?.clean()?.takeIf(String::isNotEmpty)
            val chosen = color?.invoke()?.takeIf(String::isNotEmpty)
            if (url != null && runCatching { java.net.URI(url).let { it.scheme == "https" && it.host != null && it.userInfo == null } }.getOrNull() != true) {
                link.error = "Verifică adresa HTTPS."
                return@button
            }
            save {
                val items = getJSONArray("boards").getJSONObject(target).getJSONArray("items")
                val kind = when {
                    media != null -> "image"
                    url != null -> "link"
                    chosen != null -> "color"
                    else -> "text"
                }
                items.put(body("id" to UUID.randomUUID().toString(), "label" to title,
                    "category" to group, "kind" to kind,
                    "note" to note.clean(), "sourceUrl" to (url ?: JSONObject.NULL),
                    "fileName" to JSONObject.NULL, "mediaId" to (media ?: JSONObject.NULL),
                    "colorHex" to (chosen ?: JSONObject.NULL), "position" to items.length()))
            }
        }
    }
    if (samples != null && editable && palette.size < 20) {
        sectionPage("Paletă din poză", { inspiration() })
        val available = samples.points.filter { point -> palette.none { it.optString("hex").equals(point.hex, true) } }
        val choices = available.mapIndexed { index, point ->
            point to activity.check(point.hex).apply {
                buttonTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
                isChecked = index < 20 - palette.size
            }
        }
        val preview = object : ImageView(activity) {
            private val marker = Paint(Paint.ANTI_ALIAS_FLAG)
            override fun onDraw(canvas: Canvas) {
                super.onDraw(canvas)
                val rect = android.graphics.RectF(0f,0f,samples.image.width.toFloat(),samples.image.height.toFloat())
                imageMatrix.mapRect(rect)
                for ((point,choice) in choices) {
                    if (!choice.isChecked) continue
                    val radius = ui.px(18).toFloat().coerceAtMost(minOf(rect.width(),rect.height()) / 8f)
                    val x = (rect.left + point.x * rect.width()).coerceIn(rect.left + radius,rect.right - radius)
                    val y = (rect.top + point.y * rect.height()).coerceIn(rect.top + radius,rect.bottom - radius)
                    marker.color = Color.WHITE
                    canvas.drawCircle(x,y,radius,marker)
                    marker.color = Color.parseColor(point.hex)
                    canvas.drawCircle(x,y,radius * .76f,marker)
                }
            }
        }.apply {
            setImageBitmap(samples.image)
            scaleType = ImageView.ScaleType.FIT_CENTER
            contentDescription = "Culori din fotografie"
            background = ui.box(ui.paper, radius = 18)
            clipToOutline = true
        }
        val imageHeight = (ui.px(464) * samples.image.height.toFloat() / samples.image.width).toInt()
        val limit = if (roomyPortrait && activity.resources.configuration.fontScale <= 1.15f)
            ui.height * 45 / 100 else minOf(ui.gap(425), ui.height / 3)
        ui.add(preview, ui.px(464), minOf(imageHeight.coerceAtLeast(ui.minTouch), limit), ui.gap(12))
        if (choices.isEmpty()) {
            text("Toate culorile extrase există deja în paletă.")
            button("Înapoi la paletă") { inspiration() }
            return@with
        }
        val columns = if (activity.resources.configuration.fontScale > 1.15f) 1 else 2
        for (pair in choices.chunked(columns)) {
            val row = LinearLayout(activity).apply { isBaselineAligned = false }
            for ((point,choice) in pair) {
                val circle = ui.box(Color.parseColor(point.hex),ui.directoryRule,32).apply {
                    setBounds(0, 0, ui.iconPx(48), ui.iconPx(48))
                }
                choice.setCompoundDrawablesRelative(null,null,circle,null)
                choice.setOnCheckedChangeListener { _, _ ->
                    circle.alpha = if (choice.isChecked) 255 else 100
                    preview.invalidate()
                }
                row.addView(choice,LinearLayout.LayoutParams(0,-2,1f).apply { marginEnd = ui.px(8) })
            }
            if (pair.size < columns) row.addView(View(activity),LinearLayout.LayoutParams(0,1,1f))
            add(row,8)
        }
        fun keep(openInvitation: Boolean) {
            val colors = choices.filter { it.second.isChecked }.map { it.first.hex }
            if (colors.isEmpty() || colors.size > 20 - palette.size)
                return message("Alege între 1 și ${20 - palette.size} culori.")
            save(openInvitation) {
                val rows = getJSONArray("palette")
                colors.forEach { color ->
                    rows.put(body("id" to UUID.randomUUID().toString(), "name" to "Fotografie · $color", "hex" to color))
                }
            }
        }
        text("Fotografia rămâne pe dispozitiv.")
        button("Salvează selecția",false) { keep(false) }
        button("Salvează și deschide invitația") { keep(true) }
        return@with
    }
    fun boardList() {
        boards.forEachIndexed { index, board ->
            val items = board.planItems()
            photos(items, 1, coverHeight = if (index == 0) 305 else 225)
            fun openBoard() {
                sectionPage(board.getString("name"), { inspiration() })
                photos(items, 6)
                if (palette.isNotEmpty()) {
                    text("Paletă", true)
                    paletteStrip()
                }
                fun renameBoard() {
                    sectionPage("Redenumește panoul", { inspiration() })
                    val title = input("Denumire", board.getString("name"), limit = 120)
                    button("Salvează") {
                        val value = title.requiredText(1) ?: return@button
                        save { getJSONArray("boards").getJSONObject(index).put("name", value) }
                    }
                }
                if (editable && items.size < 200) button("Fotografie din invitație", false) {
                    boardPhoto { id, photo -> idea(index, id, photo) }
                }
                if (editable && items.size < 200) button("Adaugă idee") { idea(index) }
                fun shareBoard() {
                    sectionPage("Partajare panou", { openBoard() })
                    text(board.getString("name"), true)
                    photos(items, 4)
                    paletteStrip()
                    text("Acces în echipă", true)
                    card(event.title, "Membrii cu acces la inspirație și decor pot vedea panoul și notițele echipei.")
                    if (can("team.read")) linkRow("Verifică echipa", R.drawable.workspace_people) { team() }
                    text("Acces extern", true)
                    text("Nu poți trimite separat acest panou unui furnizor. Invitația în echipă acordă acces la eveniment în funcție de rol.")
                    button("Înapoi la panou", false) { openBoard() }
                }
                if (editable) pairedActions("Redenumește panoul", ::renameBoard, "Partajare panou", ::shareBoard)
                else planButton("Partajare panou", false, ::shareBoard)
                items.forEachIndexed { position, item ->
                    card(item.getString("label"), listOfNotNull(item.planString("category"),
                        item.planString("note"), item.planString("sourceUrl")).joinToString("\n"))
                    item.planString("colorHex")?.let { swatch(it) }
                    item.planString("mediaId")?.let { media ->
                        val image = ImageView(activity).apply {
                            visibility = View.GONE
                            contentDescription = item.getString("label")
                        }
                        ui.add(image, ui.px(444), ui.gap(320), ui.gap(10))
                        button("Vezi fotografia", false) {
                            load({ readStudioPhoto(workspaceId, media, 820) }) {
                                image.setImageBitmap(it)
                                image.visibility = View.VISIBLE
                            }
                        }
                    }
                    if (editable && items.size > 1) {
                        fun move(to: Int) {
                            save {
                                val rows = getJSONArray("boards").getJSONObject(index).getJSONArray("items")
                                val source = rows.getJSONObject(position)
                                val other = rows.getJSONObject(to)
                                rows.put(position, other.put("position", position))
                                rows.put(to, source.put("position", to))
                            }
                        }
                        val controls = LinearLayout(activity).apply { gravity = Gravity.CENTER }
                        for ((target, label) in listOf(position - 1 to "Mai sus", position + 1 to "Mai jos")) {
                            val reorder = ui.action(label, false) { move(target) }
                            reorder.isEnabled = target in items.indices
                            reorder.contentDescription = "Mută ${item.getString("label")} ${label.lowercase(planRo)}"
                            controls.addView(reorder, LinearLayout.LayoutParams(0, -2, 1f))
                        }
                        add(controls)
                    }
                    if (editable) button("Modifică ideea", false) {
                        sectionPage("Modifică ideea", { inspiration() })
                        val name = input("Titlu", item.getString("label"), limit = 240)
                        val group = input("Categorie", item.getString("category"), limit = 80)
                        val note = input("Notițe pentru echipă", item.planString("note").orEmpty(), limit = 1000)
                        button("Salvează ideea") applyIdea@{
                            val title = name.requiredText(1) ?: return@applyIdea
                            val category = group.requiredText(1) ?: return@applyIdea
                            save {
                                getJSONArray("boards").getJSONObject(index).getJSONArray("items").getJSONObject(position)
                                    .put("label", title).put("category", category).put("note", note.clean())
                            }
                        }
                    }
                    if (editable) button("Elimină ideea", false) {
                        confirm("Elimini ideea?", item.getString("label"), "Elimină") {
                            save {
                                val rows = getJSONArray("boards").getJSONObject(index).getJSONArray("items")
                                rows.remove(position)
                                for (i in 0 until rows.length()) rows.getJSONObject(i).put("position", i)
                            }
                        }
                    }
                }
            }
            card(board.getString("name"), "Idei · ${items.size}") { openBoard() }.apply {
                background = null
                setPadding(0, ui.gap(4), 0, ui.gap(10))
                (getChildAt(0) as android.widget.TextView).apply {
                    val next = android.graphics.drawable.RotateDrawable().apply {
                        drawable = ui.inlineIcon(R.drawable.chevron, 32).apply { setTint(ui.ink) }
                        fromDegrees = 270f
                        toDegrees = 270f
                        level = 10000
                        setBounds(0, 0, ui.iconPx(32), ui.iconPx(32))
                    }
                    compoundDrawablePadding = ui.gap(12)
                    setCompoundDrawablesRelative(null, null, next, null)
                }
            }
        }
    }
    sectionPage("Panouri de inspirație", { operationsMenu() }, startTitle = true)
    add(ui.text("Panourile mele", 49, 780, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, 28)
    text("Panouri · ${boards.size}/20")
    boardList()
    if (editable && boards.size < 20) {
        val name = input("Numele panoului", limit = 120)
        button("Creează panou") {
            val value = name.requiredText(1) ?: return@button
            save { getJSONArray("boards").put(body("id" to UUID.randomUUID().toString(),
                "name" to value, "items" to JSONArray())) }
        }
    }
    card("Studio de design", state.getString("conceptTitle")) {
        sectionPage("Studio de design", { inspiration() })
        val ideas = boards.flatMap { it.planItems() }
        photos(ideas, 1, coverHeight = 340)
        paletteStrip()
        val title = input("Concept", state.getString("conceptTitle"), limit = 180).apply { isEnabled = editable }
        val desc = input("Descriere", state.getString("conceptDescription"), limit = 4000).apply { isEnabled = editable }
        ideas.groupBy { it.getString("category") }.forEach { (category, entries) ->
            card(category, entries.joinToString(" · ", limit = 5) { it.getString("label") })
        }
        if (editable) {
            ui.content.addView(android.widget.Space(activity), LinearLayout.LayoutParams(1, 0, 1f))
            button("Salvează conceptul") {
                save { put("conceptTitle", title.clean()); put("conceptDescription", desc.clean()) }
            }
        }
    }
    text("Paletă · ${palette.size}/20", true)
    paletteStrip()
    palette.forEachIndexed { index, color ->
        swatch(color.getString("hex"))
        text("${color.getString("name")} · ${color.getString("hex")}")
        if (editable) button("Editează culoarea", false) { addColor(color.getString("hex"), index) }
        if (editable) button("Elimină culoarea", false) {
            confirm("Elimini culoarea?", color.getString("name"), "Elimină") {
                save { getJSONArray("palette").remove(index) }
            }
        }
    }
    if (editable && palette.size < 20) {
        button("Culoare nouă", false) { addColor("#") }
        button("Culori din fotografie", false) {
            activity.workspaceResult(15218, Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).setType("image/*")) { uri ->
                request(call = { extractPalette(activity.contentResolver, uri) }) { colors ->
                    if (colors.points.isEmpty()) message("Fotografia nu conține culori opace.")
                    else planning { loadDesign(colors) }
                }
            }
        }
        text("Fotografia rămâne pe dispozitiv.")
    }
    if (palette.isNotEmpty()) button("Deschide studioul invitației", false) { studio() }
}

private data class SamplePoint(val hex: String, val x: Float, val y: Float)
private data class PhotoPalette(val image: Bitmap, val points: List<SamplePoint>)

private fun extractPalette(resolver: android.content.ContentResolver, uri: Uri): PhotoPalette {
    val bitmap = ImageDecoder.decodeBitmap(ImageDecoder.createSource(resolver, uri)) { decoder, info, _ ->
        decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
        val scale = minOf(1f, 900f / maxOf(info.size.width,info.size.height))
        decoder.setTargetSize(maxOf(1,(info.size.width * scale).toInt()), maxOf(1,(info.size.height * scale).toInt()))
    }
    val grid = Bitmap.createScaledBitmap(bitmap,64,64,false)
    val pixels = IntArray(4096)
    grid.getPixels(pixels, 0, 64, 0, 0, 64, 64)
    if (grid !== bitmap) grid.recycle()
    val points = pixels.indices.filter { Color.alpha(pixels[it]) >= 192 }.groupBy { pixels[it] and 0xE0E0E0 }
        .values.sortedByDescending { it.size }.take(6).map { group ->
            fun mean(shift: Int) = group.sumOf { (pixels[it] ushr shift) and 255 } / group.size
            val hex = "#%02X%02X%02X".format(mean(16), mean(8), mean(0))
            val cx = group.sumOf { it % 64 } / group.size
            val cy = group.sumOf { it / 64 } / group.size
            // Keep the marker on an actual sample, even for disjoint patches of one color.
            val i = group.minBy { val x = it % 64 - cx; val y = it / 64 - cy; x*x + y*y }
            SamplePoint(hex,(i % 64 + .5f) / 64,(i / 64 + .5f) / 64)
        }
    return PhotoPalette(bitmap, points)
}

private fun PlanSession.boardPhoto(chosen: (String, android.graphics.Bitmap) -> Unit) {
    load({ base ->
        val site = fetch("$base/invitation-site") as? JSONObject ?: return@load emptyMap<String,String>()
        require(site.planId("workspaceId") == workspaceId)
        val version = site.optJSONObject("draft") ?: site.optJSONObject("published")
        val sections = version?.optJSONObject("document")?.planItems("sections").orEmpty()
        val media = linkedMapOf<String,String>()
        for (section in sections) {
            val name = section.planString("title") ?: "Secțiune"
            val content = section.optJSONObject("content") ?: continue
            content.planString("mediaId")?.let { media[it] = name }
            content.planString("backgroundMediaId")?.let { media[it] = "$name · Fundal" }
            for (key in listOf("items","decorations")) {
                val rows = content.optJSONArray(key) ?: continue
                for (i in 0 until rows.length()) rows.optJSONObject(i)?.planString("mediaId")?.let {
                    media[it] = "$name · ${i + 1}"
                }
            }
        }
        media.toMap()
    }) { media ->
        if (media.isEmpty()) flow.message("Invitația nu conține fotografii încărcate pentru acest eveniment.")
        else choose("Alege o fotografie", media.values.toList()) { index ->
            val id = media.keys.elementAt(index)
            load({ readStudioPhoto(workspaceId,id,820) }) { chosen(id,it) }
        }
    }
}
