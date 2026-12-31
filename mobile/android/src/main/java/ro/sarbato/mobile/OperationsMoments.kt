package ro.sarbato.mobile

import android.annotation.SuppressLint
import android.graphics.ImageDecoder
import android.view.Gravity
import android.view.MotionEvent
import android.view.ViewConfiguration
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.nio.ByteBuffer

private fun photoCount(size: Int) = when {
    size == 1 -> "1 fotografie"
    size % 100 in 1..19 || size == 0 -> "$size fotografii"
    else -> "$size de fotografii"
}

// Keep the full image reachable while zoomed. A tap still toggles zoom via performClick.
@SuppressLint("ClickableViewAccessibility")
private fun ImageView.enablePhotoPan() {
    val slop = ViewConfiguration.get(context).scaledTouchSlop
    var x = 0f
    var y = 0f
    var moved = false
    setOnTouchListener { _, e ->
        if (scaleType != ImageView.ScaleType.MATRIX) return@setOnTouchListener false
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                x = e.x
                y = e.y
                moved = false
                parent.requestDisallowInterceptTouchEvent(true)
            }
            MotionEvent.ACTION_MOVE -> {
                val dx = e.x - x
                val dy = e.y - y
                if (!moved && dx * dx + dy * dy <= slop * slop) return@setOnTouchListener true
                moved = true
                val bounds = android.graphics.RectF(drawable.bounds)
                val matrix = android.graphics.Matrix(imageMatrix)
                matrix.mapRect(bounds)
                fun limit(delta: Float, start: Float, end: Float, size: Int) =
                    if (end - start <= size) 0f else delta.coerceIn(size - end, -start)
                matrix.postTranslate(limit(dx, bounds.left, bounds.right, width),
                    limit(dy, bounds.top, bounds.bottom, height))
                imageMatrix = matrix
                x = e.x
                y = e.y
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                parent.requestDisallowInterceptTouchEvent(false)
                if (!moved && e.actionMasked == MotionEvent.ACTION_UP) performClick()
            }
        }
        true
    }
}

internal fun PlanSession.moments(filter: Int = 0) {
    if (!requireAccess("guest_moment.read")) return
    val galleries = can("gallery.read")
    load({ (fetch(it + "/guest-moments") as JSONObject).planItems() to if (galleries)
        (fetch(it + "/galleries") as JSONObject).planItems() else emptyList() }) { (rows, albums) ->
        with(flow) {
            sectionPage("Fotografii primite", { operationsMenu() })
            text("Aprobarea și publicarea în album sunt pași separați.")
            if (galleries && can("gallery.write") && can("wedding_day.read")) button("Album nou", false) {
                readOperation(CENTER) { result ->
                    chooseEvent(result.planItems("availableEvents")) { selected ->
                        gallerySettings(selected.planId(), selected.getString("title"))
                    }
                }
            }
            tabs(listOf("Toate", "De verificat", "Publicate"), filter) { moments(it) }
            val workspacePhotos = rows.filter { it.planString("workspaceId") == workspaceId }
            val workspaceAlbums = albums.filter { it.planString("workspaceId") == workspaceId }
            workspaceAlbums.filter { filter == 0 || filter == 2 && it.state() == "PUBLISHED" }.forEach { row ->
                card(row.getString("name"), "${row.stateLabel()} · ${photoCount(row.planItems().size)}") { album(row, workspacePhotos) }
            }
            val visible = workspacePhotos.filter { row ->
                when (filter) {
                    1 -> row.needsReview()
                    2 -> row.state() == "PUBLISHED"
                    else -> true
                }
            }
            if (visible.isEmpty()) text("Nu există fotografii în această listă.")
            visible.forEach { row ->
                val reports = row.optInt("reportCount")
                val count = if (reports == 1) "1 raportare" else "$reports raportări"
                card(row.planString("caption") ?: date(row.planAt("submittedAt")),
                    "${row.stateLabel()} · $count") {
                    if (can("guest_moment.moderate")) moderate(row, workspaceAlbums, workspacePhotos, filter)
                    else message("Nu ai drept de moderare.")
                }
            }
            button("Reîncarcă", false) { moments(filter) }
        }
    }
}

