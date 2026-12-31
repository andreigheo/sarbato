package ro.sarbato.mobile

import android.app.Activity
import android.graphics.Color
import android.graphics.Rect
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.graphics.drawable.StateListDrawable
import android.content.res.ColorStateList
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.*
import kotlin.math.*

internal const val PAPER = 0xfff8f7f3.toInt()
internal const val PLUM = 0xff481138.toInt()
internal const val INK = 0xff281324.toInt()

/** Scale the artwork to the content width. Controls keep their minimum touch size. */
internal class EntryUi(val activity: Activity, val width: Int, val height: Int) {
    val density = activity.resources.displayMetrics.density
    val unit = min(width / 500f, density * 0.94f)

    // Width controls composition. Text and symbols stop growing on wider phones.
    fun fontSp(size: Int): Float {
        val body = size * min(unit / density, .54f)
        val heading = 26 * .54f + (size - 26) * .27f
        return min(body, heading).coerceAtLeast(if (size < 21) 11f else 12f)
    }
    fun fontPx(size: Int) = TypedValue.applyDimension(
        TypedValue.COMPLEX_UNIT_SP, fontSp(size), activity.resources.displayMetrics)
    fun gap(n: Int) = (n * min(unit * .75f, density * .56f)).roundToInt()
    fun controlHeight(n: Int) = max(minTouch, gap(n))
    fun iconPx(size: Int) = (size * min(unit, density * .47f)).roundToInt()

    // Keep the event bar independent from the tighter spacing of the screen above it.
    fun tabGap(n: Int) = (n * min(unit * .75f, density * .62f)).roundToInt()
    fun tabIcon(n: Int) = (n * min(unit, density * .51f)).roundToInt()
    val minTouch = (48 * density).roundToInt()

    /** Scale the glyph inside a fixed box without reducing its touch target. */
    fun fitIcon(view: ImageView, size: Int, widthPx: Int = minTouch, heightPx: Int = widthPx) {
        val edge = minOf(iconPx(size), widthPx, heightPx)
        val dx = widthPx - edge
        val dy = heightPx - edge
        view.scaleType = ImageView.ScaleType.FIT_CENTER
        view.setPadding(dx / 2, dy / 2, dx - dx / 2, dy - dy / 2)
    }

