package ro.sarbato.mobile

import android.app.AlertDialog
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.graphics.drawable.ShapeDrawable
import android.graphics.drawable.StateListDrawable
import android.graphics.drawable.shapes.PathShape
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewTreeObserver
import android.view.WindowInsets
import android.widget.*
import org.json.JSONArray
import org.json.JSONObject

private val sections = listOf("couple", "dateEvents", "location", "guests",
    "budget", "style", "existingProgress", "planningPreferences")

private fun JSONObject.nextPage(): Int {
    val index = sections.indexOfFirst { !getJSONObject(it).optBoolean("confirmed") }
    return if (index < 0) 5 else index / 2 + 1
}

internal fun SarbatoApi.readSetup(base: String, workspace: String): JSONObject =
    (fetch("$base/onboarding") as JSONObject).also { draft ->
        require(draft.getString("workspaceId") == workspace && draft.getInt("version") > 0)
        sections.forEach { draft.getJSONObject(it) }
    }

internal fun WorkspaceFlow.onboarding(lastReady: JSONObject? = null, retryFailed: (() -> Unit)? = null) {
    if ("workspace.update" !in event.capabilities) {
        message("Nu ai dreptul să modifici configurarea acestui eveniment.")
        return
    }
    val workspace = event.id
    val base = path("/onboarding").removeSuffix("/onboarding")
    request(call = { readSetup(base, workspace) }, failure = { error ->
        when {
            error is ApiError && error.status == 403 -> restricted()
            lastReady != null && lastReady.optString("workspaceId") == workspace &&
                lastReady.optString("status") == "ready" && event.eventType == "wedding" &&
                error is java.io.IOException && (error !is ApiError || error.status >= 500) ->
                if (retryFailed != null) retryFailed() else setupUnavailable(lastReady)
            else -> setupFailure(error)
        }
    }) { openSetup(it) }
}

private fun WorkspaceFlow.openSetup(draft: JSONObject) {
    when (draft.getString("status")) {
        "draft" -> editSetup(draft, draft.nextPage())
        "ready" -> if (event.eventType == "wedding") resumeGeneration(draft) else setupComplete(draft)
        else -> message("Această configurare a fost înlocuită. Redeschide evenimentul.")
    }
}

private fun WorkspaceFlow.setupComplete(draft: JSONObject) {
    page("Configurare salvată", { home() }, event.title)
    val dates = draft.getJSONObject("dateEvents")
    val extras = dates.optJSONArray("extraEvents") ?: JSONArray()
    for (index in 0 until extras.length()) text(extras.getString(index))
    if ("timeline.read" in event.capabilities) button("Deschide planul") { plan() }
    if ("task.write" in event.capabilities) button("Adaugă sarcină", false) { newTask() }
    if ("wedding_day.read" in event.capabilities) button("Coordonarea zilei", false) { planning { coordination() } }
    button("Înapoi acasă", false) { home() }
}

private fun WorkspaceFlow.editSetup(draft: JSONObject, step: Int) {
    when (step) {
        1 -> eventIdentity(draft)
        2 -> setupLocation(draft)
        3 -> {
            val current = draft.getJSONObject("budget").planString("currency")
            if (current != null && current.matches(Regex("[A-Z]{3}"))) setupBudget(draft,current)
            else {
                val id = event.id
                val endpoint = path("/bootstrap")
                request(call = {
                    val workspace = (fetch(endpoint) as JSONObject).getJSONObject("workspace")
                    check(workspace.planId() == id)
                    workspace.getString("currency")
                }, failure = { error ->
                    if (error is ApiError && error.status in listOf(403, 404)) restricted()
                    else setupFailure(error)
                }) { setupBudget(draft,it) }
            }
        }
        4 -> setupPreferences(draft)
        else -> setupSummary(draft)
    }
}

internal fun WorkspaceFlow.setupProgress(percent: Int) {
    add(ProgressBar(activity, null, android.R.attr.progressBarStyleHorizontal).apply {
        max = 100
        progress = percent.coerceIn(0, 100)
        progressTintList = ColorStateList.valueOf(0xfff06449.toInt())
        progressBackgroundTintList = ColorStateList.valueOf(0xffe6d9e3.toInt())
        contentDescription = "Progres"
    })
}

internal fun WorkspaceFlow.setupArt(resource: Int, height: Int) {
    ui.add(ui.art(resource), ui.gap(450), ui.gap(height), ui.px(15))
}

internal fun WorkspaceFlow.onboardingBar(resuming: Boolean = false) = android.widget.ProgressBar(activity,null,android.R.attr.progressBarStyleHorizontal).apply {
        val track = ui.box(if (ui.dark) 0xff4b3c50.toInt() else 0xffe6d7e3.toInt(),radius = 7)
        val accent = if (resuming && !ui.dark) 0xff9d3021.toInt() else 0xfff06449.toInt()
        val fill = android.graphics.drawable.ClipDrawable(ui.box(accent,radius = 7),
            Gravity.START,android.graphics.drawable.ClipDrawable.HORIZONTAL)
        progressDrawable = android.graphics.drawable.LayerDrawable(arrayOf(track,fill)).apply {
            setId(0,android.R.id.background)
            setId(1,android.R.id.progress)
        }
        setPadding(0,0,0,0)
    }

// This is a navigation request, not the draft or its previous step. PendingForm
// checks the account and active workspace after LoginState revalidates access.
private object ResumeSetupRead : WorkspaceDraft {
    override val retryAfterAccessFailure = true

    override fun restore(flow: WorkspaceFlow): Boolean {
        if ("workspace.update" !in flow.event.capabilities) return false
        // The original home view is gone. Keep a way back if the new read fails
        // and the user dismisses the reload dialog.
        flow.sectionPage("Continuă configurarea", { flow.home() })
        flow.button("Înapoi acasă", false) { flow.home() }
        flow.resumeReadOnReturn(this) { flow.onboarding() }
        return true
    }
}

/** Shown on the selected workspace's home. Never trust a stale step when reopening. */
internal fun WorkspaceFlow.onboardingResume(draft: JSONObject, focus: SetupFocus? = null) {
    if (draft.optString("workspaceId") != event.id || "workspace.update" !in event.capabilities) return
    if (draft.optString("status") == "ready") {
        if (event.eventType == "wedding" && "planning.read" in event.capabilities)
            card("Propunerea de plan", "Verifică starea generării și sarcinile.") { onboarding(draft) }
        return
    }
    if (draft.optString("status") != "draft") return
    val step = draft.nextPage()
    val label = listOf("Numele și data", "Reia de la locație", "Reia de la buget",
        "Reia de la preferințe", "Verifică detaliile")[step - 1]
    val heading = ui.text(if (step == 5) "Verifică detaliile" else "Continuă configurarea", 40, 750, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }
    directoryDivider()
    val compact = step == 2 && activity.resources.configuration.fontScale <= 1.15f
    if (step == 2) {
        val saved = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            addView(ui.text("✓", 25, 690, explicitColor = if (ui.dark) 0xffc7efce.toInt() else 0xff214b2e.toInt()).apply {
                ui.glyph(this, 25)
                background = ui.box(if (ui.dark) 0xff24432e.toInt() else 0xffcce5cb.toInt(), radius = 22)
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }, ui.gap(42), ui.gap(42))
            addView(ui.text("Progres salvat", 21, 610).apply {
                setPadding(ui.gap(12), 0, 0, 0)
            })
        }
        add(saved, 17)
    }
    val bar = onboardingBar(resuming = true).apply {
        max = 4
        progress = step - 1
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    if (compact) {
        val strip = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(ui.px(24), 0, 0, 0)
        }
        val column = LinearLayout(activity).apply {
            setPadding(0, ui.gap(22), 0, 0)
            orientation = LinearLayout.VERTICAL
            addView(heading)
            // Scaling the notebook down must not stretch the progress track into its space.
            addView(bar, LinearLayout.LayoutParams(ui.px(201), ui.gap(12)).apply { topMargin = ui.gap(20) })
            addView(ui.text("1 din 4 pași", 20, 600).apply {
                gravity = Gravity.START
                setPadding(0, ui.gap(11), 0, 0)
            })
        }
        strip.addView(column, LinearLayout.LayoutParams(0, -2, 1f))
        // Preserve the longest word as font scaling increases on narrow screens.
        val textWidth = kotlin.math.ceil(heading.paint.measureText("configurarea")).toInt() + ui.px(8)
        val artWidth = (ui.px(468) - textWidth).coerceIn(ui.gap(120), ui.gap(216))
        strip.addView(ui.art(R.drawable.setup_first_plan), artWidth, ui.gap(198))
        ui.add(strip, ui.px(492))
    } else {
        add(heading)
        if (step == 3) {
            val notebook = ui.art(R.drawable.onboarding_resume)
            val artHeight = ui.gap(216)
            val artWidth = (artHeight * notebook.drawable.intrinsicWidth / notebook.drawable.intrinsicHeight)
            // The ribbon runs to the edge of the source. Soften its ends inside the compact layout.
            notebook.foreground = GradientDrawable().apply {
                orientation = GradientDrawable.Orientation.LEFT_RIGHT
                val clear = ui.paper and 0x00ffffff
                setColors(intArrayOf(ui.paper, clear, clear, ui.paper), floatArrayOf(0f, .09f, .93f, 1f))
            }
            if (ui.dark) {
                notebook.background = ui.box(ui.paper, radius = 16)
                notebook.clipToOutline = true
            }
            ui.add(notebook, artWidth, artHeight, ui.gap(9))
        }
        text(if (step == 2) "1 din 4 pași" else "Ai completat ${step - 1} din 4 pași")
        ui.add(bar, ui.px(444), ui.gap(13), ui.gap(16))
    }
    val anchors = mutableMapOf<SetupAction, View>()
    if (compact) {
        val resume = formButton(label, true) { onboarding() }.apply {
            minimumHeight = ui.minTouch
            minHeight = ui.minTouch
        }
        anchors[SetupAction.RESUME] = resume
        add(LinearLayout(activity).apply {
            addView(resume, ui.px(276), -2)
            setPadding(0, 0, 0, ui.gap(24))
        }, 5)
    } else anchors[SetupAction.RESUME] = button(label) {
        if (step == 3) resumeReadOnReturn(ResumeSetupRead) { onboarding() }
        else onboarding()
    }
    if (step == 2 && ("guest.read" in event.capabilities ||
            ("invitation.read" in event.capabilities && event.eventType == "wedding"))) {
        directoryDivider()
        add(ui.text("Poți începe deja", 38, 740, true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
            setPadding(0, 0, 0, ui.gap(18))
        }, 23)
    }
    if (step == 2 || step == 3) {
        if ("guest.read" in event.capabilities) anchors[SetupAction.PEOPLE] = linkRow(
            when {
                !peopleFamily -> "Lista de participanți"
                step == 2 && "guest.write" in event.capabilities -> "Adaugă invitați"
                else -> "Lista de invitați"
            },
            R.drawable.workspace_people) { people() }
        if ("invitation.read" in event.capabilities && event.eventType == "wedding")
            anchors[SetupAction.MODELS] = linkRow(if (step == 2) "Explorează modelele" else "Modele de invitații",
                if (step == 2) R.drawable.studio_photo else R.drawable.studio_mail) { studio() }
    }
    if (compact) ui.add(View(activity), 1, ui.px(12)) else directoryDivider()
    if (step == 2 || step == 3) rememberSetupFocus(step, anchors, focus)
}