private fun PlanSession.moderate(row: JSONObject, albums: List<JSONObject>, photos: List<JSONObject>, filter: Int) {
    val endpoint = "/guest-moments/${row.planId()}"
    with(flow) {
        val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
        val albumReady = row.state() in setOf("APPROVED", "PUBLISHED")
        sectionPage("Fotografie primită", { moments(filter) }, titleSize = when {
            !roomy -> 32
            albumReady -> 38
            else -> 62
        })
        val media = row.optJSONObject("media")
        if (media == null || media.planString("guestMomentId") != row.planId()) {
            text("Fișierul nu este disponibil.")
            button("Reîncarcă", false) { moments(filter) }
            return@with
        }
        val caption = row.planString("caption")
        if (!albumReady) segmentSelector(listOf("De verificat", "Publicate"), when {
            row.needsReview() -> 0
            row.state() == "PUBLISHED" -> 1
            else -> -1
        }, prominent = true) { moments(it + 1) }
        if (!albumReady) ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) },
            ui.px(450), maxOf(1, ui.px(1)), ui.gap(25))
        val author = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = ui.minTouch
        }
        val badge = ui.text("?", if (roomy && !albumReady) 46 else 24, 720, true).apply {
            background = ui.box(ui.directoryTint, radius = 36)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        val sender = ui.text("Expeditor neidentificat", if (roomy) 35 else 24, 560).apply {
            gravity = Gravity.CENTER_VERTICAL or Gravity.START
            setPaddingRelative(if (albumReady) ui.gap(16) else ui.px(16), 0, 0, 0)
        }
        if (albumReady) {
            badge.minimumWidth = ui.gap(60)
            badge.minimumHeight = ui.gap(60)
            badge.setPadding(ui.gap(6), ui.gap(6), ui.gap(6), ui.gap(6))
            author.addView(badge, -2, -2)
        } else author.addView(badge, ui.px(60), ui.px(60))
        author.addView(sender, LinearLayout.LayoutParams(0, -2, 1f))
        add(author, if (roomy) 20 else 14)
        if (can("guest.read") && row.planString("householdId") != null) {
            sender.text = "Invitat"
            lateinit var verify: android.widget.Button
            verify = button("Verifică expeditorul", false) {
                readOperation("/households/${row.planId("householdId")}") { group ->
                    if (group.planString("workspaceId") != workspaceId ||
                        group.planString("id") != row.planString("householdId")) {
                        message("Grupul nu mai este disponibil.")
                        return@readOperation
                    }
                    val guest = group.planItems("guests").firstOrNull {
                        it.planString("id") == row.planString("guestId") && it.planString("workspaceId") == workspaceId
                    }
                    val name = guest?.personName()?.takeIf { it.isNotBlank() }
                    val groupName = group.planString("name")
                    sender.text = when {
                        name != null -> "Trimis de $name"
                        groupName != null -> "Grup · $groupName"
                        else -> "Expeditor neidentificat"
                    }
                    badge.text = (name ?: groupName).orEmpty().directoryInitials()
                    author.contentDescription = "${sender.text} · Detalii expeditor"
                    verify.visibility = View.GONE
                    message(listOfNotNull(name, groupName).joinToString(" · ").ifBlank { "Expeditor neidentificat" })
                }
            }
            author.isFocusable = true
            author.contentDescription = "Detalii expeditor"
            author.setOnClickListener { verify.performClick() }
        }
        val image = media.planString("mediaType") == "IMAGE"
        val available = image && media.optBoolean("derivativeAvailable")
        val mediaInfo = text("").apply {
            visibility = View.GONE
            setTextColor(ui.directoryMuted)
            gravity = Gravity.END
        }
        val preview = ImageView(activity).apply {
            visibility = View.GONE
            scaleType = ImageView.ScaleType.FIT_CENTER
            background = ui.box(ui.directoryTint, radius = 18)
            clipToOutline = true
            contentDescription = caption ?: "Fotografia primită"
        }
        // Keep the entire photograph within the same frame at fit and zoom.
        // A wide photo can then pan without a layout shift or a cropped preview.
        val photoHeight = if (roomy) minOf(ui.px(482), ui.height * 46 / 100) else ui.gap(482)
        val photoWidth = ui.px(454)
        ui.add(preview, photoWidth, photoHeight, ui.gap(16))
        var viewed = false
        if (available) {
            lateinit var show: android.widget.Button
            show = button("Vezi fotografia") {
                load({ base -> momentPicture(base, endpoint) }) {
                    preview.setImageBitmap(it)
                    preview.visibility = View.VISIBLE
                    viewed = true
                    if (media.optInt("width") > 0 && media.optInt("height") > 0) {
                        mediaInfo.text = "${media.optInt("width")} × ${media.optInt("height")} px"
                        mediaInfo.visibility = View.VISIBLE
                    }
                    show.visibility = View.GONE
                    if (albumReady) {
                        // Size the frame once using the decoded orientation. Keep the
                        // full photograph and the same bounds when switching to zoom.
                        val fitted = (photoWidth.toFloat() * it.height / it.width).toInt()
                        preview.layoutParams.height = maxOf(ui.minTouch, minOf(photoHeight, fitted))
                        val column = author.parent as LinearLayout
                        val position = column.indexOfChild(author)
                        column.removeView(preview)
                        column.addView(preview, position)
                        mediaInfo.visibility = View.GONE
                    }
                    preview.isFocusable = true
                    preview.contentDescription = listOfNotNull(caption, "Mărește fotografia").joinToString(" · ")
                    ui.scroll.scrollTo(0, 0)
                }
            }
            preview.enablePhotoPan()
            preview.setOnClickListener {
                val full = preview.scaleType == ImageView.ScaleType.FIT_CENTER
                if (full) {
                    val zoom = android.graphics.Matrix(preview.imageMatrix).apply {
                        postScale(2f, 2f, preview.width / 2f, preview.height / 2f)
                    }
                    preview.scaleType = ImageView.ScaleType.MATRIX
                    preview.imageMatrix = zoom
                } else preview.scaleType = ImageView.ScaleType.FIT_CENTER
                val action = if (full) "Vezi fotografia întreagă" else "Mărește fotografia"
                preview.contentDescription = listOfNotNull(caption, action).joinToString(" · ")
            }
        } else {
            text(when {
                !image -> "Acest fișier video nu poate fi previzualizat aici."
                row.state() == "REJECTED" -> "Fișierul a fost respins. Previzualizarea nu este disponibilă."
                else -> "Previzualizarea nu este încă disponibilă."
            })
        }
        val pending = row.state() == "PENDING_REVIEW"
        val submitted = row.planAt("submittedAt")
        if (pending) {
            add(ui.text(caption ?: date(submitted,"HH:mm"), if (roomy) 32 else 22, 530,
                explicitColor = ui.directoryMuted).apply {
                gravity = Gravity.START
                setPadding(0, 0, 0, ui.gap(14))
            }, 19)
        } else {
            if (caption != null) text(caption, true)
            text("${date(submitted, "d MMMM yyyy · HH:mm")} · ${event.title}")
            text(row.stateLabel())
        }
        if (row.state() in setOf("UPLOADING", "PROCESSING")) {
            text("Așteaptă finalizarea încărcării și a verificării automate înainte de moderare.")
            button("Reîncarcă", false) { moments(filter) }
            return@with
        }
        val reports = row.planItems("moderation").filter { it.state() == "OPEN" &&
            it.planString("reasonCode") != "AUTOMATED_SCAN_SAFE" }
        if (row.optInt("reportCount") > 0) text("Raportări · ${row.optInt("reportCount")}", true)
        reports.forEach { report -> report.planString("reasonCode")?.let { text("De verificat · $it") } }
        val albumsContaining = albums.withMoment(row)
        if (albumsContaining.isNotEmpty()) text(albumsContaining.joinToString("\n") { it.impactLabel() })
        if (albumReady && can("gallery.read") && can("gallery.write")) {
            val options = albums.filter { it.planString("weddingEventId") == row.planString("weddingEventId") && it.state() == "DRAFT" }
            directoryDivider()
            text("Verifică permisiunea pentru album înainte de publicare.").apply {
                compoundDrawablePadding = ui.gap(14)
                setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info, 32).apply {
                    setTint(ui.brandColor)
                }, null, null, null)
                setPadding(0, ui.gap(6), 0, ui.gap(16))
            }
            button("Adaugă în album") {
                if (!viewed) return@button message("Verifică fotografia înainte de a o selecta.")
                if (options.isEmpty()) return@button message("Creează un album pentru acest moment sau retrage unul publicat înainte de editare.")
                choose("Album în ciornă", options.map { it.getString("name") }) { index ->
                    album(options[index], photos, row.planId())
                }
            }
        }
        lateinit var reason: android.widget.EditText
        fun transition(code: String, label: String) {
            val action = button(label, code == "APPROVE" || code == "RESTORE") {
                if (code in setOf("APPROVE", "RESTORE") && !viewed) return@button message("Verifică fotografia înainte de aprobare.")
                val value = reason.clean()
                if (value.length == 1) {
                    reason.requestFocus()
                    reason.error = "Introdu cel puțin două caractere sau lasă câmpul gol."
                    return@button
                }
                val impact = when (code) {
                    "APPROVE" -> "Fotografia va fi aprobată. Adăugarea într-un album și publicarea se fac separat."
                    "HIDE" -> "Fotografia va fi ascunsă invitaților în toate albumele. Poate fi restabilită ulterior."
                    "REJECT" -> "Fotografia va fi respinsă și nu va putea fi publicată. Nu vei putea anula respingerea din aplicație."
                    "RESTORE" -> "Fotografia va reveni la starea aprobată. Pentru ca invitații să o vadă, trebuie să publici din nou albumul."
                    else -> "Fotografia va dispărea din lista de moderare și din galeriile invitaților. Nu vei putea anula ștergerea în aplicație."
                }
                val detail = buildList {
                    add(caption ?: date(row.planAt("submittedAt")))
                    add(impact)
                    if (!can("gallery.read") && row.state() != "PENDING_REVIEW") add("Nu ai acces la lista albumelor afectate.")
                    albumsContaining.forEach { add(it.impactLabel()) }
                    if (reports.isNotEmpty()) add("Raportări de verificat · ${reports.size}")
                    if (value.isNotEmpty()) add("Motiv · $value")
                }.joinToString("\n\n")
                confirm(label, detail, "Confirmă") {
                    applyModeration(row, albumsContaining, code, value)
                }
            }
            if (pending && roomy && code in setOf("APPROVE", "REJECT")) {
                action.minHeight = maxOf(ui.minTouch, ui.px(74))
                action.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(36))
                if (code == "REJECT") {
                    action.background = android.graphics.drawable.RippleDrawable(
                        android.content.res.ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper))
                }
            }
        }
        when (row.state()) {
            "APPROVED", "PUBLISHED" -> transition("HIDE", "Ascunde fotografia")
            "HIDDEN" -> if (available) transition("RESTORE", "Restabilește fotografia")
            "PENDING_REVIEW" -> {
                if (available && media.optString("moderationStatus") in setOf("AUTOMATED_SAFE", "APPROVED"))
                    transition("APPROVE", "Aprobă fotografia")
                else text("Aprobarea necesită o fotografie verificată automat și o previzualizare disponibilă.")
                transition("REJECT", "Respinge fotografia")
            }
        }
        reason = input("Motiv", limit = 1000).apply { hint = "Opțional" }
        if (pending) {
            text(row.stateLabel())
            text("${date(submitted, "d MMMM yyyy · HH:mm")} · ${event.title}")
        }
        transition("DELETE_REQUEST", "Șterge fotografia")
        val decisions = row.planItems("moderation").filter { it.state() == "DECIDED" }
        if (decisions.isNotEmpty()) button("Istoricul moderării", false) {
            message(decisions.joinToString("\n\n") { decision ->
                val title = when (decision.planString("decision")) {
                    "APPROVE" -> "Aprobare"
                    "REJECT" -> "Respingere"
                    "RESTORE" -> "Restabilire"
                    "HIDE" -> "Ascundere"
                    else -> "Decizie"
                }
                if (!available && row.state() == "REJECTED") title
                else listOfNotNull(title, decision.planString("reasonCode")).joinToString(" · ")
            })
        }
        button("Reîncarcă", false) { moments(filter) }
    }
}

