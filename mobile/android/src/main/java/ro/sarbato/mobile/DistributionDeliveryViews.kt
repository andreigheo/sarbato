package ro.sarbato.mobile

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONObject

private val EntryUi.reachedColor get() = if (dark) 0xffb1dc9f.toInt() else 0xff316e2c.toInt()
private val EntryUi.failedColor get() = if (dark) 0xffffb29e.toInt() else 0xffa02e13.toInt()
private val EntryUi.failedTint get() = if (dark) 0xff4b2824.toInt() else 0xfffce6d9.toInt()

internal fun WorkspaceFlow.deliveryProgress(total: Int,reached: Int,failed: Int) {
    val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
    val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val icon = ImageView(activity).apply {
        val positive = reached > 0
        if (positive) setImageDrawable(ui.setupIcon("tick",48,0xffffffff.toInt())) else {
            setImageResource(if (failed > 0) R.drawable.login_warning else R.drawable.mail)
            setColorFilter(if (failed > 0) ui.failedColor else ui.ink)
        }
        background = ui.box(when {
            positive -> 0xff44813b.toInt()
            failed > 0 -> ui.failedTint
            else -> ui.directoryTint
        },radius=40)
        ui.fitIcon(this, if (roomy) 74 else 46, ui.px(70))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    line.addView(icon,ui.px(70),ui.px(70))
    val stack = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    val titleSize = when {
        total < 100 -> if (roomy) 123 else 73
        total < 1000 -> if (roomy) 96 else 58
        else -> if (roomy) 67 else 45
    }
    stack.addView(ui.text("$reached din $total",titleSize,760,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    },-1,-2)
    stack.addView(ui.text("Livrate sau deschise",if (roomy) 42 else 25,550).apply { gravity = Gravity.START },-1,-2)
    line.addView(stack,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.px(24) })
    add(line,if (roomy) 38 else 18)
    if (total <= 0) return
    val bar = object : View(activity) {
        private val pen = Paint(Paint.ANTI_ALIAS_FLAG)
        private val mask = Path()
        override fun onSizeChanged(w: Int,h: Int,oldW: Int,oldH: Int) {
            mask.rewind()
            mask.addRoundRect(RectF(0f,0f,w.toFloat(),h.toFloat()),h/2f,h/2f,Path.Direction.CW)
        }
        override fun onDraw(canvas: Canvas) {
            val end = width.toFloat()
            val bottom = height.toFloat()
            val start = end * reached / total
            canvas.save()
            canvas.clipPath(mask)
            canvas.drawColor(ui.directoryTint)
            pen.color = if (ui.dark) ui.reachedColor else 0xff78a757.toInt()
            canvas.drawRect(0f,0f,start,bottom,pen)
            pen.color = if (ui.dark) ui.failedColor else 0xfffb7957.toInt()
            canvas.drawRect(maxOf(start,end - end * failed / total),0f,end,bottom,pen)
            canvas.restore()
        }
    }.apply {
        contentDescription = "Livrate sau deschise · $reached din $total. Eșuate · $failed"
    }
    ui.add(bar,ui.px(452),ui.px(30),ui.px(43))
    if (total > reached + failed) text("Alte stări · ${total - reached - failed}")
}

