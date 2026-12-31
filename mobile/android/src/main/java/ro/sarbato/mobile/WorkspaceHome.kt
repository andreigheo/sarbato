package ro.sarbato.mobile

import android.graphics.Color
import android.graphics.drawable.InsetDrawable
import android.graphics.drawable.LayerDrawable
import android.graphics.drawable.StateListDrawable
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ProgressBar
import android.widget.LinearLayout
import org.json.JSONObject
import java.time.LocalDate

private data class HomeSummary(val overview: JSONObject?, val draft: JSONObject?,
    val applied: Boolean, val invitation: JSONObject?, val venue: Boolean, val zone: java.time.ZoneId?,
    val calendar: List<JSONObject>)

private fun WorkspaceFlow.venueShortcut(title: String, reason: String, open: () -> Unit) {
    val row = LinearLayout(activity).apply {
        gravity = android.view.Gravity.CENTER_VERTICAL
        setPadding(0, 0, 0, ui.gap(18))
    }
    val details = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(ui.action(title, false, click = open).apply {
            ui.style(this, 40, 740, true, PLUM)
            isSingleLine = false
            background = null
            gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            minimumHeight = ui.minTouch
            minHeight = ui.minTouch
        }, -1, -2)
        if (reason.isNotBlank()) addView(ui.text(reason, 20, explicitColor = ui.directoryMuted).apply {
            gravity = android.view.Gravity.START
            setPadding(0, ui.gap(6), 0, 0)
        }, -1, -2)
        addView(ui.action("Vezi locații") { venueSearch() }.apply {
            minWidth = maxOf(ui.gap(280), ui.minTouch)
            setPadding(ui.gap(12), ui.gap(8), ui.gap(12), ui.gap(8))
        }, LinearLayout.LayoutParams(-2, -2).apply { topMargin = ui.gap(12) })
    }
    row.addView(details, LinearLayout.LayoutParams(0, -2, 1f))
    // Preserve the text column first. The photo is decorative and never a vendor result.
    val side = minOf(ui.gap(280), (ui.px(444) - ui.gap(16)) / 2,
        ui.px(428) - 3 * ui.minTouch - ui.px(10))
    if (activity.resources.configuration.fontScale <= 1.15f && side >= ui.gap(180)) {
        row.addView(ui.art(R.drawable.setup_style_garden).apply {
            scaleType = android.widget.ImageView.ScaleType.CENTER_CROP
            background = ui.box(ui.paper, radius = 20)
            clipToOutline = true
        }, LinearLayout.LayoutParams(side, side).apply { marginStart = ui.gap(16) })
    }
    add(row, 12)
    directoryDivider()
}

private fun WorkspaceFlow.homeSummaryRow(label: String, detail: String, top: Int) {
    val row = LinearLayout(activity).apply {
        gravity = android.view.Gravity.CENTER_VERTICAL
        addView(ui.text(label, 22, 690, explicitColor = ui.directoryMuted).apply {
            letterSpacing = .06f
            isAccessibilityHeading = true
        }, -2, -2)
        addView(ui.text(detail, 20, 500).apply {
            gravity = android.view.Gravity.END
            setPadding(ui.gap(12), 0, 0, 0)
        }, LinearLayout.LayoutParams(0, -2, 1f))
    }
    add(row, top)
}

