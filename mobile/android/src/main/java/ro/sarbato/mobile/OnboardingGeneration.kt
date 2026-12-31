package ro.sarbato.mobile

import android.content.Context
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import org.json.JSONObject
import java.util.UUID

/** Nest orders proposals by createdAt DESC, id DESC. A different generation
 * input can produce another proposal for the same draft version. */
internal fun SarbatoApi.setupProposal(workspace: String, draftId: String, version: Int): JSONObject? {
    require(UUID.fromString(workspace).toString() == workspace &&
        UUID.fromString(draftId).toString() == draftId && version > 0)
    val route = "/workspaces/$workspace/plan-proposals"
    val seen = mutableSetOf<String>()
    var cursor: String? = null
    var latest: JSONObject? = null
    while (true) {
        val page = fetch(route + (cursor?.let { "?cursor=$it" } ?: "")) as JSONObject
        val rows = page.planItems()
        for (row in rows) {
            check(row.getString("workspaceId") == workspace)
            val id = row.getString("id")
            check(UUID.fromString(id).toString() == id && seen.add(id))
            if (row.getString("onboardingDraftId") != draftId || row.getInt("onboardingVersion") != version) continue
            row.planVersion()
            if (row.getString("status") == "applied") return row
            if (latest == null) latest = row
        }
        // Never infer that generation is safe from an incomplete or looping page.
        check(page.has("nextCursor"))
        if (page.isNull("nextCursor")) return latest
        val next = page.getString("nextCursor")
        check(next != cursor && next == rows.lastOrNull()?.getString("id"))
        cursor = next
    }
}

/** Persist the opaque generation job, never the draft, proposal, name or session. */
private class Generation(private val flow: WorkspaceFlow, private val draft: JSONObject) {
    private val workspace = flow.event.id
    private val version = draft.getInt("version")
    private val draftId = draft.getString("id")
    private val user = flow.access.identity.userId
    private val store = flow.activity.getSharedPreferences("onboarding_jobs", Context.MODE_PRIVATE)
    private val token = "$user/$workspace/$draftId/$version"
    private val base = flow.path("")
    private val title = draft.getJSONObject("couple").optString("title").ifBlank { flow.event.title }

    private fun matches(candidate: JSONObject) =
        candidate.getString("workspaceId") == workspace &&
            candidate.getString("onboardingDraftId") == draftId && candidate.getInt("onboardingVersion") == version

    fun resume() {
        if (flow.event.eventType != "wedding" || "planning.read" !in flow.event.capabilities) {
            flow.home()
            return
        }
        findExisting {
            with(flow) {
                page("Propunerea de plan", { home() }, title)
                text("Configurarea este salvată. Vei putea alege sarcinile înainte de aplicare.")
                if ("planning.generate" in event.capabilities) {
                    val ai = generationPreference()
                    button("Generează planul") { start(ai.isChecked) }
                }
                button("Înapoi acasă", false) { home() }
            }
        }
    }

    private fun findExisting(missing: () -> Unit) {
        flow.request(call = { setupProposal(workspace, draftId, version) }, failure = ::failedRead) { latest ->
            val known = store.getString(token, null)
            when {
                latest != null -> resolve(latest)
                known != null -> poll(known)
                else -> missing()
            }
        }
    }

    fun start(allowAi: Boolean) = with(flow) {
        if (event.eventType != "wedding" || "planning.read" !in event.capabilities ||
            "planning.generate" !in event.capabilities || event.status != "active") {
            message("Generarea nu este disponibilă pentru acest eveniment.")
            return@with
        }
        findExisting { generate(allowAi) }
    }

    private fun generate(allowAi: Boolean) = with(flow) {
        // Completion has its own outbox notification. Only /plan-generations yields the planning job.
        val route = "$base/plan-generations"
        val payload = body("mode" to if (allowAi) "auto" else "deterministic")
        val intent = EventEntryIntent(activity, user, "$route/$version", payload)
        request(call = {
            val response = fetch(route, "POST", payload, version, intent.key()) as JSONObject
            val job = response.getJSONObject("job")
            val id = job.planId()
            check(store.edit().putString(token, id).commit())
            intent.complete()
            job to response.planString("existingProposalId")
        }, failure = ::failedRead) { (job, existing) ->
            if (existing != null) proposal(existing) else poll(job.planId())
        }
    }

