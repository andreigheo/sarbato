package ro.sarbato.mobile

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.security.MessageDigest
import java.time.LocalDate
import java.util.UUID

/** Scoped to one authenticated user. Never retain a view, Activity or session cookie. */
internal class EventEntryDraft {
    private var userId: String? = null
    var returnToContexts = false
    var fresh = EventEntryFields()
    var edit: EventEntryFields? = null
    fun forUser(id: String): EventEntryDraft {
        if (userId != id) {
            returnToContexts = false
            fresh = EventEntryFields()
            edit = null
            userId = id
        }
        return this
    }
}

internal val eventMomentLabels = linkedMapOf(
    "civil" to "Cununia civilă", "religious" to "Cununia religioasă",
    "reception" to "Recepție", "welcomeDinner" to "Cină de bun venit", "brunch" to "Brunch"
)

private val partnerFields = listOf("partnerOne","partnerTwo","partnerOneName","partnerTwoName",
    "partnerOnePhotoId","partnerTwoPhotoId","preferred")
private val weddingMoments = setOf("civil","religious","reception")

internal fun JSONObject.needsEventAlignment(kind: String): Boolean {
    val couple = getJSONObject("couple")
    val dates = getJSONObject("dateEvents")
    return listOf(couple,dates).any { !it.isNull("eventType") && it.opt("eventType") != kind } ||
        kind != "wedding" && (partnerFields.any { !couple.isNull(it) } || weddingMoments.any { dates.optBoolean(it) })
}

internal class EventEntryFields(val source: JSONObject? = null, summary: WorkspaceSummary? = null) {
    private val couple = source?.getJSONObject("couple") ?: JSONObject()
    private val moments = source?.getJSONObject("dateEvents") ?: JSONObject()
    val workspaceId = summary?.id
    val workspaceOrganizer = summary?.organizerName
    val workspaceTitle = summary?.title
    var kind = summary?.eventType ?: "wedding"
    val alignment = source?.needsEventAlignment(kind) == true
    private val differentKind = listOf(couple,moments).any { !it.isNull("eventType") && it.opt("eventType") != kind }
    var title = if (differentKind) summary?.title.orEmpty() else couple.planString("title") ?: summary?.title.orEmpty()
    private val savedOrganizer = couple.planString("organizerName") ?: couple.planString("organizer")
    var organizer = if (differentKind) summary?.organizerName ?: savedOrganizer.orEmpty()
        else savedOrganizer ?: summary?.organizerName.orEmpty()
    var first = if (kind == "wedding") couple.planString("partnerOne").orEmpty() else ""
    var second = if (kind == "wedding") couple.planString("partnerTwo").orEmpty() else ""
    var date = (moments.opt("date") as? String ?: moments.opt("exactDate") as? String ?: summary?.eventDate)
        ?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
    var unknown = date == null && (summary != null || moments.optBoolean("confirmed") || moments.optBoolean("flexibleDate"))
    val choices = eventMomentLabels.keys.associateWith {
        moments.optBoolean(it, kind == "wedding" && it in listOf("civil", "religious", "reception"))
    }.toMutableMap()
    var custom = moments.optJSONArray("extraEvents")?.let { items ->
        List(items.length()) { items.opt(it) as? String ?: "" }.filter { it.isNotBlank() }
    }.orEmpty()
    var details = false
    var choosingExtra = false
    var choosingDate: LocalDate? = null
    class MomentEdits(val choices: MutableMap<String, Boolean>, var text: String)
    var momentEdits: MomentEdits? = null
    // Keep the original creation fingerprint when only the onboarding fields are corrected.
    var creation: EventEntryIntent? = null
    var pending: String? = null
    @Volatile var createdId: String? = null
    val wedding get() = kind == "wedding"

    fun workspace(): JSONObject = body("title" to title.trim(), "eventType" to kind).apply {
        if (!unknown) put("eventDate", requireNotNull(date).toString())
        if (wedding) {
            if (first.isNotBlank()) put("partnerOneName", first.trim())
            if (second.isNotBlank()) put("partnerTwoName", second.trim())
        } else if (organizer.isNotBlank()) put("organizerName", organizer.trim())
    }

    fun sections(): JSONObject {
        val people = body("confirmed" to true, "title" to title.trim(), "eventType" to kind)
        if (wedding) {
            people.put("partnerOne", first.trim()).put("partnerTwo", second.trim())
            if (source != null && organizer.isNotBlank()) people.put("organizerName",organizer.trim())
        } else people.put("organizerName", organizer.trim())
        val day = body("confirmed" to true, "date" to (if (unknown) "" else requireNotNull(date).toString()),
            "flexibleDate" to (unknown || moments.optBoolean("flexibleDate") && date != null &&
                moments.optString("date") == date.toString()), "extraEvents" to JSONArray(custom))
        if (alignment || moments.has("eventType")) day.put("eventType",kind)
        for ((key, enabled) in choices) {
            // The server materializes all three wedding moments unless explicitly disabled.
            day.put(key, enabled && (wedding || key !in weddingMoments))
        }
        return body("couple" to people, "dateEvents" to day)
    }
}

