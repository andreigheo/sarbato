package ro.sarbato.mobile

import android.net.Uri
import android.text.InputType
import org.json.JSONObject
import java.util.UUID

private val areas = mapOf("users" to "Utilizatori", "workspaces" to "Spații",
    "vendor-organizations" to "Organizații", "review-moderation" to "Moderare",
    "subscription-products" to "Catalog", "support-cases" to "Suport", "incidents" to "Incidente",
    "security-alerts" to "Alerte", "feature-flags" to "Funcții progresive", "releases" to "Versiuni",
    "retention-runs" to "Retenție", "data-subject-requests" to "Cereri de confidențialitate",
    "backups" to "Copii de siguranță", "restores" to "Restaurări", "beta/programs" to "Program beta",
    "beta/cohorts" to "Grupuri beta", "beta/invitations" to "Invitații beta",
    "beta/participants" to "Participanți beta", "beta/feedback" to "Triere")
private val purposes = mapOf("users" to "USER_SUSPEND", "workspaces" to "WORKSPACE_SUSPEND",
    "vendor-organizations" to "VENDOR_SUSPEND")
private val auditAreas = mapOf("users" to "users", "workspaces" to "workspaces", "vendor-organizations" to "vendors",
    "support-cases" to "support", "feature-flags" to "feature-flags", "retention-runs" to "privacy",
    "data-subject-requests" to "privacy", "backups" to "backups", "restores" to "restores")

private fun areaPermission(area: String) = when (area) {
    "users" -> "user.read"
    "workspaces" -> "workspace.read"
    "vendor-organizations" -> "vendor.read"
    "review-moderation" -> "review_moderate"
    "subscription-products" -> "subscription.read"
    "support-cases" -> "support.read"
    "security-alerts","incidents" -> "security.read"
    "feature-flags" -> "feature_flag.read"
    "data-subject-requests","retention-runs" -> "privacy.read"
    "beta/programs","beta/cohorts","beta/invitations","beta/participants","beta/feedback" -> "beta.read"
    "releases","backups","restores" -> "release.read"
    else -> error("Unknown platform area")
}

private fun SarbatoApi.platformGrants(user: String): Set<String> {
    val profile = fetch("/me") as JSONObject
    if (profile.getJSONObject("user").planId() != user || !profile.getJSONObject("contexts").optBoolean("platform"))
        throw ApiError("",403)
    val grants = profile.getJSONArray("globalCapabilities")
    return List(grants.length(), grants::getString).toSet()
}

internal fun WorkspaceFlow.platformPage(title: String, back: () -> Unit, detail: String? = null) {
    sectionPage(title,back)
    val secure = android.view.WindowManager.LayoutParams.FLAG_SECURE
    val window = activity.window
    val alreadyProtected = window.attributes.flags and secure != 0
    window.addFlags(secure)
    ui.content.getChildAt(0)?.addOnAttachStateChangeListener(object : android.view.View.OnAttachStateChangeListener {
        override fun onViewAttachedToWindow(view: android.view.View) = Unit
        override fun onViewDetachedFromWindow(view: android.view.View) {
            if (!alreadyProtected) window.clearFlags(secure)
            view.removeOnAttachStateChangeListener(this)
        }
    })
    detail?.let { text(it) }
}

internal fun WorkspaceFlow.deniedPlatform() {
    platformPage("Acces restricționat", { contexts() })
    text("Acest cont nu are permisiunea necesară pentru această secțiune de administrare.")
    button("Verifică din nou") { refreshEvents() }
    button("Înapoi la cont",false) { contexts() }
}

