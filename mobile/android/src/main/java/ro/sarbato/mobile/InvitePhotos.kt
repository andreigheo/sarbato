package ro.sarbato.mobile

import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.widget.CheckBox
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.view.Gravity
import android.view.View
import android.widget.Toast
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.UUID

internal const val PHOTO_REQUEST = 85

/** Memory only. The signed URL is needed to retry PUT without creating a second moment. */
internal class GuestTransfer {
    val photos = mutableListOf<GuestPhotoSelection>()
    var event: Pair<String, String>? = null
    var picking = false
    @Volatile var running = false
    @Volatile var completed = false
    @Volatile var stopRequested = false
    var blocked: GuestPhotoSelection? = null
}

internal class GuestPhotoSelection(val uri: Uri, val checksum: String, val type: String, val preview: Bitmap) {
    val fieldKey = UUID.randomUUID().toString()
    val intent = PlanIntent()
    var description = ""
    var created: JSONObject? = null
    var uploaded: String? = null
    var complete = false
    var status: String? = null
}

private fun photoState(status: String) = when (status) {
    "PUBLISHED" -> "Publicată"
    "REJECTED" -> "Respinsă"
    "APPROVED" -> "Aprobată"
    "HIDDEN" -> "Ascunsă"
    "PROCESSING" -> "În procesare"
    "PENDING_REVIEW" -> "În verificare"
    "UPLOADING" -> "Încărcare nefinalizată"
    "DELETED" -> "Ștearsă"
    else -> "Stare indisponibilă"
}

private fun InviteActivity.photoReadError(error: Throwable, retry: () -> Unit) {
    if (error is ApiError && error.status in setOf(401, 403, 404, 410)) return expired()
    page("Invitație indisponibilă")
    label(if (error is ApiError) error.explanation else "Verifică internetul și încearcă din nou.")
    action("Reîncarcă", run = retry)
}

// Keep only the pending local selection across HOME. Check the invitation and
// the chosen event before exposing any event title, caption or thumbnail.
internal fun InviteActivity.resumeGuestPhoto() {
    val target = link ?: return expired()
    val transfer = target.photoTransfer
    page("Se verifică invitația…")
    refreshGuestOnReturn = ::resumeGuestPhoto
    request({ ticket -> publicLink("/guest/bootstrap?token=" + ticket.token) as JSONObject },
        { photoReadError(it, ::resumeGuestPhoto) }) { fresh ->
        val events = fresh.planItems("events")
        val event = target.photoEvent
        val uri = target.photoUri
        when {
            transfer.completed -> {
                val sent = transfer.photos.filter { it.complete }
                target.clearPhotos()
                photoReceipt(sent.size, sent.map { it.status.orEmpty() })
            }
            event == null || uri == null -> guestPhotos(events)
            events.none { it.planId() == event.first && it.getString("title") == event.second } -> {
                target.clearPhotos()
                photoEventChanged(transfer)
            }
            else -> confirmGuestPhoto(event, uri)
        }
    }
}

private fun InviteLink.clearPhotos() {
    photoEvent = null
    photoUri = null
    photoTransfer = GuestTransfer()
}

private fun InviteActivity.photoEventChanged(transfer: GuestTransfer) {
    page("Moment indisponibil", ::companionGuide)
    label("Momentul ales a fost modificat sau retras. Verifică programul înainte de a selecta din nou fotografiile.")
    val sent = transfer.photos.count { it.complete }
    if (sent > 0) label("Fotografii trimise înainte de schimbare · $sent")
    action("Înapoi la ghid") { companionGuide() }
}

internal fun InviteActivity.photoReceipt(count: Int? = null, statuses: List<String> = emptyList()) {
    page(if (count == 1) "Fotografie trimisă" else "Trimitere finalizată", ::companionGuide)
    refreshGuestOnReturn = { photoList(true) }
    if (count != null && count > 1) label("$count fotografii trimise")
    label("Organizatorii verifică imaginile înainte de publicare.")
    statuses.forEachIndexed { index, status -> label("Fotografia ${index + 1} · " + photoState(status)) }
    action("Fotografiile mele",false) { photoList(true) }
    action("Înapoi la ghid") { companionGuide() }
}

