package ro.sarbato.mobile

import android.content.ClipboardManager
import android.text.InputType
import android.view.Gravity
import android.widget.Button
import android.widget.LinearLayout
import android.widget.Space

internal fun EntryActivity.invitationForm() = with(ui) {
    val tall = height >= px(1000) && activity.resources.configuration.fontScale <= 1.15f
    // Weighted gaps collapse when the editor or the keyboard needs the space.
    fun space(weight: Float) {
        if (tall) content.addView(Space(activity), LinearLayout.LayoutParams(0, 0, weight))
    }
    space(.20f)
    add(art(R.drawable.invitation_envelope), gap(480), gap(467), gap(15))
    space(.19f)
    add(text("Ai o invitație?", 64, 750, true).apply { isAccessibilityHeading = true },
        px(468), top = 0)
    space(.10f)
    add(text("Deschide linkul primit sau lipește-l aici.", 22), px(470), top = gap(9))
    val link = field("Linkul invitației", InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI, 301)
    link.isSaveEnabled = false
    link.importantForAutofill = android.view.View.IMPORTANT_FOR_AUTOFILL_NO
    link.imeOptions = android.view.inputmethod.EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING or
        android.view.inputmethod.EditorInfo.IME_ACTION_DONE
    val caption = text("Linkul invitației", 23, 670).apply {
        gravity = Gravity.START
        labelFor = link.id
    }
    space(.12f)
    add(caption, px(442), top = gap(42))
    val inputRow = LinearLayout(activity).apply {
        isBaselineAligned = false
        gravity = Gravity.CENTER_VERTICAL
        setPadding(0, px(5), px(9), px(5))
        background = box(PAPER, 0xffcfc1c8.toInt())
    }
    link.background = null
    link.setCompoundDrawablesRelative(null, null, inlineIcon(R.drawable.calendar, 30), null)
    inputRow.addView(link, LinearLayout.LayoutParams(0, -2, 1f))
    val paste = action("Lipește", false) {
        val clip = activity.getSystemService(ClipboardManager::class.java).primaryClip
        val value = if (clip != null && clip.itemCount > 0) clip.getItemAt(0).text else null
        if (value.isNullOrBlank()) {
            message("Copiază mai întâi linkul invitației.")
        } else {
            link.setText(value.toString().trim())
            link.setSelection(link.length())
        }
    }
    style(paste, 21, 550, false, PLUM)
    paste.background = box(0xfff5f2ee.toInt(), 0xffcfc1c8.toInt(), 13)
    paste.minHeight = minTouch
    paste.minimumHeight = minTouch
    val pasteWidth = paste.paint.measureText(paste.text.toString()).toInt() + gap(24)
    inputRow.addView(paste, maxOf(minTouch, gap(120), pasteWidth), -2)
    space(.04f)
    add(inputRow, px(448), top = gap(13))
    lateinit var submit: Button
    submit = action("Deschide invitația") {
        val target = InviteLink.parse(link.text.trim().toString())
        if (target == null) {
            editError(link, "Introdu linkul primit de la Sarbato pentru eveniment sau echipă.")
        } else {
            link.text.clear()
            launchInvite(target)
        }
    }
    link.setOnEditorActionListener { _, action, _ ->
        action == android.view.inputmethod.EditorInfo.IME_ACTION_DONE && submit.performClick()
    }
    submit.minHeight = controlHeight(73)
    space(.09f)
    add(submit, px(450), top = gap(34))
    space(.08f)
    add(text("Pentru a confirma prezența nu ai nevoie de cont.", 19), px(470), top = gap(24))
    space(.18f)
}