private fun WorkspaceFlow.setupHeader(draft: JSONObject, step: Int, title: String, save: () -> Unit) {
    setupPage(title, event.eventTypeLabel, step, {
        if (draft.nextPage() == 5) setupSummary(draft) else editSetup(draft, step - 1)
    }, save)
}

// Only consume the unused height of the native ScrollView. When the keyboard,
// large type or extra fields need the space, the gaps collapse automatically.
private fun EntryUi.setupSpacing(vararg anchors: Pair<View, Float>): List<Space> {
    val spacers = anchors.map { (anchor, weight) ->
        Space(activity).also { space ->
            content.addView(space, content.indexOfChild(anchor), LinearLayout.LayoutParams(1, 0, weight))
        }
    }
    // beginPage already reserves the bottom margin above Android's gesture area.
    return spacers
}

internal fun WorkspaceFlow.setupFailure(error: Throwable) {
    if (error is ApiError && error.status in listOf(401, 403, 404)) {
        message(error.explanation)
        select(null)
        return
    }
    val detail = when {
        error is ApiError && error.status in listOf(409, 412) ->
            "Datele s-au schimbat pe server. Notează modificările locale înainte de a reîncărca."
        error is ApiError -> error.explanation
        else -> "Nu am putut confirma rezultatul. Verifică datele salvate înainte de a încerca din nou."
    }
    confirm("Verifică datele", "$detail Reîncărcarea înlocuiește modificările locale.", "Reîncarcă") { onboarding() }
}

private fun WorkspaceFlow.saveSetup(draft: JSONObject, step: Int, first: JSONObject, second: JSONObject, exit: Boolean) {
    val workspace = event.id
    val route = path("/onboarding")
    val patch = body(
        "currentStep" to maxOf(draft.getInt("currentStep"), minOf(8, step * 2 + 1)),
        sections[step * 2 - 2] to first.put("confirmed", true),
        sections[step * 2 - 1] to second.put("confirmed", true)
    )
    request(call = {
        val saved = fetch(route, "PATCH", patch, draft.getInt("version")) as JSONObject
        val current = readSetup(route.removeSuffix("/onboarding"), workspace)
        if (saved.getInt("version") != current.getInt("version")) throw ApiError("VERSION_CONFLICT", 412)
        current
    }, failure = { error ->
        if (step in 2..4 && error is ApiError && error.status in listOf(403, 404)) restricted()
        else setupFailure(error)
    }) {
        if (exit) home() else openSetup(it)
    }
}

private fun JSONObject.section(name: String) = JSONObject(getJSONObject(name).toString())
private fun EditText.value() = text.toString().trim()

private val EntryUi.setupBorder get() = if (dark) 0xff8a7488.toInt() else 0xffd7cbd4.toInt()

internal fun EntryUi.styleSwitch(control: Switch) {
    val ui = this
    control.apply {
        isSaveEnabled = false
        showText = false
        switchMinWidth = ui.gap(76)
        switchPadding = ui.gap(12)
        setPadding(ui.px(8), 0, ui.px(6), 0)
        minimumHeight = ui.minTouch
        thumbDrawable = ui.box(Color.TRANSPARENT, radius = 20).apply {
            setSize(ui.gap(40), ui.gap(40))
            setColor(Color.WHITE)
            setStroke(maxOf(1, ui.px(2)), ui.setupBorder)
        }
        trackDrawable = ui.box(ui.setupBorder, radius = 21).apply { setSize(ui.gap(76), ui.gap(42)) }
        trackTintList = ColorStateList(arrayOf(intArrayOf(android.R.attr.state_checked), intArrayOf()),
            intArrayOf(ui.brandColor, ui.setupBorder))
    }
}

