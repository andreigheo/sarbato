package ro.sarbato.mobile

import android.view.Gravity
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONObject
import java.time.Duration

internal val operationalAreas = setOf("feature-flags","releases","retention-runs","data-subject-requests","backups","restores")
internal val retentionSections = linkedMapOf("policies" to "Politici","holds" to "Excepții",
    "deletions" to "Ștergeri","items" to "Execuții")

internal fun WorkspaceFlow.operationsHeading(title: String,status: String?,icon: Int = R.drawable.studio_layers) {
    val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val edge = ui.gap(111)
    line.addView(ImageView(activity).apply {
        setImageResource(icon)
        setColorFilter(ui.ink)
        background = ui.box(ui.directoryTint,radius=60)
        ui.fitIcon(this, 61, edge)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },edge,edge)
    val stack = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    stack.addView(ui.text(title,38,760,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    },-1,-2)
    if (!status.isNullOrBlank()) {
        val badge = ui.text(status,21,610).apply {
            background = ui.box(ui.directoryTint,radius=19)
            setPadding(ui.gap(14),ui.gap(6),ui.gap(14),ui.gap(6))
        }
        stack.addView(badge,LinearLayout.LayoutParams(-2,-2).apply { topMargin = ui.gap(7) })
    }
    line.addView(stack,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(18) })
    add(line,24)
    directoryDivider()
}

internal fun WorkspaceFlow.operationSummary(area: String,item: JSONObject) {
    val icon = when (area) {
        "restores" -> R.drawable.reset_clock
        "backups","retention-runs","data-subject-requests" -> R.drawable.document_folder
        else -> R.drawable.studio_layers
    }
    operationsHeading(item.platformLabel(area),item.planString("status")?.platformStatus(),icon)
    item.planString("environment")?.let { text("Mediu · $it",true) }
    if (item.has("policyId") && item.isNull("environment")) text("Mediul acestei rulări nu este confirmat.")
    item.platformDate("createdAt")?.let { text("Înregistrat · $it") }
}

// Keep storage locations, provider identifiers, access keys and private request data out of the UI.
internal fun JSONObject.trimOperation(area: String) {
    for (name in listOf("requestedById","requesterUserId","assignedUserId","createdById","approvedById","releasedById",
        "target","targetId","reason","releaseReason","scopeId","details","verification","impact","artifactId",
        "idempotencyKey","errorRedacted","manifest","cursor","evidence","checksums","commitSha","rejectionReason")) remove(name)
    if (area == "backups" || area == "restores") {
        val foreign = if (area == "backups") "backupRunId" else "restoreRunId"
        for (field in listOf("artifacts","verifications","validations")) for (proof in platformRows(field)) {
            require(proof.planId(foreign) == planId())
            for (name in listOf("storageKey","checksumSha256","encryptionKeyId","metadata","verifiedById")) proof.remove(name)
        }
    }
}

internal fun PlatformDesk.retentionSummary(result: JSONObject,back: () -> Unit) = with(flow) {
    text("Cereri",true).isAccessibilityHeading = true
    linkRow("Export de date",R.drawable.document_folder) {
        platformList("data-subject-requests",previous=back,initialQuery="Export de date")
    }
    val deletions = result.platformRows("deletions")
    linkRow("Ștergere",R.drawable.reset_clock,"Cereri recente · ${deletions.size}") {
        platformList("retention-runs",previous=back,groupFilter="deletions")
    }
    platformSectionTitle("Retenție")
    for ((section,label) in retentionSections) {
        if (section == "deletions") continue
        val rows = result.platformRows(section)
        linkRow(label,if (section == "items") R.drawable.reset_clock else R.drawable.document_folder,
            "Înregistrări · ${rows.size}") {
            platformList("retention-runs",previous=back,groupFilter=section)
        }
    }
    result.platformRows().firstOrNull { it.planString("mode") == "DRY_RUN" }?.let { simulation ->
        linkRow("Ultima simulare",R.drawable.calendar,simulation.platformDetailLine()) {
            openRecord("retention-runs",simulation,back)
        }
    }
}