    private class Waiting(
        val id: String,
        val bar: android.widget.ProgressBar,
        val status: android.widget.TextView,
        val refresh: android.widget.Button,
        val read: Runnable
    )
    private var screen: Waiting? = null

    private fun poll(id: String) {
        val shown = screen?.takeIf { it.id == id && it.refresh.isAttachedToWindow }
        if (shown != null) {
            if (!shown.refresh.isEnabled) return
            shown.refresh.removeCallbacks(shown.read)
            shown.refresh.isEnabled = false
        }
        flow.request(inlineProgress = shown != null, call = {
            (fetch("/jobs/${UUID.fromString(id)}") as JSONObject).also {
                check(it.planId() == id && it.getString("workspaceId") == workspace)
            }
        }, failure = ::failedRead) { job ->
            when (val state = job.getString("status")) {
                "queued", "running", "retrying" -> waiting(id, job.getInt("progress"),state)
                "completed" -> {
                    val payload = job.optJSONObject("result")
                    val result = payload?.optJSONObject("planGeneration")?.planString("proposalId")
                        ?: payload?.planString("proposalId")
                    if (result != null) proposal(result) else unavailable()
                }
                "failed", "cancelled", "dead_letter" -> unavailable(stopped = true)
                else -> unavailable()
            }
        }
    }

    private fun waiting(id: String, progress: Int, state: String) = with(flow) {
        val panel = screen?.takeIf { it.id == id && it.refresh.isAttachedToWindow } ?: run {
            // Completing setup may have changed the workspace title and date.
            // Revalidate the selection before showing Home, including on system Back.
            beginPage("Pregătim planul", { select(workspace) })
            saveForm = { WeddingSetupReturn }
            val short = ui.height < ui.px(600)
            val enlarged = activity.resources.configuration.fontScale > 1.15f
            // Distribute unused portrait height without enlarging the artwork or pushing actions off-screen.
            fun spacer(weight: Float) {
                if (!short) ui.content.addView(android.widget.Space(activity),
                    android.widget.LinearLayout.LayoutParams(1, 0, weight))
            }
            if (!short) {
                spacer(.24f)
                ui.add(ui.art(R.drawable.sarbato_wordmark, "Sarbato"), ui.gap(210), ui.gap(84),
                    ui.gap(if (enlarged) 18 else 49))
                spacer(.76f)
                val notebook = ui.art(R.drawable.onboarding_plan).apply {
                    importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
                    if (ui.dark) {
                        background = ui.box(PAPER, radius = 24)
                        clipToOutline = true
                    }
                }
                val artHeight = ui.gap(if (enlarged) 240 else 478)
                val artWidth = artHeight * notebook.drawable.intrinsicWidth / notebook.drawable.intrinsicHeight
                ui.add(notebook, artWidth, artHeight, if (ui.dark) ui.gap(12) else 0)
                spacer(1f)
            }
            add(ui.text("Pregătim planul",57,780,true).apply { isAccessibilityHeading = true }, if (short) 12 else 0)
            add(ui.text(title,32,520), if (short || enlarged) 10 else 28)
            val bar = android.widget.ProgressBar(activity,null,android.R.attr.progressBarStyleHorizontal).apply {
                max = 100
                isIndeterminate = false
                contentDescription = "Progresul pregătirii planului"
                val track = ui.box(if (ui.dark) 0xff4b3c50.toInt() else 0xffe6d7e3.toInt(),radius = 9)
                val fill = android.graphics.drawable.ClipDrawable(ui.box(0xfff06449.toInt(),radius = 9),
                    android.view.Gravity.START,android.graphics.drawable.ClipDrawable.HORIZONTAL)
                progressDrawable = android.graphics.drawable.LayerDrawable(arrayOf(track,fill)).apply {
                    setId(0,android.R.id.background)
                    setId(1,android.R.id.progress)
                }
                setPadding(0,0,0,0)
            }
            ui.add(bar,ui.px(432),ui.gap(16),ui.gap(if (short || enlarged) 14 else 37))
            val status = ui.text("",21,560)
            add(status,8)
            ui.add(ui.text("Vei putea verifica sarcinile înainte să aplici planul.",23),ui.px(364),top=ui.gap(9))
            spacer(.8f)
            val leave = ui.action("Înapoi acasă", false, true) { select(workspace) }
            val gap = if (short || enlarged) 12 else 64
            add(leave, gap)
            leave.fitSetupViewport(ui.scroll) { height ->
                leave.post {
                    if (leave.isAttachedToWindow && height == ui.scroll.height && leave.bottom > 0) {
                        val params = leave.layoutParams as android.widget.LinearLayout.LayoutParams
                        val available = height - (leave.bottom - params.topMargin) - ui.px(10)
                        val margin = available.coerceIn(ui.gap(12), ui.gap(gap))
                        if (params.topMargin != margin) leave.layoutParams = params.apply { topMargin = margin }
                    }
                }
            }
            val refresh = ui.action("Verifică starea",false,true) { poll(id) }
            // Automatic reads handle quick jobs. Offer a manual check if waiting continues.
            refresh.visibility = android.view.View.GONE
            add(refresh,4)
            spacer(.2f)
            refresh.postDelayed({
                if (refresh.isAttachedToWindow) refresh.visibility = android.view.View.VISIBLE
            }, 10000)
            val read = object : Runnable {
                override fun run() {
                    if (!refresh.isAttachedToWindow) return
                    if (bar.isShown && activity.hasWindowFocus()) poll(id)
                    else refresh.postDelayed(this,2500)
                }
            }
            Waiting(id,bar,status,refresh,read).also { screen = it }
        }
        val percent = progress.coerceIn(0,100)
        panel.bar.progress = percent
        panel.status.text = when (state) {
            "queued" -> "Cererea este în așteptare"
            "retrying" -> "Se reia pregătirea planului"
            else -> "În lucru · $percent%"
        }
        panel.refresh.isEnabled = true
        panel.refresh.postDelayed(panel.read,2500)
        Unit
    }

