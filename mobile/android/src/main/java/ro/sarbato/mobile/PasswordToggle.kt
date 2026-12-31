package ro.sarbato.mobile

import android.graphics.Color
import android.text.method.PasswordTransformationMethod
import android.widget.EditText
import android.widget.ImageButton

/** The button and the editor always agree, including after the window loses focus. */
internal class PasswordToggle(private val input: EditText, private val subject: String) {
    var changingVisibility = false
        private set

    // TextView can notify TextWatchers even when only the transformation changes.
    private fun transform(show: Boolean) {
        changingVisibility = true
        try {
            input.transformationMethod = if (show) null else PasswordTransformationMethod.getInstance()
        } finally {
            changingVisibility = false
        }
    }

    val button = ImageButton(input.context).apply {
        contentDescription = "Arată $subject"
        setImageResource(R.drawable.eye)
        setBackgroundColor(Color.TRANSPARENT)
        setOnClickListener {
            if (!input.isEnabled) return@setOnClickListener
            val show = input.transformationMethod != null
            transform(show)
            input.setSelection(input.length())
            contentDescription = if (show) "Ascunde $subject" else "Arată $subject"
            alpha = if (show) 0.6f else 1f
        }
    }

    fun mask(clear: Boolean) {
        transform(false)
        if (clear) input.text.clear()
        button.contentDescription = "Arată $subject"
        button.alpha = 1f
    }
}
