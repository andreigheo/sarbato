package ro.sarbato.mobile

import android.content.Intent
import android.graphics.BitmapFactory
import android.net.Uri
import android.provider.OpenableColumns
import android.text.InputType
import android.widget.ImageView
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

internal fun JSONObject.assetReady() = optJSONObject("derivative")?.optString("status") == "AVAILABLE" &&
    optString("sourceStatus") == "AVAILABLE" && optString("scanStatus") == "CLEAN"

internal fun VendorOffice.choosePortfolioImage() {
    if (!documentAccess("read") || !documentAccess("upload")) return
    val orgId = id
    val picker = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
        .setType("image/*").putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("image/jpeg", "image/png", "image/webp"))
    flow.activity.workspaceResult(15267, picker, organizationId = orgId) { uri -> portfolioFile(orgId, uri) }
}

internal fun VendorOffice.portfolio() {
    load({
        val profile = if (can("profile.read")) fetch("$base/profile") as? JSONObject else null
        val items = (fetch("$base/portfolio-assets") as JSONObject).planItems()
        check((profile == null || profile.vendorId == id) && items.all { it.vendorId == id })
        profile to items
    }) { (current, items) ->
        with(flow) {
            screen("Portofoliu") { this@portfolio.profile() }
            val visible = current?.planString("publicationStatus") == "PUBLISHED"
            if (!visible) text("Profilul nu este public. Imaginile selectate pentru publicare devin vizibile odată cu profilul.")
            if (items.isNotEmpty()) text("Imagini · ${items.size}   Selectate pentru publicare · ${items.count { it.optBoolean("published") }}")
            if (documentAccess("upload")) button("Adaugă imagine") { choosePortfolioImage() }
            button("Actualizează", false) { portfolio() }
            if (items.isEmpty()) text("Nu ai imagini disponibile. Fișierele noi apar după scanare și procesare.")
            for (item in items) {
                val ready = item.assetReady()
                val published = item.optBoolean("published")
                val url = "/api/v1/marketplace/portfolio-assets/" + item.planId("artifactId")
                val used = listOfNotNull(if (current?.planString("logoUrl") == url) "Logo" else null,
                    if (current?.planString("coverImageUrl") == url) "Copertă" else null)
                val state = when {
                    !ready -> "În verificare sau indisponibilă"
                    published && !visible -> "Selectată pentru publicare"
                    published -> "Publicată"
                    else -> "Privată"
                }
                if (published && ready && visible) {
                    val photo = vendorPicture(item.getString("altText"), item.planString("url"))
                    photo.setOnClickListener { preview(item) }
                    ui.add(photo, ui.gap(444), ui.gap(245), ui.px(20))
                }
                val size = item.optJSONObject("derivative")?.let {
                    if (it.optInt("width") > 0 && it.optInt("height") > 0) "${it.getInt("width")} × ${it.getInt("height")} px" else null
                }
                card(item.getString("title"), (listOfNotNull(state, size, item.planString("altText")) + used).joinToString("\n"))
                if (published && ready && visible) button("Vezi imaginea", false) { preview(item) }
                if (published && ready && can("profile.write") && can("profile.read") && item.planString("url") == url) {
                    button("Folosește în profil", false) {
                        selectOption("Alege destinația", listOf("Copertă", "Logo")) { position ->
                            editProfile(current, if (position == 0) "coverImageUrl" else "logoUrl", url)
                        }
                    }
                }
                if (documentAccess("write")) {
                    button("Editează imaginea", false) { editAsset(item) }
                    if (ready || published) {
                        val label = if (published) "Retrage imaginea" else "Publică imaginea"
                        button(label, false) {
                            val detail = when {
                                published && used.isNotEmpty() -> "Imaginea va dispărea și din profil. Înlocuiește adresa din profil după retragere."
                                published -> "Imaginea nu va mai fi vizibilă în catalog."
                                visible -> "Imaginea și descrierea vor fi vizibile în catalog."
                                else -> "Imaginea va fi vizibilă după publicarea profilului."
                            }
                            confirm(label, item.getString("title") + " · $name\n" + detail, label) {
                                save("/portfolio-assets/${item.planId()}", body("published" to !published), item, "PATCH") { portfolio() }
                            }
                        }
                    }
                }
            }
        }
    }
}

internal fun VendorOffice.preview(item: JSONObject, back: () -> Unit = { portfolio() }) {
    load({
        val path = "/marketplace/portfolio-assets/${item.planId("artifactId")}"
        require(item.planString("url") == "/api/v1$path")
        val connection = URL(BuildConfig.API_BASE + path).openConnection() as HttpURLConnection
        try {
            connection.instanceFollowRedirects = false
            connection.useCaches = false
            connection.connectTimeout = 10000
            connection.readTimeout = 20000
            check(connection.responseCode == 200)
            connection.inputStream.use { stream ->
                val data = java.io.ByteArrayOutputStream()
                val block = ByteArray(65536)
                while (true) {
                    val count = stream.read(block)
                    if (count < 0) break
                    require(data.size() + count <= 15 * 1024 * 1024)
                    data.write(block, 0, count)
                }
                val bytes = data.toByteArray()
                val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
                require(options.outWidth > 0 && options.outHeight > 0)
                while (maxOf(options.outWidth, options.outHeight) / options.inSampleSize.coerceAtLeast(1) > 1600)
                    options.inSampleSize = options.inSampleSize.coerceAtLeast(1) * 2
                options.inJustDecodeBounds = false
                requireNotNull(BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options))
            }
        } finally { connection.disconnect() }
    }) { bitmap ->
        screen(item.getString("title"), back)
        flow.add(ImageView(flow.activity).apply {
            adjustViewBounds = true
            contentDescription = item.getString("altText")
            setImageBitmap(bitmap)
        })
    }
}