internal class PlatformDesk(val flow: WorkspaceFlow, private val grants: Set<String>) {
    // The launch API retired /platform/beta even for accounts retaining legacy grants.
    fun allows(capability: String) = !capability.startsWith("beta.") && "platform.$capability" in grants
    fun <T> authorized(capability: String, call: SarbatoApi.() -> T, done: (T) -> Unit) {
        if (!flow.access.platform || !allows(capability)) return flow.deniedPlatform()
        val user = flow.access.identity.userId
        flow.request(call = {
            val fresh = platformGrants(user)
            val read = when (capability) {
                "user.suspend", "user.reactivate" -> "user.read"
                "workspace.suspend", "workspace.reactivate" -> "workspace.read"
                "vendor.suspend", "vendor.reactivate" -> "vendor.read"
                "review_decide" -> "review_view_private"
                "support.write", "support.close" -> "support.read"
                "beta.invite", "beta.manage", "beta.triage" -> "beta.read"
                "feature_flag.write" -> "feature_flag.read"
                else -> capability
            }
            if ("platform.$capability" !in fresh || "platform.$read" !in fresh)
                throw ApiError("",403)
            val mfa = fetch("/me/mfa") as JSONObject
            if (mfa.optBoolean("required") && !mfa.optBoolean("enrolled")) throw ApiError("MFA_REQUIRED",403)
            call()
        }, failure = { error ->
            when ((error as? ApiError)?.status) {
                403 -> if (error.code in setOf("MFA_REQUIRED","STEP_UP_REQUIRED"))
                    flow.confirm("Verificare suplimentară necesară", "Reverifică autentificarea în doi pași, apoi deschide din nou înregistrarea.",
                        "Verifică") { flow.platformSummary() }
                    else flow.deniedPlatform()
                409,412 -> flow.confirm("Înregistrare modificată", "Reîncarcă datele înainte de a continua.", "Reîncarcă") { flow.platformSummary() }
                else -> flow.message((error as? ApiError)?.explanation ?: "Rezultatul nu poate fi confirmat. Verifică ultima versiune.")
            }
        }, done = done)
    }
}

internal fun WorkspaceFlow.platformSummary() {
    if (!access.platform) return deniedPlatform()
    request(call = {
        val grants = platformGrants(access.identity.userId)
        grants to (fetch("/me/mfa") as JSONObject)
    }, failure = { error ->
        if (error is ApiError && error.status == 403) deniedPlatform() else message("Nu s-a putut verifica accesul intern.")
    }) { (grants, mfa) ->
        val desk = PlatformDesk(this, grants)
        platformPage("Administrare", { contexts() })
        platformHeading()
        if (!mfa.optBoolean("enrolled")) {
            button("Configurează autentificarea în doi pași") { enrollAdmin() }
            if (mfa.optBoolean("required")) return@request
        }
        fun show(dashboard: JSONObject?) {
            val totals = mapOf("users" to "users","workspaces" to "workspaces","vendor-organizations" to "vendors",
                "support-cases" to "supportOpen","incidents" to "incidentsOpen","security-alerts" to "alertsOpen")
            val priority = listOf("users","workspaces","vendor-organizations","support-cases","incidents",
                "security-alerts","services","data-subject-requests","review-moderation")
            for (key in (priority + areas.keys).distinct()) {
                if (key == "services") {
                    if (dashboard != null) platformArea(key,"Integrări și servicii",null) { desk.platformServices() }
                } else if (desk.allows(areaPermission(key))) {
                    val count = totals[key]?.let { dashboard?.optJSONObject("counts")?.opt(it) as? Number }
                    platformArea(key,areas.getValue(key),count?.toInt()) { desk.platformList(key) }
                }
            }
            if (dashboard != null) text("Mediu · ${dashboard.getString("environment")}", true)
            if (mfa.optBoolean("enrolled"))
                text("Verificare în doi pași activă · ${mfa.optInt("recoveryCodesRemaining")} coduri de recuperare")
            if (dashboard == null && areas.none { desk.allows(areaPermission(it.key)) })
                text("Nu ai primit acces la secțiunile de administrare disponibile pe telefon.")
            button("Reîmprospătează", false) { platformSummary() }
        }
        if (desk.allows("dashboard.read")) desk.authorized("dashboard.read", { fetch("/platform/dashboard") as JSONObject }) { show(it) }
        else show(null)
    }
}