    fun inlineIcon(res: Int, size: Int) = requireNotNull(activity.getDrawable(res)).mutate().apply {
        val edge = iconPx(size)
        val width = intrinsicWidth.coerceAtLeast(1)
        val height = intrinsicHeight.coerceAtLeast(1)
        val scale = edge.toFloat() / maxOf(width, height)
        setBounds(0, 0, (width * scale).roundToInt(), (height * scale).roundToInt())
    }
    val content = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        setBackgroundColor(PAPER)
    }
    val scroll = ScrollView(activity).apply {
        setBackgroundColor(PAPER)
        isFillViewport = true
        isVerticalScrollBarEnabled = false
        addView(content, ViewGroup.LayoutParams(-1, -2))
    }

    var dark = false
        private set
    val paper get() = if (dark) 0xff151116.toInt() else PAPER
    val ink get() = if (dark) 0xfff4eef5.toInt() else INK
    val brandColor get() = if (dark) 0xffd3afd4.toInt() else PLUM

    fun applyTheme(theme: String) {
        val system = activity.resources.configuration.uiMode and android.content.res.Configuration.UI_MODE_NIGHT_MASK
        dark = theme == "dark" || theme == "system" && system == android.content.res.Configuration.UI_MODE_NIGHT_YES
        // The root owns the space reserved for the gesture bar and display cutouts.
        // It remains visible outside the scroll viewport, even with no bottom tabs.
        (scroll.parent as? FrameLayout)?.setBackgroundColor(paper)
        val lightBar = android.view.WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
        activity.window.insetsController?.setSystemBarsAppearance(if (dark) 0 else lightBar, lightBar)
        scroll.setBackgroundColor(paper)
        content.setBackgroundColor(paper)
    }

    fun keepEditorVisible() {
        // On a direct tap, ScrollView sometimes only reveals the cursor above
        // the IME. When the viewport shrinks, expose the full editor and its eye.
        scroll.isSmoothScrollingEnabled = false
        scroll.addOnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
            if (bottom - top < oldBottom - oldTop) revealEditor()
        }
    }

    fun revealEditor() {
        scroll.post {
            val editor = scroll.findFocus() as? EditText ?: return@post
            val rect = Rect()
            editor.getDrawingRect(rect)
            scroll.offsetDescendantRectToMyCoords(editor, rect)
            val overlap = rect.bottom + px(12) - (scroll.scrollY + scroll.height)
            if (overlap > 0) scroll.scrollBy(0, overlap)
        }
    }

    fun px(n: Int) = (n * unit).roundToInt()
    fun add(view: View, w: Int, h: Int = -2, top: Int = 0) {
        content.addView(view, LinearLayout.LayoutParams(w, h).apply { topMargin = top })
    }
    fun art(res: Int, label: String? = null) = ImageView(activity).apply {
        setImageResource(res)
        if (dark && (res == R.drawable.sarbato_wordmark || res == R.drawable.onboarding_skyline)) {
            // These illustrations have an opaque, off-white background. Use the ink channel for opacity.
            colorFilter = android.graphics.ColorMatrixColorFilter(floatArrayOf(
                0f,0f,0f,0f,Color.red(brandColor).toFloat(),
                0f,0f,0f,0f,Color.green(brandColor).toFloat(),
                0f,0f,0f,0f,Color.blue(brandColor).toFloat(),
                0f,-1.15f,0f,1.10f,0f
            ))
        }
        scaleType = ImageView.ScaleType.FIT_CENTER
        contentDescription = label
    }

    fun style(view: TextView, size: Int, weight: Int, heading: Boolean, color: Int) {
        view.apply {
            val face = if (heading) R.font.afacadflux else R.font.inter
            typeface = resources.getFont(face)
            fontVariationSettings = "'wght' $weight"
            setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(size))
            includeFontPadding = false
            setTextColor(when (color) { INK -> ink; PLUM -> brandColor; PAPER -> paper; else -> color })
            setPadding(0, 0, 0, 0)
            gravity = Gravity.CENTER
        }
    }

    fun text(value: String, size: Int, weight: Int = 450, heading: Boolean = false, explicitColor: Int? = null) =
        TextView(activity).also {
            style(it, size, weight, heading, if (heading) PLUM else INK)
            if (explicitColor != null) it.setTextColor(explicitColor)
            it.text = value
        }

    fun box(fill: Int, stroke: Int = Color.TRANSPARENT, radius: Int = 18) = GradientDrawable().apply {
        cornerRadius = (if (radius in 10..24) gap(radius) else px(radius)).toFloat()
        setColor(when (fill) { PAPER -> paper; PLUM -> brandColor; Color.WHITE -> if (dark) 0xff1d171f.toInt() else fill; else -> fill })
        if (stroke != Color.TRANSPARENT) setStroke(max(1, px(2)), when (stroke) { PLUM -> brandColor; 0xffe2dadd.toInt() -> if (dark) 0xff4b3c50.toInt() else stroke; else -> stroke })
    }

    fun formOutline() = StateListDrawable().apply {
        addState(intArrayOf(android.R.attr.state_focused), box(PAPER, PLUM, 13).apply {
            setStroke(px(3), brandColor)
        })
        addState(intArrayOf(), box(PAPER, 0xff8d7e87.toInt(), 13).apply {
            setStroke(max(1, px(1)), 0xff8d7e87.toInt())
        })
    }

    fun action(label: String, primary: Boolean = true, link: Boolean = false, click: () -> Unit) =
        Button(activity).apply {
            isAllCaps = false
            text = label
            style(this, if (link) 22 else 25, if (link) 550 else 700, false,
                if (primary) PAPER else PLUM)
            val shape = box(if (primary) PLUM else PAPER, if (link) Color.TRANSPARENT else PLUM)
            background = RippleDrawable(ColorStateList.valueOf(0x337f627b), shape, null)
            stateListAnimator = null
            minHeight = if (link) minTouch else controlHeight(65)
            minimumHeight = minHeight
            if (link) paintFlags = paintFlags or android.graphics.Paint.UNDERLINE_TEXT_FLAG
            if (primary && (label == "Continuă" || label == "Verifică detaliile" || label == "Generează planul" || label == "Aplică planul" || label == "Vezi locații" || label == "Reia de la locație") && activity is EntryActivity && activity.workspace != null) {
                val arrow = requireNotNull(activity.getDrawable(R.drawable.back)).mutate()
                arrow.setTint(paper)
                val size = iconPx(37)
                val end = android.graphics.drawable.RotateDrawable().apply {
                    drawable = arrow
                    fromDegrees = 180f
                    toDegrees = 180f
                    level = 10000
                    setBounds(0,0,size,size)
                }
                addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
                    val gap = ((width - paint.measureText(text.toString()).toInt() - size - px(19)) / 2)
                    if (gap >= px(8) && compoundDrawablesRelative[2] == null) {
                        compoundDrawablePadding = px(19)
                        setPaddingRelative(gap - px(3),paddingTop,gap - px(3),paddingBottom)
                        setCompoundDrawablesRelative(null,null,end,null)
                    }
                }
            }
            setOnClickListener { click() }
        }
}