internal fun WorkspaceFlow.retentionFacts(item: JSONObject) {
    item.planString("targetType")?.let { text("Tip · ${it.maskedText()}") }
    item.planString("purgeBehavior")?.let { action ->
        val label = when (action) {
            "DELETE" -> "Ștergere"
            "DELETE_OBJECT_AND_ROW" -> "Ștergere fișier și înregistrare"
            "ARCHIVE" -> "Arhivare"
            "ANONYMIZE","ANONYMIZE_PAYLOAD" -> "Anonimizare"
            "TOMBSTONE" -> "Marcare ca șters"
            else -> null
        }
        if (label != null) text("Acțiunea politicii · $label")
    }
    (item.opt("policyVersion") as? Number)?.let { text("Versiunea politicii · $it") }
    for ((key,label) in mapOf("expiresAt" to "Expiră","releasedAt" to "Excepție ridicată","queryFrom" to "De la",
        "queryTo" to "Până la","startedAt" to "Început")) {
        item.platformDate(key)?.let { text("$label · $it") }
    }
    if (item.planString("mode") == "DRY_RUN") text("Simularea identifică datele eligibile fără să le șteargă.")
    text("Consultarea raportului nu pornește operațiuni.")
}

private val proofLabels = mapOf("android" to "Teste Android","ios" to "Teste iOS","visual" to "Verificare vizuală",
    "web" to "Teste web","unit" to "Teste unitare","integration" to "Integrare","database" to "Bază de date",
    "objects" to "Fișiere","noOverlap" to "Fără suprapuneri","completed" to "Finalizare","valid" to "Validare",
    "artifacts" to "Fișiere verificate","schema" to "Schemă","migrations" to "Migrări","smoke" to "Teste de bază")
private val evidenceStatuses = setOf("VERIFIED","COMPLETE","COMPLETED","SUCCESS","SUCCEEDED","PASSED","FAILED",
    "PENDING","QUEUED","RUNNING","IN_PROGRESS","SKIPPED","BLOCKED","INCLUDED","EXCLUDED","NOT_CONFIGURED","UNKNOWN")

// Evidence is an arbitrary JSON object. Render only bounded outcome labels, never payloads or addresses.
private fun WorkspaceFlow.proofDetails(node: JSONObject,checks: Boolean = false) {
    for (key in node.keys().asSequence().take(40)) {
        val label = proofLabels[key] ?: if (!checks && key.matches(Regex("[a-zA-Z][a-zA-Z0-9 _-]{0,40}")) &&
            !Regex("(?i)secret|token|key|password|credential|storage|path|url|checksum").containsMatchIn(key))
            key.maskedText() else continue
        val raw = node.optJSONObject(key)?.opt("status") ?: node.opt(key)
        val value = when (raw) {
            true -> "Da"
            false -> "Nu"
            is String -> raw.uppercase().takeIf { it in evidenceStatuses }?.platformStatus()
            is Number -> if (key == "artifacts") raw.toString() else null
            else -> null
        }
        if (value != null) text("$label · $value")
    }
}

internal fun WorkspaceFlow.releaseFacts(item: JSONObject,report: Boolean = false) {
    for ((key,label) in listOf("testEvidence" to "Teste","securityScans" to "Verificări de securitate","migrations" to "Migrări")) {
        val node = item.optJSONObject(key)
        val entries = node?.length() ?: item.optJSONArray(key)?.length()
        card(label,if (entries == null) "Fără date" else "Înregistrări · $entries")
        if (node != null) proofDetails(node)
    }
    if (report) {
        if (!item.isNull("backupVerificationId")) text("Versiunea are o verificare de copie asociată.")
        item.planString("nodeVersion")?.let { text("Node.js · ${it.maskedText()}") }
        item.planString("pnpmVersion")?.let { text("pnpm · ${it.maskedText()}") }
        text("Raportul prezintă dovezile înregistrate pentru această versiune. Nu publică versiunea.")
    }
}