internal fun EntryUi.setupIcon(key: String, edge: Int = 36, tint: Int = brandColor): Drawable {
    val size = iconPx(edge)
    if (key in setOf("calendar", "chevron")) {
        return requireNotNull(activity.getDrawable(if (key == "calendar") R.drawable.calendar else R.drawable.chevron))
            .mutate().apply { setTint(tint); setBounds(0, 0, size, size) }
    }
    val path = Path().apply {
        fun circle(x: Int, y: Int, radius: Float) = addCircle(x.toFloat(), y.toFloat(), radius, Path.Direction.CW)
        fun line(x: Int, y: Int, x2: Int, y2: Int) {
            moveTo(x.toFloat(), y.toFloat())
            lineTo(x2.toFloat(), y2.toFloat())
        }
        when (key) {
            "country" -> {
                line(3, 22, 3, 3)
                cubicTo(9f, -1f, 14f, 7f, 21f, 3f)
                lineTo(21f, 15f)
                cubicTo(14f, 19f, 9f, 11f, 3f, 15f)
            }
            "venue" -> {
                moveTo(12f, 23f)
                cubicTo(10f, 20f, 3f, 14f, 3f, 10f)
                cubicTo(3f, -1f, 21f, -1f, 21f, 10f)
                cubicTo(21f, 14f, 14f, 20f, 12f, 23f)
                circle(12, 10, 3f)
            }
            "bed" -> {
                addRoundRect(2f, 11f, 22f, 18f, 2f, 2f, Path.Direction.CW)
                line(4, 20, 4, 18); line(20, 20, 20, 18)
                line(4, 11, 4, 5); lineTo(20f, 5f); lineTo(20f, 11f)
                line(7, 11, 7, 9); lineTo(11f, 9f); lineTo(11f, 11f)
                line(13, 11, 13, 9); lineTo(17f, 9f); lineTo(17f, 11f)
            }
            "category" -> {
                line(2, 7, 12, 2); lineTo(22f, 7f); lineTo(12f, 12f); close()
                line(2, 12, 12, 17); lineTo(22f, 12f)
                line(2, 17, 12, 22); lineTo(22f, 17f)
            }
            "attachment" -> {
                moveTo(20f, 11f)
                lineTo(11f, 20f)
                cubicTo(5f, 26f, -3f, 17f, 3f, 11f)
                lineTo(12f, 2f)
                cubicTo(16f, -2f, 22f, 4f, 18f, 8f)
                lineTo(9f, 17f)
                cubicTo(7f, 19f, 4f, 16f, 6f, 14f)
                lineTo(15f, 5f)
            }
            "coins" -> {
                addOval(9f, 2f, 22f, 8f, Path.Direction.CW)
                line(9, 5, 9, 10)
                line(22, 5, 22, 15)
                for (y in listOf(10f, 15f)) {
                    moveTo(22f, y)
                    quadTo(22f, y + 3f, 14f, y + 3f)
                }
                addOval(2f, 10f, 14f, 16f, Path.Direction.CW)
                line(2, 13, 2, 19)
                line(14, 13, 14, 19)
                for (y in listOf(16f, 19f)) {
                    moveTo(2f, y)
                    cubicTo(2f, y + 4f, 14f, y + 4f, 14f, y)
                }
            }
            "wallet" -> {
                addRoundRect(2f, 6f, 21f, 21f, 2f, 2f, Path.Direction.CW)
                line(3, 6, 17, 2); lineTo(18f, 6f)
                addRoundRect(16f, 11f, 23f, 16f, 2f, 2f, Path.Direction.CW)
            }
            "flowers" -> {
                moveTo(5f, 4f)
                lineTo(9f, 7f); lineTo(12f, 2f); lineTo(15f, 7f); lineTo(19f, 4f)
                cubicTo(19f, 17f, 5f, 17f, 5f, 4f)
                line(12, 14, 12, 22)
                quadTo(4f, 22f, 2f, 15f); quadTo(9f, 15f, 12f, 22f)
                quadTo(15f, 15f, 22f, 15f); quadTo(20f, 22f, 12f, 22f)
            }
            "photo" -> {
                line(3, 7, 7, 7); lineTo(9f, 3f); lineTo(15f, 3f); lineTo(17f, 7f)
                lineTo(22f, 7f); lineTo(22f, 21f); lineTo(2f, 21f); lineTo(2f, 7f); close()
                circle(12, 13, 4f)
            }
            "music" -> {
                circle(5, 18, 3f); circle(17, 15, 3f)
                line(8, 18, 8, 5); lineTo(20f, 2f); lineTo(20f, 15f)
                line(8, 10, 20, 7)
            }
            "guestlist" -> for (y in listOf(4, 11, 18)) {
                line(2, y, 4, y + 2); lineTo(7f, y - 2f); line(11, y, 22, y)
            }
            "notifFreq" -> {
                moveTo(3f, 18f); quadTo(5f, 15f, 5f, 10f)
                cubicTo(5f, 0f, 19f, 0f, 19f, 10f)
                quadTo(19f, 15f, 21f, 18f); close()
                line(12, 2, 12, 3); moveTo(10f, 21f); quadTo(12f, 23f, 14f, 21f)
            }
            "aiLevel" -> {
                fun star(x: Float, y: Float, r: Float) {
                    moveTo(x, y-r); quadTo(x+1f, y-1f, x+r, y)
                    quadTo(x+1f, y+1f, x, y+r); quadTo(x-1f, y+1f, x-r, y)
                    quadTo(x-1f, y-1f, x, y-r)
                }
                star(9f, 14f, 8f); star(18f, 6f, 5f)
            }
            "concern" -> {
                line(12, 2, 15, 9); lineTo(23f, 10f); lineTo(17f, 15f); lineTo(19f, 22f)
                lineTo(12f, 18f); lineTo(5f, 22f); lineTo(7f, 15f); lineTo(1f, 10f)
                lineTo(9f, 9f); close()
            }
            "speakers" -> {
                addRoundRect(8f, 2f, 16f, 14f, 4f, 4f, Path.Direction.CW)
                moveTo(4f, 10f); cubicTo(4f, 21f, 20f, 21f, 20f, 10f)
                line(12, 18, 12, 22); line(8, 22, 16, 22)
            }
            "people" -> {
                circle(9, 7, 4f); moveTo(2f, 21f); cubicTo(2f, 12f, 16f, 12f, 16f, 21f)
                moveTo(16f, 3f); cubicTo(21f, 3f, 21f, 11f, 16f, 11f)
                moveTo(18f, 15f); quadTo(22f, 16f, 22f, 21f)
            }
            "settings" -> for ((x, y) in listOf(16 to 5, 7 to 12, 14 to 19)) {
                line(2, y, x-3, y); circle(x, y, 2.5f); line(x+3, y, 22, y)
            }
            "edit" -> {
                line(2, 22, 3, 17); lineTo(18f, 2f); lineTo(22f, 6f)
                lineTo(7f, 21f); close(); line(15, 5, 19, 9)
            }
            "copy" -> {
                addRoundRect(3f, 8f, 16f, 21f, 2f, 2f, Path.Direction.CW)
                line(8, 6, 8, 3); lineTo(21f, 3f); lineTo(21f, 16f); lineTo(18f, 16f)
            }
            "up", "down" -> {
                val tip = if (key == "up") 4 else 20
                line(12, 24 - tip, 12, tip)
                line(6, (tip + 12) / 2 + (12 - tip) / 4, 12, tip)
                lineTo(18f, tip + (12 - tip) * .75f)
            }
            "show", "hide" -> {
                moveTo(2f,12f)
                cubicTo(7f,2f,17f,2f,22f,12f)
                cubicTo(17f,22f,7f,22f,2f,12f)
                circle(12,12,3f)
                if (key == "hide") line(3,3,21,21)
            }
            "delete" -> {
                line(3,6,21,6); line(9,3,15,3)
                line(6,6,7,21); lineTo(17f,21f); lineTo(18f,6f)
                line(10,10,10,17); line(14,10,14,17)
            }
            "tick" -> { line(4, 12, 10, 18); lineTo(20f, 7f) }
        }
    }
    return ShapeDrawable(PathShape(path, 24f, 24f)).apply {
        paint.color = tint
        paint.style = Paint.Style.STROKE
        paint.isAntiAlias = true
        paint.strokeWidth = if (key == "tick") 2.6f else 1.65f
        paint.strokeJoin = Paint.Join.ROUND
        paint.strokeCap = Paint.Cap.ROUND
        intrinsicWidth = size
        intrinsicHeight = size
        setBounds(0, 0, size, size)
    }
}

// Keep the original version for If-Match, even when the user returns after another
// client has saved. Hidden fields survive only in this account-scoped editor.
private data class LocationReturn(
    val source: String, val kind: String, val country: String, val city: String,
    val selected: Boolean, val venue: String, val address: String, val estimate: String,
    val transport: String, val rooms: String, val expanded: Boolean, val picker: String?
) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (flow.event.eventType != kind || "workspace.update" !in flow.event.capabilities) return false
        val draft = JSONObject(source)
        if (draft.optString("workspaceId") != flow.event.id || draft.optString("status") != "draft") return false
        flow.setupLocation(draft, this)
        return true
    }
}

