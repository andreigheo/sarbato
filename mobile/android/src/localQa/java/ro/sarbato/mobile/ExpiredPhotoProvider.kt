package ro.sarbato.mobile

import android.database.Cursor
import android.database.MatrixCursor
import android.graphics.Bitmap
import android.os.CancellationSignal
import android.os.ParcelFileDescriptor
import android.provider.DocumentsContract.Document
import android.provider.DocumentsContract.Root
import android.provider.DocumentsProvider
import java.io.ByteArrayOutputStream
import java.io.FileNotFoundException

/** M246: the picker can list an image after the storage account's read access has expired. */
class ExpiredPhotoProvider : DocumentsProvider() {
    private companion object {
        const val DIRECTORY = "m246-root"
        const val PHOTO = "m246-photo"
        const val TITLE = "Sarbato QA"
    }

    // Generate the fixture entirely in memory. Only the metadata is available to DocumentsUI.
    private val photoSize by lazy {
        val bitmap = Bitmap.createBitmap(2, 2, Bitmap.Config.ARGB_8888)
        try {
            bitmap.eraseColor(0xff481138.toInt())
            val png = ByteArrayOutputStream()
            check(bitmap.compress(Bitmap.CompressFormat.PNG, 100, png))
            png.size().toLong()
        } finally {
            bitmap.recycle()
        }
    }

    override fun onCreate() = true

    private fun row(projection: Array<out String>?, fields: Map<String, Any?>): Cursor {
        val columns = projection ?: fields.keys.toTypedArray()
        return MatrixCursor(columns, 1).apply {
            val result = newRow()
            for (name in columns) result.add(fields[name])
        }
    }

    override fun queryRoots(projection: Array<out String>?): Cursor = row(projection, linkedMapOf(
        Root.COLUMN_ROOT_ID to DIRECTORY,
        Root.COLUMN_DOCUMENT_ID to DIRECTORY,
        Root.COLUMN_TITLE to TITLE,
        Root.COLUMN_ICON to R.drawable.sarbato,
        Root.COLUMN_FLAGS to Root.FLAG_LOCAL_ONLY,
        Root.COLUMN_MIME_TYPES to "image/png",
        Root.COLUMN_SUMMARY to null,
        Root.COLUMN_AVAILABLE_BYTES to null
    ))

    override fun queryDocument(documentId: String, projection: Array<out String>?): Cursor {
        if (documentId != DIRECTORY && documentId != PHOTO) throw FileNotFoundException()
        val image = documentId == PHOTO
        return row(projection, linkedMapOf(
            Document.COLUMN_DOCUMENT_ID to documentId,
            Document.COLUMN_DISPLAY_NAME to if (image) "M246-refuz.png" else TITLE,
            Document.COLUMN_MIME_TYPE to if (image) "image/png" else Document.MIME_TYPE_DIR,
            Document.COLUMN_FLAGS to 0,
            Document.COLUMN_SIZE to if (image) photoSize else null,
            Document.COLUMN_LAST_MODIFIED to null
        ))
    }

    override fun queryChildDocuments(parentDocumentId: String, projection: Array<out String>?, sortOrder: String?): Cursor {
        if (parentDocumentId != DIRECTORY) throw FileNotFoundException()
        return queryDocument(PHOTO, projection)
    }

    override fun isChildDocument(parentDocumentId: String, documentId: String) =
        parentDocumentId == DIRECTORY && documentId == PHOTO

    override fun openDocument(documentId: String, mode: String, signal: CancellationSignal?): ParcelFileDescriptor {
        if (documentId != PHOTO) throw FileNotFoundException()
        throw SecurityException("Contul de stocare QA a expirat.")
    }
}