internal fun PlatformDesk.platformList(area: String, history: Boolean = false, focus: String? = null,
    previous: (() -> Unit)? = null, initialQuery: String = "", unresolvedOnly: Boolean = false, groupFilter: String? = null) {
    val directory = area in setOf("users","workspaces","vendor-organizations")
    val commerce = area == "review-moderation" || area == "subscription-products"
    val cases = area in caseAreas
    val operations = area in operationalAreas
    val groups = if (area == "retention-runs" && !history) retentionSections.keys.filter { groupFilter == null || groupFilter == it } else listOf("items")
    val endpoint = if (history) "operation-history/" + auditAreas.getValue(area) else area
    authorized(areaPermission(area), {
        val page = fetch("/platform/$endpoint") as JSONObject
        if (history) {
            require(page.planId("userId") == flow.access.identity.userId)
            for (row in page.platformRows()) {
                row.remove("actorUserId")
                if (!page.optBoolean("canAudit") || !allows("audit.read")) row.remove("reason")
            }
        } else if (area == "users") page.platformRows().forEach { it.remove("email") }
        else if (area == "vendor-organizations") page.platformRows().forEach { it.remove("contactEmail") }
        else if (cases) page.platformRows().forEach { it.trimCase(area) }
        else if (operations) {
            if (area == "retention-runs") page.matchRetentionPolicies()
            groups.forEach { group -> page.platformRows(group).forEach { it.trimOperation(area) } }
        }
        page
    }) { response ->
        val back = previous ?: { if (history) platformList(area) else flow.platformSummary() }
        fun refresh(query: String,onlyOpen: Boolean = unresolvedOnly) =
            platformList(area,history,focus,previous,query,onlyOpen,groupFilter)
        val rows = groups.flatMap { group ->
            response.platformRows(group).filter { row -> focus == null || row.planString("targetId") == focus }.map { group to it }
        }
        fun display(query: String, unresolved: Boolean) {
            with(flow) {
                platformPage(if (history) "Istoric · " + areas.getValue(area) else areas.getValue(area), back)
                response.planString("environment")?.let { text("Mediu · $it") }
                if (!history && cases) platformSectionTitle(if (area == "security-alerts") "Securitate" else areas.getValue(area))
                if (!history && groupFilter == null && area in auditAreas) button("Istoricul operațiunilor", false) {
                    platformList(area,true,previous = { refresh(query,unresolved) })
                }
                if (!history && area == "backups") {
                    linkRow("Program automat",R.drawable.document_folder) { backupSchedules { refresh(query) } }
                    platformSectionTitle("Recente")
                }
                val overview = !history && area == "retention-runs" && groupFilter == null && query.isEmpty()
                if (overview) retentionSummary(response) { refresh(query) }
                if (groupFilter != null) platformSectionTitle(retentionSections.getValue(groupFilter))
                if (!history && area == "beta/cohorts" && allows("beta.invite")) text("Selectează un grup pentru a invita un participant.")
                if (!history && area == "vendor-organizations") platformSectionTitle("Furnizori")
                if (!history && area == "subscription-products") platformSectionTitle("Catalog")
                if ((directory || commerce || cases || operations) && (rows.isNotEmpty() || query.isNotEmpty())) {
                    platformSearch(query) { refresh(it,unresolved) }
                } else if (rows.isNotEmpty()) {
                    val term = input("Caută în rezultate", query)
                    button("Caută",false) { display(term.clean(),unresolved) }
                    if (query.isNotBlank()) button("Șterge căutarea", false) { display("",unresolved) }
                }
                if (overview) {
                    button("Reîmprospătează",false) { refresh(query) }
                    return
                }
                if (!history && cases) caseFilter(unresolved) { refresh(query,it) }
                if (!history && area == "review-moderation")
                    button(if (unresolved) "Toate" else "Doar deschise", false) {
                        refresh(query,!unresolved)
                    }
                if ((directory || cases || operations) && response.platformRows().size == 100)
                    text(if (history) "Istoricul cuprinde ultimele 100 de operațiuni din secțiune."
                        else "Căutarea include cele mai recente 100 de înregistrări.")
                val matching = rows.filter { (_,row) ->
                    if (directory || commerce || cases || operations) return@filter row.matchesDirectory(area,query) &&
                        (!unresolved || row.state() !in setOf("CLOSED","RESOLVED","CANCELLED"))
                    val label = row.platformLabel(area)
                    (!unresolved || row.state() !in setOf("CLOSED","RESOLVED","CANCELLED")) &&
                        listOf(label, row.platformDetailLine(), row.planString("key").orEmpty()).any { it.contains(query,true) }
                }
                val splitByEnvironment = !history && area in setOf("backups","restores","releases") &&
                    matching.map { it.second.planString("environment") }.distinct().size > 1
                val listed = if (splitByEnvironment) matching.sortedBy { it.second.planString("environment") } else matching
                if (matching.isEmpty()) text("Nu există înregistrări pentru selecția curentă.")
                else text("Rezultate · ${matching.size}")
                val returnHere = { if (directory || commerce || cases || operations) refresh(query,unresolved) else display(query,unresolved) }
                fun moreRows(start: Int) {
                    listed.drop(start).take(25).forEachIndexed { index, (group, row) ->
                        if (splitByEnvironment && (index == 0 || listed[start + index - 1].second.planString("environment") != row.planString("environment")))
                            text("Mediu · " + (row.planString("environment") ?: "Necunoscut"),true)
                        if (groups.size > 1 && (index == 0 || matching[start + index - 1].first != group))
                            text(retentionSections.getValue(group), true)
                        val title = row.platformLabel(area)
                        if (history) {
                            val reason = if (response.optBoolean("canAudit")) row.planString("reason")?.maskedText() else null
                            card(title,listOfNotNull(row.platformDetailLine(), row.planString("outcome"), reason).joinToString("\n"))
                        } else if (directory) platformIdentity(area,row) { openRecord(area,row,returnHere) }
                        else if (operations) linkRow(title,if (area == "restores") R.drawable.reset_clock else R.drawable.document_folder,
                            row.platformDetailLine()) { openRecord(area,row,returnHere) }
                        else if (cases) caseRow(area,row) { openRecord(area,row,returnHere) }
                        else if (area == "subscription-products") platformProduct(row) { openRecord(area,row,returnHere) }
                        else if (area == "review-moderation") {
                            val summary = row.moderationSource() + "\n" + row.platformDetailLine()
                            if (allows("review_view_private")) card(title,summary) { openRecord(area,row,returnHere) }
                            else card(title,summary + "\nNu ai acces la conținutul privat al sesizării.")
                        } else card(title,row.platformDetailLine()) { openRecord(area,row,returnHere) }
                    }
                    if (start + 25 < matching.size) {
                        val next = button("Mai multe", false) {}
                        next.setOnClickListener { next.visibility = android.view.View.GONE; moreRows(start + 25) }
                    }
                }
                moreRows(0)
                button("Reîmprospătează",false) { refresh(query,unresolved) }
            }
        }
        display(initialQuery, unresolvedOnly)
    }
}