private fun WorkspaceFlow.setupLocation(draft: JSONObject, prior: LocationReturn? = null) {
    val place = draft.section("location")
    val guests = draft.section("guests")
    lateinit var save: (Boolean) -> Unit
    setupHeader(draft, 2, if (event.eventType == "wedding") "Locul și invitații" else "Locul și participanții") { save(true) }
    val wedding = event.eventType == "wedding"
    fun TextView.locationStyle(size: Int, weight: Int) {
        fontVariationSettings = "'wght' $weight"
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(size))
    }
    fun View.topGap(size: Int) {
        (layoutParams as? LinearLayout.LayoutParams)?.topMargin = ui.gap(size)
    }
    if (wedding) {
        val largeText = activity.resources.configuration.fontScale > 1.15f
        val header = ui.content.getChildAt(0) as? LinearLayout
        header?.topGap(6)
        (header?.getChildAt(1) as? TextView)?.apply {
            locationStyle(31, 760)
            if (!largeText) (layoutParams as? LinearLayout.LayoutParams)?.marginStart =
                (ui.px(154) - ui.minTouch).coerceAtLeast(0)
        }
        (header?.getChildAt(2) as? Button)?.apply {
            locationStyle(19, 620)
            isSingleLine = false
            layoutParams.width = ui.px(if (largeText) 220 else 154)
            background = android.graphics.drawable.RippleDrawable(
                ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper))
        }
        ui.content.getChildAt(1)?.apply {
            topGap(11)
            layoutParams.width = ui.px(434)
        }
        (ui.content.getChildAt(2) as? TextView)?.apply {
            topGap(19)
            locationStyle(21, 550)
            setPadding(ui.px(6),0,0,0)
        }
        (ui.content.getChildAt(3) as? TextView)?.apply {
            topGap(1)
            locationStyle(53, 740)
            setPadding(ui.px(4),0,0,0)
        }
    }
    var picker = prior?.picker
    val firstLocationField = ui.content.childCount
    val country = setupPlaceField("Țară", prior?.country ?: place.planString("country").orEmpty(),
        resume = picker == "Țară") { picker = it }
    val cityField = ui.content.childCount
    val city = setupPlaceField("Oraș", prior?.city ?: place.planString("city").orEmpty(), country,
        resume = picker == "Oraș") { picker = it }
    val selected = Switch(activity).apply {
        ui.style(this, 23, 480, false, INK)
        text = "Avem deja locația"
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        isChecked = prior?.selected ?: place.optBoolean("venueSelected",
            !place.planString("venue").isNullOrBlank() || !place.planString("venueAddress").isNullOrBlank())
        ui.styleSwitch(this)
        if (wedding) {
            locationStyle(23, 520)
            isSingleLine = false
            setPadding(ui.px(8),0,ui.px(4),0)
        }
        add(this, if (wedding) 14 else 5)
    }
    val venue = input("Locație", prior?.venue ?: place.planString("venue").orEmpty())
    val address = input("Adresa locației", prior?.address ?: place.planString("venueAddress").orEmpty())
    if (wedding) (address.layoutParams as LinearLayout.LayoutParams).bottomMargin = ui.gap(19)
    val art = ui.art(R.drawable.onboarding_town).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        if (wedding) translationY = -ui.px(3).toFloat()
    }
    // Let the town use the available width on taller phones. The surrounding
    // weighted gaps collapse first when the location is still undecided.
    if (ui.height >= ui.px(1020) && activity.resources.configuration.fontScale <= 1.15f)
        ui.add(art, ui.px(416), ui.px(191))
    else ui.add(art, ui.gap(416), ui.gap(if (wedding) 191 else 178))
    // Hide the labels together with their editors when the venue is undecided.
    fun visibility() {
        val start = ui.content.indexOfChild(selected)
        val end = ui.content.indexOfChild(art)
        if (start >= 0) for (index in start + 1 until end)
            ui.content.getChildAt(index).visibility = if (selected.isChecked) View.VISIBLE else View.GONE
        art.visibility = if (selected.isChecked) View.GONE else View.VISIBLE
    }
    selected.setOnCheckedChangeListener { _, _ -> visibility() }
    visibility()
    val estimateLabel = text(if (wedding) "Câți invitați estimați?" else "Câți participanți estimezi?", true)
    if (wedding) {
        estimateLabel.topGap(5)
        estimateLabel.locationStyle(23, 720)
        estimateLabel.setPadding(ui.px(5),0,0,0)
        estimateLabel.setTextColor(ui.brandColor)
    }
    val count = EditText(activity).apply {
        ui.style(this, 40, 740, true, PLUM)
        if (wedding) locationStyle(42, 740)
        contentDescription = "Număr estimat de persoane"
        inputType = InputType.TYPE_CLASS_NUMBER
        minHeight = ui.minTouch
        background = null
        gravity = Gravity.CENTER
        setText(prior?.estimate ?: guests.optString("guestCount"))
        isSaveEnabled = false
    }
    fun adjust(delta: Int) {
        val previous = count.value().toIntOrNull() ?: 0
        count.setText((previous.coerceIn(0, 9999999) + delta).coerceIn(0, 9999999).toString())
    }
    add(LinearLayout(activity).apply {
        gravity = Gravity.CENTER
        background = ui.formOutline()
        fun stepper(label: String, description: String, delta: Int) {
            val control = ui.action(label, false) { adjust(delta) }.apply {
                ui.style(this, 39, 440, false, PLUM)
                ui.glyph(this, if (wedding) 49 else 37)
                if (wedding) {
                    background = android.graphics.drawable.RippleDrawable(
                        ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper))
                } else background = null
                contentDescription = description
                minimumHeight = ui.minTouch
                minHeight = ui.minTouch
            }
            addView(control, maxOf(ui.minTouch, ui.gap(83)), -2)
        }
        fun divider() = addView(View(activity).apply { setBackgroundColor(ui.setupBorder) },
            maxOf(1,ui.px(2)), ui.gap(46))
        stepper("−", "Scade numărul", -1)
        divider()
        addView(count, LinearLayout.LayoutParams(0, -2, 1f))
        divider()
        stepper("+", "Crește numărul", 1)
    }, if (wedding) 15 else 10)
    add(ui.text("Poți modifica numărul oricând.", 20).apply {
        gravity = Gravity.START
        if (wedding) {
            locationStyle(19, 480)
            setPadding(ui.px(8),0,0,0)
            setTextColor(ui.directoryMuted)
        }
    }, 7)
    var expanded = false
    lateinit var toggle: Button
    fun toggleTransport() {
        expanded = !expanded
        val start = ui.content.indexOfChild(toggle)
        for (i in start + 1..start + 4)
            ui.content.getChildAt(i).visibility = if (expanded) View.VISIBLE else View.GONE
        toggle.stateDescription = if (expanded) "Extins" else "Restrâns"
        val arrow = android.graphics.drawable.RotateDrawable().apply {
            drawable = ui.setupIcon("chevron", 28, ui.ink)
            fromDegrees = 0f
            toDegrees = 180f
            level = if (expanded) 10000 else 0
            setBounds(0, 0, ui.iconPx(28), ui.iconPx(28))
        }
        val bed = if (wedding) ui.setupIcon("bed", 43, ui.ink) else ui.setupIcon("bed", 39)
        toggle.setCompoundDrawablesRelative(bed, null, arrow, null)
    }
    toggle = button("Transport și cazare", false) { toggleTransport() }.apply {
        background = ui.box(ui.paper, ui.setupBorder, 14)
        isSingleLine = false
        if (wedding) {
            locationStyle(22, 680)
            minHeight = ui.controlHeight(60)
            minimumHeight = minHeight
            topGap(27)
            layoutParams.width = ui.px(448)
        }
        compoundDrawablePadding = ui.gap(if (wedding) 23 else 18)
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        setPadding(ui.px(21), ui.px(6), ui.px(13), ui.px(6))
    }
    val transport = input("Persoane cu transport", prior?.transport ?: guests.optString("transport"), InputType.TYPE_CLASS_NUMBER, 7)
    val rooms = input("Persoane cu cazare", prior?.rooms ?: guests.optString("accommodation"), InputType.TYPE_CLASS_NUMBER, 7)
    expanded = prior?.expanded?.not() ?: (transport.text.isBlank() && rooms.text.isBlank())
    toggleTransport()
    saveForm = {
        LocationReturn(draft.toString(), event.eventType, country.text.toString(), city.text.toString(),
            selected.isChecked, venue.text.toString(), address.text.toString(), count.text.toString(),
            transport.text.toString(), rooms.text.toString(), expanded, picker)
    }
    save = save@{ exit ->
        if (selected.isChecked && venue.value().isBlank() && address.value().isBlank()) {
            venue.requestFocus()
            venue.error = "Introdu numele sau adresa locației."
            return@save
        }
        for (field in listOf(count, transport, rooms)) {
            if (field.value().isNotBlank() && field.value().toIntOrNull() !in 0..9999999) {
                if (field != count && !expanded) toggleTransport()
                field.requestFocus()
                field.error = "Introdu un număr de persoane valid."
                return@save
            }
        }
        place.put("country", country.value()).put("city", city.value()).put("venueSelected", selected.isChecked)
        // The API materializes the first non-null address, venue or city.
        place.put("venue", venue.value().takeIf { selected.isChecked && it.isNotBlank() })
        place.put("venueAddress", address.value().takeIf { selected.isChecked && it.isNotBlank() })
        // An absent estimate is unknown. An explicit zero remains a real estimate.
        guests.put("guestCount", count.value().ifBlank { null })
        guests.put("transport", transport.value().ifBlank { null })
        guests.put("accommodation", rooms.value().ifBlank { null })
        saveSetup(draft, 2, place, guests, exit)
    }
    button("Continuă") { save(false) }.apply {
        if (wedding) {
            locationStyle(26, 650)
            isSingleLine = false
            topGap(33)
            layoutParams.width = ui.px(456)
            minHeight = ui.controlHeight(65)
            minimumHeight = minHeight
        }
        if (activity.resources.configuration.fontScale <= 1.15f) {
            ui.setupSpacing(ui.content.getChildAt(2) to .55f,
                ui.content.getChildAt(firstLocationField) to 1f, ui.content.getChildAt(cityField) to .65f,
                selected to .55f, estimateLabel to .9f, toggle to 1f, this to 1.25f)
        }
    }
}

private val styles = linkedMapOf("garden" to "Grădină", "modern" to "Modern",
    "traditional" to "Tradițional", "minimal" to "Minimalist")
private val frequencies = linkedMapOf("saptamanal" to "Săptămânal", "zilnic" to "Zilnic", "important" to "Doar ce e important")
private val levels = linkedMapOf("minimal" to "La cerere", "echilibrat" to "Echilibrat", "proactiv" to "Proactiv")
private val concerns = linkedMapOf("buget" to "Bugetul", "timp" to "Timpul", "furnizori" to "Furnizorii",
    "invitati" to "Participanții", "ziua" to "Ziua evenimentului")

private fun WorkspaceFlow.choice(label: String, data: JSONObject, key: String, values: Map<String, String>) {
    fun value() = values[data.optString(key)] ?: data.optString(key)
    val selected = ui.text(value(), 21).apply { gravity = Gravity.START or Gravity.CENTER_VERTICAL }
    val largeText = activity.resources.configuration.fontScale > 1.15f
    val line = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        orientation = if (largeText) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
        val name = ui.text(label, 22, 730, explicitColor = ui.brandColor).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            setCompoundDrawablesRelative(ui.setupIcon(if (key == "weeklyTime") "calendar" else key, 36), null, null, null)
            compoundDrawablePadding = ui.gap(21)
        }
        if (largeText) {
            addView(name, -1, -2)
            selected.setPadding(ui.iconPx(36) + ui.gap(21), ui.gap(5), 0, 0)
            addView(selected, -1, -2)
        } else {
            addView(name, LinearLayout.LayoutParams(0, -2, 1.36f))
            addView(View(activity).apply { setBackgroundColor(ui.setupBorder) }, maxOf(1, ui.px(2)), ui.gap(35))
            selected.setPadding(ui.px(12), 0, 0, 0)
            addView(selected, LinearLayout.LayoutParams(0, -2, 1f))
        }
    }
    val row = LinearLayout(activity).apply {
        minimumHeight = ui.controlHeight(64)
        gravity = Gravity.CENTER_VERTICAL
        setPadding(ui.px(18), ui.gap(8), ui.px(12), ui.gap(8))
        background = ui.formOutline()
        isFocusable = true
        addView(line, LinearLayout.LayoutParams(0, -2, 1f))
        addView(ImageView(activity).apply { setImageDrawable(ui.setupIcon("chevron", 28)); ui.fitIcon(this, 28, ui.gap(28)) }, ui.gap(28), ui.gap(28))
        contentDescription = "$label  ·  ${value()}"
        setOnClickListener {
            AlertDialog.Builder(activity).setTitle(label)
                .setSingleChoiceItems(values.values.toTypedArray(), values.keys.indexOf(data.optString(key))) { dialog, index ->
                    data.put(key, values.keys.elementAt(index))
                    selected.text = value()
                    contentDescription = "$label  ·  ${value()}"
                    dialog.dismiss()
                }.show()
        }
    }
    add(row, if (key == "notifFreq") 20 else 14)
}

private fun JSONObject.selectedStyles(): List<String> {
    val list = optJSONArray("styles") ?: return emptyList()
    return List(list.length()) { list.getString(it) }
}

