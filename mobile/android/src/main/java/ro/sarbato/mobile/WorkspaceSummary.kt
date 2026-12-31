package ro.sarbato.mobile

import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.format.DateTimeParseException
import kotlin.math.roundToInt

/** Authenticated GET /workspaces. Keep event details out of diagnostics. */
internal class WorkspaceSummary private constructor(
    val id: String,
    val title: String,
    val role: String,
    val roleLabel: String,
    val eventType: String,
    val eventTypeLabel: String,
    val eventDate: String?,
    val organizerName: String?,
    val location: String?,
    val progress: Int?,
    val status: String,
    val capabilities: Set<String>,
) {
    // A detail read can reveal a revocation while the old search is still open.
    // Only the normal account refresh may grant additional capabilities.
    fun restrictTo(current: Set<String>): WorkspaceSummary =
        if (current.containsAll(capabilities)) this else WorkspaceSummary(
            id, title, role, roleLabel, eventType, eventTypeLabel, eventDate, organizerName, location,
            progress, status, capabilities.intersect(current)
        )

    companion object {
        private val uuid = Regex(
            "[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}" +
                "|00000000-0000-0000-0000-000000000000|ffffffff-ffff-ffff-ffff-ffffffffffff",
            RegexOption.IGNORE_CASE
        )

        private val roles = mapOf(
            "couple_owner" to "Proprietar",
            "couple_partner" to "Co-organizator",
            "wedding_planner" to "Organizator de evenimente",
            "family_collaborator" to "Familie",
            "viewer" to "Vizualizator",
        )

        val eventTypes = mapOf(
            "wedding" to "Nuntă",
            "baptism" to "Botez",
            "birthday" to "Aniversare personală",
            "corporate" to "Eveniment de companie",
            "conference" to "Conferință",
            "anniversary" to "Aniversare",
            "private_party" to "Petrecere privată",
            "festival" to "Festival",
            "fundraiser" to "Strângere de fonduri",
            "other" to "Alt eveniment",
        )

        fun parseList(source: JSONArray): List<WorkspaceSummary> = List(source.length()) { index ->
            val item = source.optJSONObject(index) ?: invalid()
            val id = item.string("id")
            val title = item.string("title").trim()
            val role = item.string("role")
            val type = item.string("eventType")
            val status = item.string("status")
            if (!uuid.matches(id) || title.isEmpty()) invalid()
            if (status !in setOf("active", "archived", "suspended")) invalid()

            val grants = item.optJSONArray("capabilities") ?: invalid()
            val capabilities = buildSet {
                for (i in 0 until grants.length()) {
                    val key = grants.opt(i) as? String ?: invalid()
                    if (key.isBlank()) invalid()
                    add(key)
                }
            }
            WorkspaceSummary(
                id = id,
                title = title,
                role = role,
                roleLabel = roles[role] ?: invalid(),
                eventType = type,
                eventTypeLabel = eventTypes[type] ?: invalid(),
                eventDate = item.eventDate(),
                organizerName = if (item.isNull("organizerName")) null else item.string("organizerName").trim().ifBlank { null },
                location = if (item.isNull("location")) null else item.string("location").trim().ifBlank { null },
                progress = item.progress(),
                status = status,
                capabilities = capabilities,
            )
        }

        // Android's getString/optString can coerce JSON null and non-string values.
        private fun JSONObject.string(key: String) = opt(key) as? String ?: invalid()

        private fun JSONObject.eventDate(): String? {
            if (isNull("eventDate")) return null
            val date = string("eventDate")
            if (date.length != 10) invalid()
            try {
                LocalDate.parse(date)
            } catch (_: DateTimeParseException) {
                invalid()
            }
            return date
        }

        private fun JSONObject.progress(): Int? {
            if (isNull("progress")) return null
            val value = (opt("progress") as? Number)?.toDouble() ?: invalid()
            if (value !in 0.0..100.0) invalid()
            return value.roundToInt()
        }

        private fun invalid(): Nothing = throw IllegalArgumentException("Date de eveniment nevalide.")
    }
}