private fun InviteActivity.choosePhoto(event: Pair<String, String>) {
    val target = link ?: return expired()
    target.photoEvent = event
    target.photoTransfer.picking = true
    try {
        @Suppress("DEPRECATION")
        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            type = "image/*"
            addCategory(Intent.CATEGORY_OPENABLE)
            putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("image/jpeg", "image/png", "image/webp"))
        }, PHOTO_REQUEST)
    } catch (_: ActivityNotFoundException) {
        target.photoTransfer.picking = false
        if (target.photoUri == null) target.photoEvent = null
        Toast.makeText(this, "Nu există un selector de imagini.", Toast.LENGTH_SHORT).show()
    }
}

internal fun InviteActivity.guestPhotos(events: List<JSONObject>) {
    rsvpPage("Fotografii", ::companionGuide)
    refreshGuestOnReturn = ::resumeGuestPhoto
    label("Trimite doar imagini pentru care ai acordul persoanelor fotografiate. Organizatorii verifică imaginile înainte de publicare.")
    val draft = link?.photoTransfer ?: return expired()
    val event = draft.event
    if (event != null && draft.photos.isNotEmpty()) {
        action("Continuă selecția") { resumeGuestPhoto() }
    } else if (events.isEmpty()) label("Nu sunt încă momente publicate pentru încărcarea fotografiilor.")
    else action("Alege o fotografie") {
        showDialog(AlertDialog.Builder(this).setTitle("Pentru ce moment?")
            .setItems(events.map { it.getString("title") }.toTypedArray()) { _, index ->
                val row = events[index]
                choosePhoto(row.planId() to row.getString("title"))
            }.setNegativeButton("Renunță", null))
    }
    action("Fotografiile mele", false) { photoList(true) }
    action("Galeria publicată", false) { photoList(false) }
}

private fun InviteActivity.photoList(own: Boolean, reported: MutableSet<String> = mutableSetOf(), selected: String? = null) {
    val endpoint = if (own) "moments" else "gallery"
    fun reload() = photoList(own, reported)
    fun resume() = photoList(own, reported, selected)
    refreshGuestOnReturn = ::resume
    request({ target ->
        val bootstrap = publicLink("/guest/bootstrap?token=" + target.token) as JSONObject
        val rows = publicLink("/guest/$endpoint?token=" + target.token) as JSONObject
        body("events" to bootstrap.getJSONArray("events"), "items" to rows.getJSONArray("items"))
    }, { photoReadError(it, ::resume) }) { data ->
        val events = data.planItems("events")
        page(if (own) "Fotografiile mele" else "Galerie", { guestPhotos(events) })
        refreshGuestOnReturn = ::reload
        var reopen: (() -> Unit)? = null
        if (data.planItems().isEmpty()) label("Nu sunt încă fotografii.")
        fun photo(moment: JSONObject, media: JSONObject?) {
            val name = moment.planString("caption") ?: "Fotografie"
            val status = moment.optString("status")
            if (own) {
                label(name + " · " + photoState(status))
                events.firstOrNull { it.planId() == moment.planString("weddingEventId") }
                    ?.planString("title")?.let { label(it) }
            }
            if (media?.optBoolean("derivativeAvailable") == true && media.optString("mediaType") == "IMAGE"
                && media.optString("moderationStatus") in setOf("AUTOMATED_SAFE", "APPROVED")
                && moment.optString("status") !in setOf("HIDDEN", "REJECTED", "DELETED")) {
                val id = moment.planId()
                fun viewPhoto() {
                    photoPreview(id, name, !own, { photoList(own, reported, id) }, ::reload)
                }
                action(if (own) "Vezi fotografia" else name, false, ::viewPhoto)
                if (id == selected) reopen = ::viewPhoto
            }
            if (own && media?.optString("mediaType") == "IMAGE" && status in setOf("APPROVED", "PUBLISHED")) {
                val id = moment.planId()
                if (id in reported) label("Ai cerut retragerea fotografiei. Organizatorii verifică solicitarea.")
                else action("Solicită retragerea fotografiei",false) {
                    showDialog(AlertDialog.Builder(this).setTitle("Retragi acordul pentru această fotografie?")
                        .setMessage("$name\nOrganizatorii primesc o raportare. Fotografia nu este ascunsă sau ștearsă automat.")
                        .setNegativeButton("Renunță",null)
                        .setPositiveButton("Trimite solicitarea") { _,_ ->
                            request({ ticket ->
                                val response = publicLink("/guest/moments/$id/reports?token=" + ticket.token,
                                    "POST",body("reason" to "Îmi retrag acordul pentru publicarea acestei fotografii."),
                                    UUID.randomUUID().toString()) as JSONObject
                                check(response.getBoolean("reported"))
                                response
                            }, ::guideError) {
                                reported.add(id)
                                Toast.makeText(this,"Raportare trimisă.",Toast.LENGTH_SHORT).show()
                                reload()
                            }
                        })
                }
            }
        }
        data.planItems().forEach { row ->
            if (own) photo(row, row.optJSONObject("media"))
            else {
                label(row.getString("name"), true)
                row.planString("description")?.let { label(it) }
                row.planItems().forEach { photo(it.getJSONObject("moment"), it.optJSONObject("media")) }
            }
        }
        if (own && data.planItems().any { it.optString("status") in setOf("UPLOADING","PROCESSING","PENDING_REVIEW") })
            label("Pentru a retrage acordul înainte de aprobare, contactează gazdele prin mesajul în care ai primit invitația.")
        action("Actualizează", false, ::reload)
        // A signed preview can outlive publication. Reopen only an eligible
        // row from the newly authorized list and always obtain a new URL.
        reopen?.invoke()
    }
}

