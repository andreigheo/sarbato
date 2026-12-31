package ro.sarbato.mobile

import android.net.Uri
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONObject

private fun SarbatoApi.closingTasks(base: String): List<JSONObject> {
    val tasks = linkedMapOf<String, JSONObject>()
    val pages = mutableSetOf<String>()
    var cursor: String? = null
    do {
        val suffix = cursor?.let { "&cursor=" + Uri.encode(it) }.orEmpty()
        val page = fetch("$base/tasks?category=post_wedding$suffix") as JSONObject
        page.planItems().filter { it.planString("category") == "post_wedding" }.forEach { tasks[it.planId()] = it }
        cursor = page.planString("nextCursor")
        check(cursor == null || pages.add(cursor))
    } while (cursor != null)
    return tasks.values.filter { it.state() != "ARCHIVED" }.sortedBy { it.state() == "COMPLETED" }
}

internal fun PlanSession.closing() {
    if (!can("task.read")) return closingOverview(emptyList())
    load({ base -> closingTasks(base) }) { tasks -> closingOverview(tasks) }
}

private fun WorkspaceFlow.archiveArtwork(photo: Int, compact: Boolean) {
    val size = if (compact) ui.gap(200) else
        ui.gap(296) + (ui.height - ui.minTouch * 16).coerceIn(0, ui.px(78))
    val artWidth = minOf(ui.px(440), size * 17 / 10)
    val panel = FrameLayout(activity).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        if (ui.dark) {
            background = ui.box(PAPER, radius = 20)
            clipToOutline = true
        }
        addView(ui.art(R.drawable.reset_envelope), FrameLayout.LayoutParams(
            artWidth * 68 / 100, size, Gravity.END or Gravity.CENTER_VERTICAL))
        val border = maxOf(1, size / 28)
        val print = ui.art(photo).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            setBackgroundColor(PAPER)
            setPadding(border, border, border, border * 2)
            elevation = ui.gap(5).toFloat()
            rotation = -8f
        }
        addView(print, FrameLayout.LayoutParams(artWidth / 2, size * 78 / 100,
            Gravity.START or Gravity.CENTER_VERTICAL).apply { marginStart = artWidth / 18 })
    }
    ui.add(panel, artWidth, size, ui.gap(10))
}

private fun PlanSession.closingBanner(archive: Boolean = false, tasks: Int = 0) = with(flow) {
    val art = if (event.eventType in setOf("conference","corporate")) R.drawable.setup_style_modern
        else R.drawable.setup_style_garden
    val compact = ui.height < ui.px(930) || activity.resources.configuration.fontScale > 1.15f
    // Let each extra checklist row reclaim space from the photo on shorter displays.
    val extra = (ui.height - ui.minTouch * (16 + tasks)).coerceIn(0, ui.px(96))
    if (archive) archiveArtwork(art, compact) else ui.add(ui.art(art).apply {
        scaleType = ImageView.ScaleType.CENTER_CROP
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }, ui.px(500), if (compact) ui.gap(170) else ui.gap(316) + extra, ui.px(16))
    add(ui.text(event.title, 48, 760, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, 22)
    eventMetadata("Data nu e stabilită")
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) },
        ui.px(440), maxOf(1, ui.px(1)), ui.gap(16))
}

