package ro.sarbato.mobile

import android.util.TypedValue
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.Space
import android.widget.TextView

internal fun EntryActivity.offlinePage(retry: () -> Unit): Button = with(ui) {
    fun TextView.sp(size: Int) = setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(size))
    scroll.isFocusable = false
    scroll.accessibilityPaneTitle = "Nu ai conexiune"
    content.isFocusableInTouchMode = false
    content.isFocusable = false
    content.setPadding(0, 0, 0, px(28))

    // Distribute the spare viewport height. On short screens or with larger type
    // these gaps collapse before any content needs scrolling.
    fun space(weight: Float) = content.addView(Space(activity), LinearLayout.LayoutParams(1, 0, weight))
    val compact = height < px(940) || activity.resources.configuration.fontScale > 1.15f
    space(7f)
    add(art(R.drawable.sarbato_wordmark, "Sarbato").apply {
        translationX = unit / 2
        translationY = unit / 2
    }, gap(if (compact) 168 else 202), gap(if (compact) 71 else 85), top = gap(if (compact) 24 else 48))
    val cloudHeight = (height - px(597)).coerceIn(gap(145), gap(458))
    space(24f)
    add(art(R.drawable.offline_cloud), gap(488), if (compact) minOf(cloudHeight, height / 4) else cloudHeight,
        top = gap(if (compact) 16 else 27))
    space(25f)
    add(text("Nu ai conexiune", 63, 815, true).apply {
        sp(if (compact) 55 else 63)
        textScaleX = .98f
        translationY = unit * 2
        isAccessibilityHeading = true
    }, px(468))
    space(10f)
    add(text("Verifică internetul și încearcă din nou.", 23, 480).apply {
        sp(23)
        textScaleX = .968f
        translationY = unit
        translationX = px(2).toFloat()
    }, px(450), top = gap(22))
    val button = action("Încearcă din nou", click = retry).apply {
        sp(28)
        textScaleX = .962f
        minHeight = controlHeight(73)
        setPadding(px(14), gap(6), 0, gap(8))
        accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
    }
    space(10f)
    add(button, px(448), top = gap(if (compact) 40 else 96))
    space(24f)
    button
}

internal fun EntryActivity.offlineAccount(state: LoginState) {
    val retry = offlinePage { state.submit(LoginAction.RESTORE) }
    val label = retry.text
    observeLogin update@{
        if (isFinishing || isDestroyed) return@update
        val result = state.consume()
        if (state.account?.offline != true) {
            refreshLogin(state)
            return@update
        }
        retry.isEnabled = state.pending == null
        retry.text = if (retry.isEnabled) label else "Se verifică…"
        if (result?.isFailure == true) {
            android.widget.Toast.makeText(this, "Conexiunea lipsește în continuare.",
                android.widget.Toast.LENGTH_SHORT).show()
        }
    }
}
