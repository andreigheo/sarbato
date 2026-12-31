package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONObject
import java.text.Normalizer
import java.time.LocalDate

internal fun WorkspaceFlow.platformHeading() {
    val shield = object : View(activity) {
        private val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            color = ui.brandColor
            strokeWidth = 2f
            strokeJoin = Paint.Join.ROUND
            strokeCap = Paint.Cap.ROUND
        }
        private val emblem = Path().apply {
            moveTo(24f,12f)
            quadTo(28f,14f,34f,15f)
            lineTo(34f,22f)
            quadTo(34f,31f,24f,36f)
            quadTo(14f,31f,14f,22f)
            lineTo(14f,15f)
            quadTo(20f,14f,24f,12f)
            close()
            moveTo(20f,24f)
            lineTo(23f,27f)
            lineTo(28f,21f)
        }
        override fun onDraw(canvas: Canvas) {
            val side = minOf(ui.iconPx(114), width, height)
            canvas.translate((width - side) / 2f, (height - side) / 2f)
            canvas.scale(side / 48f, side / 48f)
            canvas.drawPath(emblem,pen)
        }
    }.apply {
        background = ui.box(ui.directoryTint,radius=60)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    line.addView(shield,ui.gap(114),ui.gap(114))
    line.addView(ui.text("Acces intern",44,760,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    },LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(20) })
    ui.add(line,ui.px(450),top=ui.gap(24))
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) },ui.px(446),ui.gap(2),ui.gap(22))
}

internal fun WorkspaceFlow.platformArea(key: String,title: String,count: Int?,open: () -> Unit) {
    val symbol = when (key) {
        "users" -> R.drawable.workspace_people
        "workspaces" -> R.drawable.studio_layers
        "vendor-organizations" -> R.drawable.role_service
        "support-cases" -> R.drawable.mail
        "incidents" -> R.drawable.login_warning
        "security-alerts" -> R.drawable.workspace_bell
        "review-moderation" -> R.drawable.people_directory_filter
        "data-subject-requests" -> R.drawable.plan_task_assignee
        "subscription-products" -> R.drawable.vendor_plan
        "retention-runs" -> R.drawable.reset_clock
        "backups","restores" -> R.drawable.document_folder
        else -> R.drawable.studio_layers
    }
    val line = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(78)
        setPadding(0,ui.gap(12),0,ui.gap(12))
        isFocusable = true
        setOnClickListener { open() }
    }
    fun mark(id: Int,size: Int) {
        val edge = ui.gap(size)
        line.addView(ImageView(activity).apply {
            setImageResource(id)
            setColorFilter(ui.ink)
            ui.fitIcon(this, size, edge)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        },edge,edge)
    }
    mark(symbol,40)
    line.addView(ui.text(title,27,640).apply {
        gravity = Gravity.START
    },LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(32) })
    if (count != null) {
        val quantity = ui.text(count.toString(),21,600,false,ui.directoryMuted)
        if (key in setOf("incidents","support-cases","security-alerts"))
            quantity.contentDescription = "Deschise · $count"
        line.addView(quantity,LinearLayout.LayoutParams(-2,-2).apply { marginEnd = ui.gap(12) })
    }
    mark(R.drawable.people_directory_next,23)
    add(line,0)
    val indent = ui.gap(40) + ui.gap(32)
    val rule = View(activity).apply {
        background = android.graphics.drawable.InsetDrawable(android.graphics.drawable.ColorDrawable(ui.directoryRule),
            indent,0,0,0)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    ui.add(rule,ui.px(444),maxOf(1,ui.px(1)))
}

private fun String.platformKey(): String = Normalizer.normalize(lowercase(planRo),Normalizer.Form.NFD)
    .replace(Regex("\\p{M}+"),"").trim()