private fun PlanSession.closingOverview(tasks: List<JSONObject>) {
    with(flow) {
        sectionPage("După eveniment", { operationsMenu() })
        closingBanner(tasks = tasks.take(4).size)
        add(ui.text("Ultimii pași", 22, 700, explicitColor = ui.directoryMuted).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        }, 19)
        tasks.take(4).forEach { task ->
            val status = task.getString("status")
            val toggle: (() -> Unit)? = if (can("task.write") && status != "blocked") ({
                transition(task, if (status == "completed") "REOPEN" else "COMPLETE", { closing() })
            }) else null
            taskLine(task.getString("title"), task.planString("assigneeName").orEmpty(), status,
                task.planString("assigneeName"), toggle) { detail(task.planId()) { closing() } }
        }
        val count = tasks.count { it.state() == "COMPLETED" }
        if (can("task.read")) linkRow("Lista finală", R.drawable.workspace_plan,
            if (tasks.isEmpty()) "Adaugă sarcini pentru încheiere" else "Finalizate · $count din ${tasks.size}") {
            finalTasks { closing() }
        }
        if (can("wedding_day.read")) linkRow("Încheie programul", R.drawable.calendar,
            "Verificări, incidente și sesiuni deschise") {
            readOperation(DAY_PLANS) { result ->
                val plans = result.planItems().filter {
                    it.planString("workspaceId") == workspaceId && it.state() in setOf("LIVE","PAUSED")
                }
                when (plans.size) {
                    0 -> message("Nu există programe în desfășurare sau în pauză de încheiat.")
                    1 -> finishPlan(plans.single())
                    else -> choose("Alege programul", plans.map {
                        it.getString("name") + " · " + it.stateLabel()
                    }) { finishPlan(plans[it]) }
                }
            }
        }
        if (can("review.read")) linkRow("Recenzii", R.drawable.role_service, "Colaborări eligibile") { reviews() }
        if (can("guest_moment.read")) linkRow("Fotografii primite", R.drawable.studio_photo, "Moderare și albume") { moments() }
        if (can("budget.read")) linkRow("Buget final", R.drawable.workspace_budget, "Verifică plățile și soldul") { budget() }
        linkRow("Arhivă", R.drawable.workspace_more, "Documente și exporturi") { archive() }
        if (can("guest.read") && (canThankByEmail() || can("announcement.read") && can("wedding_day.read"))) {
            peopleStretch()
            val write = canThankByEmail() || can("announcement.write") && can("announcement.read") && can("wedding_day.read")
            button(if (write) "Pregătește mulțumirile" else "Istoricul mulțumirilor") { thanks() }
        }
    }
}

internal fun PlanSession.finalTasks(back: () -> Unit) {
    val reload = { finalTasks(back) }
    load({ base -> closingTasks(base) }) { tasks ->
        with(flow) {
            sectionPage("Lista finală", back)
            val done = tasks.count { it.state() == "COMPLETED" }
            if (tasks.isEmpty()) text("Nu ai sarcini pentru perioada de după eveniment.")
            else {
                text("Finalizate · $done din ${tasks.size}", true)
                setupProgress(done * 100 / tasks.size)
            }
            tasks.forEach { task ->
                val status = task.getString("status")
                val toggle: (() -> Unit)? = if (can("task.write") && status != "blocked") ({
                    transition(task, if (status == "completed") "REOPEN" else "COMPLETE", reload)
                }) else null
                taskLine(task.getString("title"), listOfNotNull(task.stateLabel(), task.planString("assigneeName"),
                    task.planAt("dueAt")?.let { date(it) }).joinToString(" · "), status, task.planString("assigneeName"), toggle) {
                    detail(task.planId(), reload)
                }
            }
            if (can("task.write")) button("Adaugă la lista finală") {
                editTask(origin = TaskOrigin(afterEvent = true),back = reload)
            }
            button("Toate sarcinile", false) { taskList(back = reload) }
            button("Verifică din nou", false, reload)
        }
    }
}

private fun JSONObject.completedForReview() = optJSONObject("booking")?.let { booking ->
    booking.state() == "COMPLETED" && booking.planString("id") == planString("bookingId") &&
        booking.planString("workspaceId") == planString("workspaceId") &&
        booking.planString("vendorOrganizationId") == planString("vendorOrganizationId")
} == true

private fun JSONObject.reviewExpired() = state() == "EXPIRED" ||
    planAt("expiresAt")?.let { !it.isAfter(java.time.Instant.now()) } == true

private fun PlanSession.ownEligibility(row: JSONObject) =
    row.planString("workspaceId") == workspaceId && row.planString("eligibleUserId") == flow.access.identity.userId