private fun InviteActivity.photoPreview(id: String, name: String, report: Boolean, resume: () -> Unit, back: () -> Unit) {
    refreshGuestOnReturn = resume
    var image: Bitmap? = null
    request({ target ->
        val url = guestPreview(id, target.token)
        val connection = signedStorage(url, target.token)
        try {
            require(connection.responseCode == 200)
            image = decodeGuestPhoto(connection.inputStream.use { it.readPhoto() })
        } finally { connection.disconnect() }
        JSONObject()
    }, { error ->
        if (error is ApiError && error.status == 404) back() else photoReadError(error, resume)
    }) {
        page(name, back)
        refreshGuestOnReturn = resume
        guestImage(requireNotNull(image), name)
        if (report) {
            val key = UUID.randomUUID().toString()
            action("Raportează fotografia", false) {
                val reasons = arrayOf("Nu am autorizat publicarea", "Conținut nepotrivit", "Date personale expuse")
                showDialog(AlertDialog.Builder(this).setTitle("Motivul raportării")
                    .setItems(reasons) { _, choice ->
                        showDialog(AlertDialog.Builder(this).setTitle("Trimiți raportarea?")
                            .setMessage(reasons[choice]).setNegativeButton("Renunță", null)
                            .setPositiveButton("Trimite") { _, _ ->
                                request({ target ->
                                    val response = publicLink("/guest/moments/$id/reports?token=" + target.token,
                                        "POST", body("reason" to reasons[choice]), key) as JSONObject
                                    check(response.getBoolean("reported"))
                                    response
                                }, ::guideError) {
                                    Toast.makeText(this, "Raportare trimisă.", Toast.LENGTH_SHORT).show()
                                    back()
                                }
                            })
                    }.setNegativeButton("Renunță", null))
            }
        }
    }
}