internal fun PlatformDesk.openRecord(area: String, row: JSONObject, back: () -> Unit) {
    val id = row.planString("id") ?: return flow.message("Înregistrare fără identificator.")
    val path = "/platform/$area/${Uri.encode(id)}"
    val directory = area in setOf("users","workspaces","vendor-organizations")
    val reload = { openRecord(area,row,back) }
    fun display(item: JSONObject) {
        flow.platformPage(areas.getValue(area),back)
        if (directory) flow.platformIdentity(area,item)
        else if (area in caseAreas) flow.caseHeader(area,item)
        else if (area in operationalAreas) flow.operationSummary(area,item)
        else if (area == "subscription-products") flow.platformProduct(item)
        else if (area == "review-moderation") {
            flow.platformSectionTitle(item.platformLabel(area))
            flow.text(item.moderationSource(),true)
            flow.text(item.platformDetailLine())
        } else {
            flow.text(item.platformLabel(area),true)
            flow.text(item.platformDetailLine())
        }
        if (!directory && area in auditAreas) flow.button("Vezi istoricul",false) { platformList(area,true,id,reload) }
        recordFields(area,item,reload)
        if (directory) flow.button("Vezi istoricul") { platformList(area,true,id,reload) }
        if (area == "review-moderation" && item.state() !in setOf("RESOLVED","CLOSED") ||
            area in purposes && id != flow.access.identity.userId && item.state() in setOf("ACTIVE","SUSPENDED"))
            platformDecision(area,path,item) { platformList(area) }
    }
    if (area in operationalAreas) {
        authorized(areaPermission(area), { readOperation(area,row) }) { display(it) }
    } else if (area in purposes || area in setOf("support-cases","review-moderation")) {
        val permission = if (area == "review-moderation") "review_view_private" else areaPermission(area)
        authorized(permission, {
            (fetch(path) as JSONObject).also { item ->
                require(item.planString("id") == id)
                if (area == "users") {
                    item.remove("email")
                    item.platformRows("sessions").forEach { it.remove("id") }
                } else if (area == "vendor-organizations") {
                    item.remove("contactEmail")
                    val listed = (fetch("/platform/vendor-organizations") as JSONObject).platformRows()
                        .singleOrNull { it.planString("id") == id }
                    if (listed != null) {
                        if (listed.planVersion() != item.planVersion()) throw ApiError("VERSION_CONFLICT",412)
                        item.put("publicationStatus",listed.opt("publicationStatus") ?: JSONObject.NULL)
                        item.put("visibleActiveBookings",listed.opt("visibleActiveBookings"))
                    }
                } else if (area == "support-cases") {
                    item.trimCase(area,true)
                } else if (area == "review-moderation") {
                    item.validateModeration()
                } else if (area == "workspaces") {
                    require(item.platformRows("memberships").all { it.planId("workspaceId") == id })
                    item.optJSONObject("eventProfile")?.let { require(it.planId("workspaceId") == id) }
                }
            }
        }) { display(it) }
    } else if (area in caseAreas) {
        authorized("security.read", {
            val current = (fetch("/platform/$area") as JSONObject).platformRows().singleOrNull { it.planString("id") == id }
                ?: throw ApiError("VERSION_CONFLICT",412)
            current.trimCase(area,true)
            current
        }) { display(it) }
    } else if (area == "subscription-products") {
        authorized("subscription.read", {
            (fetch("/platform/subscription-products") as JSONObject).platformRows()
                .singleOrNull { it.planString("id") == id } ?: throw ApiError("VERSION_CONFLICT",412)
        }) { display(it) }
    } else display(row)
}