internal fun JSONObject.matchesDirectory(area: String,term: String): Boolean {
    val key = term.platformKey()
    return key.isEmpty() || listOfNotNull(platformLabel(area),platformDetailLine(),platformEventDate(),
        planString("timezone"),planString("country")?.maskedText(),planString("legalName")?.maskedText(),
        if (area == "support-cases") planString("id")?.take(8)?.let { "#$it" } else null,
        if (area == "review-moderation") moderationSource() else null).any { it.platformKey().contains(key) }
}

internal fun JSONObject.platformEventDate(): String? {
    val day = optJSONObject("eventProfile")?.planString("eventDate") ?: planString("weddingDate") ?: return null
    return runCatching { LocalDate.parse(day.take(10)).planDate() }.getOrNull()
}

internal fun WorkspaceFlow.platformSearch(query: String,applyFilter: (String) -> Unit) {
    val term = formInput(text("Caută în rezultate",true),query,
        InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS,160).apply {
        importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
        importantForContentCapture = View.IMPORTANT_FOR_CONTENT_CAPTURE_NO
        imeOptions = EditorInfo.IME_ACTION_SEARCH or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
        setSingleLine()
        val search = requireNotNull(activity.getDrawable(R.drawable.people_directory_search)).mutate()
        search.setTint(ui.ink)
        search.setBounds(0, 0, ui.iconPx(30), ui.iconPx(30))
        setCompoundDrawablesRelative(search,null,null,null)
        compoundDrawablePadding = ui.gap(12)
        setOnEditorActionListener { _,action,_ ->
            if (action == EditorInfo.IME_ACTION_SEARCH) {
                applyFilter(clean())
                true
            } else false
        }
    }
    fun action(title: String,click: () -> Unit) =
        ui.action(title,false,click=click).apply {
            ui.style(this,21,640,false,PLUM)
            background = ui.box(ui.directoryTint,radius=14)
            setPadding(ui.gap(12),ui.gap(6),ui.gap(12),ui.gap(6))
            minWidth = ui.minTouch
            minimumWidth = ui.minTouch
            minHeight = ui.minTouch
            minimumHeight = ui.minTouch
        }
    val actions = listOfNotNull(action("Caută") { applyFilter(term.clean()) },
        if (query.isNotBlank()) action("Șterge căutarea") { applyFilter("") } else null)
    val gap = ui.gap(8)
    val buttonsWidth = actions.sumOf {
        maxOf(ui.minTouch,kotlin.math.ceil(it.paint.measureText(it.text.toString())).toInt() + it.paddingLeft + it.paddingRight) + gap
    }
    val inline = ui.px(444) - buttonsWidth >= 4 * ui.minTouch && activity.resources.configuration.fontScale <= 1.15f
    val controls = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    if (inline) controls.addView(term,LinearLayout.LayoutParams(0,-2,1f)) else add(term,8)
    if (!inline && buttonsWidth > ui.px(444)) controls.orientation = LinearLayout.VERTICAL
    for (control in actions) {
        val params = when {
            inline -> LinearLayout.LayoutParams(-2,-2).apply { marginStart = gap }
            controls.orientation == LinearLayout.VERTICAL -> LinearLayout.LayoutParams(-1,-2).apply {
                if (controls.childCount > 0) topMargin = gap
            }
            else -> LinearLayout.LayoutParams(0,-2,1f).apply { if (controls.childCount > 0) marginStart = gap }
        }
        controls.addView(control,params)
    }
    add(controls,8)
}