internal fun PlanSession.reviews(bookingId: String? = null, back: () -> Unit = { closing() }) {
    if (!requireAccess("review.read")) return
    readOperation("/review-eligibilities") { result ->
        with(flow) {
            val rows = result.planItems().filter { ownEligibility(it) && (bookingId == null || it.planString("bookingId") == bookingId) }
            sectionPage("Recenzii", back)
            if (rows.isEmpty()) {
                text("Nu ai încă rezervări eligibile.")
                text("Poți evalua colaborarea după ce furnizorul marchează serviciul ca finalizat, înainte de arhivarea rezervării.")
            }
            rows.forEach { row ->
                val review = row.optJSONObject("review")
                val eligible = row.state() == "ELIGIBLE" && row.completedForReview() && !row.reviewExpired()
                val title = row.optJSONObject("booking")?.planString("title") ?: "Rezervare"
                val provider = row.optJSONObject("booking")?.optJSONObject("vendorSnapshot")?.planString("displayName")
                val status = review?.stateLabel() ?: when {
                    row.state() == "REVOKED" -> "Drept retras"
                    row.state() == "CONSUMED" -> "Recenzie deja folosită"
                    row.reviewExpired() -> "Perioada pentru recenzie a expirat"
                    !row.completedForReview() -> "Rezervarea nu mai este eligibilă"
                    eligible && !can("review.write") -> "Ai acces doar pentru citire"
                    eligible -> "Poți scrie o recenzie"
                    else -> "În așteptare"
                }
                val deadline = if (eligible && review == null) row.planAt("expiresAt")?.let { "Până la ${date(it)}" } else null
                card(title, listOfNotNull(provider, status, deadline, row.planString("revocationReason")).joinToString(" · ")) {
                    if (review != null) reviewDetail(review.planId()) { reviews(bookingId, back) }
                    else if (eligible && can("review.write") && !row.reviewExpired())
                        reviewDraft(row, null, { reviews(bookingId, back) }) { reviews(bookingId, back) }
                    else message("Nu poți publica o recenzie pentru această rezervare.")
                }
            }
            button("Verifică din nou", false) { reviews(bookingId, back) }
            if (bookingId == null && can("booking.read")) button("Rezervări", false) { bookings() }
        }
    }
}

private val criteria = mapOf("QUALITY" to "Calitate", "COMMUNICATION" to "Comunicare",
    "RELIABILITY" to "Seriozitate", "VALUE" to "Raport calitate-preț",
    "PROFESSIONALISM" to "Profesionalism", "FLEXIBILITY" to "Flexibilitate")