private fun InviteActivity.confirmGuestPhoto(event: Pair<String, String>, uri: Uri) {
    val target = link ?: return expired()
    val transfer = target.photoTransfer
    if (transfer.event != null && transfer.event != event) return expired()
    transfer.event = event
    target.photoEvent = event
    target.photoUri = uri
    val photos = transfer.photos
    fun cancel() {
        val sent = photos.count { it.complete }
        val started = photos.any { it.intent.snapshot() != null }
        val effect = if (started) "Fotografii trimise · $sent din ${photos.size}. Se pierde selecția de pe telefon. Fișierele deja încărcate nu vor fi retrase."
            else "Se pierde selecția din aplicație. Fotografiile de pe telefon rămân neschimbate."
        showDialog(AlertDialog.Builder(this).setTitle("Renunți la selecție?")
            .setMessage(effect)
            .setNegativeButton("Continuă editarea", null)
            .setPositiveButton("Renunță") { _, _ -> target.clearPhotos(); companionGuide() })
    }
    fun show() {
        rsvpPage("Fotografii", ::cancel)
        refreshGuestOnReturn = ::open
        label(event.second)
        val locked = transfer.blocked != null || photos.any { it.created != null || it.intent.snapshot() != null }
        if (locked) {
            label("Trimise · ${photos.count { it.complete }} din ${photos.size}")
            label("La reluare, fotografiile deja confirmate sunt omise. Bifează din nou acordul pentru cele rămase.")
        }
        val consent = CheckBox(this).apply {
            text = "Am acordul persoanelor din fotografii."
            isSaveEnabled = false
            ui.style(this, 21, 560, false, INK)
            minimumHeight = ui.minTouch
            buttonTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
        }
        val fields = photos.mapIndexed { index, photo ->
            val number = index + 1
            val preview = FrameLayout(this).apply {
                background = ui.box(ui.paper, radius = 20)
                clipToOutline = true
            }
            val image = ImageView(this).apply {
                contentDescription = "Fotografia $number din ${photos.size}"
                scaleType = ImageView.ScaleType.CENTER_CROP
                setImageBitmap(photo.preview)
                setOnClickListener {
                    val full = ImageView(this@confirmGuestPhoto).apply {
                        adjustViewBounds = true
                        setImageBitmap(photo.preview)
                        contentDescription = photo.description.ifBlank { "Fotografia $number" }
                    }
                    showDialog(AlertDialog.Builder(this@confirmGuestPhoto).setView(full)
                        .setPositiveButton("Închide", null))
                }
            }
            preview.addView(image, -1, -1)
            // Leave room for the visibility notice, opt-in and both decisions.
            val previewHeight = if (photos.size == 1) minOf(ui.px(296), ui.height * 27 / 100)
                else minOf(ui.px(211), ui.height * 18 / 100)
            ui.add(preview, ui.px(452), maxOf(2 * ui.minTouch, previewHeight), ui.gap(13))
            when {
                photo.complete -> label(photo.status?.let(::photoState) ?: "Trimisă spre verificare")
                photo === transfer.blocked -> {
                    label("Nu se mai poate relua încărcarea acestei fotografii. Verifică mai întâi lista „Fotografiile mele”.")
                    if (photos.any { it !== photo && !it.complete }) action("Continuă fără fotografia $number",false) {
                        showDialog(AlertDialog.Builder(this).setTitle("Elimini fotografia $number din selecție?")
                            .setMessage("Fișierul de pe telefon rămâne neschimbat. O încărcare începută nu se șterge de pe server.")
                            .setNegativeButton("Renunță",null)
                            .setPositiveButton("Elimină") { _,_ ->
                                photos.remove(photo)
                                transfer.blocked = null
                                target.photoUri = photos.first().uri
                                show()
                            })
                    }
                }
                photo.uploaded != null -> label("Imagine încărcată. Confirmarea serverului este în așteptare.")
                photo.intent.snapshot() != null -> label("Încărcare nefinalizată")
            }
            val editor = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
            ui.add(editor, ui.px(444))
            memberKey = "photo/" + photo.fieldKey
            val caption = field("Descriere opțională", photo.description, 1000, true, editor)
            caption.isEnabled = !locked
            editor.visibility = if (photo.description.isBlank()) View.GONE else View.VISIBLE
            if (!locked) {
                val toggle = ui.action("Editează fotografia $number", false) {
                    editor.visibility = if (editor.visibility == View.VISIBLE) View.GONE else View.VISIBLE
                    if (editor.visibility == View.GONE) {
                        caption.clearFocus()
                        window.insetsController?.hide(android.view.WindowInsets.Type.ime())
                    }
                }
                ui.style(toggle, 18, 660, false, PLUM)
                toggle.isSingleLine = false
                toggle.setPadding(ui.gap(16), ui.gap(5), ui.gap(16), ui.gap(5))
                val editWidth = kotlin.math.ceil(toggle.paint.measureText(toggle.text.toString())).toInt() + ui.gap(40)
                if (editWidth <= ui.px(232) && resources.configuration.fontScale <= 1.15f) {
                    preview.addView(toggle, FrameLayout.LayoutParams(maxOf(ui.minTouch, editWidth), -2,
                        Gravity.BOTTOM or Gravity.END).apply { setMargins(0,0,ui.gap(8),ui.gap(8)) })
                } else {
                    // Long labels can wrap without hiding the image or clipping the action.
                    ui.content.addView(toggle, ui.content.indexOfChild(editor),
                        LinearLayout.LayoutParams(ui.px(444), -2).apply { topMargin = ui.gap(8) })
                }
                if (photos.size > 1) editor.addView(ui.action("Elimină fotografia $number", false) {
                    photos.remove(photo)
                    target.photoUri = photos.first().uri
                    show()
                }, -1, -2)
            }
            caption.addTextChangedListener(object : android.text.TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                    photo.description = s?.toString().orEmpty()
                    consent.isChecked = false
                }
                override fun afterTextChanged(s: android.text.Editable?) = Unit
            })
            caption
        }
        // Keep only small previews in memory. Read originals one file at a time.
        if (!locked && photos.size < 6) action("Adaugă o fotografie", false) { choosePhoto(event) }
        action("Cine vede fotografiile?", false) {
            showDialog(AlertDialog.Builder(this).setTitle("Cine vede fotografiile?")
                .setMessage("Fotografiile ajung la organizatori pentru verificare. Ei decid ce publică și cine are acces la galerie. Dacă vrei să rămână private, nu le trimite.")
                .setPositiveButton("Am înțeles", null))
        }
        ui.add(ui.text("Organizatorii primesc originalele, inclusiv metadatele. După verificare, le pot publica în galeria evenimentului.", 19, 470),
            ui.px(444), top = ui.gap(11))
        if (locked) action("Fotografiile mele",false) { photoList(true) }
        if (transfer.blocked != null) {
            action("Renunță",false,::cancel)
            return
        }
        ui.add(consent, ui.px(444), top = ui.gap(18))
        val remaining = photos.count { !it.complete }
        val send = action(if (remaining == 1) "Trimite spre verificare" else "Trimite $remaining fotografii") {
            if (!consent.isChecked) return@action
            showDialog(AlertDialog.Builder(this).setTitle(if (remaining == 1) "Trimiți fotografia?" else "Trimiți $remaining fotografii?")
                .setMessage(event.second + "\nOrganizatorii pot publica imaginile în galerie.")
                .setNegativeButton("Renunță", null)
                .setPositiveButton("Confirm și trimit") { _, _ ->
                    if (link !== target || target.photoTransfer !== transfer) return@setPositiveButton expired()
                    if (!consent.isChecked || transfer.running || transfer.completed) return@setPositiveButton
                    fields.forEachIndexed { index, field ->
                        if (!locked) photos[index].description = field.text.toString().trim()
                        field.isEnabled = false
                    }
                    target.photoEvent = event
                    target.photoUri = photos.first().uri
                    val progress = ui.text("Pregătim fotografiile…",24,650,true).apply {
                        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
                    }
                    val progressView = LinearLayout(this).apply {
                        orientation = LinearLayout.VERTICAL
                        setPadding(ui.px(18),ui.px(18),ui.px(18),ui.px(18))
                        addView(progress,-1,-2)
                        addView(ui.text("Oprirea nu retrage fișierele deja încărcate. Operația în curs se poate încheia.",20,490),-1,-2)
                        val stop = ui.action("Oprește trimiterea",false) {}
                        stop.setOnClickListener {
                            transfer.stopRequested = true
                            stop.isEnabled = false
                            progress.text = "Oprim trimiterea…"
                        }
                        addView(stop,-1,-2)
                    }
                    transfer.stopRequested = false
                    transfer.running = true
                    request({ ticket ->
                        try {
                            for ((index,photo) in photos.withIndex()) {
                                if (photo.complete) continue
                                transfer.checkRunning()
                                runOnUiThread {
                                    if (!transfer.stopRequested && progress.isAttachedToWindow)
                                        progress.text = "Fotografia ${index + 1} din ${photos.size}"
                                }
                                val visible = publicLink("/guest/bootstrap?token=" + ticket.token) as JSONObject
                                if (visible.planItems("events").none { it.planId() == event.first &&
                                        it.getString("title") == event.second }) throw GuestPhotoEventChanged()
                                transfer.checkRunning()
                                try {
                                    val bytes = if (photo.uploaded == null) {
                                        try {
                                            contentResolver.openInputStream(photo.uri)?.use { it.readPhoto() }
                                                ?: throw PhotoSessionUnavailable()
                                        } catch (_: SecurityException) {
                                            throw PhotoSessionUnavailable()
                                        } catch (_: java.io.FileNotFoundException) {
                                            throw PhotoSessionUnavailable()
                                        } catch (_: IllegalArgumentException) {
                                            throw PhotoSessionUnavailable()
                                        }
                                    } else null
                                    try {
                                        sendGuestPhoto(ticket.token,event.first,photo,bytes,transfer)
                                    } finally { bytes?.fill(0) }
                                } catch (error: PhotoSessionUnavailable) {
                                    transfer.blocked = photo
                                    throw error
                                }
                            }
                            transfer.completed = true
                            JSONObject()
                        } finally {
                            transfer.running = false
                        }
                    }, { error ->
                        if (error is GuestPhotoEventChanged) {
                            target.clearPhotos()
                            photoEventChanged(transfer)
                            return@request
                        }
                        if (error is ApiError && error.status in setOf(401, 403, 410)) {
                            target.clearPhotos()
                            guideError(error)
                            return@request
                        }
                        show()
                        if (transfer.stopRequested || error is PhotoTransferStopped) {
                            showDialog(AlertDialog.Builder(this).setTitle("Trimitere oprită")
                                .setMessage("Trimise și confirmate · ${photos.count { it.complete }} din ${photos.size}. Verifică lista fotografiilor înainte de a relua.")
                                .setPositiveButton("Am înțeles",null))
                        } else if (error is PhotoSessionUnavailable) {
                            showDialog(AlertDialog.Builder(this).setTitle("Încărcare întreruptă")
                                .setMessage("Sesiunea nu mai permite încărcarea. Verifică „Fotografiile mele” înainte de a selecta din nou imaginile netrimise.")
                                .setPositiveButton("Am înțeles", null))
                        } else {
                            guideError(error)
                        }
                    }) {
                        target.clearPhotos()
                        photoReceipt(photos.size,photos.map { it.status.orEmpty() })
                    }
                    showDialog(AlertDialog.Builder(this).setView(progressView).setCancelable(false))
                })
        }
        val upload = ui.inlineIcon(R.drawable.document_upload, 40).apply { setTint(ui.paper) }
        val spacing = ui.gap(18)
        val inset = (ui.px(444) - upload.bounds.width() - spacing -
            kotlin.math.ceil(send.paint.measureText(send.text.toString())).toInt()) / 2
        if (inset >= ui.gap(16)) {
            send.compoundDrawablePadding = spacing
            send.setCompoundDrawablesRelative(upload, null, null, null)
            send.setPaddingRelative(inset - ui.gap(3), send.paddingTop, inset - ui.gap(3), send.paddingBottom)
        }
        send.isEnabled = false
        send.alpha = .55f
        consent.setOnCheckedChangeListener { _, checked ->
            send.isEnabled = checked
            send.alpha = if (checked) 1f else .55f
        }
        action("Renunță", false, ::cancel)
    }
    if (photos.any { it.uri == uri }) return show()
    rsvpPage("Pregătește fotografia", ::cancel)
    refreshGuestOnReturn = ::open
    var selected: GuestPhotoSelection? = null
    request({
        val bytes = requireNotNull(contentResolver.openInputStream(uri)).use { it.readPhoto() }
        try {
            val type = requireNotNull(contentResolver.getType(uri))
            require(type in setOf("image/jpeg", "image/png", "image/webp"))
            selected = GuestPhotoSelection(uri, bytes.photoHash(), type, decodeGuestPhoto(bytes, 560, type))
        } finally { bytes.fill(0) }
        JSONObject()
    }, {
        if (photos.isEmpty()) {
            target.clearPhotos()
            label("Alege o imagine JPEG, PNG sau WebP de cel mult 20 MB.")
            action("Alege altă fotografie") { choosePhoto(event) }
            action("Înapoi la ghid", false) { companionGuide() }
        } else {
            target.photoUri = photos.first().uri
            show()
            Toast.makeText(this, "Alege o imagine JPEG, PNG sau WebP de cel mult 20 MB.", Toast.LENGTH_LONG).show()
        }
    }) {
        val added = requireNotNull(selected)
        if (photos.none { it.checksum == added.checksum }) photos.add(added)
        else {
            target.photoUri = photos.first().uri
            Toast.makeText(this, "Fotografia este deja în selecție.", Toast.LENGTH_SHORT).show()
        }
        show()
    }
}

