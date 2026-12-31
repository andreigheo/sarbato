package ro.sarbato.mobile

// packages/contracts uses zod/v3: trim().toLowerCase().email().max(320).
private val registrationEmail = Regex(
    """(?!\.)(?!.*\.\.)[a-z0-9_'+.-]*[a-z0-9_+-]@(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,}"""
)

internal fun isRegistrationEmail(value: String): Boolean {
    // ECMAScript trim includes the byte order mark and Unicode space separators.
    val email = value.trim { it in '\t'..'\r' || it == '\uFEFF' || Character.isSpaceChar(it) }.lowercase()
    return email.length <= 320 && registrationEmail.matches(email)
}

// Same UTF-16 length and ASCII character classes as passwordSchema.
// Keep only the four results, never a copy of the input.
internal class PasswordCriteria(value: CharSequence) {
    val tooLong = value.length > 128
    val lengthOk = value.length >= 8 && !tooLong
    val mixedCase = value.any { it in 'a'..'z' } && value.any { it in 'A'..'Z' }
    val digit = value.any { it in '0'..'9' }
    val valid = lengthOk && mixedCase && digit
}