private fun WorkspaceFlow.homeWeekTask(label: String, day: String, deadline: String, last: Boolean,
    toggle: () -> Unit, calendar: (() -> Unit)?, open: () -> Unit) {
    val row = LinearLayout(activity).apply { gravity = android.view.Gravity.CENTER_VERTICAL }
    val circle = android.graphics.drawable.GradientDrawable().apply {
        shape = android.graphics.drawable.GradientDrawable.OVAL
        setStroke(maxOf(1, ui.px(2)), ui.directoryMuted)
    }
    row.addView(android.widget.ImageButton(activity).apply {
        background = android.graphics.drawable.InsetDrawable(circle, (ui.minTouch - ui.iconPx(38)) / 2)
        contentDescription = "Finalizează · $label"
        setOnClickListener { toggle() }
    }, ui.minTouch, ui.minTouch)
    val details = LinearLayout(activity).apply {
        minimumHeight = ui.controlHeight(72)
        gravity = android.view.Gravity.CENTER_VERTICAL
        setPadding(ui.px(6), ui.gap(9), 0, ui.gap(9))
        addView(ui.text(label, 25, 610).apply {
            gravity = android.view.Gravity.START
        }, LinearLayout.LayoutParams(0, -2, 1f))
        isFocusable = true
        setOnClickListener { open() }
    }
    row.addView(details, LinearLayout.LayoutParams(0, -2, 1f))
    val time = deadline.substringAfterLast(" · ")
    val dateView = if (calendar == null) {
        ui.text(day, 22, 560, explicitColor = ui.directoryMuted).apply { contentDescription = deadline }
    } else {
        ui.action("$day · $time", primary = false, link = true, click = calendar).apply {
            minWidth = ui.minTouch
            minimumWidth = ui.minTouch
            contentDescription = "Calendar · $label · $deadline"
        }
    }
    row.addView(dateView.apply {
        gravity = Gravity.END or Gravity.CENTER_VERTICAL
        setPadding(ui.gap(10), 0, 0, 0)
    }, -2, -2)
    add(row, 0)
    // Inside the week, start the rule under the task title, clear of the check circle.
    if (last) directoryDivider()
    else ui.add(View(activity).apply {
        background = InsetDrawable(android.graphics.drawable.ColorDrawable(ui.directoryRule),
            ui.minTouch + ui.px(6), 0, ui.px(2), 0)
    }, ui.px(444), maxOf(1, ui.px(1)))
}

internal fun WorkspaceFlow.home() = renderHome(null)

// A keyboard anchor contains no view or draft data. PendingForm scopes it to this user and event.
internal data class SetupFocus(val step: Int, val key: SetupAction) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if ("workspace.update" !in flow.event.capabilities) return false
        flow.resumeReadOnReturn(this) { flow.renderHome(this) }
        return true
    }
}

internal enum class SetupAction { RESUME, PEOPLE, MODELS }

internal fun WorkspaceFlow.rememberSetupFocus(step: Int, anchors: Map<SetupAction, View>, focus: SetupFocus?) {
    for ((action, view) in anchors) {
        val primary = action == SetupAction.RESUME
        val outline = ui.box(Color.TRANSPARENT, radius = if (primary) 14 else 8).apply {
            setStroke((ui.minTouch / 24).coerceAtLeast(1), if (primary) ui.paper else ui.brandColor)
        }
        val ring = StateListDrawable().apply {
            addState(intArrayOf(android.R.attr.state_focused), InsetDrawable(outline, ui.minTouch / 16))
            addState(intArrayOf(), android.graphics.drawable.ColorDrawable(Color.TRANSPARENT))
        }
        view.foreground = view.foreground?.let { LayerDrawable(arrayOf(it, ring)) } ?: ring
    }
    saveForm = {
        if (activity.isChangingConfigurations) {
            anchors.entries.firstOrNull { it.value.hasFocus() }?.let { SetupFocus(step, it.key) }
        } else null
    }
    if (focus == null || focus.step != step) return
    val target = anchors[focus.key] ?: return
    target.post {
        if (target.isAttachedToWindow && target.isEnabled && !target.isInTouchMode && target.requestFocus()) {
            target.requestRectangleOnScreen(android.graphics.Rect(0, 0, target.width, target.height), true)
        }
    }
}

