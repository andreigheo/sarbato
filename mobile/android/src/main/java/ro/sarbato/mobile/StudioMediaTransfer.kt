package ro.sarbato.mobile

import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.net.Uri
import android.provider.Settings
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.lang.ref.WeakReference
import java.security.MessageDigest

private fun ByteArray.photoFingerprint() = MessageDigest.getInstance("SHA-256").digest(this)
    .joinToString("") { "%02x".format(it) }

// Picker cancellation delivers no URI. Restore only the original section, never the picker or an upload.
private data class PhotoReturn(val slot: PhotoSlot, val section: String, val workspace: String,
    val user: String, val version: Int?, val checksum: String) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.peopleCan("invitation.write")) return false
        flow.returnToPhoto(this, null)
        return true
    }
}

internal fun Studio.pickStudioPhoto(slot: PhotoSlot, alternate: Boolean = false) {
    if (!canWrite) return flow.restricted()
    val key = draft.toString().toByteArray().photoFingerprint()
    val photo = PhotoReturn(slot, slot.section(this).getString("id"), event.id, flow.access.identity.userId,
        version, key)
    val previous = WeakReference(this)
    // Wait for this exact encrypted checkpoint before handing focus to another activity.
    recovery.save(draft, version)
    flow.request(call = {
        val copy = recovery.read().getOrThrow()
        require(copy?.getJSONObject("draft")?.toString()?.toByteArray()?.photoFingerprint() == key)
    }, failure = { flow.message("Schița nu a putut fi păstrată. Salvează pe server și încearcă din nou.") }) {
        val picker = Intent(if (alternate) Intent.ACTION_GET_CONTENT else Intent.ACTION_OPEN_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType("image/*").putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("image/jpeg", "image/png", "image/webp"))
        try {
            flow.activity.workspaceResult(15268, picker) { uri -> returnToPhoto(photo, uri, previous.get()) }
            if (flow.activity.fileSelection?.code == 15268) {
                flow.saveStudioInput = null
                flow.saveForm = { photo }
            }
        } catch (_: SecurityException) {
            flow.activity.abandonFileSelection()
            photoDenied(photo)
        }
    }
}

private fun SarbatoApi.checkPhotoAccess(workspace: String, version: Int?): JSONObject? {
    val bootstrap = fetch("/workspaces/$workspace/bootstrap") as JSONObject
    val current = bootstrap.getJSONObject("workspace")
    val grants = bootstrap.getJSONObject("membership").getJSONArray("capabilities")
    if (current.planId() != workspace || current.optString("status") != "active" ||
        (0 until grants.length()).none { grants.optString(it) == "invitation.write" }) throw ApiError("", 403)
    val result = fetch("/workspaces/$workspace/invitation-site")
    val site = if (result === JSONObject.NULL) null else result as JSONObject
    if (site != null && site.planId("workspaceId") != workspace) throw ApiError("", 403)
    if (site?.planVersion() != version) throw ApiError("VERSION_CONFLICT", 412)
    return site
}