private fun PlanSession.reviewDraft(eligibility: JSONObject, review: JSONObject?, list: () -> Unit, back: () -> Unit) {
    with(flow) {
        val booking = eligibility.getJSONObject("booking")
        val vendor = booking.optJSONObject("vendorSnapshot")
        val provider = vendor?.planString("displayName")
        sectionPage("Recenzie", back)
        val service = booking.getString("title")
        val label = provider ?: service
        val profile = vendor?.optJSONObject("profile")
        val compact = ui.height < ui.px(930) || activity.resources.configuration.fontScale > 1.15f
        val side = ui.gap(if (compact) 108 else 178)
        val header = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, ui.gap(12), 0, ui.gap(25))
            addView(vendorPicture(label, profile?.vendorCover(), compact = true).apply {
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
            }, side, side)
            val info = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                setPaddingRelative(ui.gap(24), 0, 0, 0)
                addView(ui.text(label, 39, 740, true).apply {
                    gravity = Gravity.START
                    isAccessibilityHeading = true
                })
                if (label != service) addView(ui.text(service, 24).apply { gravity = Gravity.START })
                booking.planAt("serviceEndAt")?.let {
                    addView(ui.text(date(it), 21, explicitColor = ui.directoryMuted).apply { gravity = Gravity.START })
                }
            }
            addView(info, LinearLayout.LayoutParams(0,-2,1f))
        }
        add(header, if (compact) 12 else 34)
        directoryDivider()
        val current = review?.let { record ->
            record.planItems("versions").single { it.planString("id") == record.planString("currentDraftVersionId") }
        }
        add(ui.text("Cum a fost colaborarea?", 36, 740, true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        }, if (compact) 16 else 34)
        // Keep native rating, touch, keyboard and accessibility handling. Draw the same
        // outline for an empty star as in the mockup, even on themes with solid grey stars.
        val overall = object : android.widget.RatingBar(activity) {
            private val star = android.graphics.Path().apply {
                moveTo(0f,-1f)
                lineTo(.31f,-.35f); lineTo(.97f,-.25f)
                lineTo(.48f,.23f); lineTo(.60f,.91f)
                lineTo(0f,.59f); lineTo(-.60f,.91f)
                lineTo(-.48f,.23f); lineTo(-.97f,-.25f)
                lineTo(-.31f,-.35f); close()
            }
            private val ink = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                color = ui.brandColor
                strokeJoin = android.graphics.Paint.Join.ROUND
                strokeWidth = .12f
            }
            override fun onDraw(canvas: android.graphics.Canvas) {
                val slot = (width - paddingLeft - paddingRight).toFloat() / numStars
                val radius = minOf(ui.iconPx(37).toFloat(), slot * .39f, height * .42f)
                for (i in 0 until numStars) {
                    val column = if (layoutDirection == View.LAYOUT_DIRECTION_RTL) numStars - i - 1 else i
                    ink.style = if (i < rating) android.graphics.Paint.Style.FILL_AND_STROKE
                        else android.graphics.Paint.Style.STROKE
                    canvas.save()
                    canvas.translate(paddingLeft + (column + .5f) * slot, height / 2f)
                    canvas.scale(radius, radius)
                    canvas.drawPath(star, ink)
                    canvas.restore()
                }
            }
        }.apply {
            numStars = 5
            stepSize = 1f
            rating = current?.optInt("overallRating")?.toFloat() ?: 0f
            contentDescription = "Nota generală din 5 stele"
            minimumHeight = ui.minTouch
            isSaveEnabled = false
        }
        ui.add(overall, minOf(ui.px(444), ui.minTouch * 8), ui.minTouch, top = ui.gap(12))
        val details = input("Experiența ta", current?.getString("body").orEmpty(), type = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE, limit = 4000)
        details.hint = "Ce le-ai spune altor organizatori?"
        details.gravity = Gravity.TOP or Gravity.START
        details.minLines = 5
        text("Cel puțin 20 de caractere. Nu include date private sau cod HTML.")
        val title = input("Titlu", current?.getString("title").orEmpty(), limit = 180)
        val author = input("Nume public", review?.planString("publicDisplayName") ?: "Organizator", limit = 120)
        text("Salvarea ciornei nu publică recenzia. Furnizorul poate vedea ciorna. Nu include date private.")
        val scale = listOf("Alege nota", "1", "2", "3", "4", "5")
        val grades = criteria.mapValues { (key, label) ->
            val selector = peopleChoice(label, scale, current?.optJSONObject("criterionSnapshot")?.optInt(key) ?: 0)
            if (key == "COMMUNICATION" && !compact && ui.scroll.height > 0) {
                // Grow the empty review field only if the second selector still
                // fits above the navigation inset. Longer reviews remain scrollable.
                ui.content.measure(View.MeasureSpec.makeMeasureSpec(ui.width, View.MeasureSpec.EXACTLY),
                    View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED))
                val throughSelector = ui.content.measuredHeight - ui.content.paddingBottom
                val spare = ui.scroll.height - throughSelector - ui.gap(10)
                details.minLines = 5 + (spare / details.lineHeight.coerceAtLeast(1)).coerceIn(0, 2)
            }
            selector
        }
        val authentic = check("Confirm că relatarea descrie experiența mea reală.")
        button("Salvează ciorna") {
            val label = title.requiredText(1) ?: return@button
            val name = author.requiredText(1) ?: return@button
            val experience = details.requiredText(20) ?: return@button
            if (Regex("""<[^>]+>|\b(?:iban|cvv|password|secret|token)\b""", RegexOption.IGNORE_CASE).containsMatchIn(experience)) {
                details.error = "Elimină datele private și etichetele HTML."
                details.requestFocus()
                return@button
            }
            if (overall.rating.toInt() !in 1..5 || grades.values.any { it.selectedItemPosition !in 1..5 })
                return@button message("Completează toate notele.")
            if (kotlin.math.abs(grades.values.map { it.selectedItemPosition }.average() - overall.rating) > 1.25)
                return@button message("Nota generală trebuie să fie la cel mult 1,25 puncte de media celor șase note.")
            if (eligibility.reviewExpired()) return@button message("Perioada pentru recenzie a expirat.")
            if (!authentic.isChecked) return@button message("Confirmă autenticitatea recenziei.")
            val payload = body("title" to label, "body" to experience, "publicDisplayName" to name, "overallRating" to overall.rating.toInt(),
                "criteria" to JSONObject(grades.mapValues { it.value.selectedItemPosition }))
            if (review == null) saveOperation("/reviews",
                payload.put("eligibilityId", eligibility.planId()).put("authenticityConfirmed", true)) { reviewDetail(it.planId(), list) }
            else saveOperation("/reviews/${review.planId()}/draft", payload, review.planVersion(), false, "PATCH") {
                reviewDetail(review.planId(), list)
            }
        }
        button("Renunță", false) {
            confirm("Renunți la modificări?", "Modificările nesalvate se vor pierde.", "Renunță", back)
        }
    }
}