internal enum class Destination { REGISTER, LOGIN, MAGIC, RESET, INVITATION }

internal fun EntryUi.welcome(open: (Destination) -> Unit): View {
    val brand = art(R.drawable.sarbato_wordmark, "Sarbato").apply { translationX = unit }
    // Include the wordmark's transparent inset in the minimum top margin.
    add(brand, gap(210), gap(88), gap(36))
    val calendar = art(R.drawable.welcome_calendar)
    val calendarMin = gap(145)
    val calendarHeight = (height * .33f).roundToInt().coerceIn(calendarMin, gap(477))
    add(calendar, gap(496), calendarHeight, gap(9))

    val title = text("Evenimentul tău,\nîn ordine.", 59, 810, true).apply {
        // Respect Android's nonlinear SP scaling. Keep the longest word intact at 200%.
        setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(59))
        val wordWidth = paint.measureText("Evenimentul")
        if (wordWidth > px(468)) setTextSize(TypedValue.COMPLEX_UNIT_PX, textSize * px(468) / wordWidth)
        letterSpacing = -0.006f
        val baselineStep = if (resources.configuration.fontScale > 1f) textSize else textSize * 54 / 59
        setLineSpacing(baselineStep - lineHeight, 1f)
        translationX = px(4).toFloat()
        isAccessibilityHeading = true
    }
    add(title, px(476))
    val description = text("Planul, invitații și bugetul, într-un singur loc.", 21, 560).apply {
        letterSpacing = -0.009f
    }
    add(description, px(480), top = gap(7))

    fun choice(label: String, destination: Destination, top: Int): Button {
        val primary = destination == Destination.REGISTER
        val link = destination == Destination.INVITATION
        val button = action(label, primary, link) { open(destination) }.apply {
            setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSp(if (link) 22 else 26))
            fontVariationSettings = if (link) "'wght' 600" else "'wght' 750"
            letterSpacing = if (link) -0.01f else -0.014f
            if (!link) setPadding(gap(8), 0, 0, gap(4))
            minHeight = if (link) minTouch else controlHeight(if (primary) 64 else 66)
            minimumHeight = minHeight
        }
        add(button, px(450), top = top)
        return button
    }

    val register = choice("Creează un cont", Destination.REGISTER, gap(51))
    choice("Conectează-te", Destination.LOGIN, gap(18))
    choice("Am o invitație", Destination.INVITATION, gap(8))
    content.setPadding(0, 0, 0, gap(4))

    // Measure the actual lines and 48 dp targets before allocating the space between groups.
    content.measure(View.MeasureSpec.makeMeasureSpec(width, View.MeasureSpec.EXACTLY),
        View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED))
    val spare = height - content.measuredHeight
    if (spare < 0) {
        calendar.layoutParams = calendar.layoutParams.apply {
            this.height = max(calendarMin, calendarHeight + spare)
        }
    } else {
        // Keep the illustration, title and subtitle together on tall screens.
        // Once the internal gaps reach their limits, centre the whole group.
        fun spaceAbove(view: View, amount: Int) {
            val params = view.layoutParams as LinearLayout.LayoutParams
            params.topMargin += amount
            view.layoutParams = params
        }
        val aboveArt = min(gap(98), (spare * .22f).roundToInt())
        val aboveTitle = min(gap(25), (spare * .06f).roundToInt())
        val aboveActions = min(gap(130), (spare * .24f).roundToInt())
        spaceAbove(brand, (spare - aboveArt - aboveTitle - aboveActions) * 2 / 5)
        spaceAbove(calendar, aboveArt)
        spaceAbove(title, aboveTitle)
        spaceAbove(register, aboveActions)
    }
    return scroll
}

internal fun EntryUi.accessHeader(close: () -> Unit, brandWidth: Int = 142): Triple<FrameLayout, ImageView, ImageButton> {
    val row = FrameLayout(activity)
    val back = ImageButton(activity).apply {
        setImageResource(R.drawable.back)
        contentDescription = "Înapoi"
        setBackgroundColor(Color.TRANSPARENT)
        fitIcon(this, 36)
        setOnClickListener { close() }
    }
    row.addView(back, FrameLayout.LayoutParams(minTouch, minTouch, Gravity.START or Gravity.CENTER_VERTICAL))
    val brand = art(R.drawable.sarbato_wordmark, "Sarbato")
    if (dark) back.setColorFilter(brandColor)
    row.addView(brand, FrameLayout.LayoutParams(gap(brandWidth), gap(brandWidth * 88 / 210), Gravity.CENTER))
    add(row, px(470), controlHeight(76), gap(13))
    return Triple(row, brand, back)
}