private fun WorkspaceFlow.renderHome(focus: SetupFocus?) {
    val permissions = event.capabilities
    val canSetup = event.status == "active" && "workspace.update" in permissions
    eventHeading(event.eventDate?.let { LocalDate.parse(it).planDate() } ?: "Data nu e stabilită")
    if ("planning.read" !in permissions && !canSetup) {
        homeLinks()
        return
    }
    request(call = {
        val overview = if ("planning.read" in permissions) fetch(path("/dashboard")) as JSONObject else null
        val draft = if (!canSetup) null else try {
            readSetup(path(""), event.id)
        } catch (error: ApiError) {
            // The one setup draft is private to its author, unlike the shared dashboard.
            // Only keep the dashboard after an independent check of the same active membership.
            val unavailable = (error.status == 409 && error.code == "VERSION_CONFLICT") ||
                (error.status == 500 && error.code == "INTERNAL_ERROR")
            if (overview == null || !unavailable) throw error
            val current = WorkspaceSummary.parseList(fetch("/workspaces") as org.json.JSONArray)
                .singleOrNull { it.id == event.id }
            if (current == null || current.status != "active" || current.role != event.role ||
                current.capabilities != permissions) throw ApiError("", 403)
            null
        }
        val applied = if (draft != null && draft.optString("status") == "ready" &&
            event.eventType == "wedding" && overview != null) {
            try {
                setupProposal(event.id, draft.planId(), draft.planVersion())?.getString("status") == "applied"
            } catch (error: ApiError) {
                if (error.status in setOf(401, 402, 403, 423)) throw error
                false
            } catch (_: java.io.IOException) { false }
        } else false
        val suggestion = overview?.optJSONObject("nextBestAction")?.planString("type")
        val invitation = if (suggestion == "invitation.publish" && "invitation.write" in permissions &&
            "invitation.read" in permissions && event.status == "active") {
            try {
                (fetch(path("/invitation-site")) as? JSONObject)?.takeIf {
                    it.planString("workspaceId") == event.id && it.optString("status") == "draft" &&
                        it.optJSONObject("draft") != null
                }
            } catch (error: ApiError) {
                if (error.status in setOf(401, 402, 403, 423)) throw error
                null
            } catch (_: java.io.IOException) { null }
        } else null
        val action = overview?.optJSONObject("nextBestAction")
        val id = action?.planString("taskId")
        val venue = if (applied && suggestion == "task" && id != null &&
            "task.read" in permissions && "marketplace.read" in permissions) {
            val row = overview.planItems("urgentTasks").firstOrNull {
                it.planString("id") == id && it.planString("category") != null
            } ?: try {
                fetch(path("/tasks/$id")) as? JSONObject
            } catch (error: ApiError) {
                if (error.status in setOf(401, 402, 403, 423)) throw error
                null
            } catch (_: java.io.IOException) { null }
            row != null && row.planString("id") == id && row.planString("title") == action.planString("title") &&
                row.planString("category") == "venue"
        } else false
        val upcoming = overview?.planItems("upcomingDates").orEmpty().filter {
            calendarSourceAllowed(it, permissions::contains)
        }
        var calendar = emptyList<JSONObject>()
        val zone = if (upcoming.isNotEmpty() || "task.read" in permissions && overview?.planItems("urgentTasks")?.any {
                it.planString("id") != id && it.planString("dueAt") != null
            } == true) {
            try {
                val bootstrap = fetch(path("/bootstrap")) as JSONObject
                val workspace = bootstrap.getJSONObject("workspace")
                val membership = bootstrap.getJSONObject("membership")
                val grants = membership.getJSONArray("capabilities")
                val current = List(grants.length(), grants::getString).toSet()
                if (workspace.planString("id") != event.id || workspace.planString("status") != event.status ||
                    membership.planString("roleTemplate") != event.role || current != permissions) throw ApiError("", 403)
                calendar = upcoming
                java.time.ZoneId.of(workspace.getString("timezone"))
            } catch (error: ApiError) {
                if (error.status in setOf(401, 402, 403, 423)) throw error
                null
            } catch (_: java.io.IOException) { null }
              catch (_: java.time.DateTimeException) { null }
        } else null
        HomeSummary(overview, draft, applied, invitation, venue, zone, calendar)
    }, failure = { error ->
        if (error is ApiError && error.status in setOf(401, 403)) restricted()
        else if (error is ApiError && error.status in setOf(402, 423)) refreshEvents()
        else {
            text("Nu am putut încărca sumarul evenimentului.")
            button("Încearcă din nou") { home() }
            homeLinks()
        }
    }) { (overview, draft, applied, invitation, venue, zone, calendar) ->
        val action = overview?.optJSONObject("nextBestAction")
        val plan = overview?.optJSONObject("planning")
        val taskId = action?.planString("taskId")
        val urgent = plan != null && plan.optInt("overdueTasks") > 0
        fun nextAction() {
            if (action == null) return
            // The dashboard proposes publication even when the organizer never chose invitations.
            if (action.optString("type") == "invitation.publish") {
                if (invitation != null) invitationShortcut(invitation.getJSONObject("draft"))
                return
            }
            if (action.optString("type") in setOf("guest.contacts","campaign.send","rsvp.reminder","rsvp.deadline") &&
                (overview.optJSONObject("guestCrm")?.optInt("invited") ?: 0) == 0) return
            val open: () -> Unit = when {
                taskId != null && "task.read" in permissions -> ({ task(taskId) })
                action.optString("type") == "milestone" && "timeline.read" in permissions -> ({ plan() })
                action.optString("type") == "critical_risk" && "risk.read" in permissions -> ({ planning { risks() } })
                else -> destination(action.planString("href")) ?: return
            }
            if (applied) add(ui.text("URMĂTORUL PAS", 22, 700, explicitColor = ui.directoryMuted).apply {
                gravity = android.view.Gravity.START
                isAccessibilityHeading = true
                letterSpacing = .09f
            }, 24)
            else text("URMĂTORUL PAS", true)
            val reason = when (val value = action.optString("reason")) {
                "Task urgent întârziat" -> "Sarcină urgentă cu termen depășit"
                "Task important întârziat" -> "Sarcină importantă cu termen depășit"
                "Task blocat care oprește alte activități" -> "Această sarcină blochează alte activități"
                "Task urgent cu termen apropiat" -> "Sarcină urgentă cu termen apropiat"
                "Task important cu termen apropiat" -> "Sarcină importantă cu termen apropiat"
                "Primul task disponibil din faza curentă" -> "Prima sarcină disponibilă din etapa curentă"
                "Milestone apropiat cu sarcini incomplete" -> "Se apropie termenul unei etape cu sarcini nefinalizate"
                else -> value
            }
            if (venue) venueShortcut(action.getString("title"), reason, open)
            else card(action.getString("title"), reason, open)
        }
        val deferProposal = invitation != null && draft?.planString("status") == "ready" && !applied
        if (urgent && !applied) nextAction()
        if (applied) {
            directoryDivider()
            val label = ui.text("✓  Plan aplicat", 22, 680, explicitColor = if (ui.dark)
                0xffc7efce.toInt() else 0xff214b2e.toInt()).apply {
                background = ui.box(if (ui.dark) 0xff24432e.toInt() else 0xffe6f0e2.toInt(), radius = 20)
                setPadding(ui.gap(20), ui.gap(10), ui.gap(20), ui.gap(10))
                contentDescription = "Plan aplicat"
            }
            // Keep the badge on the same content rail when width is capped in landscape.
            add(LinearLayout(activity).apply {
                setPadding(0, 0, 0, ui.gap(14))
                addView(label, -2, -2)
            }, 16)
            directoryDivider()
        } else if (draft != null && !deferProposal) onboardingResume(draft, focus)
        if (!urgent || applied) nextAction()
        val displayedDeadlines = mutableSetOf<JSONObject>()
        fun openCalendar(entry: JSONObject) {
            val instant = entry.planAt("startAt") ?: return
            planning {
                if (calendarSourceAllowed(entry, this::can)) {
                    agenda(instant.atZone(this.zone).toLocalDate(), false) { flow.home() }
                } else {
                    flow.home()
                    flow.message("Nu mai ai acces la această activitate.")
                }
            }
        }
        val emptyPlan = plan?.optInt("totalTasks") == 0 && !applied && invitation == null &&
            calendar.isEmpty() && event.eventType != "wedding"
        val shortDraft = event.eventType == "wedding" && draft?.optString("status") == "draft" &&
            plan?.optInt("totalTasks") == 0 && calendar.isEmpty() && invitation == null &&
            activity.resources.configuration.fontScale <= 1.15f
        if (emptyPlan) peopleStretch(.16f)
        if (plan != null) {
            val total = plan.optInt("totalTasks")
            val done = plan.optInt("completedTasks")
            val compactSummary = (invitation != null || applied) && total > 0 &&
                activity.resources.configuration.fontScale <= 1.15f
            val progressLabel = "$done din $total sarcini finalizate"
            if (shortDraft) homeSummaryRow("PLANUL TĂU", "Nu ai încă sarcini.", 16)
            else if (compactSummary) homeSummaryRow("PLANUL TĂU", progressLabel, 16)
            else text("PLANUL TĂU", true)
            if (total == 0) {
                if (!shortDraft) text("Nu ai încă sarcini. Poți începe cu prima activitate din plan.")
            } else {
                if (!compactSummary) text(progressLabel)
                val compactProgress = compactSummary && invitation != null
                val progressBar = if (compactProgress) onboardingBar()
                    else ProgressBar(activity, null, android.R.attr.progressBarStyleHorizontal)
                progressBar.progress = plan.optInt("progressPercent").coerceIn(0, 100)
                progressBar.progressTintList = android.content.res.ColorStateList.valueOf(ui.brandColor)
                if (compactProgress) {
                    progressBar.progressBackgroundTintList = android.content.res.ColorStateList.valueOf(ui.directoryRule)
                    ui.add(progressBar, ui.px(440), maxOf(1, ui.gap(5)), ui.gap(6))
                } else add(progressBar, if (compactSummary) 3 else 14)
                val due = plan.optInt("dueThisWeek")
                val dueLabel = if (due == 1) "Următoarele 7 zile · o sarcină" else "Următoarele 7 zile · $due sarcini"
                val late = plan.optInt("overdueTasks")
                val otherUrgent = if ("task.read" in permissions)
                    overview.planItems("urgentTasks").filter { it.planString("id") != taskId }.take(4)
                else emptyList()
                val compactWeek = compactSummary && invitation != null && late == 0 && otherUrgent.isNotEmpty()
                if (compactWeek) homeSummaryRow("De urmărit", dueLabel, 12)
                else text(dueLabel)
                if (late > 0) text(if (late == 1) "O sarcină cu termen depășit" else "$late sarcini cu termen depășit")
                if (otherUrgent.isNotEmpty()) {
                    if (!compactWeek) text("De urmărit", true)
                    val today = zone?.let { LocalDate.now(it) }
                    otherUrgent.forEachIndexed { index, task ->
                        val toggle: (() -> Unit)? = if ("task.write" in permissions && event.status == "active" &&
                            task.getString("status") in setOf("not_started","in_progress","waiting")) ({
                            planning {
                                if (requireAccess("task.write")) transition(task, "COMPLETE", { flow.home() })
                            }
                        }) else null
                        val deadline = task.planAt("dueAt")
                        val date = when {
                            deadline == null -> "Fără termen"
                            zone == null -> null
                            else -> deadline.atZone(zone).format(java.time.format.DateTimeFormatter.ofPattern(
                                "d MMM yyyy · HH:mm", planRo))
                        }
                        val day = if (deadline != null && zone != null) deadline.atZone(zone).toLocalDate() else null
                        if (compactWeek && toggle != null && day != null && today != null && date != null &&
                            day in today..today.plusDays(6) && task.planString("blockedReason") == null &&
                            task.planString("assigneeName") == null) {
                            // Keep the calendar action on the matching task instead of showing the deadline twice.
                            val entry = calendar.firstOrNull {
                                it.planString("sourceType") == "task_due" && it.planString("sourceId") == task.planId() &&
                                    it.planAt("startAt") == deadline
                            }
                            val calendarAction = entry?.also { displayedDeadlines.add(it) }
                                ?.let { row -> { openCalendar(row) } }
                            homeWeekTask(task.getString("title"), day.planDate("EEE").trimEnd('.'), date,
                                index == otherUrgent.lastIndex, toggle, calendarAction) {
                                task(task.planId())
                            }
                        } else {
                            taskLine(task.getString("title"), listOfNotNull(date, task.planString("blockedReason"),
                                task.planString("assigneeName")).joinToString(" · "), task.getString("status"),
                                task.planString("assigneeName"),toggle) { task(task.planId()) }
                        }
                    }
                }
            }
        }
        if (overview != null && "guest.read" in permissions) {
            val count = overview.getJSONObject("guestCrm").getInt("activeGuests")
            if (count > 0 || invitation != null) linkRow(if (event.eventType in setOf("wedding","baptism")) "Lista de invitați"
                else "Lista de participanți", R.drawable.workspace_people,
                when (count) {
                    0 -> "Lista este goală"
                    1 -> "O persoană"
                    else -> "$count persoane"
                }) { people() }.apply {
                    if (invitation != null && activity.resources.configuration.fontScale <= 1.15f) {
                        // Align the people icon with the task circles, keeping the full row tappable.
                        setPaddingRelative((ui.minTouch - ui.iconPx(34)) / 2, paddingTop, paddingEnd, paddingBottom)
                    }
                }
        }
        if (deferProposal) onboardingResume(draft)
        if (canSetup && draft == null) text("Configurarea nu este disponibilă momentan.")
        val otherDates = calendar.filterNot { it in displayedDeadlines }.take(3)
        if (zone != null && otherDates.isNotEmpty()) {
            text("ÎN CALENDAR",true)
            otherDates.forEach { item ->
                val instant = item.planAt("startAt") ?: return@forEach
                val start = instant.atZone(zone)
                val date = start.toLocalDate().planDate()
                card(item.getString("title"), if (item.optBoolean("allDay")) date else "$date · ${start.toLocalTime().withSecond(0).withNano(0)}") {
                    openCalendar(item)
                }
            }
        }
        homeLinks(emptyPlan, shortDraft)
    }
}