private data class BudgetReturn(
    val source: String, val kind: String, val initialCurrency: String, val raw: String,
    val budget: String, val style: String, val expanded: Boolean, val choosingCurrency: Boolean,
    val pendingExit: Boolean? = null, val recheckDraft: Boolean = false
) : WorkspaceDraft {
    override fun afterExpiry() = copy(recheckDraft = true)
    override val retryAfterAccessFailure = true

    override fun restore(flow: WorkspaceFlow): Boolean {
        if (flow.event.eventType != kind || "workspace.update" !in flow.event.capabilities) return false
        val draft = JSONObject(source)
        if (draft.optString("workspaceId") != flow.event.id || draft.optString("status") != "draft") return false
        if (pendingExit == null && !recheckDraft) {
            flow.setupBudget(draft, initialCurrency, this)
            return true
        }

        flow.recheckSetup(this, draft, "Verifică bugetul", pendingExit, "budget", budget, "style", style) {
            flow.setupBudget(draft, initialCurrency, this)
        }
        return true
    }
}

// HOME may interrupt a write after Nest accepted it. Only read after membership
// validation. Never replay a mutation on resume or adopt a concurrent version.
private fun WorkspaceFlow.recheckSetup(
    checkpoint: WorkspaceDraft, draft: JSONObject, title: String, pendingExit: Boolean?,
    first: String, firstValue: String, second: String, secondValue: String, edit: () -> Unit
) {
    val workspace = event.id
    val base = path("")
    request(call = { readSetup(base, workspace) }, failure = { error ->
        if (!error.temporaryAccessFailure()) restricted()
        else {
            page(title, { home() })
            text("Nu am putut verifica dacă s-au salvat modificările.")
            retainDuringRestore(checkpoint)
            saveForm = { checkpoint }
            button("Încearcă din nou") { retryPendingForm() }
        }
    }) { current ->
        when {
            current.planId() != draft.planId() || current.optString("status") != "draft" -> openSetup(current)
            current.planVersion() == draft.planVersion() -> edit()
            pendingExit != null && sameStudioValue(current.section(first), JSONObject(firstValue)) &&
                sameStudioValue(current.section(second), JSONObject(secondValue)) ->
                if (pendingExit) home() else openSetup(current)
            else -> {
                edit()
                confirm("Verifică datele",
                    "Datele s-au schimbat pe server. Reîncărcarea înlocuiește modificările locale.",
                    "Reîncarcă") { onboarding() }
            }
        }
    }
}

private fun WorkspaceFlow.setupBudget(draft: JSONObject, initialCurrency: String, prior: BudgetReturn? = null) {
    val budget = prior?.let { JSONObject(it.budget) } ?: draft.section("budget").put("currency", initialCurrency)
    val style = prior?.let { JSONObject(it.style) } ?: draft.section("style")
    var choosingCurrency = prior?.choosingCurrency == true
    lateinit var save: (Boolean) -> Unit
    setupHeader(draft, 3, "Bugetul și stilul") { save(true) }
    val wedding = event.eventType == "wedding"
    val largeText = activity.resources.configuration.fontScale > 1.15f
    val roomy = wedding && !largeText && ui.height >= ui.px(1020)
    fun TextView.budgetStyle(size: Int, weight: Int) {
        fontVariationSettings = "'wght' $weight"
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(size))
    }
    fun View.topGap(size: Int) {
        (layoutParams as? LinearLayout.LayoutParams)?.topMargin = ui.gap(size)
    }
    fun feedback() = android.graphics.drawable.RippleDrawable(
        ColorStateList.valueOf(0x337f627b), null, ui.box(ui.paper))
    if (wedding) {
        val header = ui.content.getChildAt(0) as? LinearLayout
        val saveWidth = ui.px(if (largeText) 220 else 154)
        header?.topGap(6)
        (header?.getChildAt(1) as? TextView)?.apply {
            budgetStyle(31, 760)
            if (!largeText) (layoutParams as? LinearLayout.LayoutParams)?.marginStart =
                (saveWidth - ui.minTouch).coerceAtLeast(0)
        }
        (header?.getChildAt(2) as? Button)?.apply {
            budgetStyle(19, 620)
            isSingleLine = false
            layoutParams.width = saveWidth
            background = feedback()
        }
        ui.content.getChildAt(1)?.apply {
            topGap(11)
            layoutParams.width = ui.px(434)
        }
        (ui.content.getChildAt(2) as? TextView)?.apply {
            topGap(19)
            budgetStyle(21, 550)
            setPadding(ui.px(6),0,0,0)
        }
        (ui.content.getChildAt(3) as? TextView)?.apply {
            topGap(1)
            budgetStyle(53, 770)
            if (roomy) {
                minHeight = ui.gap(69)
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
            }
            setPadding(ui.px(3),0,0,0)
        }
    }
    val estimate = SetupEstimate(this,budget,prior?.raw)
    val amount = estimate.field
    val amountLabel = ui.content.getChildAt(ui.content.indexOfChild(amount) - 1)
    if (wedding) {
        (amountLabel as? TextView)?.apply {
            topGap(if (roomy) 25 else 15)
            setPadding(ui.px(3),0,0,0)
            setTextColor(ui.brandColor)
        }
    }
    ui.content.removeView(amount)
    val money = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL; background = ui.formOutline() }
    amount.background = null
    if (wedding) {
        money.setAddStatesFromChildren(true)
        amount.budgetStyle(27, 540)
        amount.setPadding(ui.px(22), ui.gap(9), ui.px(8), ui.gap(9))
        amount.minHeight = ui.controlHeight(68)
        amount.minimumHeight = amount.minHeight
    }
    amount.setCompoundDrawablesRelative(ui.setupIcon("wallet", if (wedding) 38 else 35), null, null, null)
    amount.compoundDrawablePadding = ui.gap(if (roomy) 32 else 23)
    val editor = FrameLayout(activity).apply {
        setAddStatesFromChildren(true)
        addView(amount, -1, -2)
    }
    if (largeText) {
        money.orientation = LinearLayout.VERTICAL
        money.addView(editor,-1,-2)
    } else money.addView(editor,LinearLayout.LayoutParams(0,-2,1f))
    val currencies = listOf("RON","EUR",initialCurrency).distinct()
    val currency = ui.action(budget.getString("currency"),false) {}.apply {
        background = null
        setCompoundDrawablesRelative(null, null, ui.setupIcon("chevron", 28), null)
        ui.style(this, 23, 560, false, INK)
        setPadding(ui.px(8), 0, ui.px(if (roomy) 21 else 12), 0)
        contentDescription = "Monedă · $text"
        setOnClickListener {
            amount.clearFocus()
            val heading = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(ui.px(28),ui.gap(26),ui.px(28),ui.gap(12))
                addView(ui.text("Monedă",30,720,true).apply { isAccessibilityHeading = true })
                addView(ui.text("Suma rămâne aceeași. Nu se face conversie valutară.",22))
            }
            choosingCurrency = true
            chooseBudgetCurrency(heading, currencies, currencies.indexOf(text.toString())) { index ->
                choosingCurrency = false
                if (index != null) {
                    text = currencies[index]
                    contentDescription = "Monedă · $text"
                    budget.put("currency",text.toString())
                }
            }
        }
    }
    if (wedding) {
        currency.budgetStyle(23, 560)
        currency.background = feedback()
        currency.isSingleLine = false
        currency.minHeight = ui.controlHeight(68)
        currency.minimumHeight = currency.minHeight
    }
    money.addView(View(activity).apply { setBackgroundColor(0xffcbbbc4.toInt()) },
        if (largeText) -1 else ui.px(2), if (largeText) maxOf(1,ui.px(1)) else ui.gap(43))
    money.addView(currency,if (largeText) -1 else ui.px(if (wedding) 130 else 128),-2)
    if (wedding) ui.add(money,ui.px(448),top = ui.gap(15)) else add(money,8)
    estimate.attachIssue(ui)
    val styleHeader = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        if (resources.configuration.fontScale > 1.15f) orientation = LinearLayout.VERTICAL
    }
    val captions = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        if (wedding) setPadding(ui.px(4),0,0,0)
        addView(ui.text("Ce stil vă place?",22,680).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
            if (wedding) {
                budgetStyle(23, 730)
                setTextColor(ui.brandColor)
            }
        })
        addView(ui.text("Alegeți unul sau mai multe.",19).apply {
            gravity = Gravity.START
            if (wedding) {
                budgetStyle(20, 470)
                setTextColor(ui.directoryMuted)
            }
        }, LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.px(if (wedding) 5 else 7) })
    }
    if (styleHeader.orientation == LinearLayout.VERTICAL) styleHeader.addView(captions,-1,-2)
    else styleHeader.addView(captions,LinearLayout.LayoutParams(0,-2,1f))
    if (wedding) ui.add(styleHeader,ui.px(448),top = ui.gap(30)) else add(styleHeader,24)
    val selected = style.selectedStyles().toMutableSet()
    val photos = listOf(R.drawable.setup_style_garden, R.drawable.setup_style_modern,
        R.drawable.setup_style_traditional, R.drawable.setup_style_minimal)
    // Keep a complete selectable tile in view even with large type in landscape.
    val labelPaint = ui.text("", 22, 690).paint
    val widest = styles.values.maxOf { labelPaint.measureText(it) }
    // Scale both axes of the photos together. Give enlarged labels room before switching to one column.
    val minTile = maxOf(ui.minTouch, kotlin.math.ceil(widest).toInt() + ui.px(16))
    val inset = if (wedding) ui.gap(4) else 0
    val gutter = ui.gap(14)
    val maxGrid = ui.px(if (wedding) 460 else 454)
    val required = inset + minTile * 2 + gutter
    val columns = if (required > maxGrid) 1 else 2
    // On tall phones align the two outer edges with the amount field. The
    // compact grid still leaves room for enlarged labels and short viewports.
    val aligned = !largeText && columns == 2 && ui.height >= ui.px(1020) &&
        money.layoutParams.width + inset >= required
    val gridWidth = if (columns == 1) maxOf(ui.gap(454), minTile).coerceAtMost(ui.px(454))
        else if (aligned) money.layoutParams.width + inset
        else maxOf(ui.gap(if (wedding) 460 else 454), required)
    // Centre each compact photo in its half of the amount field, keeping its aspect and tap area.
    val balance = !largeText && columns == 2
    val spare = if (balance) (money.layoutParams.width - gridWidth + inset).coerceAtLeast(0) else 0
    val edge = minOf((spare + gutter) / 4, spare / 2)
    val rowWidth = if (balance) gridWidth - inset + spare else gridWidth
    val maxPhotoHeight = (ui.height * .64f).toInt().coerceAtLeast(ui.minTouch)
    // Place the TalkBack outline below Romanian descenders without moving the next row.
    val focusSpace = if (wedding) 8 else 0
    val tiles = mutableListOf<Pair<ImageView, CheckBox>>()
    val rows = mutableListOf<LinearLayout>()
    styles.entries.chunked(columns).forEachIndexed { rowIndex, entries ->
        val row = LinearLayout(activity).apply {
            if (balance) setPaddingRelative(edge, 0, edge, 0)
            else if (columns == 2) setPaddingRelative(inset, 0, 0, 0)
        }
        rows.add(row)
        entries.forEachIndexed { index, (styleId, label) ->
            val photoIndex = rowIndex * columns + index
            val naturalHeight = if (rowIndex == 0) 194 else 188
            val photoHeight = minOf(maxPhotoHeight, when {
                columns == 1 -> ui.gap(390)
                aligned -> (rowWidth - gutter) * naturalHeight / 444
                else -> ui.gap(naturalHeight)
            })
            val photo = ui.art(photos[photoIndex]).apply {
                scaleType = ImageView.ScaleType.CENTER_CROP
                background = ui.box(ui.paper, radius = 15)
                clipToOutline = true
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }
            val diameter = ui.gap(if (wedding) 36 else 40)
            val mark = ImageView(activity).apply {
                importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
            }
            fun indicate(checked: Boolean) {
                mark.background = ui.box(Color.TRANSPARENT, radius = 22).apply {
                    setColor(if (checked) PLUM else Color.WHITE)
                    setStroke(maxOf(1, ui.px(2)), if (checked) Color.WHITE else PLUM)
                }
                mark.setImageDrawable(if (checked) ui.setupIcon("tick", 24, Color.WHITE) else null)
                ui.fitIcon(mark, 24, diameter)
            }
            val toggle = CheckBox(activity).apply {
                ui.style(this, 22, 650, false, PLUM)
                text = label
                buttonDrawable = null
                background = if (wedding) feedback() else null
                if (wedding) {
                    budgetStyle(22, 690)
                    isSingleLine = false
                    minHeight = ui.minTouch
                    minimumHeight = ui.minTouch
                }
                isSaveEnabled = false
                isChecked = styleId in selected
                indicate(isChecked)
                setPadding(0, photoHeight + ui.px(if (wedding) 7 else 6), 0, ui.px(focusSpace))
                gravity = Gravity.CENTER_HORIZONTAL or Gravity.TOP
                setOnCheckedChangeListener { _, value ->
                    amount.clearFocus()
                    if (value) selected.add(styleId) else selected.remove(styleId)
                    indicate(value)
                }
            }
            tiles.add(photo to toggle)
            val tile = FrameLayout(activity).apply {
                addView(photo, -1, photoHeight)
                addView(mark, FrameLayout.LayoutParams(diameter, diameter, Gravity.END or Gravity.TOP).apply {
                    topMargin = ui.gap(if (wedding) 12 else 10)
                    marginEnd = ui.gap(if (wedding) 14 else 12)
                })
                addView(toggle, -1, -2)
            }
            row.addView(tile, LinearLayout.LayoutParams(0, -2, 1f).apply {
                if (index > 0) marginStart = gutter + spare - 2 * edge
            })
        }
        val gap = when {
            rowIndex > 0 -> if (roomy) 24 else 18
            wedding -> 22
            else -> 26
        }
        ui.add(row, rowWidth, top = ui.gap(gap) - if (rowIndex > 0) ui.px(focusSpace) else 0)
    }
    val options = setupOptions(budget, style, selected, styleHeader, prior?.expanded == true)
    saveForm = {
        val expanded = options.checkpoint()
        style.put("styles", JSONArray(selected.toList()))
        BudgetReturn(draft.toString(), event.eventType, initialCurrency, estimate.rawText(),
            budget.toString(), style.toString(), expanded, choosingCurrency)
    }
    if (choosingCurrency) currency.performClick()
    if (wedding) (styleHeader.getChildAt(1) as? Button)?.apply {
        budgetStyle(19, 600)
        isSingleLine = false
        if (!largeText) layoutParams.width = ui.px(184)
    }
    add(Space(activity), 6)
    save = save@{ exit ->
        val value = estimate.read() ?: return@save
        if (!options.validate()) return@save
        if (value.isBlank()) {
            budget.remove("budget")
            budget.remove("amount")
        } else {
            budget.put("budget", value)
            if (budget.has("amount")) {
                if (budget.opt("amount") is Number) budget.put("amount", value.toBigDecimal())
                else budget.put("amount", value)
            }
        }
        style.put("styles", JSONArray(selected.toList()))
        // Keep only plain input while the request is in flight. A normal page
        // transition clears it, and denied access clears the selected event.
        retainDuringRestore(BudgetReturn(draft.toString(), event.eventType, initialCurrency,
            estimate.rawText(), budget.put("confirmed", true).toString(), style.put("confirmed", true).toString(),
            options.expanded(), choosingCurrency, pendingExit = exit))
        saveSetup(draft, 3, budget, style, exit)
    }
    button("Continuă") { save(false) }.apply {
        if (wedding) {
            budgetStyle(26, 650)
            isSingleLine = false
            topGap((if (roomy) 47 else 41) - focusSpace)
            layoutParams.width = ui.px(460)
        }
        if (balance) {
            val spacers = ui.setupSpacing(
                ui.content.getChildAt(1) to .5f, ui.content.getChildAt(2) to .5f,
                amountLabel to 1f, styleHeader to 1f, rows[0] to 1f, rows[1] to 1.25f, this to 1.5f
            )
            if (wedding || aligned) fitBudgetGrid(ui, this, tiles, spacers, options.expanded)
        }
    }
}

