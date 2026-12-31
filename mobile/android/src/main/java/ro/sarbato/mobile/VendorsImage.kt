package ro.sarbato.mobile

import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.Gravity
import android.widget.FrameLayout
import android.widget.ImageView
import org.json.JSONObject
import java.lang.ref.WeakReference
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

private val portfolioLoader = Executors.newSingleThreadExecutor()
private const val compactImageLimit = 380

// Catalog URLs are user-editable. Never send requests, credentials or redirects to arbitrary hosts.
private val portfolioAsset = Regex("(?:/api/v1|" + Regex.escape(BuildConfig.API_BASE) +
    ")(/marketplace/portfolio-assets/[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})")
private fun portfolioPath(url: String?) = portfolioAsset.matchEntire(url.orEmpty())?.groupValues?.get(1)

internal data class VendorCover(val url: String, val logo: Boolean, val fallbackLogo: String? = null)
internal fun JSONObject.vendorCover(): VendorCover? {
    // Keep the relative URL used to identify the matching item in the public portfolio.
    fun asset(key: String) = portfolioPath(planString(key))?.let { "/api/v1$it" }
    val cover = asset("coverImageUrl")
    val logo = asset("logoUrl")
    return if (cover != null) VendorCover(cover, false, logo?.takeUnless { it.equals(cover, ignoreCase = true) })
        else logo?.let { VendorCover(it, true) }
}

// Only a missing or undecodable image warrants trying the profile's other asset.
// In particular, do not follow a redirect or issue another request on an access error.
private fun loadPortfolioImage(path: String, limit: Int): Bitmap? {
    val connection = URL(BuildConfig.API_BASE + path).openConnection() as HttpURLConnection
    val bytes = InvitationBytes()
    try {
        connection.instanceFollowRedirects = false
        connection.useCaches = false
        connection.connectTimeout = 7000
        connection.readTimeout = 12000
        when (connection.responseCode) {
            404, 410 -> return null
            200 -> connection.inputStream.use { it.copyTo(bytes) }
            else -> throw java.io.IOException()
        }
    } finally { connection.disconnect() }
    return try { bytes.bitmap(limit) } catch (_: Exception) { null }
}

private class VendorImage(val flow: WorkspaceFlow, val path: String, val size: Int,
                          val fallbackLogo: String?) : ImageView(flow.activity) {
    private var started = false
    fun fitLogo() {
        scaleType = ImageView.ScaleType.FIT_CENTER
        val inset = flow.ui.gap(12)
        setPadding(inset, inset, inset, inset)
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (started || !isShown) return
        started = true
        val target = WeakReference(this)
        val primary = path
        val fallback = fallbackLogo
        val limit = if (size == compactImageLimit) width.coerceIn(compactImageLimit, 512) else size
        portfolioLoader.execute {
            if (target.get()?.isAttachedToWindow != true) return@execute
            val first: Bitmap?
            val bitmap = try {
                first = loadPortfolioImage(primary, limit)
                first ?: if (fallback != null && target.get()?.isAttachedToWindow == true)
                    loadPortfolioImage(fallback, limit) else null
            } catch (_: Exception) { return@execute }
            if (bitmap == null) return@execute
            target.get()?.post {
                val image = target.get() ?: return@post
                if (image.isAttachedToWindow && image.flow.activity.workspace === image.flow) {
                    if (first == null) image.fitLogo()
                    (image.parent as? FrameLayout)?.getChildAt(0)?.visibility = android.view.View.GONE
                    image.setImageBitmap(bitmap)
                }
            }
        }
    }
}

internal fun WorkspaceFlow.vendorPicture(label: String, cover: VendorCover?, compact: Boolean = false,
                                         initialsLimit: Int? = null): FrameLayout =
    vendorPicture(label, cover?.url, compact, logo = cover?.logo == true, initialsLimit = initialsLimit,
        fallbackLogo = cover?.fallbackLogo)

internal fun WorkspaceFlow.vendorPicture(label: String, url: String?, compact: Boolean = false,
                                         full: Boolean = false, logo: Boolean = false, initialsLimit: Int? = null,
                                         fallbackLogo: String? = null): FrameLayout {
    val frame = FrameLayout(activity)
    frame.background = ui.box(if (ui.dark) 0xff382736.toInt() else 0xffefe4eb.toInt(), radius = if (compact) 14 else 20)
    frame.clipToOutline = true
    frame.contentDescription = label
    val initials = label.split(" ").filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1) }.uppercase(planRo)
    val mark = ui.text(initials, if (compact) 42 else 80, 740, true)
    if (initialsLimit != null) mark.fitInitials(initialsLimit)
    mark.importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
    frame.addView(mark, FrameLayout.LayoutParams(-1, -2, Gravity.CENTER))
    val path = portfolioPath(url) ?: return frame
    val fallback = if (logo || full) null else portfolioPath(fallbackLogo)?.takeUnless { it.equals(path, ignoreCase = true) }
    val size = if (full) 1500 else if (compact) compactImageLimit else 800
    frame.addView(VendorImage(this, path, size, fallback).apply {
        if (logo) fitLogo()
        else scaleType = if (full) ImageView.ScaleType.FIT_CENTER else ImageView.ScaleType.CENTER_CROP
    }, -1, -1)
    return frame
}