private fun WorkspaceFlow.homeLinks(emptyPlan: Boolean = false, shortDraft: Boolean = false) {
    val tabs = eventTabs()
    val grants = event.capabilities
    if ("task.write" in grants && event.status == "active") {
        val create = planButton("Adaugă o sarcină") { newTask() }
        if (emptyPlan) showAddIcon(create)
    }
    if (emptyPlan) peopleStretch(.21f)
    // Keep room for the event switcher above the tabs without shrinking any touch target.
    if (!shortDraft) add(ui.text("ORGANIZARE", 22, 680).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, 12)
    if ("timeline.read" in grants) card("Etapele planului", "Repere și progres") { plan() }.apply {
        gravity = Gravity.CENTER_VERTICAL
        setPadding(ui.gap(16), ui.gap(8), ui.gap(16), ui.gap(8))
    }
    val shortcuts = buildList<Pair<String, () -> Unit>> {
        if ("task.read" in grants) add("Sarcini" to { tasks() })
        if ("calendar.read" in grants) {
            add("Calendar" to { calendar() })
            add("Programul zilei" to { timeline() })
        }
    }
    homeShortcuts(shortcuts)
    if (!tabs && "guest.read" in grants) card(if (event.eventType in setOf("wedding", "baptism")) "Invitați" else "Participanți") { people() }
    if (!tabs && "budget.read" in grants) card("Buget") { budget() }
    if (!tabs) planButton("Mai mult", false) { more() }
    if (emptyPlan) peopleStretch(.63f)
    planButton("Schimbă evenimentul", false) { refreshEvents() }
}

