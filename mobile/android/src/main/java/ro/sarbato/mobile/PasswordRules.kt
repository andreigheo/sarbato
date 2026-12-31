package ro.sarbato.mobile

import android.graphics.Rect
import android.text.Editable
import android.text.TextUtils
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.Space
import android.widget.TextView

/** M005 is an editing state of M003. The initial explanation returns when both passwords match. */
internal class PasswordRules(private val ui: EntryUi) {
    private val hint = ui.text("Minimum 8 caractere, o literă mică, o majusculă și o cifră.", 16, 500)
        .apply {
            letterSpacing = .008f
            gravity = Gravity.START
        }
    private val group = LinearLayout(ui.activity)
    private val length = indicator("8 caractere")
    private val letters = indicator("Litere mici și mari")
    private val digit = indicator("O cifră")
    var showingRules = false
        private set
    private val markSize = ui.iconPx(32)

    fun present(inlineError: Boolean) {
        hint.visibility = if (inlineError || showingRules) View.GONE else View.VISIBLE
        group.visibility = if (!inlineError && showingRules) View.VISIBLE else View.GONE
    }

    private fun indicator(label: String) = ui.text(label, 18, 500).apply {
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        compoundDrawablePadding = ui.gap(10)
        minHeight = ui.gap(40)
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    }

    init {
        group.gravity = Gravity.CENTER_VERTICAL
        group.setPadding(0, ui.gap(5), 0, ui.gap(5))
        group.isBaselineAligned = false
        group.visibility = View.GONE
        letters.textScaleX = .975f
        val items = listOf(length, letters, digit)
        val available = ui.px(440)
        val horizontal = items.sumOf {
            val label = it.paint.measureText(it.text.toString())
            val widest = if (it === length) maxOf(label, it.paint.measureText("Maxim 128")) else label
            kotlin.math.ceil(widest).toInt() + markSize + it.compoundDrawablePadding
        } + ui.gap(36) <= available
        if (!horizontal) group.orientation = LinearLayout.VERTICAL
        items.forEachIndexed { index, item ->
            if (horizontal && index > 0) {
                group.addView(Space(ui.activity), LinearLayout.LayoutParams(0, 0, 1f))
            }
            group.addView(item, LinearLayout.LayoutParams(if (horizontal) -2 else -1, -2))
        }
        ui.add(hint, available, top = ui.px(1))
        ui.add(group, available, top = ui.px(1))
    }

    private fun TextView.updateRule(met: Boolean, label: String, tooLong: Boolean = false) {
        val status = when {
            tooLong -> "depășit"
            met -> "îndeplinită"
            else -> "lipsește"
        }
        val description = "$label, $status"
        if (description == contentDescription) return
        text = label
        contentDescription = description
        val icon = requireNotNull(ui.activity.getDrawable(if (met) R.drawable.rule_met else R.drawable.rule_unmet))
        icon.setBounds(0, 0, markSize, markSize)
        setCompoundDrawables(icon, null, null, null)
    }

    fun bind(password: EditText, confirm: EditText, updateSubmit: () -> Unit) {
        // Showing the rules changes the form height, including when a user
        // edits a previously matching confirmation with the keyboard open.
        fun revealRules() {
            ui.scroll.post {
                if (!group.isShown) return@post
                val editor = when {
                    password.hasFocus() -> password
                    confirm.hasFocus() -> confirm
                    else -> return@post
                }
                val rect = Rect()
                editor.getDrawingRect(rect)
                ui.scroll.offsetDescendantRectToMyCoords(editor, rect)
                val last = if (editor === password) group.bottom else rect.bottom
                val movement = minOf(last + ui.px(12) - ui.scroll.height, rect.top) - ui.scroll.scrollY
                if (movement > 0) ui.scroll.scrollBy(0, movement)
            }
        }
        group.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
            if (group.visibility == View.VISIBLE) revealRules()
        }
        // Reopening the keyboard shrinks the viewport without resizing the rules.
        ui.scroll.addOnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
            if (bottom - top < oldBottom - oldTop && password.hasFocus() && group.isShown) {
                revealRules()
            }
        }
        val changes = object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: Editable?) {
                val rules = PasswordCriteria(password.text)
                showingRules = password.length() > 0 &&
                    (!rules.valid || !TextUtils.equals(password.text, confirm.text))
                if (showingRules) {
                    length.updateRule(rules.lengthOk, if (rules.tooLong) "Maxim 128" else "8 caractere", rules.tooLong)
                    letters.updateRule(rules.mixedCase, "Litere mici și mari")
                    digit.updateRule(rules.digit, "O cifră")
                }
                updateSubmit()
            }
        }
        password.addTextChangedListener(changes)
        confirm.addTextChangedListener(changes)
    }
}