// Survive a lost response and process death with only a request fingerprint and UUID.
// Never persist the organizer's name, contact details, titles or date here.
internal class EventEntryIntent(context: Context, userId: String, path: String, payload: JSONObject) {
    private val store = context.applicationContext.getSharedPreferences("entry_intents", Context.MODE_PRIVATE)
    private val fingerprint = digest("$userId|$path|$payload")
    fun pending(): Boolean = synchronized(lock) { store.contains(fingerprint) }

    fun key(): String = synchronized(lock) {
        store.getString(fingerprint, null) ?: UUID.randomUUID().toString().also {
            check(store.edit().putString(fingerprint, it).commit())
        }
    }

    fun complete() {
        synchronized(lock) { store.edit().remove(fingerprint).apply() }
    }

    // A validated POST can outlive the form. Associate its original fingerprint with
    // this account and workspace, so a later edit through the list can finish it too.
    fun rememberCreation(user: String,id: String,key: String): Unit = synchronized(lock) {
        if (store.getString(fingerprint,null) == key)
            check(store.edit().putString(receipt(user,id),"$fingerprint:$key").commit())
    }

    companion object {
        private val lock = Any()
        private fun digest(value: String) = MessageDigest.getInstance("SHA-256")
            .digest(value.toByteArray()).joinToString("") { "%02x".format(it) }
        private fun receipt(user: String,id: String) = "created:" + digest("$user|$id")
        fun finishCreation(context: Context,user: String,id: String) {
            val store = context.applicationContext.getSharedPreferences("entry_intents", Context.MODE_PRIVATE)
            synchronized(lock) {
                val name = receipt(user,id)
                val saved = store.getString(name,null) ?: return
                val fingerprint = saved.substringBefore(':')
                val remove = store.edit().remove(name)
                if (store.getString(fingerprint,null) == saved.substringAfter(':')) remove.remove(fingerprint)
                remove.apply()
            }
        }
    }
}

private fun JSONObject.includesSections(changes: JSONObject) =
    !needsEventAlignment(changes.getJSONObject("couple").getString("eventType")) &&
    listOf("couple", "dateEvents").all { name ->
        val actual = getJSONObject(name)
        val expected = changes.getJSONObject(name)
        expected.keys().asSequence().all { key ->
            val value = expected.get(key)
            if (value is JSONArray) value.toString() == actual.optJSONArray(key)?.toString()
            else value == actual.opt(key)
        }
    }

internal fun SarbatoApi.saveEventIdentity(
    workspaceId: String, source: JSONObject?, changes: JSONObject
) {
    val endpoint = "/workspaces/$workspaceId/onboarding"
    fun read() = (fetch(endpoint) as JSONObject).also {
        check(it.getString("workspaceId") == workspaceId)
    }
    val space = (fetch("/workspaces/$workspaceId/bootstrap") as JSONObject).getJSONObject("workspace")
    if (space.planId() != workspaceId || space.planString("status") != "active") throw ApiError("",403)
    if (space.planString("eventType") != changes.getJSONObject("couple").planString("eventType"))
        throw ApiError("EVENT_TYPE_CHANGED",412)
    val current = read()
    val version = current.getInt("version")
    if (current.planString("status") in setOf("draft","ready") && current.includesSections(changes) &&
        current.getInt("currentStep") >= 3) return
    if (current.getString("status") != "draft" ||
        (source == null && (version != 1 || current.needsEventAlignment(space.getString("eventType")))) ||
        (source != null && (source.getString("workspaceId") != workspaceId ||
            source.planId() != current.planId() || source.getInt("version") != version))) {
        throw ApiError("VERSION_CONFLICT", 412)
    }
    val patch = body("currentStep" to maxOf(3, current.getInt("currentStep")))
    for (name in listOf("couple", "dateEvents")) {
        val merged = current.getJSONObject(name)
        val updates = changes.getJSONObject(name)
        if (name == "couple" && updates.getString("eventType") != "wedding")
            for (field in partnerFields) merged.remove(field)
        for (key in updates.keys()) merged.put(key, updates.get(key))
        if (name == "dateEvents" && merged.has("exactDate")) merged.put("exactDate", merged.get("date"))
        patch.put(name, merged)
    }
    val saved = fetch(endpoint, "PATCH", patch, version = version) as JSONObject
    val verified = read()
    if (saved.planId("workspaceId") != workspaceId || saved.planId() != current.planId() ||
        saved.planVersion() != version + 1 || verified.planId() != saved.planId() ||
        verified.getInt("version") != saved.getInt("version") || !verified.includesSections(changes) ||
        verified.getInt("currentStep") != patch.getInt("currentStep")) throw ApiError("VERSION_CONFLICT", 412)
}