    private fun resolve(current: JSONObject) {
        when (current.getString("status")) {
            "ready_for_review" -> proposal(current.planId())
            "applied" -> flow.openAppliedPlan()
            "rejected", "superseded" -> with(flow) {
                page("Propunerea nu mai este activă", { home() }, title)
                text("Poți continua organizarea din planul evenimentului.")
                button("Deschide planul") { plan() }
                button("Înapoi acasă", false) { home() }
            }
            else -> unavailable()
        }
    }

    private fun proposal(id: String) {
        // Keep Back available until the completed job's proposal actually arrives.
        val waiting = screen?.refresh?.isAttachedToWindow == true
        flow.request(inlineProgress = waiting, call = {
            (fetch("$base/plan-proposals/${UUID.fromString(id)}") as JSONObject).also {
                require(matches(it) && it.planId() == id)
            }
        }, failure = ::failedRead) {
            if (it.getString("status") == "ready_for_review") flow.reviewSetupPlan(it)
            else resolve(it)
        }
    }

    private fun failedRead(error: Throwable) {
        when {
            error is ApiError && error.status == 403 -> flow.restricted()
            error is ApiError && error.status in listOf(409, 412) -> flow.setupFailure(error)
            else -> unavailable(error)
        }
    }

    fun unavailable(problem: Throwable? = null, stopped: Boolean = false) = with(flow) {
        beginPage("Planul nu e gata", { home() })
        val compact = ui.height < ui.px(930) || activity.resources.configuration.fontScale > 1.15f
        // The scroll viewport already excludes the gesture bar. Keep all three actions within
        // reach on short portrait screens before taking space from the text or touch targets.
        if (compact) ui.content.setPadding(0, 0, 0, ui.px(8))
        // Fill only unused height. With enlarged text the gaps collapse before scrolling.
        fun spacer(weight: Float) {
            ui.content.addView(android.widget.Space(activity), android.widget.LinearLayout.LayoutParams(1, 0, weight))
        }
        spacer(20f)
        ui.accessHeader({ back() }, if (compact) 150 else 202)
        spacer(22f)
        val warning = if (ui.dark) RecoveryArtwork(activity) else ui.art(R.drawable.onboarding_warning).apply {
            // The source ends inside the shadow. Blend its last rows into the native page background.
            foreground = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(ui.paper and 0x00ffffff, ui.paper)).apply {
                setSize(-1, ui.px(if (compact) 9 else 15))
            }
            foregroundGravity = Gravity.BOTTOM or Gravity.FILL_HORIZONTAL
            importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        val artworkHeight = when {
            ui.width > ui.height -> 76
            compact -> 180
            else -> 296
        }
        ui.add(warning, ui.px(450), ui.px(artworkHeight), ui.px(15))
        spacer(20f)
        add(ui.text("Planul nu e gata", if (compact) 49 else 60,780,true).apply {
            isAccessibilityHeading = true
            gravity = android.view.Gravity.CENTER
        }, 19)
        spacer(13f)
        val explanation = if (stopped) "Generarea s-a oprit.\nDetaliile evenimentului sunt salvate."
            else "Am salvat detaliile evenimentului.\nÎncearcă din nou sau revino mai târziu."
        val details = ui.text(explanation,23,480).apply {
            gravity = android.view.Gravity.CENTER
            accessibilityLiveRegion = android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        add(details, 15)
        val dates = draft.getJSONObject("dateEvents")
        val date = (dates.planString("date") ?: dates.planString("exactDate"))?.let {
            runCatching { java.time.LocalDate.parse(it.take(10)).planDate() }.getOrNull()
        } ?: "Data nu e stabilită"
        spacer(14f)
        ui.add(android.view.View(activity).apply { setBackgroundColor(ui.directoryRule) },
            ui.px(440), maxOf(1, ui.px(1)), ui.px(if (compact) 10 else 24))
        val identity = ui.text("$title · $date", 23, 560).apply {
            gravity = android.view.Gravity.CENTER
            setCompoundDrawablesRelative(ui.setupIcon("calendar", 35), null, null, null)
            compoundDrawablePadding = ui.px(10)
            minHeight = ui.gap(69)
            setPaddingRelative(ui.px(14), ui.gap(10), ui.px(14), ui.gap(10))
        }
        add(android.widget.LinearLayout(activity).apply {
            gravity = android.view.Gravity.CENTER
            addView(identity, -2, -2)
        }, 0)
        directoryDivider()
        val error = problem as? ApiError
        if (error != null) text(error.explanation)
        val manual = if ("planning.write" in event.capabilities) {
            formButton("Continuă manual", false) { plan() }
        } else null
        val goHome = formButton("Înapoi acasă", false) { home() }.apply {
            background = null
            paintFlags = paintFlags or android.graphics.Paint.UNDERLINE_TEXT_FLAG
        }
        val gap = ui.gap(18)
        val half = (ui.px(444) - gap) / 2
        val inline = !compact && half >= ui.minTouch && listOfNotNull(manual, goHome).all {
            it.paint.measureText(it.text.toString()) + it.compoundPaddingLeft + it.compoundPaddingRight <= half
        }
        // Keep the retry and the event identity in the same position with read-only planning.
        spacer(if (inline) 23f else 10f)
        // The service deduplicates by input hash even for failed runs. Never claim a new job.
        button(if (stopped) "Verifică starea" else "Încearcă din nou") {
            onboarding(draft) {
                // Keep keyboard focus, scroll and the saved event on the same screen after a failed read.
                details.text = "Detaliile evenimentului sunt salvate.\nVerifică conexiunea și încearcă din nou."
            }
        }.apply {
            minHeight = ui.controlHeight(72)
            ui.style(this, 27, 670, false, ui.paper)
        }
        if (inline && manual != null) {
            add(android.widget.LinearLayout(activity).apply {
                addView(manual, android.widget.LinearLayout.LayoutParams(0, -2, 1f))
                addView(goHome, android.widget.LinearLayout.LayoutParams(0, -2, 1f).apply {
                    marginStart = gap
                })
            }, 42)
        } else {
            if (manual != null) button("Continuă manual", false) { plan() }
            add(goHome, if (inline) 42 else 6)
        }
        spacer(1f)
        Unit
    }
}

internal fun WorkspaceFlow.generationPreference(): android.widget.CheckBox {
    text("Planul pornește de la regulile de organizare. Dacă există deja o cerere pentru aceleași date, o reluăm.")
    return check("Permite folosirea detaliilor evenimentului de către serviciul AI de planificare, dacă este disponibil")
}

internal fun WorkspaceFlow.startGeneration(draft: JSONObject, allowAi: Boolean) = Generation(this, draft).start(allowAi)
internal fun WorkspaceFlow.resumeGeneration(draft: JSONObject) = Generation(this, draft).resume()

internal fun WorkspaceFlow.setupUnavailable(draft: JSONObject) = Generation(this, draft).unavailable()