private fun WorkspaceFlow.returnToPhoto(photo: PhotoReturn, uri: Uri?, previous: Studio? = null) {
    if (!hasEvent || event.id != photo.workspace || access.identity.userId != photo.user || !peopleCan("invitation.write"))
        return restricted()
    val checkpoint = StudioRecovery(this)
    request(call = {
        val site = checkPhotoAccess(photo.workspace, photo.version)
        val local = requireNotNull(checkpoint.read().getOrThrow())
        val copy = local.getJSONObject("draft")
        require(local.getInt("version") == (photo.version ?: 0) &&
            copy.toString().toByteArray().photoFingerprint() == photo.checksum &&
            copy.getJSONObject("document").getJSONArray("sections").getJSONObject(photo.slot.index).getString("id") == photo.section)
        Triple(site, copy, TemplateLibrary.load(activity.applicationContext))
    }, failure = { error ->
        if (error is ApiError && error.status == 403) restricted()
        else {
            page("Verifică schița", { home() })
            text("Nu am putut confirma versiunea invitației. Fotografia nu a fost încărcată.")
            button("Redeschide studioul") { studio() }
        }
    }) { (site, copy, models) ->
        val session = previous?.takeIf { it.flow === this && it.draft.toString() == copy.toString() }
            ?: Studio(this, models, site).also { restored ->
                // Keep the comparison baseline from the server. Restoring is not an undoable edit.
                restored.draft.keys().asSequence().toList().forEach { restored.draft.remove(it) }
                for (field in copy.keys()) restored.draft.put(field, copy.get(field))
            }
        if (uri == null) {
            photo.slot.close(session)
            return@request
        }
        request(call = {
            val stream = activity.contentResolver.openInputStream(uri) ?: throw java.io.FileNotFoundException()
            stream.readStudioPhoto()
        }, failure = { error ->
            val denied = generateSequence(error) { it.cause }.take(8).any {
                it is SecurityException || it is android.system.ErrnoException &&
                    (it.errno == android.system.OsConstants.EACCES || it.errno == android.system.OsConstants.EPERM)
            }
            if (denied) session.photoDenied(photo)
            else {
                page("Alege o fotografie", { photo.slot.close(session) })
                saveForm = { photo }
                text(when {
                    error is java.io.FileNotFoundException -> "Fișierul nu mai este disponibil. Alege o altă copie a fotografiei."
                    error is ApiError && error.status == 413 -> "Fotografia depășește 20 MB. Alege o imagine mai mică."
                    else -> "Alege o imagine JPEG, PNG sau WebP statică, de cel mult 20 MB."
                })
                button("Alege alt fișier") { session.pickStudioPhoto(photo.slot) }
                button("Înapoi la schiță", false) { photo.slot.close(session) }
            }
        }) { bitmap -> StudioCropEditor(session, photo.slot, bitmap, null).show() }
    }
}

private fun Studio.photoDenied(photo: PhotoReturn) {
    with(flow) {
        val slot = photo.slot
        sectionPage("Alege fotografii", { slot.close(this@photoDenied) }, titleSize = 51)
        saveForm = { photo }
        val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
        val span = minOf(ui.px(348), ui.gap(if (roomy) 496 else 330))
        ui.add(StudioPhotoNotice(activity), span, span * 323 / 390, ui.gap(if (roomy) 167 else 48))
        ui.add(ui.text("Acces la fotografii oprit", 64, 760, true).apply {
            isAccessibilityHeading = true
        }, ui.px(454), top = ui.gap(if (roomy) 54 else 22))
        ui.add(ui.text("Telefonul a refuzat accesul. Poți alege un singur fișier fără a permite accesul la toată galeria. Schița este păstrată.",
            32), ui.px(432), top = ui.gap(23))
        val open = formButton("Deschide setările", true) {
            val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", activity.packageName, null))
            runCatching { activity.startActivity(intent) }.onFailure { message("Setările nu pot fi deschise pe acest dispozitiv.") }
        }
        val file = formButton("Alege un fișier", false) { pickStudioPhoto(slot, alternate = true) }
        val draft = formButton("Înapoi la schiță", false) { slot.close(this@photoDenied) }
        listOf(open, file, draft).forEachIndexed { index, action ->
            ui.style(action, 36, 680, false, if (index == 0) PAPER else PLUM)
            action.setPadding(ui.gap(12), ui.gap(8), ui.gap(12), ui.gap(8))
            action.minHeight = ui.controlHeight(95)
            ui.add(action, ui.px(456), top = ui.gap(if (index == 0 && roomy) 62 else 20))
        }
    }
}