internal fun PlanSession.reviewDetail(id: String, back: () -> Unit = { reviews() }) {
    if (!requireAccess("review.read")) return
    val endpoint = "/reviews/$id"
    load({ base ->
        val review = fetch(base + endpoint) as JSONObject
        require(review.planId() == id && review.planId("workspaceId") == workspaceId &&
            review.planString("authorUserId") == flow.access.identity.userId)
        val eligibility = if (review.state() in setOf("DRAFT", "SUBMITTED"))
            (fetch("$base/review-eligibilities") as JSONObject).planItems().singleOrNull {
                ownEligibility(it) && it.planId() == review.planId("eligibilityId") &&
                    it.planId("bookingId") == review.planId("bookingId") &&
                    it.planId("vendorOrganizationId") == review.planId("vendorOrganizationId")
            } else null
        review to eligibility
    }) { (review, eligibility) ->
        with(flow) {
            val draft = review.state() in setOf("DRAFT", "SUBMITTED")
            val versionId = review.planString(if (draft) "currentDraftVersionId" else "publishedVersionId")
            val latest = review.planItems("versions").singleOrNull { it.planString("id") == versionId }
            if (latest == null) {
                page("Recenzie", back, review.stateLabel())
                text("Versiunea recenziei nu este disponibilă.")
                button("Verifică din nou") { reviewDetail(id, back) }
                return@with
            }
            page(latest.getString("title"), back, review.stateLabel())
            eligibility?.optJSONObject("booking")?.let { booking ->
                text(listOfNotNull(booking.optJSONObject("vendorSnapshot")?.planString("displayName"),
                    booking.planString("title")).joinToString(" · "), true)
            }
            val author = review.getString("publicDisplayName")
            text("Nume public · $author")
            text(latest.getString("body"))
            text("Nota generală · ${latest.getInt("overallRating")}/5", true)
            review.planItems("criteria").filter { it.planId("versionId") == latest.planId() }.forEach {
                text("${criteria[it.getString("criterion")]} · ${it.getInt("rating")}/5")
            }
            if (review.state() == "PUBLISHED") {
                review.planAt("publishedAt")?.let { text("Publicată la ${date(it)}") }
                review.optJSONObject("reply")?.takeIf { it.state() == "PUBLISHED" &&
                    it.planString("reviewId") == id && it.planString("reviewVersionId") == versionId }?.let {
                    card("Răspunsul furnizorului", it.getString("body"))
                }
            }
            val eligible = eligibility != null && eligibility.state() in setOf("ELIGIBLE", "CONSUMED") &&
                !eligibility.reviewExpired()
            if (draft && !eligible) text("Publicarea nu mai este disponibilă pentru această colaborare.")
            if (eligible && eligibility.optJSONObject("booking") != null && can("review.write")) {
                button("Editează ciorna", false) {
                    reviewDraft(eligibility, review, back) { reviewDetail(id, back) }
                }
                if (review.state() == "DRAFT") button("Trimite pentru publicare", false) {
                    confirm("Trimiți recenzia?", "Salvezi această versiune ca trimisă. Publicarea se confirmă separat.", "Trimite") {
                        saveOperation("$endpoint/submit", JSONObject(), review.planVersion(), keyed = false) { reviewDetail(id, back) }
                    }
                }
            }
            if (eligible && can("review.publish")) button("Publică") {
                confirm("Publici recenzia?", "Recenzia va fi publică sub numele $author. Confirm că descriu experiența mea și că textul poate fi publicat.", "Publică") {
                    saveOperation("$endpoint/publish", body("authenticityConfirmed" to true), review.planVersion()) {
                        reviewDetail(id, back)
                    }
                }
            }
            if (review.state() == "PUBLISHED" && can("review.withdraw")) button("Retrage recenzia", false) {
                confirm("Retragi recenzia?", latest.getString("title"), "Retrage") {
                    saveOperation("$endpoint/withdraw", JSONObject(), review.planVersion()) { back() }
                }
            }
            button("Verifică din nou", false) { reviewDetail(id, back) }
        }
    }
}

private fun PlanSession.canThankByEmail() = can("campaign.write") && can("campaign.read") && can("invitation.read")