internal fun WorkspaceFlow.platformIdentity(area: String,item: JSONObject,open: (() -> Unit)? = null) {
    val label = item.platformLabel(area)
    val large = open == null
    val person = area == "users" || area == "vendor-organizations"
    val active = item.state() == "ACTIVE"
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(if (large) 152 else 124)
        setPadding(0,ui.gap(15),0,ui.gap(15))
        if (open != null) {
            isFocusable = true
            setOnClickListener { open() }
        }
    }
    if (person || !large) {
        val size = if (large) 96 else 76
        val edge = ui.gap(size)
        val avatar = if (person) personAvatar(label,size) else ImageView(activity).apply {
            setImageResource(R.drawable.calendar)
            setColorFilter(ui.ink)
            background = ui.box(if (!active) ui.directoryTint else if (ui.dark) 0xff284431.toInt() else 0xffdaead2.toInt(),radius=size)
            ui.fitIcon(this, 38, edge)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        val side = if (avatar is android.widget.TextView) maxOf(edge,
            avatar.paint.measureText(avatar.text.toString()).toInt() + ui.gap(12),avatar.lineHeight + ui.gap(8)) else edge
        // The full name remains visible even if enlarged initials would crowd it out.
        if (side <= ui.px(120)) row.addView(avatar,LinearLayout.LayoutParams(side,side).apply { marginEnd = ui.gap(19) })
    }
    val stack = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    stack.addView(ui.text(label,if (large) 40 else 31,760,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = large
    },-1,-2)
    if (!person) {
        val place = item.optJSONObject("eventProfile")?.planString("location")?.maskedText()
        val info = listOfNotNull(item.platformEventDate(),place).joinToString(" · ")
        if (info.isNotBlank()) stack.addView(ui.text(info,21,490,false,ui.directoryMuted).apply {
            gravity = Gravity.START
        },-1,-2)
    }
    if (area == "vendor-organizations") item.planString("country")?.let { country ->
        val place = ui.text(country.maskedText(),21,530,false,ui.directoryMuted).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            setCompoundDrawablesRelative(ui.setupIcon("venue",25,ui.directoryMuted),null,null,null)
            compoundDrawablePadding = ui.gap(7)
        }
        stack.addView(place,LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(6) })
    }
    val state = ui.text(item.state().platformStatus(),20,580).apply {
        background = ui.box(if (!active) ui.directoryTint else if (ui.dark) 0xff284431.toInt() else 0xffdaead2.toInt(),radius=24)
        if (active) {
            setCompoundDrawablesRelative(ui.setupIcon("tick",23,ui.ink),null,null,null)
            compoundDrawablePadding = ui.gap(6)
        }
        setPadding(ui.gap(12),ui.gap(5),ui.gap(12),ui.gap(5))
    }
    row.addView(stack,LinearLayout.LayoutParams(0,-2,1f))
    if (person || large || activity.resources.configuration.fontScale > 1.15f ||
        state.paint.measureText(state.text.toString()) + state.compoundPaddingLeft + state.compoundPaddingRight > ui.px(126))
        stack.addView(state,LinearLayout.LayoutParams(-2,-2).apply { topMargin = ui.gap(6) })
    else row.addView(state)
    if (open != null) row.addView(ImageView(activity).apply {
        setImageResource(R.drawable.people_directory_next)
        setColorFilter(ui.ink)
        ui.fitIcon(this, 24, ui.gap(24))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },ui.gap(24),ui.gap(24))
    add(row,5)
    directoryDivider()
}


internal fun WorkspaceFlow.platformFact(label: String,value: String,icon: Int,service: Boolean = false) {
    val line = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(100)
        setPadding(0,ui.gap(10),0,ui.gap(10))
        isScreenReaderFocusable = true
    }
    line.addView(ImageView(activity).apply {
        setImageResource(icon)
        setColorFilter(ui.ink)
        ui.fitIcon(this, 42, ui.gap(42))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },ui.gap(42),ui.gap(42))
    val body = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        fun factLine(text: String, primary: Boolean) {
            val field = if (primary) ui.text(text,29,730,true) else ui.text(text,22,510,false,ui.directoryMuted)
            field.gravity = Gravity.START
            addView(field,-1,-2)
        }
        factLine(label,service)
        factLine(value,!service)
    }
    line.addView(body,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(28) })
    add(line,0)
    directoryDivider()
}