internal fun PlatformDesk.platformDecision(area: String, path: String, row: JSONObject, back: () -> Unit) = with(flow) {
    val version = row.optInt("version")
    if (version <= 0) return@with
    val choices = when (area) {
        "review-moderation" -> {
            val review = row.getJSONObject("review")
            if (review.platformRows("versions").isEmpty()) return@with
            moderationChoices.filterKeys {
                when (it) {
                    "RESTORE_CONTENT" -> review.state() == "HIDDEN" && review.planString("publishedVersionId") != null &&
                        review.optString("verificationStatus") != "REVOKED"
                    "REVOKE_VERIFICATION" -> review.optString("verificationStatus") != "REVOKED"
                    "HIDE_CONTENT","SUSPEND_REVIEW" -> review.state() == "PUBLISHED"
                    "REJECT_REVIEW" -> review.state() !in setOf("REJECTED","ARCHIVED","WITHDRAWN")
                    else -> true
                }
            }
        }
        else -> if (row.optString("status").equals("SUSPENDED",true)) mapOf("reactivate" to "Reactivează")
            else mapOf("suspend" to "Suspendă")
    }
    val permission = when (area) {
        "review-moderation" -> "review_decide"
        "users" -> "user." + choices.keys.first()
        "workspaces" -> "workspace." + choices.keys.first()
        "vendor-organizations" -> "vendor." + choices.keys.first()
        else -> return@with
    }
    if (!allows(permission)) return@with
    val decision = if (area == "review-moderation") moderationSelection(choices) else chooseOption("Decizie",choices)
    val reason = input("Motivul deciziei",type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or
        InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS,limit = 2000).apply {
        minLines = 4
        gravity = android.view.Gravity.TOP or android.view.Gravity.START
        importantForAutofill = android.view.View.IMPORTANT_FOR_AUTOFILL_NO
        importantForContentCapture = android.view.View.IMPORTANT_FOR_CONTENT_CAPTURE_NO
        imeOptions = imeOptions or android.view.inputmethod.EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
    }
    val keys = mutableMapOf<String,String>()
    val target = row.platformLabel(area)
    button("Verifică decizia") {
        val action = decision()
        if (action !in choices) return@button message("Alege o decizie.")
        val why = reason.text.trim().toString()
        if (why.length < 8) return@button message("Explică motivul în cel puțin opt caractere.")
        val data = body("reason" to why, "version" to version)
        val key = keys.getOrPut(action + why) { UUID.randomUUID().toString() }
        val warning = when (action) {
            "suspend" -> "Accesul va fi suspendat."
            "reactivate" -> "Accesul va fi restabilit."
            "NO_ACTION" -> "Sesizarea se va închide fără schimbarea vizibilității recenziei."
            "RESTORE_CONTENT" -> "Recenzia va redeveni publică și sesizarea se va închide."
            "REVOKE_VERIFICATION" -> "Recenzia nu va mai apărea în lista publică. Sesizarea se va închide."
            else -> "Recenzia nu va fi vizibilă public. Sesizarea se va închide."
        }
        val impact = if (area == "vendor-organizations") row.opt("visibleActiveBookings") as? Number else null
        val reviewCase = row.planString("sourceType") == "DISPUTE" && area == "review-moderation"
        val summary = listOfNotNull(target,warning,impact?.let { "Rezervări active vizibile · $it" },
            if (reviewCase) when (action) {
                "NO_ACTION","RESTORE_CONTENT" -> "Contestația furnizorului va fi respinsă."
                else -> "Contestația furnizorului va fi acceptată."
            } else null,"Motivul introdus va fi înregistrat.").joinToString("\n")
        confirm(choices.getValue(action), summary, "Confirmă") {
            if (action == "suspend") {
                stepUp(purposes.getValue(area), back, permission, target) { proof ->
                    authorized(permission, { suspendAccess("$path/suspend",data,version,key,proof) }) { back() }
                }
            } else authorized(permission, {
                when (area) {
                    "review-moderation" -> {
                        val current = fetch(path) as JSONObject
                        current.validateModeration()
                        if (current.planId() != row.planId() || current.planVersion() != version ||
                            current.planId("reviewId") != row.planId("reviewId") ||
                            current.getJSONObject("review").planVersion() != row.getJSONObject("review").planVersion() ||
                            current.state() in setOf("RESOLVED","CLOSED")) throw ApiError("VERSION_CONFLICT",412)
                        val result = fetch("$path/decisions","POST",body("reason" to why,"decision" to action),version,key) as JSONObject
                        require(result.planId("caseId") == row.planId() && result.planId("reviewId") == row.planId("reviewId") &&
                            result.planString("decision") == action)
                    }
                    else -> { fetch("$path/reactivate","POST",data,version,key); Unit }
                }
            }) { back() }
        }
    }
}