private class PhotoSessionUnavailable : Exception()
private class GuestPhotoEventChanged : Exception()

private class PhotoTransferStopped : Exception()

private fun GuestTransfer.checkRunning() {
    if (stopRequested) throw PhotoTransferStopped()
}

private fun GuestPhotoSelection.acceptStatus(row: JSONObject, event: String): Boolean {
    require(row.planString("weddingEventId") == event)
    val state = row.getString("status")
    if (state == "UPLOADING") return false
    if (state !in setOf("PROCESSING","PENDING_REVIEW","APPROVED","PUBLISHED","REJECTED","HIDDEN"))
        throw PhotoSessionUnavailable()
    uploaded = row.planId()
    status = state
    complete = true
    created = null
    return true
}

private fun SarbatoApi.sendGuestPhoto(token: String, event: String, photo: GuestPhotoSelection, bytes: ByteArray?,
    transfer: GuestTransfer) {
    val path = "/guest/moments"
    val query = "?token=$token"
    transfer.checkRunning()
    if (photo.uploaded == null) {
        requireNotNull(bytes)
        if (bytes.photoHash() != photo.checksum) throw PhotoSessionUnavailable()
        val data = body("weddingEventId" to event, "mediaType" to "IMAGE",
            "originalFileName" to ("fotografie." + photo.type.substringAfter('/')), "contentType" to photo.type,
            "sizeBytes" to bytes.size, "checksumSha256" to photo.checksum)
        if (photo.description.isNotBlank()) data.put("caption", photo.description)
        transfer.checkRunning()
        val created = photo.created ?: (publicLink(path + query, "POST", data,
            photo.intent.keyFor(data)) as JSONObject).also { photo.created = it }
        // Repeating the same key returns the existing moment, without a new upload URL.
        val moment = created.optJSONObject("moment") ?: created
        if (photo.acceptStatus(moment,event)) return
        val upload = created.optJSONObject("upload") ?: throw PhotoSessionUnavailable()
        if (upload.planAt("expiresAt")?.isAfter(java.time.Instant.now()) != true) throw PhotoSessionUnavailable()
        require(upload.getString("method") == "PUT" &&
            upload.getJSONObject("headers").getString("content-type") == photo.type)
        transfer.checkRunning()
        val connection = signedStorage(upload.getString("url"), token)
        try {
            connection.requestMethod = "PUT"
            connection.doOutput = true
            connection.setRequestProperty("Content-Type", photo.type)
            connection.setFixedLengthStreamingMode(bytes.size)
            connection.outputStream.use { stream ->
                var offset = 0
                while (offset < bytes.size) {
                    transfer.checkRunning()
                    val length = minOf(65536,bytes.size - offset)
                    stream.write(bytes,offset,length)
                    offset += length
                }
            }
            if (connection.responseCode in setOf(401,403,410)) throw PhotoSessionUnavailable()
            require(connection.responseCode in 200..299)
            photo.uploaded = moment.planId()
            photo.created = null
        } finally { connection.disconnect() }
    } else {
        // The confirmation request may have succeeded before the connection failed.
        // Never repeat /complete for an image already under review or published.
        val moments = publicLink(path + query) as JSONObject
        val current = moments.planItems().singleOrNull { it.planId() == photo.uploaded }
            ?: throw PhotoSessionUnavailable()
        if (photo.acceptStatus(current,event)) return
    }
    transfer.checkRunning()
    val result = try {
        publicLink("$path/${photo.uploaded}/complete$query", "POST",
            body("checksumSha256" to photo.checksum)) as JSONObject
    } catch (error: ApiError) {
        if (error.status == 409 || error.status == 404) throw PhotoSessionUnavailable()
        throw error
    }
    require(result.planId() == photo.uploaded && photo.acceptStatus(result,event))
}

