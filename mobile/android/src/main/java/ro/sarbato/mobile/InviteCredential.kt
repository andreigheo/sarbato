package ro.sarbato.mobile

import android.app.AlertDialog
import android.app.Dialog
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.View
import android.view.WindowManager
import android.widget.ImageView
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private class GuestQrResponse : ByteArrayOutputStream() {
    override fun write(bytes: ByteArray, offset: Int, length: Int) {
        require(length in 0..(131072 - count))
        super.write(bytes, offset, length)
    }
    override fun write(value: Int) {
        require(count < 131072)
        super.write(value)
    }
    fun clear() { buf.fill(0); reset() }
}

private fun NetworkCapabilities?.supportsAccessCode(): Boolean =
    this != null && hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
        (BuildConfig.BUILD_TYPE == "localQa" || hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED))

private class GuestPass(
    val image: Bitmap,
    val household: String,
    val event: String,
    val used: Boolean,
    val expiration: Instant,
    val zone: ZoneId
)

private fun SarbatoApi.guestPass(target: InviteLink, width: Int): GuestPass {
    val token = android.net.Uri.encode(target.token)
    val context = publicLink("/guest/bootstrap?token=$token") as JSONObject
    val household = context.getJSONObject("household")
    val events = context.planItems("events")
    require(events.isNotEmpty() && household.planItems("members").isNotEmpty())
    // The guest endpoint issues a household pass for the first visible event only.
    // Never use a code for a different group, a personal credential or an unrelated event.
    fun current(): JSONObject {
        val pass = publicLink("/guest/check-in/credential?token=$token") as JSONObject
        pass.remove("token")
        require(pass.planString("credentialType") == "HOUSEHOLD" && pass.isNull("guestId") &&
            pass.planString("householdId") == household.planId() && pass.state() in setOf("ACTIVE","USED") &&
            pass.isNull("revokedAt") && pass.isNull("rotatedAt") &&
            requireNotNull(pass.planAt("expiresAt")).isAfter(Instant.now()))
        return pass
    }
    val before = current()
    val event = events.single { it.planId() == before.planId("weddingEventId") }
    val zone = event.planString("timezone")?.let { ZoneId.of(it) } ?: ZoneId.systemDefault()
    val response = GuestQrResponse()
    try {
        guestQr(target.token, response)
        // The metadata and QR are separate GETs. Reject a rotation between them.
        val after = current()
        require(after.planId() == before.planId() && after.planId("weddingEventId") == event.planId())
        return GuestPass(drawCredential(response.toString("UTF-8"), width), household.getString("name"),
            event.getString("title"), after.state() == "USED", requireNotNull(after.planAt("expiresAt")), zone)
    } finally { response.clear() }
}

internal fun InviteActivity.entryQr() {
    val connection = getSystemService(ConnectivityManager::class.java)
    val epoch = accessGeneration
    fun unavailable() {
        showDialog(AlertDialog.Builder(this).setTitle("Acces la eveniment")
            .setMessage("Codul grupului nu este disponibil. Verifică internetul și invitația sau cere ajutor la intrare.")
            .setNegativeButton("Închide", null)
            .setPositiveButton("Verifică din nou") { _, _ -> entryQr() })
    }
    if (connection == null || !connection.getNetworkCapabilities(connection.activeNetwork).supportsAccessCode())
        return unavailable()
    val width = ui.px(440)
    var pass: GuestPass? = null
    request({ target ->
        pass = guestPass(target, width)
        JSONObject()
    }, { error ->
        if (error is ApiError && error.status in setOf(401,403,410)) expired()
        else if (epoch == accessGeneration) unavailable()
    }) {
        val data = requireNotNull(pass)
        if (epoch != accessGeneration || link == null) {
            data.image.recycle()
            return@request
        }
        val remaining = minOf(60_000L, Duration.between(Instant.now(),data.expiration).toMillis(),
            (link?.expires ?: 0L) - SystemClock.elapsedRealtime())
        val network = connection.activeNetwork
        if (remaining <= 0 || network == null || !connection.getNetworkCapabilities(network).supportsAccessCode()) {
            data.image.recycle()
            unavailable()
        } else presentPass(data, connection, network, remaining)
    }
}