// Insets may settle several layouts after rotation. Always recompute from the
// untrimmed grid, including when a taller viewport becomes available again.
private fun fitBudgetGrid(ui: EntryUi, next: View, tiles: List<Pair<ImageView, CheckBox>>,
                          spacers: List<Space>, expanded: () -> Boolean) {
    val layout = next.layoutParams as LinearLayout.LayoutParams
    val originalGap = layout.topMargin
    val originals = tiles.map { (photo, toggle) -> photo.layoutParams.height to toggle.paddingTop }
    val fit = object : ViewTreeObserver.OnPreDrawListener, View.OnAttachStateChangeListener {
        private var fullBottom = 0
        private var lastHeight = 0

        override fun onViewAttachedToWindow(view: View) {
            view.viewTreeObserver.addOnPreDrawListener(this)
        }

        override fun onViewDetachedFromWindow(view: View) {
            view.viewTreeObserver.removeOnPreDrawListener(this)
        }

        override fun onPreDraw(): Boolean {
            val available = ui.scroll.height
            if (available == lastHeight || expanded() ||
                next.rootWindowInsets?.isVisible(WindowInsets.Type.ime()) == true) return true
            if (fullBottom == 0) fullBottom = next.bottom - spacers.sumOf { it.height }
            lastHeight = available
            val overflow = fullBottom - available
            val needed = if (overflow > 0) overflow + ui.px(8) else 0
            val gap = minOf(needed, (originalGap - ui.px(14)).coerceAtLeast(0))
            val trim = (needed - gap + 1) / 2
            // Use scrolling instead of excessive cropping on short displays.
            val fits = trim <= ui.px(36)
            val margin = originalGap - if (fits) gap else 0
            val crop = if (fits) trim else 0
            if (layout.topMargin == margin && tiles.first().first.layoutParams.height == originals.first().first - crop)
                return true
            layout.topMargin = margin
            next.layoutParams = layout
            tiles.forEachIndexed { index, (photo, toggle) ->
                val (height, padding) = originals[index]
                photo.layoutParams = photo.layoutParams.apply { this.height = height - crop }
                toggle.setPadding(0, padding - crop, 0, toggle.paddingBottom)
            }
            return false
        }
    }
    next.addOnAttachStateChangeListener(fit)
    if (next.isAttachedToWindow) fit.onViewAttachedToWindow(next)
}

private data class PreferencesReturn(
    val source: String, val kind: String, val progress: String, val preferences: String,
    val helpers: String, val expanded: Boolean, val pendingExit: Boolean? = null,
    val recheckDraft: Boolean = false
) : WorkspaceDraft {
    override val retryAfterAccessFailure = true
    override fun afterExpiry() = copy(recheckDraft = true)

    override fun restore(flow: WorkspaceFlow): Boolean {
        if (flow.event.eventType != kind || "workspace.update" !in flow.event.capabilities) return false
        val draft = JSONObject(source)
        if (draft.optString("workspaceId") != flow.event.id || draft.optString("status") != "draft") return false
        if (pendingExit == null && !recheckDraft) flow.setupPreferences(draft, this)
        else flow.recheckSetup(this, draft, "Verifică preferințele", pendingExit,
            "existingProgress", progress, "planningPreferences", preferences) {
            flow.setupPreferences(draft, this)
        }
        return true
    }
}