internal fun WorkspaceFlow.runFacts(area: String,item: JSONObject,report: Boolean = false) {
    val start = item.platformDate("startedAt")
    val end = item.platformDate("completedAt")
    if (start != null) text("Început · $start")
    if (end != null) text("Încheiat · $end")
    if (start != null && end != null) {
        val seconds = Duration.between(requireNotNull(item.planAt("startedAt")),requireNotNull(item.planAt("completedAt"))).seconds
        if (seconds >= 0) text("Durată · ${seconds / 60} min ${seconds % 60} s",true)
    }
    item.platformDate("expiresAt")?.let { text("Expiră · $it") }
    if (area == "backups") {
        val files = item.platformRows("artifacts")
        text("Fișiere · ${files.size}",true)
        for (file in files) {
            val label = when (file.optString("kind")) {
                "DATABASE" -> "Bază de date"
                "OBJECTS" -> "Fișiere"
                else -> "Fișier de rezervă"
            }
            val size = file.optLong("sizeBytes",-1)
            card(label,if (size < 0) "Dimensiune necunoscută" else "$size octeți")
        }
    }
    val checks = item.platformRows(if (area == "backups") "verifications" else "validations")
    text("Verificări · ${checks.size}",true)
    if (checks.isEmpty()) text("Nu există o verificare înregistrată pentru această operațiune.")
    for (check in checks.sortedByDescending { it.planString("verifiedAt") ?: it.planString("createdAt") }) {
        platformFact(check.optString("status").platformStatus(),
            check.platformDate("verifiedAt") ?: check.platformDate("createdAt").orEmpty(),R.drawable.calendar)
        if (report) check.optJSONObject("checks")?.let { proofDetails(it,true) }
    }
    text("Consultarea raportului nu pornește operațiuni.")
}

internal fun SarbatoApi.readOperation(area: String,row: JSONObject): JSONObject {
    require(area in operationalAreas)
    val id = row.planId()
    val current = when (area) {
        "backups","restores" -> fetch("/platform/$area/$id") as JSONObject
        "feature-flags" -> readFlag(id,row.getString("environment"))
        else -> {
            val result = fetch("/platform/$area") as JSONObject
            if (area == "retention-runs") result.matchRetentionPolicies()
            val groups = if (area == "retention-runs") retentionSections.keys else setOf("items")
            groups.flatMap { result.platformRows(it) }.singleOrNull { it.planString("id") == id }
                ?: throw ApiError("VERSION_CONFLICT",412)
        }
    }
    require(current.planId() == id && current.planString("environment") == row.planString("environment"))
    current.trimOperation(area)
    return current
}

internal fun PlatformDesk.evidenceReport(area: String,item: JSONObject,reload: () -> Unit) {
    require(area in setOf("backups","restores","releases"))
    authorized("release.read",{ readOperation(area,item) }) { fresh ->
        with(flow) {
            platformPage(if (area == "releases") "Raport de versiune" else "Rezultate",reload)
            operationSummary(area,fresh)
            if (area == "releases") releaseFacts(fresh,true) else runFacts(area,fresh,true)
            button("Reîmprospătează") { evidenceReport(area,fresh,reload) }
        }
    }
}

internal fun JSONObject.matchRetentionPolicies() {
    val policies = platformRows("policies").associateBy { it.planId() }
    for (run in platformRows()) {
        val policy = policies[run.planString("policyId") ?: continue] ?: continue
        if (policy.planVersion() == run.optInt("policyVersion") && policy.planString("entityType") == run.planString("entityType")) {
            run.put("environment",policy.planString("environment"))
        }
    }
}

internal fun WorkspaceFlow.rolloutProgress(value: Int) {
    val progressBar = android.widget.ProgressBar(activity,null,android.R.attr.progressBarStyleHorizontal).apply {
        max = 100
        progress = value
        contentDescription = "Procent de implementare"
        progressTintList = android.content.res.ColorStateList.valueOf(
            if (ui.dark) 0xffb3de99.toInt() else 0xff548b3d.toInt())
        progressBackgroundTintList = android.content.res.ColorStateList.valueOf(ui.directoryTint)
    }
    add(progressBar,6)
}