internal fun WorkspaceFlow.deliveryLine(name: String?,address: String,status: String,label: String,
    timestamp: String?,open: (() -> Unit)?) {
    val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
    val reached = status == "delivered" || status == "opened"
    val tone = when {
        reached -> ui.reachedColor
        status == "failed" -> ui.failedColor
        else -> ui.ink
    }
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = ui.controlHeight(if (roomy) 131 else 101)
        setPadding(0,ui.gap(15),0,ui.gap(15))
        if (open != null) {
            isFocusable = true
            setOnClickListener { open() }
            accessibilityDelegate = object : View.AccessibilityDelegate() {
                override fun onInitializeAccessibilityNodeInfo(host: View,info: android.view.accessibility.AccessibilityNodeInfo) {
                    super.onInitializeAccessibilityNodeInfo(host,info)
                    info.addAction(android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction(
                        android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK,"Corectează adresa"))
                }
            }
        }
    }
    row.addView(ImageView(activity).apply {
        setImageResource(R.drawable.mail)
        setColorFilter(tone)
        ui.fitIcon(this, if (roomy) 63 else 41, ui.px(41))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },ui.px(41),ui.px(41))
    val body = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    body.addView(ui.text(name ?: address,if (roomy) 38 else 26,640).apply { gravity = Gravity.START },-1,-2)
    if (name != null) body.addView(ui.text(address,if (roomy) 26 else 19,450,false,ui.directoryMuted).apply { gravity = Gravity.START },-1,-2)
    if (timestamp != null) body.addView(ui.text(timestamp,18,450,false,ui.directoryMuted).apply { gravity = Gravity.START },-1,-2)
    row.addView(body,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.px(21); marginEnd = ui.px(6) })
    val badge = ui.text(label,if (roomy) 33 else 23,650,false,tone).apply {
        val tint = when {
            reached -> if (ui.dark) 0xff26422a.toInt() else 0xffdfecd5.toInt()
            status == "failed" -> ui.failedTint
            else -> ui.directoryTint
        }
        background = ui.box(tint,radius=30)
        val padding = ui.px(16)
        setPadding(padding,ui.px(8),padding,ui.px(8))
        if (activity.resources.configuration.fontScale <= 1.15f) maxWidth = ui.px(155)
    }
    if (activity.resources.configuration.fontScale > 1.15f)
        body.addView(badge,LinearLayout.LayoutParams(-2,-2).apply { topMargin = ui.gap(7) })
    else row.addView(badge)
    add(row,0)
    directoryDivider()
}

internal fun JSONObject.deliveryReason() = when (planString("failureCode")?.uppercase()) {
    "CAMPAIGN_ADDRESS_CHANGED" -> "Adresa s-a schimbat după confirmarea destinatarilor."
    "CAMPAIGN_TARGET_INACTIVE" -> "Verifică dacă destinatarul și invitația mai sunt active."
    "CAMPAIGN_RECIPIENT_INVALID","CAMPAIGN_HOUSEHOLD_MISSING" -> "Verifică persoana de contact și grupul."
    "EMAIL_INVALID","INVALID_EMAIL","INVALID_ADDRESS" -> "Adresa de email nu este validă."
    "EMAIL_ADDRESS_UNAVAILABLE" -> "Adresa nu este disponibilă."
    else -> "Mesajul nu a putut fi livrat. Verifică adresa înainte de o nouă trimitere."
}

internal fun WorkspaceFlow.failedDeliveryNotice(title: String,item: JSONObject) {
    val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
    val row = LinearLayout(activity).apply {
        gravity = Gravity.CENTER_VERTICAL
        background = ui.box(ui.failedTint,radius=20)
        setPadding(ui.px(20),ui.px(12),ui.px(18),ui.px(12))
    }
    row.addView(ui.text("!",36,760,false,ui.failedColor).apply {
        ui.glyph(this, 34)
        background = ui.box(ui.failedTint,ui.failedColor,50).apply { setStroke(ui.px(4),ui.failedColor) }
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },ui.px(53),ui.px(53))
    val stack = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
    stack.addView(ui.text(title,if (roomy) 58 else 36,750,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    },-1,-2)
    stack.addView(ui.text(item.deliveryReason(),if (roomy) 30 else 21,490).apply { gravity = Gravity.START },-1,-2)
    item.planString("address")?.let { address ->
        stack.addView(ui.text(address,19,480).apply { gravity = Gravity.START },-1,-2)
    }
    row.addView(stack,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.px(20) })
    ui.add(row,ui.px(464),top=ui.gap(if (roomy) 39 else 24))
    deliveryDivider(15)
}