private fun WorkspaceFlow.protectedField(label: String, limit: Int) =
    input(label, type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD, limit = limit)
        .apply {
            importantForAutofill = android.view.View.IMPORTANT_FOR_AUTOFILL_NO
            imeOptions = imeOptions or android.view.inputmethod.EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
        }

internal fun WorkspaceFlow.enrollAdmin() {
    val endpoint = "/me/mfa/totp/enrollments"
    request(call = { fetch(endpoint,"POST",body("label" to "Sarbato Android")) as JSONObject }) { enrollment ->
        platformPage("Autentificare în doi pași", { platformSummary() }, "Introdu manual cheia în aplicația de autentificare.")
        text(enrollment.getString("secret"), true).isSaveEnabled = false
        if (enrollment.has("expiresInSeconds")) text("Valabilitate · ${enrollment.optInt("expiresInSeconds")} secunde")
        val code = protectedField("Codul generat",40)
        val id = Uri.encode(enrollment.getString("enrollmentId"))
        button("Activează") {
            val payload = body("code" to (code.requiredText(6) ?: return@button))
            code.text.clear()
            request(call = { fetch("$endpoint/$id/confirm","POST",payload) as JSONObject }) { result ->
                platformPage("Coduri de recuperare", { platformSummary() }, "Păstrează-le într-un loc sigur. Sunt afișate o singură dată.")
                val codes = result.getJSONArray("recoveryCodes")
                for (i in 0 until codes.length()) text(codes.getString(i),true).isSaveEnabled = false
                button("Am salvat codurile") { platformSummary() }
            }
        }
    }
}