private fun WorkspaceFlow.setupPreferences(draft: JSONObject, prior: PreferencesReturn? = null) {
    val progress = prior?.let { JSONObject(it.progress) } ?: draft.section("existingProgress")
    val preferences = prior?.let { JSONObject(it.preferences) } ?: draft.section("planningPreferences")
    lateinit var save: (Boolean) -> Unit
    setupHeader(draft, 4, "Ce ați rezolvat?") { save(true) }
    val normalText = activity.resources.configuration.fontScale <= 1.15f
    fun done(label: String, key: String, planningKey: String = key) {
        // Planning reads guest_list before guestList. Keep a legacy key in sync only
        // when already present, and read the planner's value before the mobile alias.
        val legacyList = key == "guestlist" && !progress.isNull("guest_list")
        val planned = progress.optBoolean(planningKey, progress.optBoolean(key))
        val value = if (legacyList) progress.optBoolean("guest_list", planned) else planned
        val control = check(label, value)
        control.background = ui.formOutline()
        control.minHeight = ui.controlHeight(67)
        control.setPadding(ui.px(18),ui.gap(6),ui.px(12),ui.gap(6))
        control.buttonDrawable = null
        // The compound drawable resets child bounds. Scale the full pair together.
        val green = if (ui.dark) 0xffc7efce.toInt() else 0xff48632d.toInt()
        val tick = LayerDrawable(arrayOf(ui.box(green, radius = 6),
            ui.setupIcon("tick", 24, if (ui.dark) ui.paper else Color.WHITE))).apply {
            setLayerInset(1, ui.iconPx(5), ui.iconPx(5), ui.iconPx(5), ui.iconPx(5))
        }
        val box = StateListDrawable().apply {
            addState(intArrayOf(android.R.attr.state_checked), tick)
            addState(intArrayOf(), ui.box(ui.paper, ui.brandColor, 6))
        }
        val symbols = LayerDrawable(arrayOf(box, ui.setupIcon(if (key == "agenda") "calendar" else key, 38))).apply {
            setLayerInset(0, 0, ui.iconPx(4), ui.iconPx(64), ui.iconPx(4))
            setLayerInset(1, ui.iconPx(59), 0, 0, 0)
            setBounds(0, 0, ui.iconPx(97), ui.iconPx(41))
        }
        control.setCompoundDrawablesRelative(symbols, null, null, null)
        control.compoundDrawablePadding = ui.gap(23)
        control.setOnCheckedChangeListener { _, selected ->
            progress.put(key, selected).put(planningKey, selected)
            if (legacyList) progress.put("guest_list", selected)
        }
        if (progress.has(key)) progress.put(key, value)
        progress.put(planningKey, value)
    }
    val first = ui.content.childCount
    done("Locație rezervată", "venue")
    if (event.eventType == "conference" || event.eventType == "corporate") {
        done("Program stabilit", "agenda")
        done("Vorbitori confirmați", "speakers")
    } else {
        done("Fotograf ales", "photo", "photoVideo")
        done("Muzică aleasă", "music", "entertainment")
    }
    done("Lista începută", "guestlist", "guestList")
    val heading = ui.text("Preferințe",34,730,true).apply { gravity = Gravity.START }
    add(heading, 26)
    for ((key, default) in mapOf("notifFreq" to "saptamanal", "aiLevel" to "minimal", "concern" to "buget"))
        if (preferences.optString(key).isBlank()) preferences.put(key, default)
    choice("Notificări", preferences, "notifFreq", frequencies)
    choice("Asistent AI", preferences, "aiLevel", levels)
    choice("Prioritate", preferences, "concern", concerns)
    lateinit var more: Button
    var extra = emptyList<View>()
    more = ui.action("Alte detalii",false,true) {
        val expand = extra.first().visibility != View.VISIBLE
        extra.forEach { it.visibility = if (expand) View.VISIBLE else View.GONE }
        more.text = if (expand) "Ascunde detaliile" else "Alte detalii"
        more.post { ui.scroll.smoothScrollTo(0, if (expand) more.top else 0) }
    }
    add(more,12)
    val start = ui.content.childCount
    text("Ce mai este pregătit?",true).isAccessibilityHeading = true
    fun detail(label: String, key: String) {
        check(label,progress.optBoolean(key)).setOnCheckedChangeListener { _, checked ->
            progress.put(key,checked)
        }
    }
    detail("Catering ales", "catering")
    detail("Videograf ales", "video")
    detail("Organizator contractat", "planner")
    detail("Invitații create", "invitations")
    if (preferences.planString("weeklyTime") == null) preferences.put("weeklyTime","3-5")
    choice("Timp pe săptămână",preferences,"weeklyTime",
        linkedMapOf("1-3" to "1–3 ore","3-5" to "3–5 ore","5+" to "Peste 5 ore"))
    val initialHelpers = prior?.helpers ?: preferences.planString("helpers").orEmpty()
    val helpers = input("Cine te ajută?",initialHelpers,limit=maxOf(240,initialHelpers.length))
    extra = (start until ui.content.childCount).map { ui.content.getChildAt(it) }
    if (prior?.expanded == true) more.text = "Ascunde detaliile"
    else extra.forEach { it.visibility = View.GONE }
    fun checkpoint(exit: Boolean? = null) =
        PreferencesReturn(draft.toString(), event.eventType, progress.toString(), preferences.toString(),
            helpers.text.toString(), extra.first().visibility == View.VISIBLE, pendingExit = exit)
    saveForm = { checkpoint() }
    save = { exit ->
        if (helpers.value().isNotBlank() || preferences.has("helpers")) preferences.put("helpers",helpers.value())
        progress.put("confirmed", true)
        preferences.put("confirmed", true)
        retainDuringRestore(checkpoint(exit))
        saveSetup(draft, 4, progress, preferences, exit)
    }
    val verify = button("Verifică detaliile") { save(false) }
    verify.isSingleLine = false
    verify.layoutParams.width = ui.px(460)
    if (normalText) {
        // The root includes the cutout. Use the scroll viewport once insets settle.
        val title = ui.content.getChildAt(first - 1)
        val venue = ui.content.getChildAt(first)
        fun gap(view: View, size: Int) {
            val params = view.layoutParams as LinearLayout.LayoutParams
            if (params.topMargin != ui.gap(size)) {
                params.topMargin = ui.gap(size)
                view.layoutParams = params
            }
        }
        fun fit(height: Int) {
            val roomy = height >= ui.px(1024)
            gap(title, if (roomy) 24 else 8)
            gap(venue, if (roomy) 35 else 12)
            gap(heading, if (roomy) 40 else 14)
            gap(verify, if (roomy) 30 else 8)
        }
        verify.fitSetupViewport(ui.scroll, ::fit)
        ui.setupSpacing(title to .5f, venue to .75f, heading to 1f, more to .65f, verify to .9f)
    }
}

internal fun View.fitSetupViewport(viewport: ScrollView, fit: (Int) -> Unit) {
    val resize = View.OnLayoutChangeListener { _, _, top, _, bottom, _, _, _, _ ->
        if (viewport.rootWindowInsets?.isVisible(WindowInsets.Type.ime()) != true) fit(bottom - top)
    }
    fit(viewport.height)
    viewport.addOnLayoutChangeListener(resize)
    addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
        override fun onViewAttachedToWindow(view: View) = Unit
        override fun onViewDetachedFromWindow(view: View) = viewport.removeOnLayoutChangeListener(resize)
    })
}

// PendingForm checks account and workspace. Re-read the current version without
// retaining consent or replaying a completion request after configuration changes.
internal object WeddingSetupReturn : WorkspaceDraft {
    override fun afterExpiry() = this
    override val retryAfterAccessFailure = true
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (flow.event.eventType != "wedding" || "workspace.update" !in flow.event.capabilities) return false
        flow.onboarding()
        return true
    }
}

private data class SetupMomentReturn(
    val kind: String, val id: String, val version: Int, val moment: String
) : WorkspaceDraft {
    override val retryAfterAccessFailure = true
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (flow.event.eventType != kind || "workspace.update" !in flow.event.capabilities) return false
        val workspace = flow.event.id
        val base = flow.path("")
        flow.resumeReadOnReturn(this) {
            flow.request(call = { readSetup(base, workspace) }, failure = { error ->
                if (error is ApiError && error.status in setOf(403, 404)) flow.restricted()
                else {
                    flow.sectionPage("Detaliile evenimentului", { flow.home() })
                    flow.saveForm = { this }
                    flow.text("Nu am putut verifica detaliile evenimentului.")
                    flow.button("Încearcă din nou") { restore(flow) }
                }
            }) { current ->
                when {
                    current.planId() != id -> flow.home()
                    current.optString("status") != "draft" -> flow.openSetup(current)
                    current.planVersion() == version && current.nextPage() == 5 ->
                        flow.setupSummary(current, moment)
                    else -> {
                        // Never merge a local edit into a different server revision.
                        flow.sectionPage("Detaliile s-au schimbat", { flow.home() })
                        flow.protectPrivateForm(blockCapture = false)
                        flow.saveForm = { this }
                        flow.text("Poți copia numele momentului înainte de a reîncărca detaliile.")
                        flow.text(moment, true).setTextIsSelectable(true)
                        flow.button("Reîncarcă detaliile") { flow.onboarding() }
                    }
                }
            }
        }
        return true
    }
}