private fun JSONObject.needsReview() = state() == "PENDING_REVIEW" ||
    planItems("moderation").any { it.state() == "OPEN" }

private fun List<JSONObject>.withMoment(row: JSONObject) = filter { album ->
    album.planString("workspaceId") == row.planString("workspaceId") &&
        album.planString("weddingEventId") == row.planString("weddingEventId") &&
        album.planItems().any { it.getJSONObject("moment").planId() == row.planId() }
}

private fun JSONObject.impactLabel() =
    listOfNotNull(planString("name"), stateLabel(), galleryAudiences[planString("visibility")]).joinToString(" · ")

// Album membership and reports can change independently of the moment version.
private fun PlanSession.applyModeration(
    row: JSONObject, albums: List<JSONObject>, code: String, reason: String
) {
    if (!requireAccess("guest_moment.moderate") || !requireAccess("guest_moment.read")) return
    fun versions(items: List<JSONObject>) = items.associate { it.planId() to it.planVersion() }
    val id = row.planId()
    val galleries = can("gallery.read")
    load({ base ->
        val fresh = (fetch("$base/guest-moments") as JSONObject).planItems().singleOrNull {
            it.planString("workspaceId") == workspaceId && it.planId() == id
        }
        val current = if (galleries) (fetch("$base/galleries") as JSONObject).planItems().withMoment(row)
            else emptyList()
        fresh != null && fresh.planVersion() == row.planVersion() && fresh.state() == row.state() &&
            fresh.optInt("reportCount") == row.optInt("reportCount") &&
            fresh.optJSONObject("media")?.planVersion() == row.getJSONObject("media").planVersion() &&
            versions(fresh.planItems("moderation")) == versions(row.planItems("moderation")) &&
            versions(current) == versions(albums)
    }) { valid ->
        if (!valid) flow.message("Fotografia, raportările sau albumele s-au schimbat. Reîncarcă lista și verifică din nou.")
        else saveOperation("/guest-moments/$id/transitions",
            body("transition" to code).apply { if (reason.isNotEmpty()) put("reason", reason) },
            row.planVersion()) { moments() }
    }
}

