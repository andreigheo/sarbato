package ro.sarbato.mobile

import android.animation.ValueAnimator
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapShader
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Shader
import android.graphics.drawable.BitmapDrawable
import android.os.Build
import android.os.Bundle
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.view.ViewTreeObserver
import android.view.animation.AccelerateInterpolator
import android.widget.FrameLayout
import android.widget.ImageView
import kotlin.math.roundToInt

class LaunchActivity : Activity() {
    private var welcomeScroll: View? = null
    private var opening = false

    override fun onResume() {
        super.onResume()
        opening = false
    }

    override fun onSaveInstanceState(outState: Bundle) {
        welcomeScroll?.let { outState.putInt("welcomeScroll", it.scrollY) }
        super.onSaveInstanceState(outState)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT < 35) {
            @Suppress("DEPRECATION")
            window.setDecorFitsSystemWindows(false)
        }
        // The system's own exit fade would cover the first frames of the local mark.
        if (Build.VERSION.SDK_INT >= 31) splashScreen.setOnExitAnimationListener { it.remove() }

        val root = FrameLayout(this)
        val page = FrameLayout(this)
        root.addView(page)
        val launch = if (savedInstanceState == null) LaunchView(this) else null
        launch?.let { root.addView(it) }
        setContentView(root)
        window.isNavigationBarContrastEnforced = false
        window.insetsController?.hide(
            if (launch != null) WindowInsets.Type.systemBars() else WindowInsets.Type.statusBars()
        )
        page.setOnApplyWindowInsetsListener { view, insets ->
            val safe = insets.getInsetsIgnoringVisibility(
                WindowInsets.Type.displayCutout() or WindowInsets.Type.navigationBars()
            )
            view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
            insets
        }
        page.viewTreeObserver.addOnGlobalLayoutListener(object : ViewTreeObserver.OnGlobalLayoutListener {
            override fun onGlobalLayout() {
                page.viewTreeObserver.removeOnGlobalLayoutListener(this)
                page.post {
                    if (isFinishing || isDestroyed) return@post
                    showWelcome(page, savedInstanceState?.getInt("welcomeScroll") ?: 0)
                    if (launch != null) {
                        launch.reveal(page) {
                            root.removeView(launch)
                            window.insetsController?.show(WindowInsets.Type.navigationBars())
                        }
                    }
                }
            }
        })
    }

    private fun showWelcome(page: FrameLayout, offset: Int) {
        val width = page.width - page.paddingLeft - page.paddingRight
        val height = page.height - page.paddingTop - page.paddingBottom
        val compactWidth = (320 * resources.displayMetrics.density).roundToInt()
        val ui = EntryUi(this, minOf(width, maxOf(height, compactWidth)), height)
        val scroll = ui.welcome { destination ->
            if (!opening) {
                opening = true
                startActivity(Intent(this, EntryActivity::class.java).putExtra("screen", destination.name))
            }
        }
        welcomeScroll = scroll
        page.setBackgroundColor(PAPER)
        page.addView(scroll)
        if (offset > 0) {
            scroll.viewTreeObserver.addOnPreDrawListener(object : ViewTreeObserver.OnPreDrawListener {
                override fun onPreDraw(): Boolean {
                    scroll.viewTreeObserver.removeOnPreDrawListener(this)
                    scroll.scrollTo(0, offset)
                    return true
                }
            })
        }
    }
}

private class LaunchView(context: Context) : ViewGroup(context) {
    private val mark = ImageView(context).apply {
        setImageResource(R.drawable.sarbato)
        contentDescription = context.getString(R.string.launch_description)
        scaleType = ImageView.ScaleType.FIT_CENTER
    }
    // Mirror only the unprinted grain above the envelope, at native pixel density.
    private val grain = Paint().apply {
        val image = (mark.drawable as BitmapDrawable).bitmap
        val tile = Bitmap.createBitmap(image, 0, 0, image.width, 22)
        shader = BitmapShader(tile, Shader.TileMode.MIRROR, Shader.TileMode.MIRROR)
    }
    private val edge = Paint()

    init {
        setWillNotDraw(false)
        addView(mark)
    }

    fun reveal(page: View, complete: () -> Unit) {
        if (!ValueAnimator.areAnimatorsEnabled()) {
            complete()
            return
        }
        // Keep the two illustrations apart. Invisible controls must not receive taps or focus.
        page.visibility = INVISIBLE
        mark.animate().alpha(0f).setDuration(400).setInterpolator(AccelerateInterpolator(2f))
            .withEndAction {
                mark.visibility = INVISIBLE
                page.visibility = VISIBLE
                animate().alpha(0f).setDuration(180).withEndAction(complete).start()
            }.start()
    }

    override fun onDraw(canvas: Canvas) {
        canvas.drawPaint(grain)
        val w = width.toFloat()
        val h = height.toFloat()
        edge.color = 0xff4b1946.toInt()
        canvas.drawRect(0f, 0f, w, 1f, edge)
        canvas.drawRect(0f, 0f, 1f, h, edge)
        edge.color = 0xff491644.toInt()
        canvas.drawRect(0f, h - 1f, w, h, edge)
        edge.color = 0xff745674.toInt()
        canvas.drawRect(w - 1f, 0f, w, h, edge)
    }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        super.onMeasure(widthMeasureSpec, heightMeasureSpec)
        val side = minOf(minOf(measuredWidth, measuredHeight) * .42f,
            resources.displayMetrics.density * 174f).roundToInt()
        val exact = MeasureSpec.makeMeasureSpec(side, MeasureSpec.EXACTLY)
        mark.measure(exact, exact)
    }

    override fun onLayout(changed: Boolean, left: Int, top: Int, right: Int, bottom: Int) {
        val x = ((width - mark.measuredWidth) / 2f).roundToInt()
        val y = ((height - mark.measuredHeight) / 2f).roundToInt()
        mark.layout(x, y, x + mark.measuredWidth, y + mark.measuredHeight)
    }
}
