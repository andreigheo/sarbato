package ro.sarbato.mobile

import android.app.AlertDialog
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.drawable.GradientDrawable
import android.os.Handler
import android.os.Looper
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import org.json.JSONObject
import java.lang.ref.WeakReference
import java.util.concurrent.Executors

private val guestImages = Executors.newSingleThreadExecutor()

/** Load only published objects visible to this ticket. No persistent media cache. */
private class GuestPhoto(
    private val host: InviteActivity,
    private val objectId: String,
    private val description: String,
    private val crop: StudioCrop? = null,
    private val tintColor: Int = Color.TRANSPARENT,
    private val enlarge: Boolean = false
) : View(host) {
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG)
    private var photo: Bitmap? = null
    private var failed = false
    private var loading = false
    init {
        contentDescription = description
        if (enlarge) setOnClickListener {
            if (failed) {
                failed = false
                contentDescription = description
                invalidate()
            } else if (photo != null && host.link?.isGuest == true) {
                val image = android.widget.ImageView(host).apply {
                    adjustViewBounds = true
                    contentDescription = description
                    setImageBitmap(photo)
                }
                host.showDialog(AlertDialog.Builder(host).setView(image).setPositiveButton("Închide", null))
            }
        }
    }

    override fun onDraw(canvas: Canvas) {
        val bitmap = photo
        if (bitmap != null) {
            val matrix = crop?.transform(bitmap, width, height) ?: Matrix().apply {
                setRectToRect(RectF(0f, 0f, bitmap.width.toFloat(), bitmap.height.toFloat()),
                    RectF(0f, 0f, width.toFloat(), height.toFloat()), Matrix.ScaleToFit.CENTER)
            }
            canvas.drawBitmap(bitmap, matrix, paint)
        } else if (failed && enlarge) {
            paint.color = PLUM
            paint.textSize = host.ui.fontPx(18)
            paint.textAlign = Paint.Align.CENTER
            canvas.drawColor(PAPER)
            val message = "Imagine indisponibilă · Reîncearcă"
            val label = if (paint.measureText(message) <= width - 4) message else "Reîncearcă"
            paint.textSize *= minOf(1f, (width - 4).coerceAtLeast(1) / paint.measureText(label).coerceAtLeast(1f))
            canvas.drawText(label, width / 2f, (height - paint.ascent() - paint.descent()) / 2f, paint)
        } else if (!loading && !failed) {
            val ticket = host.link?.takeIf { it.isGuest } ?: return
            loading = true
            load(WeakReference(this), host.api, ticket, objectId, maxOf(width, height).coerceIn(256, 1200))
        }
        canvas.drawColor(tintColor)
    }

    companion object {
        private fun load(target: WeakReference<GuestPhoto>, api: SarbatoApi, ticket: InviteLink, id: String, size: Int) {
            guestImages.execute {
                if (target.get()?.isAttachedToWindow != true || android.os.SystemClock.elapsedRealtime() >= ticket.expires) return@execute
                val result = runCatching {
                    val bytes = InvitationBytes()
                    api.guestInvitationMedia(id, ticket.token, bytes)
                    bytes.bitmap(size)
                }.getOrNull()
                Handler(Looper.getMainLooper()).post {
                    val view = target.get() ?: return@post
                    if (!view.isAttachedToWindow || view.host.link !== ticket || view.host.isFinishing || view.host.isDestroyed) return@post
                    view.loading = false
                    view.photo = result
                    view.failed = result == null
                    if (result == null) view.contentDescription = if (view.enlarge) "Imagine indisponibilă. Reîncearcă" else "Imagine indisponibilă"
                    view.invalidate()
                }
            }
        }
    }
}

internal fun InviteActivity.guestArtwork(id: String, cover: Boolean = false): View =
    GuestPhoto(this, id, if (cover) "Coperta invitației" else "Ornament", if (cover) StudioCrop() else null)

internal fun InviteActivity.mediaPreview(stack: LinearLayout, content: JSONObject,
                                         crop: StudioCrop? = null, height: Int = ui.px(284)) {
    val id = content.planString("mediaId") ?: return
    val description = content.planString("alt") ?: if (crop == null)
        content.planString("caption") ?: "Fotografie din invitație" else "Deschide imaginea"
    stack.addView(GuestPhoto(this, id, description, crop = crop, enlarge = true), -1, height)
}

internal fun InviteActivity.mediaBackground(frame: FrameLayout, content: JSONObject, hero: Boolean) {
    val style = content.optJSONObject("sectionStyle")
    val main = hero && content.planString("mediaId") != null
    val id = if (main) content.planString("mediaId") else if (style?.optString("backgroundMode") == "image")
        content.planString("backgroundMediaId") ?: content.planString("mediaId") else null
    if (id != null) {
        val photo = GuestPhoto(this, id, content.planString("alt") ?: "Fotografie de fundal",
            content.photoPosition(main), content.photoOverlay(main))
        frame.addView(photo, 0, FrameLayout.LayoutParams(-1, -1))
    } else if (style?.optString("backgroundMode") == "gradient") {
        val angle = ((style.optInt("gradientAngle", 135) % 360 + 360 + 22) % 360) / 45
        frame.background = GradientDrawable(GradientDrawable.Orientation.values()[(angle + 4) % 8],
            intArrayOf(style.optString("gradientFrom").studioColor(), style.optString("gradientTo").studioColor()))
    }
}
