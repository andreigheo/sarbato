package ro.sarbato.mobile

import android.text.InputType
import org.json.JSONObject
import java.math.BigDecimal

internal fun JSONObject.setupAmount(): String {
    val raw = if (isNull("budget")) opt("amount") else opt("budget")
    if (raw == null || raw === JSONObject.NULL) return ""
    if (raw is Number) return raw.toString().toBigDecimalOrNull()?.stripTrailingZeros()?.toPlainString() ?: raw.toString()
    return raw.toString().trim()
}

// Validate the original text before giving it to DigitsKeyListener. The latter
// silently strips minus signs, letters and overlong input from imported drafts.
private fun validEstimate(raw: String): Boolean {
    if (!raw.matches(Regex("""[0-9]{1,14}([.,][0-9]{1,2})?"""))) return false
    val amount = BigDecimal(raw.replace(',', '.'))
    val cents = amount.movePointRight(2).longValueExact()
    // Nest's planning projection uses Math.round(Number(value) * 100).
    return cents <= 9007199254740991L && Math.round(amount.toDouble() * 100) == cents
}

// The server reads this value with Number(), which rejects decimal commas.
internal fun JSONObject.requiresEstimateReview(): Boolean {
    val value = setupAmount()
    return value.isNotEmpty() && (',' in value || !validEstimate(value))
}

internal fun String.displayEstimate(): String {
    if (!validEstimate(this)) return if (isBlank()) "" else "Verifică suma"
    val raw = replace('.', ',')
    val whole = raw.substringBefore(',').reversed().chunked(3).joinToString(".").reversed()
    return whole + if (',' in raw) "," + raw.substringAfter(',') else ""
}

internal class SetupEstimate(flow: WorkspaceFlow, source: JSONObject, restoring: String? = null) {
    private val initial = source.setupAmount()
    private val needsCorrection = initial.isNotEmpty() && !validEstimate(initial)
    // Keep pasted input intact for validation. A numeric key listener would
    // silently remove characters such as the minus sign from a pasted amount.
    val field = flow.input("Buget estimat", if (needsCorrection) "" else initial.replace('.', ','),
        type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS, limit = 32).apply {
        setRawInputType(InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL)
    }
    private lateinit var issue: FormIssue
    private var formatted: Pair<String, String>? = null

    init {
        if (needsCorrection) {
            flow.text("Suma salvată nu poate fi citită. Introdu suma corectă înainte de a continua.")
        } else if (source.requiresEstimateReview()) {
            flow.text("Confirmă suma pentru a păstra zecimalele.")
        }
        // A partially typed decimal must remain editable, including an unfinished separator.
        if (restoring != null) set(restoring)
        if (!field.hasFocus()) format()
    }

    // Attach after the currency row so long errors move the style choices down.
    fun attachIssue(ui: EntryUi) {
        issue = FormIssue(ui, field)
        val revealIssue = field.onFocusChangeListener
        field.setOnFocusChangeListener { view, focused ->
            revealIssue?.onFocusChange(view, focused)
            if (focused) {
                val previous = formatted
                formatted = null
                if (previous != null && previous.first == field.text.toString()) set(previous.second)
            } else format()
        }
        field.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: android.text.Editable?) {
                if (issue.visible && (validEstimate(rawText()) || (!needsCorrection && s.isNullOrEmpty())))
                    issue.show(null)
            }
        })
    }

    private fun set(value: String) {
        field.setText(value)
        field.setSelection(field.length())
    }

    private fun format() {
        val raw = field.text.toString()
        if (!validEstimate(raw)) return
        val shown = raw.displayEstimate()
        formatted = shown to raw
        if (shown != raw) set(shown)
    }

    fun rawText(): String {
        val shown = field.text.toString()
        return formatted?.takeIf { it.first == shown }?.second ?: shown
    }

    fun read(): String? {
        val raw = rawText()
        if (raw.isEmpty() && !needsCorrection) return ""
        if (!validEstimate(raw)) {
            field.requestFocus()
            issue.show("Introdu o sumă fără separatori de mii, cu cel mult două zecimale.")
            return null
        }
        return raw.replace(',', '.')
    }
}