private fun InviteActivity.presentPass(data: GuestPass, connection: ConnectivityManager, network: Network, remaining: Long) {
    val modal = Dialog(this, android.R.style.Theme_Material_Light_NoActionBar_Fullscreen)
    val panel = EntryUi(this, ui.width, ui.height)
    val secureWindow = requireNotNull(modal.window)
    secureWindow.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
    secureWindow.setTitle("Acces la eveniment")
    panel.scroll.isSaveEnabled = false
    panel.scroll.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
    panel.scroll.importantForContentCapture = View.IMPORTANT_FOR_CONTENT_CAPTURE_NO_EXCLUDE_DESCENDANTS
    modal.setContentView(panel.scroll)
    panel.add(panel.text("Acces la eveniment", 38, 740, true).apply { isAccessibilityHeading = true },
        panel.px(444), top = panel.px(48))
    panel.add(panel.text(data.event, 27, 650), panel.px(440), top = panel.px(19))
    panel.add(panel.text(data.household, 23), panel.px(440), top = panel.px(7))
    val image = ImageView(this).apply {
        isSaveEnabled = false
        scaleType = ImageView.ScaleType.CENTER
        contentDescription = "Codul QR al grupului pentru acces"
        setImageBitmap(data.image)
    }
    panel.add(image, panel.px(440), data.image.height, panel.px(20))
    val expiry = data.expiration.atZone(data.zone).format(DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm z",planRo))
    panel.add(panel.text(if (data.used) "Cod deja folosit · Acces de grup" else "Cod activ · Acces de grup", 23,680),
        panel.px(444), top = panel.px(13))
    panel.add(panel.text("Expiră la $expiry", 21),panel.px(444),top = panel.px(8))
    panel.add(panel.text("Arată codul doar personalului de la intrare.",21),panel.px(444),top = panel.px(16))
    panel.add(panel.text("Se ascunde automat în cel mult un minut.",20),panel.px(444),top = panel.px(7))
    panel.add(panel.action("Ascunde codul") { modal.dismiss() },panel.px(440), top = panel.px(20))
    panel.content.setPadding(0,0,0,panel.px(56))
    val main = Handler(Looper.getMainLooper())
    val hide = Runnable { modal.dismiss() }
    val monitor = object : ConnectivityManager.NetworkCallback() {
        override fun onLost(lost: Network) { if (lost == network) modal.dismiss() }
        override fun onAvailable(current: Network) { if (current != network) modal.dismiss() }
        override fun onCapabilitiesChanged(current: Network, capabilities: NetworkCapabilities) {
            if (current != network || !capabilities.supportsAccessCode()) modal.dismiss()
        }
        override fun onBlockedStatusChanged(current: Network, blocked: Boolean) {
            if (current == network && blocked) modal.dismiss()
        }
    }
    var watching = false
    fun release() {
        main.removeCallbacks(hide)
        if (watching) {
            watching = false
            runCatching { connection.unregisterNetworkCallback(monitor) }
        }
        image.setImageDrawable(null)
        data.image.recycle()
        if (accessDialog === modal) accessDialog = null
    }
    modal.setOnDismissListener { release() }
    try {
        connection.registerDefaultNetworkCallback(monitor, main)
        watching = true
        accessDialog = modal
        modal.show()
        main.postDelayed(hide, remaining)
    } catch (_: RuntimeException) {
        if (modal.isShowing) modal.dismiss() else release()
    }
}

// Read only the horizontal runs emitted by the API's qrcode SVG renderer.
private fun drawCredential(svg: String, available: Int): Bitmap {
    val size = svg.substringAfter("viewBox=\"0 0 ").substringBefore(' ').toInt()
    require(size in 25..181 && svg.contains("viewBox=\"0 0 $size $size\""))
    val path = svg.substringAfter("<path stroke=").substringAfter(" d=\"").substringBefore('"')
    val module = (available / (size + 4)).coerceIn(1, 24)
    val image = Bitmap.createBitmap((size + 4) * module, (size + 4) * module, Bitmap.Config.ARGB_8888)
    val canvas = Canvas(image)
    canvas.drawColor(Color.WHITE)
    canvas.scale(module.toFloat(), module.toFloat())
    canvas.translate(2f, 2f)
    val paint = Paint().apply { color = Color.BLACK }
    var x = 0
    var y = 0
    var offset = 0
    val command = Regex("""([Mm])([0-9]+) ([0-9]+)(?:\.5)?h([0-9]+)""")
    for (run in command.findAll(path)) {
        require(run.range.first == offset)
        offset = run.range.last + 1
        val absolute = run.groupValues[1] == "M"
        x = (if (absolute) 0 else x) + run.groupValues[2].toInt()
        y = (if (absolute) 0 else y) + run.groupValues[3].toInt()
        val end = x + run.groupValues[4].toInt()
        require(x in 0 until size && y in 0 until size && end in x + 1..size)
        canvas.drawRect(x.toFloat(), y.toFloat(), end.toFloat(), y + 1f, paint)
        x = end
    }
    require(offset > 0 && offset == path.length)
    return image
}