private fun PlanSession.thanks() {
    val programs = can("announcement.read") && can("wedding_day.read")
    load({ base ->
        if (programs) (fetch(base + DAY_PLANS) as JSONObject).planItems()
            .filter { it.planString("workspaceId") == workspaceId } else emptyList()
    }) { plans ->
        with(flow) {
            sectionPage("Mulțumiri", { closing() })
            if (programs) text("Alege programul",true)
            if (programs && plans.isEmpty()) text("Nu ai încă un program pentru acest eveniment.")
            plans.forEach { plan ->
                card(plan.getString("name"), plan.stateLabel()) { thanksHistory(plan.planId()) }
            }
            if (canThankByEmail()) {
                text("Prin email",true)
                text("Alege un grup dintre destinatarii invitației publicate. Verifică adresa disponibilă înainte de trimitere.")
                button("Pregătește un email",false) { thanksGroup(null) }
            }
        }
    }
}

private fun PlanSession.thanksGroup(plan: String?, query: String = "", cursor: String? = null) {
    readOperation("/households?search=" + Uri.encode(query) + (cursor?.let { "&cursor=" + Uri.encode(it) } ?: "")) { result ->
        with(flow) {
            page("Alege grupul", { if (plan != null) thanksHistory(plan) else thanks() })
            val field = input("Caută grup", query)
            button("Caută", false) { thanksGroup(plan, field.clean()) }
            if (result.planItems().isEmpty()) text("Nu am găsit niciun grup.")
            result.planItems().forEach { group ->
                card(group.getString("name"), "Persoane · ${group.getInt("guestsCount")}") {
                    if (plan == null) thanksEmail(group) { thanksGroup(null,query,cursor) }
                    else thanksEditor(plan, group.planId()) { thanksGroup(plan, query, cursor) }
                }
            }
            result.planString("nextCursor")?.let { button("Următoarele", false) { thanksGroup(plan, query, it) } }
        }
    }
}

// The workspace list can still contain the role defaults after an individual permission is removed.
internal fun SarbatoApi.archiveSession(session: PlanSession, base: String, ownerOnly: Boolean = false): PlanSession {
    val context = fetch("$base/bootstrap") as JSONObject
    val current = context.getJSONObject("workspace")
    val member = context.getJSONObject("membership")
    val role = member.planString("roleTemplate")
    val status = current.planString("status")
    if (current.planString("id") != session.workspaceId || role != session.flow.event.role ||
        status != session.flow.event.status || status != "active" ||
        ownerOnly && role != "couple_owner") throw ApiError("", 403)
    val grants = member.getJSONArray("capabilities")
    return PlanSession(session.flow, session.workspaceId, session.zone, session.eventDate,
        List(grants.length(), grants::getString).toSet(), true, session.workspaceCurrency)
        .also { it.directFromMore = session.directFromMore }
}

private fun PlanSession.archive() {
    load({ archiveSession(this@archive, it) }) { it.archiveMenu() }
}

private fun PlanSession.archiveMenu() {
    with(flow) {
        sectionPage("Arhivă", { closing() })
        closingBanner(archive = true)
        text("Exportul nu șterge date și nu schimbă starea evenimentului.")
        if (can("guest_moment.read")) linkRow("Album foto", R.drawable.studio_photo) { moments() }
        if (can("invitation.read")) linkRow("Invitația", R.drawable.mail, "Opțional") { studio() }
        if (can("contract.read")) linkRow("Contracte", R.drawable.document_folder) { contracts() }
        if (can("budget.read")) linkRow("Buget final", R.drawable.workspace_budget) { budget() }
        peopleStretch()
        if (can("document.read")) button(if (can("document.download")) "Descarcă documente" else "Documente", false) { documents() }
        if (event.role == "couple_owner") button("Copie a datelor", false) { dataRequests() }
        button("Starea evenimentului", false) { archiveStatus { archive() } }
        if (can("wedding_day.read")) button("Exportă programul și rapoartele") { reports() }
    }
}

private fun SarbatoApi.workspaceExports(workspaceId: String) =
    (fetch("/me/data-subject-requests") as JSONObject).planItems().filter { it.exportFor("WORKSPACE", workspaceId) }

