package ro.sarbato.mobile

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import java.util.UUID

internal const val INVITE_TICKET = "inviteTicket"
internal enum class InviteKind { GUEST, COMPANION, RSVP, TEAM, VENDOR }
internal class InviteLink(val kind: InviteKind, val token: String) {
    val expires = SystemClock.elapsedRealtime() + 30 * 60_000L
    val isGuest get() = kind == InviteKind.GUEST || kind == InviteKind.COMPANION || kind == InviteKind.RSVP
    var photoEvent: Pair<String, String>? = null
    var photoUri: Uri? = null
    var photoTransfer = GuestTransfer()
    val accessKey = UUID.randomUUID().toString()
    val openKey = UUID.randomUUID().toString()
    @Volatile var markedAccess = false
    @Volatile var markedOpen = false
    // Scoped to this in-memory invitation, including replays and rotation.
    var reduceOpeningMotion = false
    @Volatile var submitting = false
    @Volatile var uncertain = false
    @Volatile var acceptedId: String? = null
    @Volatile var declined = false

    companion object {
        private val tokenPattern = Regex("[A-Za-z0-9_-]{32,1000}")
        fun parse(value: String): InviteLink? {
            if (value.length !in 1..2048 || value.any { it.isWhitespace() || it.isISOControl() }) return null
            val uri = Uri.parse(value)
            val issued = if (BuildConfig.BUILD_TYPE == "localQa")
                uri.scheme == "http" && uri.encodedAuthority == "127.0.0.1:3000"
            else uri.scheme == "https" && uri.encodedAuthority in setOf("sarbato.space", "www.sarbato.space")
            if (!issued || uri.fragment != null || uri.queryParameterNames != setOf("token")) return null
            val token = uri.getQueryParameters("token").singleOrNull() ?: return null
            if (!tokenPattern.matches(token) || uri.encodedQuery != "token=$token") return null
            val kind = when (uri.encodedPath?.removeSuffix("/")) {
                "/guest" -> InviteKind.GUEST
                "/guest/companion" -> InviteKind.COMPANION
                "/guest/rsvp" -> InviteKind.RSVP
                "/invitation" -> InviteKind.TEAM
                "/vendor-invitation" -> InviteKind.VENDOR
                else -> return null
            }
            if (kind in setOf(InviteKind.TEAM, InviteKind.VENDOR) && token.length != 43) return null
            return InviteLink(kind, token)
        }
    }
}

/** Internal activities receive an opaque local handle, never the URL or its token. */
internal object InviteTickets {
    private val pending = linkedMapOf<String, InviteLink>()
    private val main = Handler(Looper.getMainLooper())
    fun save(link: InviteLink): String {
        while (pending.size >= 16) pending.remove(pending.keys.first())
        val key = UUID.randomUUID().toString()
        pending[key] = link
        main.postDelayed({ pending.remove(key) }, 30 * 60_000L)
        return key
    }
    fun get(key: String) = pending[key]?.takeIf { it.expires > SystemClock.elapsedRealtime() }
    fun remove(key: String) { pending.remove(key) }
}

internal fun Activity.launchInvite(link: InviteLink) {
    startActivity(Intent(this, InviteActivity::class.java).putExtra(INVITE_TICKET, InviteTickets.save(link)))
}

internal fun Activity.inviteLogin(ticket: String, useSession: Boolean, register: Boolean = false) {
    val destination = if (register) Destination.REGISTER else Destination.LOGIN
    val login = Intent(this, EntryActivity::class.java).putExtra("screen", destination.name)
        .putExtra(INVITE_TICKET, ticket)
    if (useSession && !register) {
        val sessions = SessionStore(applicationContext)
        sessions.currentId?.let {
            login.putExtra(EXCHANGED_ID, it).putExtra(EXCHANGED_REMEMBER, it == sessions.persistentId)
        }
    }
    startActivity(login)
    finish()
}