internal fun PlatformDesk.stepUp(purpose: String, cancel: () -> Unit, permission: String, target: String,
                                 done: (String) -> Unit) {
    val flag = purpose == "GLOBAL_FEATURE_FLAG"
    val expected = when (permission) {
        "feature_flag.write" -> "GLOBAL_FEATURE_FLAG"
        "user.suspend" -> "USER_SUSPEND"
        "workspace.suspend" -> "WORKSPACE_SUSPEND"
        "vendor.suspend" -> "VENDOR_SUSPEND"
        else -> return flow.deniedPlatform()
    }
    if (expected != purpose) return flow.deniedPlatform()
    authorized(permission, { (fetch("/me/mfa") as JSONObject).optBoolean("enrolled") }) { enrolled ->
        with(flow) {
            platformPage("Confirmă identitatea",cancel,target)
            if (!enrolled) {
                text("Configurează autentificarea în doi pași. După activare, selectează din nou operațiunea.")
                button("Configurează autentificarea în doi pași") { enrollAdmin() }
                return@with
            }
            text(if (flag) "Confirmarea se aplică funcției selectate." else "Confirmarea se aplică suspendării selectate.")
            val password = protectedField("Parolă",200)
            button("Continuă") {
                if (password.length() < 12) {
                    password.error = "Verifică parola."
                    return@button
                }
                val data = body("purpose" to purpose,"password" to password.text.toString())
                password.text.clear()
                authorized(permission, {
                    fetch("/auth/step-up-challenges","POST",data) as JSONObject
                }) challenge@{ challenge ->
                    if (challenge.planString("purpose") != purpose) return@challenge deniedPlatform()
                    platformPage("Verificare suplimentară",cancel,target)
                    text("Introdu codul generat de aplicația de autentificare.")
                    challenge.platformDate("expiresAt")?.let { text("Expiră · $it") }
                    val code = protectedField("Cod de verificare",40)
                    button(if (flag) "Verifică și aplică" else "Verifică și suspendă") verify@{
                        val payload = body("challengeId" to challenge.getString("challengeId"),
                            "code" to (code.requiredText(6) ?: return@verify))
                        code.text.clear()
                        authorized(permission, {
                            val proof = fetch("/auth/step-up-verifications","POST",payload) as JSONObject
                            require(proof.getString("purpose") == purpose && proof.getString("stepUpToken").isNotBlank())
                            proof.getString("stepUpToken")
                        }, done)
                    }
                    button("Solicită alt cod",false) { stepUp(purpose,cancel,permission,target,done) }
                }
            }
        }
    }
}