private fun VendorOffice.editAsset(row: JSONObject) {
    with(flow) {
        screen("Editează imaginea") { portfolio() }
        val title = input("Titlu", row.getString("title"), limit = 180)
        val alt = officeNote("Descriere pentru cititorul de ecran", row.getString("altText"), 500)
        val position = input("Poziție", row.getInt("position").toString(), InputType.TYPE_CLASS_NUMBER, 5)
        button("Salvează") {
            val value = position.clean().toIntOrNull()
            if (value == null || value !in 0..10000) return@button activity.editError(position, "Alege o poziție între 0 și 10.000.")
            val data = body("title" to (title.requiredText(1) ?: return@button), "altText" to (alt.requiredText(1) ?: return@button),
                "position" to value)
            save("/portfolio-assets/${row.planId()}", data, row, "PATCH") { portfolio() }
        }
    }
}

private fun WorkspaceFlow.portfolioFile(orgId: String, uri: Uri) {
    page("Imagine de portofoliu", back = { vendorOffice(orgId) })
    request(call = {
        val org = fetch("/vendor-organizations/$orgId") as JSONObject
        require(org.planId() == orgId && org.getString("status") == "ACTIVE")
        VendorOffice(this@portfolioFile, org)
    }, failure = { organizations() }) { office ->
        if (!office.documentAccess("upload") || !office.documentAccess("read")) return@request office.home()
        val resolver = activity.contentResolver
        val file = runCatching {
            resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
                if (it.moveToFirst()) it.getString(0) else null
            }
        }.getOrNull()?.take(255) ?: "Imagine"
        val mime = runCatching { resolver.getType(uri) }.getOrNull()
        if (mime !in setOf("image/jpeg", "image/png", "image/webp") || mime == null) {
            text("Alege o imagine JPEG, PNG sau WebP.")
            button("Înapoi la portofoliu") { office.portfolio() }
            return@request
        }
        card(file, office.name)
        val localPhoto = ImageView(activity).apply {
            adjustViewBounds = true
            contentDescription = file
            visibility = android.view.View.GONE
        }
        add(localPhoto)
        button("Previzualizează fișierul local", false) {
            office.load({
                val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                requireNotNull(resolver.openInputStream(uri)).use { BitmapFactory.decodeStream(it, null, bounds) }
                require(bounds.outWidth > 0 && bounds.outHeight > 0)
                bounds.inSampleSize = 1
                while (maxOf(bounds.outWidth, bounds.outHeight) / bounds.inSampleSize > 1200) bounds.inSampleSize *= 2
                bounds.inJustDecodeBounds = false
                requireNotNull(resolver.openInputStream(uri)).use { requireNotNull(BitmapFactory.decodeStream(it, null, bounds)) }
            }) { bitmap ->
                localPhoto.setImageBitmap(bitmap)
                localPhoto.visibility = android.view.View.VISIBLE
            }
        }
        text("Maximum 20 MB. Imaginea va fi verificată înainte să o poți publica.")
        button("Încarcă imaginea") {
            office.load({
                val digest = MessageDigest.getInstance("SHA-256")
                val size = requireNotNull(resolver.openInputStream(uri)).use { stream ->
                    var count = 0
                    val block = ByteArray(65536)
                    while (true) {
                        val n = stream.read(block)
                        if (n < 0) break
                        count += n
                        if (count > 20 * 1024 * 1024) throw ApiError("UPLOAD_MISMATCH", 413)
                        digest.update(block, 0, n)
                    }
                    require(count > 0)
                    count
                }
                val hash = digest.digest().joinToString("") { "%02x".format(it) }
                val data = body("purpose" to "VENDOR_PORTFOLIO_IMAGE", "vendorOrganizationId" to orgId,
                    "originalFileName" to file, "contentType" to mime, "sizeBytes" to size, "checksumSha256" to hash)
                val intent = EventEntryIntent(activity, access.identity.userId, "/uploads", data)
                val session = try { fetch("/uploads", "POST", data, key = intent.key()) as JSONObject }
                catch (error: ApiError) {
                    if (error.status == 410) intent.complete()
                    throw error
                }
                val path = "/uploads/${session.planId()}"
                if (session.optString("status") != "COMPLETED") {
                    val signed = session.getJSONObject("upload")
                    require(signed.getString("method") == "PUT" && signed.getJSONObject("headers").getString("Content-Type") == mime)
                    val connection = signed.storageConnection()
                    try {
                        connection.requestMethod = "PUT"
                        connection.doOutput = true
                        connection.setFixedLengthStreamingMode(size)
                        connection.setRequestProperty("Content-Type", mime)
                        connection.outputStream.use { out ->
                            requireNotNull(resolver.openInputStream(uri)).use { check(it.copyTo(out) == size.toLong()) }
                        }
                        check(connection.responseCode in 200..299)
                    } finally { connection.disconnect() }
                    fetch("$path/complete", "POST", body("checksumSha256" to hash))
                }
                val saved = fetch(path) as JSONObject
                require(saved.vendorId == orgId && saved.optString("status") == "COMPLETED" &&
                    saved.optString("purpose") == "VENDOR_PORTFOLIO_IMAGE")
                intent.complete()
            }) {
                office.screen("Imagine trimisă la verificare") { office.portfolio() }
                button("Vezi portofoliul") { office.portfolio() }
            }
        }
    }
}