private fun SarbatoApi.momentPicture(base: String, endpoint: String): android.graphics.Bitmap {
    val connection = (fetch("$base$endpoint/preview") as JSONObject).storageConnection()
    return try {
        check(connection.responseCode == 200)
        val limit = 8 * 1024 * 1024
        val bytes = connection.inputStream.use { stream ->
            val output = java.io.ByteArrayOutputStream()
            val buffer = ByteArray(16384)
            while (true) {
                val n = stream.read(buffer)
                if (n < 0) break
                check(output.size() + n <= limit)
                output.write(buffer, 0, n)
            }
            output.toByteArray()
        }
        ImageDecoder.decodeBitmap(ImageDecoder.createSource(ByteBuffer.wrap(bytes))) { decoder, info, _ ->
            val largest = maxOf(info.size.width, info.size.height)
            decoder.setTargetSampleSize((largest + 1023) / 1024)
        }
    } finally { connection.disconnect() }
}

private fun PlanSession.inspectAlbumGroups(row: JSONObject) {
    if (!requireAccess("guest.read")) return
    val ids = row.getJSONArray("householdIds")
    val audience = List(ids.length(), ids::getString).toSet()
    load({ base ->
        val groups = linkedMapOf<String,String>()
        val visited = mutableSetOf<String>()
        var cursor: String? = null
        do {
            val suffix = cursor?.let { "?cursor=" + android.net.Uri.encode(it) }.orEmpty()
            val page = fetch("$base/households$suffix") as JSONObject
            page.planItems().filter { it.planString("workspaceId") == workspaceId &&
                it.isNull("deletedAt") && it.planId() in audience }.forEach {
                groups[it.planId()] = it.getString("name") + " · Persoane active · " + it.getInt("guestsCount")
            }
            cursor = page.planString("nextCursor")
            check(cursor == null || visited.add(cursor))
        } while (cursor != null && groups.size < audience.size)
        groups
    }) { groups ->
        val missing = audience.size - groups.size
        flow.message(buildString {
            append("Grupuri selectate · ").append(audience.size)
            if (missing > 0) append("\nGrupuri indisponibile · ").append(missing)
            append("\nParticipanții au nevoie de acces valabil.")
            groups.values.forEach { append("\n\n").append(it) }
        })
    }
}