private fun PlanSession.dataRequests(notice: String? = null) {
    load({
        archiveSession(this@dataRequests, it, ownerOnly = true)
        workspaceExports(workspaceId)
    }) { rows ->
        with(flow) {
            page("Copie a datelor", { archive() }, event.title)
            notice?.let { text(it, true) }
            text("Copia include date despre cont și participarea la alte evenimente. Descărcarea ei nu este disponibilă în aplicație. Folosește rapoartele pentru program și prezență.")
            if (rows.isEmpty()) text("Nu există cereri de export pentru acest eveniment.")
            if (rows.none { it.openPrivacyRequest() }) button("Solicită o copie") {
                confirm("Înregistrezi cererea?", event.title, "Solicită") {
                    val payload = JSONObject()
                    val user = access.identity.userId
                    val intent = EventEntryIntent(activity, user, path("/data-exports"), payload)
                    load(submitExport@ { base ->
                        archiveSession(this@dataRequests, base, ownerOnly = true)
                        if (workspaceExports(workspaceId).any { it.openPrivacyRequest() }) return@submitExport false
                        val row = fetch("$base/data-exports", "POST", payload, key = intent.key()) as JSONObject
                        require(row.exportFor("WORKSPACE", workspaceId) && row.planString("requesterUserId") == user)
                        true
                    }) { submitted ->
                        intent.complete()
                        dataRequests(if (submitted) "Cererea de export a fost înregistrată." else "Există deja o cerere în curs.")
                    }
                }
            }
            button("Verifică starea", false) { dataRequests() }
            rows.forEach { accountRequest(it, "Cerere de export") }
        }
    }
}

internal fun PlanSession.reports() {
    val attendance = can("check_in.read")
    load({ (fetch(it + DAY_PLANS) as JSONObject).planItems() to if (attendance)
        (fetch(it + SESSIONS) as JSONObject).planItems() else emptyList() }) { (plans, sessions) ->
        with(flow) {
            page("Rapoarte", { archive() }, event.title)
            text("Salvează rapoartele cu date personale într-un loc sigur.")
            val format = options("Format", mapOf("xlsx" to "Excel", "csv" to "CSV"))
            plans.filter { it.planString("workspaceId") == workspaceId }.forEach { plan ->
                text(plan.getString("name"), true)
                reportActions(plan, format, session = false)
            }
            sessions.filter { it.planString("workspaceId") == workspaceId }.forEach { row ->
                text(row.getString("name"), true)
                reportActions(row, format, session = true)
            }
            if (plans.isEmpty() && sessions.isEmpty()) text("Niciun program sau sesiune de exportat.")
        }
    }
}

// Only single-household drafts whose sole destination is the guest companion
// belong here. Never turn a different audience or delivery channel into a thank-you.
internal fun JSONObject.thanksRecipient(): String? {
    if (planString("title") != "Mulțumiri") return null
    val channels = optJSONArray("channels") ?: return null
    if (channels.length() != 1 || channels.optString(0) != "GUEST_COMPANION") return null
    val audience = planItems("audiences").singleOrNull() ?: return null
    if (audience.optString("type") != "HOUSEHOLDS") return null
    val ids = audience.optJSONObject("selector")?.optJSONArray("householdIds") ?: return null
    if (ids.length() != 1) return null
    return runCatching { java.util.UUID.fromString(ids.getString(0)).toString() }.getOrNull()
}

internal fun PlanSession.thanksHistory(plan: String) {
    readOperation("$DAY_PLANS/$plan/announcements") { response ->
        with(flow) {
            sectionPage("Mulțumiri", { thanks() })
            val rows = response.planItems().filter { it.planString("workspaceId") == workspaceId &&
                it.planString("planId") == plan && it.thanksRecipient() != null }
            if (can("announcement.write")) button("Pregătește mulțumirile") { thanksGroup(plan) }
            if (rows.isEmpty()) text("Nu ai mesaje de mulțumire pentru acest program.")
            rows.forEach { row ->
                card(row.stateLabel(), "${date(row.planAt("createdAt"))}\n${row.getString("body").take(150)}") {
                    thanksDetail(plan, row.planId())
                }
            }
            button("Reîncarcă", false) { thanksHistory(plan) }
        }
    }
}

private fun JSONObject.activeRecipients() = planItems("guests").filter {
    it.state() == "ACTIVE" && it.planString("workspaceId") == planId("workspaceId") &&
        it.planString("householdId") == planId()
}.associate { it.planId() to it.planVersion() }

