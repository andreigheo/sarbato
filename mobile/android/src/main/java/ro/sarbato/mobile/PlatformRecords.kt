package ro.sarbato.mobile

import org.json.JSONObject
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

internal fun JSONObject.platformRows(name: String = "items"): List<JSONObject> {
    val rows = optJSONArray(name) ?: return emptyList()
    return (0 until rows.length()).mapNotNull { rows.optJSONObject(it) }
}

internal fun String.maskedText() = replace(Regex("""[^\s@]+@[^\s@]+"""), "•••@•••")
    .replace(Regex("""(?i)\bhttps?://\S+"""), "[link ascuns]")
    .replace(Regex("""(?<!\d)\+?\d(?:[\s().-]*\d){8,}(?!\d)"""), "[număr ascuns]")

private val dateFormat = DateTimeFormatter.ofPattern("d MMM yyyy · HH:mm",planRo).withZone(ZoneId.systemDefault())
internal fun JSONObject.platformDate(key: String) = planString(key)?.let { value ->
    runCatching { dateFormat.format(Instant.parse(value)) }.getOrNull()
}
internal fun String.platformStatus(): String = when (uppercase()) {
    "ENABLED","ACTIVE","OPERATIONAL","UP" -> "Activ"
    "SUSPENDED" -> "Suspendat"
    "DISABLED" -> "Dezactivat"
    "REMOVED" -> "Eliminat"
    "INVITED" -> "Invitat"
    "IN_REVIEW" -> "În verificare"
    "UNPUBLISHED" -> "Nepublicat"
    "INVESTIGATING","UNDER_REVIEW" -> "În analiză"
    "AWAITING_INFORMATION" -> "Așteaptă informații"
    "HIDDEN" -> "Ascuns"
    "WITHDRAWN" -> "Retras"
    "PAUSED" -> "Oprit"
    "TRIAGED" -> "Evaluat"
    "DETECTED" -> "Detectat"
    "IN_PROGRESS" -> "În lucru"
    "WAITING_USER" -> "Așteaptă utilizatorul"
    "WAITING_PROVIDER" -> "Așteaptă furnizorul"
    "OPEN" -> "Deschis"
    "APPROVED" -> "Aprobat"
    "RESOLVED" -> "Rezolvat"
    "CLOSED" -> "Închis"
    "COMPLETE","COMPLETED","PASSED","SUCCESS","SUCCEEDED" -> "Finalizat"
    "FAILED" -> "Eșuat"
    "PENDING","QUEUED","SUBMITTED" -> "În așteptare"
    "RUNNING","PROCESSING" -> "În curs"
    "CANCELLED" -> "Anulat"
    "EXPIRED" -> "Expirat"
    "PUBLISHED" -> "Publicat"
    "DRAFT" -> "Ciornă"
    "READY" -> "Pregătit"
    "REJECTED" -> "Respins"
    "DEGRADED" -> "Funcționare degradată"
    "STALE" -> "Semnal întârziat"
    "ARCHIVED" -> "Arhivat"
    "HIGH" -> "Ridicat"
    "MEDIUM","NORMAL" -> "Mediu"
    "LOW" -> "Redus"
    "CRITICAL" -> "Critic"
    "URGENT" -> "Urgent"
    "DRY_RUN" -> "Simulare"
    "EXECUTE" -> "Execuție"
    "VERIFIED" -> "Verificat"
    "SKIPPED" -> "Omis"
    "BLOCKED" -> "Blocat"
    "UNKNOWN" -> "Necunoscut"
    "INCLUDED" -> "Inclus"
    "EXCLUDED" -> "Exclus"
    "NOT_CONFIGURED" -> "Neconfigurat"
    "EXPORT" -> "Export de date"
    "DELETE","DELETION" -> "Ștergere"
    else -> betaStates[uppercase()] ?: replace('_',' ').lowercase(planRo)
}

internal fun JSONObject.platformLabel(area: String): String {
    val ref = planString("id")?.take(8).orEmpty()
    planString("action")?.let { return it.replace('.', ' ').replace('_', ' ') }
    return when (area) {
        "users" -> optJSONObject("profile")?.personName()?.takeIf(String::isNotBlank)?.maskedText() ?: "Cont · $ref"
        "review-moderation" -> "Sesizare · $ref"
        "backups" -> "Copie · ${planString("backupType") ?: ref}"
        "restores" -> "Restaurare · $ref"
        "beta/feedback" -> planString("description")?.maskedText()?.take(100) ?: "Raport · $ref"
        "beta/invitations" -> "Invitație · $ref"
        "beta/participants" -> "Participant · $ref"
        "data-subject-requests" -> planString("type")?.platformStatus() ?: "Cerere · $ref"
        else -> listOf("displayName","title","name","subject","key","releaseId","entityType","targetType","scopeType")
            .firstNotNullOfOrNull { planString(it) }?.maskedText() ?: "Înregistrare · $ref"
    }
}

internal fun JSONObject.platformDetailLine() = listOfNotNull(planString("status")?.platformStatus(),
    planString("environment"), (planString("severity") ?: planString("priority"))?.platformStatus(),
    platformDate("createdAt") ?: platformDate("openedAt")).joinToString(" · ")