// Reports and derivative files can change without incrementing the gallery version.
private fun PlanSession.publishAlbum(row: JSONObject, choices: List<JSONObject>) {
    val originals = choices.associateBy { it.planId() }
    val ids = row.planItems().map { it.getJSONObject("moment").planId() }
    readOperation("/guest-moments") { response ->
        val fresh = response.planItems().filter { it.planString("workspaceId") == workspaceId &&
            it.planString("weddingEventId") == row.planString("weddingEventId") }.associateBy { it.planId() }
        val safe = ids.isNotEmpty() && ids.all { id ->
            val before = originals[id] ?: return@all false
            val after = fresh[id] ?: return@all false
            val oldMedia = before.optJSONObject("media") ?: return@all false
            val media = after.optJSONObject("media") ?: return@all false
            after.state() in setOf("APPROVED","PUBLISHED") && after.planVersion() == before.planVersion() &&
                after.optInt("reportCount") == before.optInt("reportCount") && !after.needsReview() &&
                media.planString("guestMomentId") == id && media.planId() == oldMedia.planId() &&
                media.planVersion() == oldMedia.planVersion() && media.optBoolean("derivativeAvailable") &&
                media.planString("moderationStatus") == "APPROVED"
        }
        if (!safe) {
            flow.message("Selecția s-a schimbat sau conține fotografii indisponibile ori raportate. Reîncarcă fotografiile și verifică moderarea înainte de publicare.")
            return@readOperation
        }
        saveOperation("/galleries/${row.planId()}/publish", JSONObject(), row.planVersion()) { moments() }
    }
}

