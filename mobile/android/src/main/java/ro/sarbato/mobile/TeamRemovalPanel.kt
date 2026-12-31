package ro.sarbato.mobile

import android.app.AlertDialog
import android.content.res.ColorStateList
import android.graphics.drawable.RippleDrawable
import android.view.Gravity
import android.view.View
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Spinner

/** Retain the checked assignments when a confirmation is cancelled. */
internal class TeamRemovalPanel(private val flow: WorkspaceFlow, private val transfer: Boolean,
                                private val privateTasks: Boolean) {
    private val ui = flow.ui
    private val activity = flow.activity
    private val landscape = ui.height < ui.width
    private fun verticalGap(size: Int) = ui.gap(if (landscape) (size * 2 + 1) / 3 else size)
    private val panel = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        setPadding(ui.px(24), verticalGap(18), ui.px(24), verticalGap(if (transfer) 28 else 27))
        background = ui.box(PAPER, radius = 0).apply {
            cornerRadii = FloatArray(8) { if (it < 4) ui.px(28).toFloat() else 0f }
        }
    }
    private val sheet = AlertDialog.Builder(activity)
        .setView(ScrollView(activity).apply { addView(panel) }).create()
    private val danger = if (ui.dark) 0xffffb4ae.toInt() else 0xffba151c.toInt()
    private var actionSpace = 0
    private val error = ui.text("", 22, 610, explicitColor = danger).apply {
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        visibility = View.GONE
    }

    init {
        panel.addView(View(activity).apply {
            background = ui.box(ui.directoryRule, radius = 4)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, ui.px(60), ui.gap(8))
        add(ui.text("Retragi accesul?", 44, 770, true).apply { isAccessibilityHeading = true }, if (transfer) 18 else 26)
    }

    private fun add(view: View, top: Int) {
        panel.addView(view, LinearLayout.LayoutParams(-1, -2).apply { topMargin = verticalGap(top) })
    }

    fun note(label: String, bold: Boolean = false) =
        add(ui.text(label, 22, if (bold) 660 else 460, explicitColor = if (bold) ui.ink else ui.directoryMuted),
            if (transfer) 6 else 10)

    private fun addInlineIfFits(left: View, right: View, minimumRight: Int, top: Int): Boolean {
        val gap = ui.gap(18)
        val probe = View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED)
        left.measure(probe, probe)
        right.measure(probe, probe)
        val needed = left.measuredWidth + gap + maxOf(minimumRight, right.measuredWidth)
        if (needed > ui.width - panel.paddingLeft - panel.paddingRight) return false
        add(LinearLayout(activity).apply {
            gravity = Gravity.CENTER
            addView(left, LinearLayout.LayoutParams(-2, -2).apply { marginEnd = gap })
            addView(right, if (right is Spinner) LinearLayout.LayoutParams(0, -2, 1f)
                else LinearLayout.LayoutParams(-2, -2))
        }, top)
        return true
    }

    fun context(email: String, event: String, multiple: Boolean) {
        val title = ui.text(event, 22, 460, explicitColor = ui.directoryMuted)
        if (transfer && addInlineIfFits(ui.text(email, 22, 660), title, 0, 6)) {
            // Separate withdrawal from cancellation using the space freed by the second line.
            if (!multiple && !landscape) actionSpace = minOf(title.measuredHeight + ui.gap(6), ui.gap(32))
            return
        }
        note(email, true)
        note(event)
    }

    fun assignee(choices: List<String>, taskCount: String): Spinner {
        val selector = Spinner(activity).apply {
            id = View.generateViewId()
            if (ui.dark) setPopupBackgroundDrawable(ui.box(ui.paper, ui.directoryRule, 12))
            adapter = ui.choiceAdapter(choices, wrapChoices = true) {
                (this as? android.widget.CheckedTextView)?.checkMarkDrawable = null
                setCompoundDrawablesRelative(null, null, ui.setupIcon("chevron", 34, ui.ink), null)
                compoundDrawablePadding = ui.gap(12)
                setPaddingRelative(ui.gap(15), ui.gap(8), ui.gap(28), ui.gap(8))
                setTextColor(ui.ink)
            }
            minimumHeight = ui.minTouch
            background = ui.formOutline()
            // The selected row already provides its own chevron and padding.
            setPaddingRelative(0, 0, 0, 0)
        }
        val caption = ui.text("Alege alt responsabil", 22, 660).apply {
            gravity = Gravity.START
            labelFor = selector.id
        }
        // A restored choice may be longer than the initially displayed one.
        val sample = selector.adapter.getView(0, null, selector) as android.widget.TextView
        val widest = choices.maxOf { kotlin.math.ceil(sample.paint.measureText(it)).toInt() } +
            sample.compoundPaddingLeft + sample.compoundPaddingRight + selector.paddingLeft + selector.paddingRight
        val count = ui.text(taskCount, 22, 660).apply { gravity = Gravity.END }
        val probe = View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED)
        caption.measure(probe, probe)
        count.measure(probe, probe)
        val available = ui.width - panel.paddingLeft - panel.paddingRight
        val gap = ui.gap(18)
        // Keep the entire row below free for the selected name and email.
        if (caption.measuredWidth + gap + widest + ui.gap(16) > available &&
            caption.measuredWidth + gap + count.measuredWidth <= available) {
            add(LinearLayout(activity).apply {
                gravity = Gravity.CENTER_VERTICAL
                addView(caption, LinearLayout.LayoutParams(0, -2, 1f).apply { marginEnd = gap })
                addView(count, LinearLayout.LayoutParams(-2, -2))
            }, 16)
            add(selector, 6)
            if (!landscape) actionSpace = minOf(count.measuredHeight + ui.gap(6), ui.gap(32))
            return selector
        }
        add(count.apply { gravity = Gravity.CENTER }, 6)
        if (!addInlineIfFits(caption, selector, widest + ui.gap(16), 16)) {
            add(caption, 16)
            add(selector, 6)
        }
        return selector
    }

    fun task(title: String): CheckBox = activity.check(title).apply {
        buttonTintList = ColorStateList.valueOf(ui.brandColor)
        setOnCheckedChangeListener { _, _ -> this@TeamRemovalPanel.error.visibility = View.GONE }
        this@TeamRemovalPanel.add(this, 4)
    }

    fun invalid(reason: String) {
        error.text = reason
        error.visibility = View.VISIBLE
    }

    fun action(label: String, destructive: Boolean = false, click: () -> Unit) {
        if (error.parent == null) add(error, 4)
        val command = flow.formButton(label, false, click)
        // Fit the symbol inside the existing touch target without increasing
        // the height of the sheet or displacing the last action in landscape.
        val symbol = if (!landscape && ui.width / ui.density >= 360f &&
            activity.resources.configuration.fontScale <= 1.15f) 52 else 36
        val icon = if (destructive) ui.setupIcon("delete", symbol, danger)
            else ui.inlineIcon(R.drawable.workspace_people, symbol).apply { setTint(ui.brandColor) }
        val shape = if (destructive) ui.box(if (ui.dark) 0xff4a2023.toInt() else 0xffffe8e5.toInt(), danger, 16)
            else ui.box(if (ui.dark) 0xff302332.toInt() else 0xfff3edf3.toInt(), ui.directoryTint, 16)
        command.background = RippleDrawable(ColorStateList.valueOf(0x337f627b), shape, null)
        if (destructive) {
            command.setTextColor(danger)
            command.minHeight = ui.minTouch + actionSpace / 2
        }
        flow.centerIcon(command, icon)
        add(command, if (destructive && actionSpace > 0) 12 else 18)
    }

    fun open(onCancel: () -> Unit) {
        sheet.setOnCancelListener { onCancel() }
        val cancel = flow.formButton("Renunță", false) { sheet.cancel() }.apply {
            background = RippleDrawable(ColorStateList.valueOf(0x337f627b), ui.box(PAPER, ui.directoryRule, 16), null)
            setTextColor(ui.ink)
        }
        add(cancel, 22)
        val separation = if (actionSpace > 0) verticalGap(18) - verticalGap(12) else 0
        (cancel.layoutParams as LinearLayout.LayoutParams).topMargin += actionSpace - actionSpace / 2 + separation
        sheet.window?.apply {
            setGravity(Gravity.BOTTOM)
            setBackgroundDrawableResource(android.R.color.transparent)
            setDimAmount(.36f)
        }
        present()
    }

    private fun present() {
        flow.showEditorDialog(sheet, sensitive = privateTasks)
        sheet.window?.setLayout(-1, -2)
    }

    fun confirm(title: String, detail: String, accept: String, action: () -> Unit) {
        val theme = if (ui.dark) android.R.style.Theme_Material_Dialog_Alert else 0
        val confirmation = AlertDialog.Builder(activity, theme).setTitle(title).setMessage(detail)
            .setNegativeButton("Anulează") { _, _ -> present() }
            .setOnCancelListener { present() }
            .setPositiveButton(accept) { _, _ -> action() }.create()
        flow.showEditorDialog(confirmation, sensitive = privateTasks)
        if (confirmation.isShowing) {
            flow.fitTeamDialog(confirmation)
            confirmation.getButton(AlertDialog.BUTTON_NEGATIVE).setTextColor(ui.brandColor)
            confirmation.getButton(AlertDialog.BUTTON_POSITIVE).setTextColor(
                if (accept == "Retrage") danger else ui.brandColor)
        }
    }
}