private fun WorkspaceFlow.homeShortcuts(actions: List<Pair<String, () -> Unit>>) {
    if (actions.isEmpty()) return
    // Measure real labels with Android font scaling. Keep the whole row stacked if any label would wrap.
    val gap = ui.gap(10)
    val buttons = actions.map { (label, open) ->
        planAction(label, false, open).apply {
            minWidth = ui.minTouch
            minimumWidth = ui.minTouch
            measure(View.MeasureSpec.UNSPECIFIED, View.MeasureSpec.UNSPECIFIED)
        }
    }
    if (buttons.size == 1 || buttons.sumOf { it.measuredWidth } + gap * (buttons.size - 1) > ui.px(444)) {
        actions.forEach { (label, open) -> card(label, click = open) }
        return
    }
    val row = LinearLayout(activity)
    buttons.forEachIndexed { index, button ->
        row.addView(button, LinearLayout.LayoutParams(-2, -2, 1f).apply {
            if (index > 0) marginStart = gap
        })
    }
    add(row, 10)
}

/** Server actions are suggestions. Only route inside the current verified membership. */
internal fun WorkspaceFlow.destination(value: String?): (() -> Unit)? {
    if (value == null || !value.startsWith('/') || value.startsWith("//")) return null
    val uri = android.net.Uri.parse(value)
    val grants = event.capabilities
    if (uri.getQueryParameter("workspaceId")?.let { it != event.id } == true) return null
    fun id(key: String) = uri.getQueryParameter(key)?.let { runCatching { java.util.UUID.fromString(it).toString() }.getOrNull() }
    fun allow(grant: String, open: () -> Unit) = open.takeIf { grant in grants }
    if (uri.pathSegments.size == 2 && uri.pathSegments.first() == "contingency-plans") {
        val planId = runCatching { java.util.UUID.fromString(uri.lastPathSegment).toString() }.getOrNull() ?: return null
        return allow("contingency.read") { planning { reserve(planId) } }
    }
    return when (uri.path) {
        "/seating" -> allow("seating.read") { id("plan")?.let { tables(it) } ?: peopleTables() }
        "/transport" -> allow("transport.read") { id("plan")?.let { transport(it) } ?: transportPlans() }
        "/accommodation" -> allow("accommodation.read") { id("stay")?.let { stay(it) } ?: accommodation() }
        "/automations" -> allow("automation.read") { planning { rules() } }
        "/reviews" -> allow("review.read") {
            val reviewId = id("review")
            planning { if (reviewId == null) reviews() else reviewDetail(reviewId) }
        }
        "/event-day" -> {
            val incident = id("incident")
            if (incident == null) allow("wedding_day.read") { planning { coordination() } }
            else allow("incident.read") { notificationIncident(incident) }
        }
        "/plan", "/tasks" -> allow("task.read") { id("task")?.let { task(it) } ?: tasks() }
        "/timeline" -> allow("timeline.read") { plan() }
        "/calendar" -> allow("calendar.read") { calendar() }
        "/guests" -> allow("guest.read") { id("guest")?.let { participant(it) } ?: people() }
        "/onboarding" -> allow("workspace.update") { onboarding() }
        "/team" -> allow("team.read") { team() }
        "/invitations/editor" -> allow("invitation.read") { studio() }
        "/invitations" -> allow("invitation.read") { distribution() }
        "/rsvp" -> allow("rsvp.read") { peopleReplies() }
        "/menus" -> allow("menu.read") { logisticsMenus() }
        "/vendors" -> allow("marketplace.read") { vendors() }
        "/risks" -> allow("risk.read") { planning { risks() } }
        "/budget", "/payments" -> allow("budget.read") { budget() }
        "/documents" -> allow("document.read") { id("document")?.let { documentDetail(it) } ?: documents() }
        "/contracts" -> allow("contract.read") { id("contract")?.let { budgetContract(it) } ?: contracts() }
        "/wedding-day" -> allow("wedding_day.read") { planning { coordination() } }
        else -> null
    }
}