internal fun WorkspaceFlow.deliveryEmail(initial: String): EditText {
    val email = input("Adresa de email",initial,EMAIL,320)
    val holder = email.parent as android.view.ViewGroup
    val index = holder.indexOfChild(email)
    val params = email.layoutParams
    holder.removeViewAt(index)
    val frame = FrameLayout(activity)
    val clear = Button(activity).apply {
        ui.style(this,36,490,false,INK)
        ui.glyph(this, 34)
        text = "×"
        background = null
        contentDescription = "Șterge adresa din câmp"
        setOnClickListener {
            email.text.clear()
            email.requestFocus()
        }
    }
    email.apply {
        importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
        importantForContentCapture = View.IMPORTANT_FOR_CONTENT_CAPTURE_NO
        imeOptions = imeOptions or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
        val envelope = requireNotNull(activity.getDrawable(R.drawable.mail)).mutate()
        envelope.setTint(ui.ink)
        val roomy = roomyPortrait && resources.configuration.fontScale <= 1.15f
        val side = ui.iconPx(if (roomy) 55 else 34)
        envelope.setBounds(0, 0, side, side)
        if (roomy) {
            minimumHeight = ui.controlHeight(98)
            setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(36))
        }
        setCompoundDrawablesRelative(envelope,null,null,null)
        compoundDrawablePadding = ui.px(17)
        setPaddingRelative(ui.px(18),ui.px(13),ui.minTouch+ui.px(9),ui.px(13))
    }
    frame.addView(email,-1,-2)
    frame.addView(clear,FrameLayout.LayoutParams(ui.minTouch,ui.minTouch,Gravity.END or Gravity.CENTER_VERTICAL))
    holder.addView(frame,index,params)
    return email
}

private fun WorkspaceFlow.deliveryDivider(gap: Int) {
    ui.add(View(activity).apply { setBackgroundColor(ui.directoryRule) },ui.px(454),maxOf(1,ui.px(1)),ui.px(gap))
}

internal fun WorkspaceFlow.deliveryFilters(failed: Int,failedOnly: Boolean,select: (Boolean) -> Unit) {
    deliveryDivider(40)
    val vertical = activity.resources.configuration.fontScale > 1.25f
    val strip = LinearLayout(activity).apply {
        if (vertical) orientation = LinearLayout.VERTICAL
        background = ui.box(PAPER,ui.directoryRule,16)
    }
    listOf("Toate","Eșuate ($failed)").forEachIndexed { index,label ->
        val only = index == 1
        val current = failedOnly == only
        val tab = ui.action(label,false) { if (!current) select(only) }.apply {
            isSelected = current
            isEnabled = !current
            ui.style(this,if (roomyPortrait && !vertical) 40 else 25,if (current) 710 else 520,false,if (current) PLUM else INK)
            minimumWidth = 0
            minWidth = 0
            isSingleLine = false
            minimumHeight = ui.controlHeight(60)
            minHeight = minimumHeight
            setPadding(ui.px(7),ui.px(5),ui.px(7),ui.px(5))
            background = if (current) ui.box(ui.directoryTint,ui.directoryRule,16) else null
        }
        strip.addView(tab,if (vertical) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
    }
    ui.add(strip,ui.px(454),top=ui.gap(36))
    deliveryDivider(32)
}

internal fun WorkspaceFlow.deliveryPreview(subject: String,body: String,viewer: Studio?,published: JSONObject?) {
    val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
    add(ui.text("Previzualizare mesaj",if (roomy) 61 else 39,760,true).apply {
        isAccessibilityHeading = true
        gravity = Gravity.START
    },if (roomy) 35 else 21)
    if (viewer == null || published == null) {
        card(subject,body)
        return
    }
    val stacked = activity.resources.configuration.fontScale > 1.2f
    val panel = LinearLayout(activity).apply {
        if (stacked) orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        background = ui.box(ui.paper,ui.directoryRule,20)
        val pad = ui.px(12)
        setPadding(pad,pad,pad,pad)
    }
    // Keep the published cover at its native aspect ratio. The message wraps in
    // the remaining width, with no truncation for long subjects or large type.
    val width = if (stacked) 208 else if (roomy) 198 else 180
    panel.addView(viewer.coverSample(published,width,true),ui.px(width),-2)
    val copy = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(ui.text(subject,if (roomy) 39 else 26,680,false,ui.brandColor).apply { gravity = Gravity.START },-1,-2)
        addView(ui.text(body,if (roomy) 28 else 21,450).apply { gravity = Gravity.START },
            LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(10) })
    }
    panel.addView(copy,if (stacked) LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(13) }
        else LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.px(18); marginEnd = ui.px(5) })
    ui.add(panel,ui.px(458),top=ui.gap(15))
}