private fun PlanSession.album(row: JSONObject, moments: List<JSONObject>, added: String? = null) {
    val route = "/galleries/${row.planId()}"
    val audience = galleryAudiences[row.getString("visibility")] ?: return flow.message("Vizibilitate necunoscută.")
    val existing = row.planItems().map { it.getJSONObject("moment").planId() }
    with(flow) {
        page(row.getString("name"), { moments() }, "$audience · ${row.stateLabel()}")
        row.planString("description")?.let { text(it) }
        if (row.planString("visibility") == "HOUSEHOLDS") {
            text("Grupuri cu acces · ${row.getJSONArray("householdIds").length()}")
            if (can("guest.read")) button("Verifică grupurile selectate",false) { inspectAlbumGroups(row) }
        }
        if (added != null) text("Fotografia este bifată. Verifică selecția și salvează pentru a modifica albumul.")
        val choices = moments.filter { it.planId("weddingEventId") == row.planId("weddingEventId") &&
            it.state() in setOf("APPROVED", "PUBLISHED") }
        val editable = can("gallery.write") && row.state() == "DRAFT"
        val position = existing.withIndex().associate { it.value to it.index }
        val controls = choices.filter { editable || it.planId() in position }
            .sortedBy { position[it.planId()] ?: Int.MAX_VALUE }.associate {
                val label = listOfNotNull(date(it.planAt("submittedAt")), it.planString("caption")).joinToString(" · ")
                it.planId() to check(label, it.planId() in position || it.planId() == added).apply { isEnabled = editable }
            }
        fun selected() = controls.filterValues { it.isChecked }.keys
        if (editable) button("Salvează selecția") {
            val ids = selected()
            if (ids.size > 1000) return@button message("Alege cel mult 1000 de fotografii.")
            confirm("Înlocuiești selecția?", "${photoCount(ids.size)} · $audience", "Salvează") {
                saveOperation("$route/items", body("guestMomentIds" to JSONArray(ids.toList())), row.planVersion(),
                    false, "PUT") { moments() }
            }
        }
        if (can("guest_moment.moderate") && controls.isNotEmpty()) {
            val review = ImageView(activity).apply {
                scaleType = ImageView.ScaleType.FIT_CENTER
                background = ui.box(ui.directoryTint, radius = 18)
                clipToOutline = true
                visibility = View.GONE
            }
            ui.add(review, ui.px(450), ui.gap(440), ui.gap(16))
            val label = text("").apply { visibility = View.GONE }
            val candidates = choices.associateBy { it.planId() }
            controls.values.forEach { control ->
                control.setOnCheckedChangeListener { _, _ ->
                    review.setImageDrawable(null)
                    review.visibility = View.GONE
                    label.visibility = View.GONE
                }
            }
            button("Verifică fotografiile selectate", false) {
                val ids = selected().toList()
                if (ids.isEmpty()) return@button message("Selectează o fotografie pentru verificare.")
                val labels = ids.mapIndexed { index, id -> "${index + 1} · ${controls.getValue(id).text}" }
                selectOption("Fotografii selectate", labels) { index ->
                    val id = ids[index]
                    if (candidates[id]?.optJSONObject("media")?.optBoolean("derivativeAvailable") != true)
                        return@selectOption message("Previzualizarea nu este încă disponibilă.")
                    load({ base -> momentPicture(base, "/guest-moments/$id") }) {
                        review.setImageBitmap(it)
                        review.contentDescription = labels[index]
                        review.visibility = View.VISIBLE
                        label.text = labels[index]
                        label.visibility = View.VISIBLE
                        review.post { if (review.isAttachedToWindow) ui.scroll.smoothScrollTo(0, review.top) }
                    }
                }
            }
        }
        val publish = row.state() == "DRAFT"
        if (can("gallery.publish") && (row.state() == "PUBLISHED" || (publish && existing.isNotEmpty()))) {
            val allowed = if (publish) check("Am verificat permisiunile pentru fotografiile selectate.") else null
            if (allowed != null) controls.values.forEach { control ->
                control.setOnClickListener { allowed.isChecked = false }
            }
            val title = if (publish) "Publică albumul" else "Retrage albumul"
            button(title, false) {
                if (publish && selected() != existing.toSet()) return@button message("Salvează mai întâi selecția.")
                if (allowed != null && !allowed.isChecked) return@button message("Verifică permisiunile pentru album.")
                confirm(title, "${photoCount(existing.size)} · $audience", "Confirmă") {
                    if (publish) publishAlbum(row,choices)
                    else saveOperation("$route/unpublish", JSONObject(), row.planVersion()) { moments() }
                }
            }
        }
        if (editable) button("Detalii și vizibilitate", false) {
            if (selected() != existing.toSet()) return@button message("Salvează mai întâi selecția.")
            gallerySettings(row.planId("weddingEventId"), row.getString("name"), row)
        }
    }
}

