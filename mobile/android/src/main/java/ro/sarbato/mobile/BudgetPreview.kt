package ro.sarbato.mobile

import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.net.Uri
import android.os.ParcelFileDescriptor
import android.widget.ImageView
import java.io.File
import kotlin.math.roundToInt

private fun thumbnail(source: ImageDecoder.Source) = ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
    val size = info.size
    val scale = minOf(1.0, 900.0 / maxOf(size.width, size.height))
    decoder.setTargetSize(maxOf(1, (size.width * scale).roundToInt()), maxOf(1, (size.height * scale).roundToInt()))
    decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
}

private fun WorkspaceFlow.previewFrame(label: String, fullSheet: Boolean = false) = ImageView(activity).apply {
    contentDescription = label
    background = ui.box(if (ui.dark) 0xff392a38.toInt() else 0xffebe1e9.toInt(), radius = 20)
    val pad = if (fullSheet) ui.px(24) else ui.gap(16)
    setPadding(pad,pad,pad,pad)
    scaleType = ImageView.ScaleType.FIT_CENTER
    if (fullSheet) ui.add(this, ui.px(428), ui.px(423), ui.gap(41))
    else ui.add(this,ui.px(444),ui.gap(350),ui.gap(14))
}

internal fun WorkspaceFlow.localPreview(uri: Uri, mime: String, fullSheet: Boolean) {
    val resolver = activity.contentResolver
    val image = previewFrame("Previzualizarea documentului ales", fullSheet)
    val unavailable = ui.text("Previzualizarea nu este disponibilă. Verifică numele fișierului înainte de salvare.", 21, 500)
    unavailable.visibility = android.view.View.GONE
    add(unavailable, 0)
    request(call = {
        if (mime == "application/pdf") runCatching {
            resolver.loadThumbnail(uri, android.util.Size(640, 800), null)
        }.getOrElse {
            requireNotNull(resolver.openFileDescriptor(uri, "r")).use { activity.applicationContext.renderFirstPage(it) }
        }
        else thumbnail(ImageDecoder.createSource(resolver, uri))
    }, failure = {
        image.visibility = android.view.View.GONE
        unavailable.visibility = android.view.View.VISIBLE
    }) { image.setImageBitmap(it) }
}

internal fun WorkspaceFlow.savedPreview(document: String, version: String, mime: String) {
    val dir = activity.applicationContext.cacheDir
    val workspace = event.id
    val image = previewFrame("Previzualizarea documentului")
    image.visibility = android.view.View.GONE
    button(if (mime == "application/pdf") "Previzualizează prima pagină" else "Previzualizează documentul", false) {
        request(call = {
            val file = File.createTempFile("document-", ".part", dir)
            try {
                file.outputStream().use { copyDocument(workspace, document, version, it) }
                if (mime == "application/pdf") ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY).use {
                    activity.applicationContext.renderFirstPage(it)
                } else thumbnail(ImageDecoder.createSource(file))
            } finally { file.delete() }
        }, failure = { error ->
            if (error is ApiError && error.status == 403) restricted()
            else message("Nu am putut deschide documentul. Verifică versiunea și starea fișierului.")
        }) {
            image.setImageBitmap(it)
            image.visibility = android.view.View.VISIBLE
        }
    }
}