internal fun PlanSession.thanksDetail(plan: String, id: String) {
    load({ base ->
        val message = (fetch("$base$DAY_PLANS/$plan/announcements") as JSONObject).planItems()
            .single { it.planId() == id && it.planString("workspaceId") == workspaceId && it.planString("planId") == plan }
        val household = requireNotNull(message.thanksRecipient())
        val group = try {
            fetch("$base/households/$household") as JSONObject
        } catch (e: ApiError) {
            if (e.status != 404) throw e
            null
        }
        if (group != null) require(group.planId() == household && group.planId("workspaceId") == workspaceId)
        message to group
    }) { (row, household) ->
        with(flow) {
            val group = household?.getString("name") ?: "Grup indisponibil"
            sectionPage("Mulțumiri", { thanksHistory(plan) })
            add(ui.text(group,42,780,true).apply { gravity = android.view.Gravity.START })
            text(row.stateLabel(), true)
            val route = "/event-day/announcements/$id"
            val original = row.getString("body")
            thanksCard(original)
            text("Publicul este limitat la grupul ales, cu participare confirmată și acces valabil în aplicația participanților.")
            val delivery = row.getJSONObject("delivery")
            if (can("announcement.publish") && row.state() in setOf("PUBLISHED","SCHEDULED","DRAFT")) {
                val published = row.state() == "PUBLISHED"
                button(if (published) "Retrage mesajul" else "Anulează mesajul",false) {
                    val notice = if (published) "Mesajul poate fi deja citit." else "Mesajul nu va mai putea fi publicat."
                    confirm("Anulezi mesajul?", "$group\n$notice", "Confirmă") {
                        saveOperation("$route/cancel",JSONObject(),row.planVersion()) { thanksDetail(plan,id) }
                    }
                }
            }
            if (row.state() != "DRAFT") {
                row.planAt("publishedAt")?.let { text("Publicat · " + date(it)) }
                row.planAt("cancelledAt")?.let { text("Anulat · " + date(it)) }
                row.planAt("expiresAt")?.let { text("Expirare · " + date(it)) }
                text("Livrări înregistrate · ${delivery.optInt("total")}   Eșuate · ${delivery.optInt("failed")}")
                if (row.state() == "PUBLISHED" && delivery.optInt("total") == 0)
                    text("Nu a fost înregistrată nicio livrare. Verifică participarea și accesul grupului.")
                button("Verifică starea", false) { thanksDetail(plan, id) }
                return@with
            }
            text("Mesajul este salvat în ciornă. Nu a fost publicat.")
            if (household == null || !household.isNull("deletedAt") || household.optInt("guestsCount") < 1) {
                text("Grupul nu mai are persoane active. Verifică lista participanților.")
                button("Verifică starea", false) { thanksDetail(plan,id) }
                return@with
            }
            if (can("announcement.write")) button("Modifică mesajul", false) {
                thanksEditor(plan,household.planId(),row) { thanksDetail(plan,id) }
            }
            val expiry = row.planAt("expiresAt")
            expiry?.let { text("Expirare · " + date(it)) }
            if (expiry != null && !expiry.isAfter(java.time.Instant.now())) {
                text("Termenul de afișare a trecut. Mesajul nu mai poate fi publicat cu acest termen.")
                if (can("announcement.write")) button("Elimină termenul",false) {
                    confirm("Elimini termenul de afișare?", "Mesajul rămâne în ciornă, fără dată de expirare.", "Elimină") {
                        saveOperation(route,body("expiresAt" to JSONObject.NULL),row.planVersion(),false,"PATCH") {
                            thanksDetail(plan,id)
                        }
                    }
                }
            } else if (can("announcement.publish")) button("Publică mesajul") {
                val recipients = household.activeRecipients()
                if (recipients.size != household.getInt("guestsCount")) return@button message("Verifică din nou componența grupului.")
                val members = household.planItems("guests").filter { it.planId() in recipients }.joinToString(", ") { it.personName() }
                confirm("Publici pentru $group?", "$original\n\nPersoane active în grup · $members\nDacă cel puțin o persoană a confirmat participarea, oricine are acces valabil la acest grup va putea vedea mesajul.", "Publică") {
                    readOperation("/households/${household.planId()}") { fresh ->
                        if (fresh.planString("workspaceId") != workspaceId || fresh.planId() != household.planId() ||
                            !fresh.isNull("deletedAt") || fresh.planVersion() != household.planVersion() ||
                            fresh.activeRecipients() != recipients || fresh.optInt("guestsCount") != recipients.size ||
                            expiry?.isAfter(java.time.Instant.now()) == false) {
                            message("Grupul sau termenul s-a schimbat. Verifică din nou mesajul.")
                            return@readOperation
                        }
                        saveOperation("$route/publish", JSONObject(), row.planVersion()) { thanksDetail(plan, id) }
                    }
                }
            }
            button("Verifică starea", false) { thanksDetail(plan,id) }
        }
    }
}