private val galleryAudiences = linkedMapOf(
    "PRIVATE_ORGANIZERS" to "Doar organizatori",
    "GUESTS_WITH_ACCESS" to "Participanți cu acces",
    "HOUSEHOLDS" to "Grupuri selectate"
)

private fun PlanSession.gallerySettings(eventId: String, subtitle: String, draft: JSONObject? = null) {
    if (!requireAccess("gallery.write")) return
    if (draft != null && draft.state() != "DRAFT") return
    with(flow) {
        page(if (draft == null) "Album nou" else "Detalii și vizibilitate", { moments() }, subtitle)
        val name = input("Nume", draft?.planString("name").orEmpty(), limit = 180)
        var audience = draft?.getString("visibility") ?: "PRIVATE_ORGANIZERS"
        val options = galleryAudiences.filterKeys { it != "HOUSEHOLDS" || can("guest.read") }
        val selected = linkedSetOf<String>()
        draft?.optJSONArray("householdIds")?.let { ids ->
            for (index in 0 until ids.length()) selected.add(ids.getString(index))
        }
        lateinit var access: android.widget.Button
        val groups = android.widget.LinearLayout(activity).apply { orientation = android.widget.LinearLayout.VERTICAL }
        val summary = ui.text("", 22, 630)
        fun update() {
            access.text = "Vizibilitate · ${galleryAudiences.getValue(audience)}"
            groups.visibility = if (audience == "HOUSEHOLDS") View.VISIBLE else View.GONE
            summary.text = "Grupuri selectate · ${selected.size}"
        }
        access = button("Vizibilitate", false) {
            selectOption("Vizibilitate", options.values.toList()) {
                audience = options.keys.elementAt(it)
                update()
            }
        }
        add(groups)
        groups.addView(summary, -1, -2)
        if (can("guest.read")) {
            val listed = hashSetOf<String>()
            lateinit var more: android.widget.Button
            var cursor: String? = null
            more = ui.action("Alege grupuri", false) {
                val query = cursor?.let { "?cursor=" + android.net.Uri.encode(it) }.orEmpty()
                readOperation("/households$query") { response ->
                    response.peopleItems().forEach { group ->
                        if (group.planString("workspaceId") != workspaceId || !group.isNull("deletedAt")) return@forEach
                        val id = group.planId()
                        if (!listed.add(id)) return@forEach
                        val toggle = activity.check(group.getString("name")).apply {
                            isChecked = id in selected
                            setTextColor(ui.ink)
                            minHeight = ui.minTouch
                            setOnCheckedChangeListener { _, include ->
                                if (include) selected.add(id) else selected.remove(id)
                                update()
                            }
                        }
                        groups.addView(toggle, groups.childCount - 1, android.widget.LinearLayout.LayoutParams(-1, -2))
                    }
                    cursor = response.planString("nextCursor")
                    more.text = "Mai multe grupuri"
                    if (cursor == null) {
                        more.visibility = View.GONE
                        if (listed.isEmpty()) groups.addView(ui.text("Nu există grupuri disponibile.", 22))
                        if (!listed.containsAll(selected)) {
                            groups.addView(ui.action("Elimină grupurile indisponibile", false) {
                                selected.retainAll(listed)
                                update()
                            })
                        }
                    }
                }
            }
            groups.addView(more, -1, -2)
        }
        update()
        val description = officeNote("Descriere", draft?.planString("description").orEmpty(), 2000)
        button(if (draft == null) "Creează albumul" else "Salvează detaliile") {
            val title = name.requiredText() ?: return@button
            val ids = if (audience == "HOUSEHOLDS") selected.toList() else emptyList()
            if (audience == "HOUSEHOLDS" && ids.size !in 1..500)
                return@button message("Alege între 1 și 500 de grupuri.")
            val payload = body("name" to title, "description" to (description.clean().takeIf { it.isNotBlank() } ?: JSONObject.NULL),
                "visibility" to audience, "householdIds" to JSONArray(ids))
            if (draft == null) {
                saveOperation("/galleries", payload.put("weddingEventId", eventId)) { moments() }
            } else {
                confirm("Salvezi detaliile albumului?", "$title · ${galleryAudiences.getValue(audience)}", "Salvează") {
                    saveOperation("/galleries/${draft.planId()}", payload, draft.planVersion(), false, "PATCH") { moments() }
                }
            }
        }
    }
}