private fun WorkspaceFlow.invitationShortcut(snapshot: JSONObject) {
    directoryDivider()
    add(ui.text("URMĂTORUL PAS", 22, 700, explicitColor = ui.directoryMuted).apply {
        gravity = android.view.Gravity.START
        isAccessibilityHeading = true
        letterSpacing = .09f
    }, 24)
    val line = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        setPadding(0, 0, 0, ui.gap(20))
    }
    val column = ui.px(444) / 2
    val edit = ui.action("Continuă editarea") { studio() }.apply {
        ui.style(this, 23, 620, false, PAPER)
        minWidth = maxOf(minOf(ui.gap(if (ui.dark) 246 else 276), column), ui.minTouch)
        if (ui.dark) {
            val inset = (ui.minTouch - ui.gap(64)).coerceAtLeast(0) / 2
            background = android.graphics.drawable.InsetDrawable(background, 0, inset, 0, inset)
        }
        setPadding(ui.gap(12), ui.gap(8), ui.gap(12), ui.gap(8))
    }
    // Keep the action aligned with the title when the cover shrinks. Text gets priority.
    val labelWidth = edit.paint.measureText(edit.text.toString()) + edit.paddingLeft + edit.paddingRight
    val withCover = activity.resources.configuration.fontScale <= 1.15f && labelWidth <= column
    val arrowSize = ui.iconPx(32)
    if (labelWidth + arrowSize + ui.gap(10) <= (if (withCover) column else ui.px(444))) {
        val arrow = android.graphics.drawable.RotateDrawable().apply {
            drawable = requireNotNull(activity.getDrawable(R.drawable.back)).mutate().apply { setTint(ui.paper) }
            fromDegrees = 180f
            toDegrees = 180f
            level = 10000
            setBounds(0, 0, arrowSize, arrowSize)
        }
        edit.setCompoundDrawablesRelative(null, null, arrow, null)
        edit.compoundDrawablePadding = ui.gap(10)
    }
    val info = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(ui.text("Invitația ta", if (ui.dark) 48 else 53, 780, true).apply {
            gravity = Gravity.START
            if (ui.dark) setTextColor(ui.ink)
        })
        addView(edit, LinearLayout.LayoutParams(-2, -2).apply { topMargin = ui.gap(24) })
    }
    line.addView(info, LinearLayout.LayoutParams(0, -2, 1f))
    if (withCover) {
        line.addView(FrameLayout(activity).apply {
            addView(invitationCover(snapshot), FrameLayout.LayoutParams(ui.gap(192), ui.gap(231), Gravity.CENTER))
        }, LinearLayout.LayoutParams(0, -2, 1f))
    }
    add(line, 18)
    directoryDivider()
}

private fun WorkspaceFlow.invitationCover(snapshot: JSONObject): View {
    val settings = snapshot.getJSONObject("settings")
    val template = settings.optString("template")
    val opening = settings.optJSONObject("experience")
    val envelope = opening?.optBoolean("enabled") == true && opening.planString("coverMediaId") == null &&
        (opening.planString("opening") in setOf("matched", "model") ||
            opening.planString("opening") == null && opening.planString("style") == "envelope")
    val graphic = ui.coverOrnament(template,settings) ?: when {
        template == "nocturne" -> StationeryImage(activity, template, 2, 0, true)
        ui.stationery(settings) == null -> android.view.View(activity)
        envelope -> StationeryImage(activity, template, 0, snapshot.openingHue(), template != "bujor",
            JSONObject().put("focus", 40))
        else -> StationeryImage(activity, template, 2, snapshot.openingHue(), true)
    }
    graphic.importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
    graphic.setBackgroundColor(settings.studioInk("surface",ui.directoryTint))
    return graphic
}