// Decorative printed photographs. The refusal screen never reads a thumbnail from the device.
private class StudioPhotoNotice(context: android.content.Context) : android.view.View(context) {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG)
    private val landscape = Path()

    init { importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO }

    override fun onDraw(canvas: Canvas) {
        canvas.save()
        canvas.scale(width / 390f, height / 323f)
        fun printPhoto(x: Float, y: Float, angle: Float, front: Boolean) {
            canvas.save()
            canvas.translate(x, y)
            canvas.rotate(angle)
            pen.color = 0x16000000
            canvas.drawRoundRect(-125f, -93f, 125f, 105f, 23f, 23f, pen)
            pen.color = 0xffe6dcd7.toInt()
            canvas.drawRoundRect(-124f, -99f, 124f, 99f, 22f, 22f, pen)
            pen.color = 0xfffcf7f0.toInt()
            canvas.drawRoundRect(-122f, -97f, 122f, 97f, 21f, 21f, pen)
            landscape.rewind()
            landscape.addRoundRect(-109f, -84f, 109f, 84f, 10f, 10f, Path.Direction.CW)
            canvas.clipPath(landscape)
            canvas.drawColor(if (front) 0xffefe5dc.toInt() else 0xffd9cecc.toInt())
            if (front) {
                pen.color = 0xfffa7956.toInt()
                canvas.drawCircle(38f, -39f, 20f, pen)
                landscape.rewind()
                landscape.moveTo(-110f, 17f)
                landscape.quadTo(-76f, -17f, -46f, 13f)
                landscape.lineTo(1f, 56f)
                landscape.lineTo(54f, 9f)
                landscape.quadTo(78f, -13f, 110f, 19f)
                landscape.lineTo(110f, 85f)
                landscape.lineTo(-110f, 85f)
                landscape.close()
                pen.color = 0xffa4a061.toInt()
                canvas.drawPath(landscape, pen)
                landscape.rewind()
                landscape.moveTo(-110f, 86f)
                landscape.quadTo(-38f, 10f, 15f, 49f)
                landscape.lineTo(85f, 86f)
                landscape.close()
                pen.color = 0xff72723b.toInt()
                canvas.drawPath(landscape, pen)
            }
            canvas.restore()
        }
        printPhoto(240f, 129f, 12f, false)
        printPhoto(152f, 183f, -8f, true)
        canvas.restore()
    }
}

internal fun Studio.uploadStudioPhoto(image: () -> Bitmap, done: (String) -> Unit) {
    val workspace = event.id
    val actor = flow.access.identity.userId
    val context = flow.activity.applicationContext
    flow.request(call = {
        checkPhotoAccess(workspace, version)
        val bitmap = image()
        val transparent = bitmap.hasAlpha()
        val format = if (transparent) Bitmap.CompressFormat.PNG else Bitmap.CompressFormat.JPEG
        val bytes = ByteArrayOutputStream().use { out ->
            check(bitmap.compress(format, 93, out))
            out.toByteArray()
        }
        if (bytes.size !in 1..20971520) throw ApiError("", 413)
        val mime = if (transparent) "image/png" else "image/jpeg"
        val hash = bytes.photoFingerprint()
        val payload = body("workspaceId" to workspace, "purpose" to "INVITATION_MEDIA",
            "originalFileName" to (if (transparent) "invitatie.png" else "invitatie.jpg"),
            "contentType" to mime, "sizeBytes" to bytes.size, "checksumSha256" to hash)
        val intent = EventEntryIntent(context, actor, "/uploads", payload)
        val session = try { fetch("/uploads", "POST", payload, key = intent.key()) as JSONObject }
            catch (error: ApiError) {
                if (error.status == 410) intent.complete()
                throw error
            }
        val route = "/uploads/${session.planId()}"
        if (session.getString("status") != "COMPLETED") {
            val signed = session.getJSONObject("upload")
            require(signed.getString("method") == "PUT" && signed.getJSONObject("headers").getString("Content-Type") == mime)
            val connection = signed.storageConnection()
            try {
                connection.requestMethod = "PUT"
                connection.doOutput = true
                connection.setFixedLengthStreamingMode(bytes.size)
                connection.setRequestProperty("Content-Type", mime)
                connection.outputStream.use { it.write(bytes) }
                check(connection.responseCode in 200..299)
            } finally { connection.disconnect() }
            fetch("$route/complete", "POST", body("checksumSha256" to hash))
        }
        val record = fetch(route) as JSONObject
        require(record.planId("workspaceId") == workspace && record.optString("purpose") == "INVITATION_MEDIA" &&
            record.optString("status") == "COMPLETED" && record.optString("expectedChecksum") == hash)
        val mediaId = record.planId("storageObjectId")
        intent.complete()
        mediaId
    }, failure = { error ->
        when ((error as? ApiError)?.status) {
            403 -> flow.restricted()
            412 -> flow.message("Schița de pe server s-a schimbat. Verifică ultima versiune înainte de a continua.")
            413 -> flow.message("Imaginea procesată depășește 20 MB. Alege o imagine mai mică.")
            else -> flow.message("Încărcarea nu a fost confirmată. Schița a rămas neschimbată. Încearcă din nou.")
        }
    }, done = done)
}