// Storage requests never reuse the API connection, its headers or guest credentials.
private fun signedStorage(value: String, token: String): HttpURLConnection {
    val uri = Uri.parse(value)
    require(uri.userInfo == null && uri.fragment == null && !uri.host.isNullOrBlank())
    require(uri.scheme == "https" || (BuildConfig.BUILD_TYPE == "localQa" && uri.scheme == "http" &&
        uri.encodedAuthority == "127.0.0.1:59000"))
    require(!value.contains(token) && uri.getQueryParameter("X-Amz-Signature")?.length == 64)
    return (URL(value).openConnection() as HttpURLConnection).apply {
        instanceFollowRedirects = false
        useCaches = false
        connectTimeout = 12_000
        readTimeout = 35_000
    }
}

private fun InputStream.readPhoto(): ByteArray {
    val stream = ByteArrayOutputStream()
    val buffer = ByteArray(16384)
    while (true) {
        val n = read(buffer)
        if (n < 0) break
        require(stream.size() + n <= 20 * 1024 * 1024)
        stream.write(buffer, 0, n)
    }
    return stream.toByteArray()
}

private fun ByteArray.photoHash() = MessageDigest.getInstance("SHA-256").digest(this)
    .joinToString("") { "%02x".format(it) }

private fun decodeGuestPhoto(bytes: ByteArray, maximum: Int = 1600, expectedType: String? = null): Bitmap {
    val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
    require(options.outWidth in 1..65535 && options.outHeight in 1..65535)
    if (expectedType != null) require(options.outMimeType == expectedType)
    while (maxOf(options.outWidth, options.outHeight) / options.inSampleSize.coerceAtLeast(1) > maximum)
        options.inSampleSize = options.inSampleSize.coerceAtLeast(1) * 2
    // ImageDecoder respects EXIF rotation. The signed upload still uses the selected bytes.
    val source = android.graphics.ImageDecoder.createSource(java.nio.ByteBuffer.wrap(bytes))
    return android.graphics.ImageDecoder.decodeBitmap(source) { decoder, _, _ ->
        decoder.allocator = android.graphics.ImageDecoder.ALLOCATOR_SOFTWARE
        decoder.setTargetSampleSize(options.inSampleSize.coerceAtLeast(1))
    }
}