private fun WorkspaceFlow.setupSummary(draft: JSONObject, typedMoment: String? = null) {
    val couple = draft.getJSONObject("couple")
    val dates = draft.getJSONObject("dateEvents")
    val place = draft.getJSONObject("location")
    val guests = draft.getJSONObject("guests")
    val budget = draft.getJSONObject("budget")
    val style = draft.getJSONObject("style")
    val progress = draft.getJSONObject("existingProgress")
    val prefs = draft.getJSONObject("planningPreferences")
    val wedding = event.eventType == "wedding"
    sectionPage(if (wedding) "Detaliile nunții" else "Detaliile evenimentului", { home() }, startTitle = wedding)
    if (wedding) saveForm = { WeddingSetupReturn }
    val standard = wedding && activity.resources.configuration.fontScale <= 1.15f
    val skyline = ui.art(R.drawable.onboarding_skyline).apply {
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    ui.add(skyline, ui.gap(450), ui.gap(if (standard) 244 else 222), ui.gap(if (standard) 23 else 15))
    add(ui.text(couple.optString("title").ifBlank { event.title }, 60, 810, true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    }, if (standard) 24 else 17)
    var firstRow = true
    fun summary(index: Int, label: String, vararg parts: String?) {
        val detail = parts.filterNotNull().filter { it.isNotBlank() }.joinToString(" · ").ifBlank { "Nespecificat" }
        val icon = listOf("calendar", "people", "coins", "settings")[index-1]
        if (!firstRow) ui.add(View(activity).apply { setBackgroundColor(ui.setupBorder) },
            ui.px(444), maxOf(1, ui.px(1)))
        val row = card(label, detail) { editSetup(draft, index) }
        val words = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            while (row.childCount > 0) {
                val item = row.getChildAt(0)
                row.removeViewAt(0)
                addView(item, -1, -2)
            }
        }
        row.apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            background = null
            setPadding(ui.px(9), ui.gap(16), ui.px(10), ui.gap(16))
            minimumHeight = ui.controlHeight(if (standard) 105 else 108)
            layoutParams = (layoutParams as LinearLayout.LayoutParams).apply { topMargin = if (firstRow) ui.gap(if (standard) 38 else 14) else 0 }
            addView(ImageView(activity).apply { setImageDrawable(ui.setupIcon(icon, 43)); ui.fitIcon(this, 43, ui.gap(43)) }, ui.gap(43), ui.gap(43))
            val gap = ui.gap(if (resources.configuration.fontScale > 1.15f) 12 else 34)
            addView(words, LinearLayout.LayoutParams(0, -2, 1f).apply {
                marginStart = gap
                marginEnd = ui.px(8)
            })
            addView(ImageView(activity).apply { setImageDrawable(ui.setupIcon("edit", 32)); ui.fitIcon(this, 32, ui.gap(32)) }, ui.gap(32), ui.gap(32))
        }
        firstRow = false
    }
    val date = (dates.planString("date") ?: dates.planString("exactDate"))?.let { raw ->
        runCatching { java.time.LocalDate.parse(raw).format(entryDateFormat) }.getOrDefault(raw)
    }
    val partners = listOfNotNull(couple.planString("partnerOne"),couple.planString("partnerTwo"))
    val title = couple.planString("title") ?: event.title
    summary(1, "Numele și data",
        if (wedding) partners.takeUnless { names -> names.all { title.contains(it,ignoreCase = true) } }
            ?.joinToString(" și ") else couple.planString("organizerName") ?: event.organizerName,
        date ?: "Data nu e stabilită")
    val count = guests.optString("guestCount").toIntOrNull()
    val people = count?.let {
        when {
            it == 1 -> "O persoană"
            it != 0 && (it % 100 == 0 || it % 100 >= 20) -> "$it de persoane"
            else -> "$it persoane"
        }
    }
    summary(2, if (wedding) "Locul și invitații" else "Locul și participanții",
        place.planString("city") ?: place.planString("country"),place.planString("venue"),people)
    val unit = when (val currency = budget.planString("currency")) {
        "RON" -> "lei"
        else -> currency.orEmpty()
    }
    summary(3, "Bugetul și stilul", budget.setupAmount().displayEstimate().takeIf { it.isNotBlank() }?.let { "$it $unit".trim() },
        style.selectedStyles().joinToString { styles[it] ?: extraSetupStyles[it] ?: it })
    val frequency = prefs.planString("notifFreq")
    summary(4, "Progres și preferințe", if (progress.optBoolean("venue")) "Locație rezervată" else null,
        if (frequency == "saptamanal") "Rezumat săptămânal" else frequencies[frequency],
        levels[prefs.optString("aiLevel")].takeUnless { prefs.optString("aiLevel") == "minimal" },
        concerns[prefs.optString("concern")].takeUnless { prefs.optString("concern") == "buget" })
    // Nest creates operational events only on completion. Without a custom
    // moment a conference cannot have a run sheet or an attendance session.
    val extras = dates.optJSONArray("extraEvents") ?: JSONArray()
    val names = List(extras.length()) { extras.optString(it) }.filter(String::isNotBlank)
    if (names.isNotEmpty()) summary(1, "Momentele zilei", names.joinToString(" · "))
    val conference = event.eventType == "conference"
    val primary = if (!wedding && names.isEmpty()) {
        text("Programul și prezența au nevoie de un moment al evenimentului.")
        if (dates.optString("date").isNotBlank())
            text("Ora inițială atribuită de server este 12:00 UTC. Poți stabili orele în program.")
        input(if (conference) "Sesiune principală" else "Moment principal, opțional",
            typedMoment ?: if (conference) couple.optString("title").ifBlank { event.title }.take(100) else "", limit = 100)
    } else null
    if (primary != null) {
        protectPrivateForm(blockCapture = false)
        saveForm = { SetupMomentReturn(event.eventType, draft.planId(), draft.planVersion(), primary.text.toString()) }
    }
    val canGenerate = wedding && "planning.generate" in event.capabilities && "planning.read" in event.capabilities
    val ai = if (canGenerate) check("Permite serviciului AI să folosească detaliile evenimentului pentru plan").apply {
        isSaveEnabled = false
        isChecked = false
        if (standard) (layoutParams as LinearLayout.LayoutParams).topMargin = 0
    } else null
    if (!wedding) {
        text("Pentru acest tip de eveniment poți construi planul manual, sarcină cu sarcină.")
        peopleStretch()
        button("Înapoi acasă", false) { home() }
    }
    val route = path("/onboarding")
    val workspace = event.id
    val submit = button(if (canGenerate) "Generează planul" else "Finalizează configurarea") {
        if (budget.requiresEstimateReview()) {
            editSetup(draft, 3)
            return@button
        }
        if (draft.needsEventAlignment(event.eventType) ||
            couple.optString("eventType", dates.optString("eventType")) != event.eventType ||
            (!wedding && listOf("civil", "religious", "reception").any { dates.opt(it) != false })) {
            message("Verifică tipul evenimentului și momentele zilei înainte de finalizare.")
            editSetup(draft, 1)
        } else {
            val allowAi = ai?.isChecked == true
            val name = primary?.value().orEmpty()
            if (conference && primary != null && name.isBlank()) {
                primary.error = "Introdu numele sesiunii."
                return@button
            }
            val intent = EventEntryIntent(activity, access.identity.userId, "$route/complete", body("id" to draft.planId()))
            request(call = {
                var version = draft.planVersion()
                if (name.isNotEmpty()) {
                    val updated = draft.section("dateEvents").put("extraEvents", JSONArray().put(name))
                    val saved = fetch(route, "PATCH", body("dateEvents" to updated), version) as JSONObject
                    val current = readSetup(route.removeSuffix("/onboarding"), workspace)
                    if (current.planVersion() != saved.planVersion() ||
                        current.getJSONObject("dateEvents").optJSONArray("extraEvents")?.toString() !=
                        updated.getJSONArray("extraEvents").toString()) throw ApiError("VERSION_CONFLICT", 412)
                    version = current.planVersion()
                }
                val complete = fetch("$route/complete", "POST", JSONObject(), version, intent.key()) as JSONObject
                require(complete.getBoolean("completed") && complete.getString("planGeneration") == "not_started")
                readSetup(route.removeSuffix("/onboarding"), workspace).also { require(it.getString("status") == "ready") }
                    .also { intent.complete() }
            }, failure = { error ->
                if (error is ApiError && error.status in listOf(403, 404)) restricted()
                else setupFailure(error)
            }) {
                if (canGenerate) startGeneration(it,allowAi) else select(workspace)
            }
        }
    }
    submit.isSingleLine = false
    if (wedding) {
        submit.layoutParams.width = ui.px(450)
        submit.minHeight = ui.controlHeight(70)
        if (standard) {
            (submit.layoutParams as LinearLayout.LayoutParams).topMargin = ui.gap(if (canGenerate) 4 else 30)
            submit.fitSetupViewport(ui.scroll) { height ->
                // Measure the actual rows and touch targets after layout. Only the
                // illustration can shrink. Longer summaries remain scrollable.
                submit.post {
                    if (submit.isAttachedToWindow && height == ui.scroll.height && submit.bottom > 0) {
                        val controls = submit.bottom - skyline.height
                        val artHeight = (height - controls - ui.px(9)).coerceIn(ui.gap(160), ui.gap(244))
                        if (skyline.layoutParams.height != artHeight)
                            skyline.layoutParams = skyline.layoutParams.apply { this.height = artHeight }
                    }
                }
            }
        }
    }
}