internal fun PlatformDesk.recordFields(area: String, item: JSONObject, reload: () -> Unit) {
    with(flow) {
        fun field(label: String, value: String?) {
            if (!value.isNullOrBlank()) text("$label · $value")
        }
        fun info(label: String, name: String) = field(label, item.planString(name)?.maskedText())
        fun count(label: String, name: String) = field(label, (item.opt(name) as? Number)?.toString())
        fun time(label: String, name: String) = field(label, item.platformDate(name))
        fun note(label: String, name: String) {
            item.planString(name)?.let { card(label,it.maskedText()) }
        }
        when (area) {
            "users" -> {
                text(if (item.optBoolean("emailVerified")) "Email confirmat" else "Email neconfirmat")
                val memberships = item.platformRows("memberships")
                text("Spații de lucru · ${memberships.size}",true)
                if (allows("workspace.read")) memberships.forEach { membership ->
                    val id = membership.planId("workspaceId")
                    linkRow("Spațiu · ${id.take(8)}",R.drawable.studio_layers,membership.optString("status").platformStatus()) {
                        openRecord("workspaces",body("id" to id),reload)
                    }
                }
                val sessions = item.platformRows("sessions")
                text("Sesiuni active · ${sessions.count { it.optBoolean("active") }} din ${sessions.size}")
                field("Ultima activitate",sessions.maxByOrNull { it.optString("lastSeenAt") }?.platformDate("lastSeenAt"))
                time("Cont creat","createdAt")
            }
            "workspaces" -> {
                val profile = item.optJSONObject("eventProfile")
                // ownerIds includes every membership. Only the event profile names the organizer.
                val organizer = profile?.planString("organizerName")?.maskedText()
                if (organizer != null) platformFact("Organizator",organizer,R.drawable.plan_task_assignee)
                val team = item.platformRows("memberships")
                val active = team.count { it.state() == "ACTIVE" && it.isNull("removedAt") }
                platformFact("Echipă","Membri activi · $active din ${team.size}",R.drawable.workspace_people)
                val eventType = profile?.planString("eventType")?.let { WorkspaceSummary.eventTypes[it] }
                if (eventType != null) platformFact("Tipul evenimentului",eventType,R.drawable.calendar)
                info("Fus orar","timezone")
                info("Monedă","currency")
                time("Spațiu creat","createdAt")
            }
            "vendor-organizations" -> {
                info("Denumire legală","legalName")
                info("Țară","country")
                if (item.has("publicationStatus"))
                    field("Profil",item.planString("publicationStatus")?.platformStatus() ?: "Fără profil")
                field("Rezervări active vizibile",(item.opt("visibleActiveBookings") as? Number)?.toString())
                time("Creată","createdAt")
            }
            "review-moderation" -> moderationDetails(item)
            "support-cases" -> support(item,reload)
            "incidents","security-alerts" -> securityDetails(area,item,reload)
            "subscription-products" -> {
                note("Inclus în pachet","description")
                count("Versiune","version")
                time("Actualizat","updatedAt")
                productOptions(item,reload)
            }
            "feature-flags" -> {
                if (item.planString("key") == "system.maintenance_mode") {
                    text("Funcție de referință. Mentenanța activă se verifică în Integrări și servicii.")
                } else note("Funcție","description")
                count("Versiune","version")
                (item.opt("defaultValue") as? Boolean)?.let { text(if (it) "Activată implicit" else "Dezactivată implicit") }
                if (item.optBoolean("killSwitch")) text("Oprire de urgență activă",true)
                time("Expirare","expiresAt")
                val rules = item.platformRows("rules")
                if (rules.isEmpty()) text("Nu există reguli de implementare progresivă.")
                if (rules.isNotEmpty()) text("Implementare",true)
                rules.forEach { rule ->
                    val percent = (rule.opt("percentage") as? Number)?.toInt()?.takeIf { it in 0..100 }
                    val label = when (rule.optString("scope")) {
                        "PERCENTAGE" -> "Implementare progresivă"
                        "ENVIRONMENT" -> "Mediu"
                        "USER" -> "Utilizator"
                        "WORKSPACE" -> "Spațiu"
                        "VENDOR_ORGANIZATION" -> "Organizație"
                        "GLOBAL" -> "Global"
                        else -> "Regulă"
                    }
                    card(label,listOfNotNull(percent?.let { "$it%" },rule.platformDate("expiresAt")).joinToString(" · "))
                    if (rule.planString("scope") == "PERCENTAGE") percent?.let { rolloutProgress(it) }
                    (rule.opt("value") as? Boolean)?.let { text(if (it) "Activată pentru grup" else "Dezactivată pentru grup") }
                    if (runCatching { rule.planAt("expiresAt")?.isBefore(Instant.now()) }.getOrNull() == true) text("Regulă expirată")
                }
                if (allows("feature_flag.write")) button("Modifică accesul") { editFlag(item) }
                else text("Acces doar pentru consultare.")
            }
            "data-subject-requests","retention-runs" -> {
                info("Tip","entityType")
                info("Domeniu","scopeType")
                field("Mod",item.planString("mode")?.platformStatus())
                count("Retenție în zile","retentionDays")
                count("Arhivare în zile","archiveDays")
                count("Examinate","scannedCount")
                count("Eligibile","candidateCount")
                count("Exceptate","heldCount")
                count("Arhivate","archivedCount")
                count("Șterse","purgedCount")
                count("Erori","failedCount")
                time("Termen","dueAt")
                time("Programat","scheduledAt")
                time("Încheiat","completedAt")
                if (area == "retention-runs") retentionFacts(item)
            }
            "backups","restores" -> {
                runFacts(area,item)
                button("Vezi raportul") { evidenceReport(area,item,reload) }
            }
            "releases" -> {
                field("Originea versiunii",item.planString("provenanceStatus")?.platformStatus())
                time("Compilare","buildTimestamp")
                releaseFacts(item)
                button("Deschide raportul") { evidenceReport(area,item,reload) }
            }
            else -> if (area.startsWith("beta/")) betaRecord(area,item,reload)
        }
    }
}
