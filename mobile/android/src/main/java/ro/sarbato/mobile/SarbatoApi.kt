package ro.sarbato.mobile

import org.json.JSONObject
import org.json.JSONArray
import java.io.IOException
import java.net.HttpCookie
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

internal class ApiError(
    val code: String,
    val status: Int,
    val fieldNames: Set<String> = emptySet(),
    val retryAfterSeconds: Long? = null,
) : IOException() {
    val sessionExpired get() = status == 401 && code !in setOf("RECENT_AUTH_REQUIRED", "MFA_CODE_INVALID", "INVALID_CREDENTIALS")
    val explanation get() = when {
        code == "MFA_CODE_INVALID" -> "Cod incorect sau expirat. Verifică aplicația de autentificare."
        code == "RECENT_AUTH_REQUIRED" -> "Confirmă din nou parola înainte de a continua."
        code == "INVALID_CREDENTIALS" -> "Email sau parolă incorectă."
        code == "EMAIL_NOT_VERIFIED" -> "Confirmă adresa de email înainte de conectare."
        code == "FEATURE_DISABLED" -> "Conectarea prin link nu este disponibilă. Folosește parola."
        status == 429 -> "Ai trimis prea multe cereri. Încearcă din nou mai târziu."
        status == 401 -> "Sesiunea nu mai este activă. Conectează-te din nou."
        status == 409 -> "Aceste date sunt deja folosite. Verifică dacă ai un cont."
        status == 403 -> "Nu ai acces la această operație."
        status in 400..499 -> "Nu am putut valida datele. Verifică informațiile și încearcă din nou."
        else -> "Serviciul nu este disponibil momentan. Încearcă din nou."
    }
}

private val problemCode = Regex("[A-Z][A-Z0-9_]*")
private val fieldPath = Regex("""[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*""")

private fun HttpURLConnection.retryAfterSeconds(): Long? {
    val value = getHeaderField("Retry-After")?.trim() ?: return null
    if (value.all { it in '0'..'9' }) return value.toLongOrNull()
    // Retry-After can also be an HTTP date. Round the remaining wait up to whole seconds.
    val deadline = getHeaderFieldDate("Retry-After", -1L)
    if (deadline == -1L) return null
    return (deadline / 1000 - System.currentTimeMillis() / 1000).coerceAtLeast(0L)
}

private fun HttpURLConnection.apiError(status: Int): ApiError {
    val retryAfter = retryAfterSeconds()
    val problem = runCatching {
        errorStream?.bufferedReader()?.use { JSONObject(it.readText()) }
    }.getOrNull()
    // Retain only identifiers, never the problem detail, field messages or submitted values.
    val code = (problem?.opt("code") as? String)?.takeIf(problemCode::matches).orEmpty()
    val fields = problem?.optJSONObject("fieldErrors")
    val names = if (fields == null) emptySet() else fields.keys().asSequence()
        .filter { fieldPath.matches(it) && fields.optJSONArray(it) != null }
        .toSet()
    return ApiError(code, status, names, retryAfter)
}

internal fun body(vararg entries: Pair<String, Any>) =
    JSONObject().apply { entries.forEach { (key, value) -> put(key, value) } }

/** All requests stay on the configured origin. Guest and account operations never share cookies. */
internal class SarbatoApi(private val session: SessionStore) {
    @Volatile private var owner: String? = null
    private var allowAutoRestore = true

    val accountId: String? get() = owner?.takeIf(session::current)
    fun hasOtherSession() = session.hasSession() && accountId == null

    /** Select metadata only. The worker must still authenticate GET /workspaces. */
    @Synchronized fun restoreAccount(id: String): Boolean {
        allowAutoRestore = false
        owner = id.takeIf { session.persistentId == it }
        return accountId == id
    }

    @Synchronized fun forgetAccount() {
        allowAutoRestore = false
        owner?.let { session.clear(it) }
    }

    // Only the first ordinary login screen may implicitly select a persisted session.
    @Synchronized private fun requestId(): String {
        if (allowAutoRestore) {
            allowAutoRestore = false
            owner = session.persistentId
        }
        return accountId ?: throw ApiError("", 401)
    }

    private fun send(path: String, method: String = "GET", data: JSONObject? = null,
                     cookie: String? = null, token: String? = null,
                     version: Int? = null, key: String? = null,
                     upload: Upload? = null, output: java.io.OutputStream? = null,
                     stepUp: String? = null, issued: ((String) -> Unit)? = null): Any {
        val connection = URL(BuildConfig.API_BASE + path).openConnection() as HttpURLConnection
        try {
            connection.apply {
                connectTimeout = 8000
                // Proposal execution can take up to 60 seconds on the server.
                readTimeout = if (method == "POST" && path.contains("/copilot/proposals/") &&
                    path.endsWith("/execute")) 65000 else 12000
                instanceFollowRedirects = false
                useCaches = false
                requestMethod = method
                setRequestProperty("Accept", if (output == null) "application/json" else "*/*")
                setRequestProperty("X-Correlation-ID", UUID.randomUUID().toString())
                if (version != null) setRequestProperty("If-Match", "\"$version\"")
                if (key != null) setRequestProperty("Idempotency-Key", key)
                if (stepUp != null) setRequestProperty("X-Admin-Step-Up", stepUp)
                if (cookie != null) setRequestProperty("Cookie", cookie)
                if (token != null) setRequestProperty("X-CSRF-Token", token)
                if (upload != null) {
                    val boundary = UUID.randomUUID().toString()
                    val filename = upload.name.replace(Regex("[^A-Za-z0-9._ -]"), "_")
                    val mime = if (filename.endsWith(".csv", true)) "text/csv"
                        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    val start = ("--$boundary\r\nContent-Disposition: form-data; name=\"file\"; " +
                        "filename=\"$filename\"\r\nContent-Type: $mime\r\n\r\n").toByteArray()
                    val end = "\r\n--$boundary--\r\n".toByteArray()
                    setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
                    doOutput = true
                    setFixedLengthStreamingMode(start.size + upload.bytes.size + end.size)
                    outputStream.use { it.write(start); it.write(upload.bytes); it.write(end) }
                } else if (data != null) {
                    val bytes = data.toString().toByteArray()
                    setRequestProperty("Content-Type", "application/json")
                    doOutput = true
                    setFixedLengthStreamingMode(bytes.size)
                    outputStream.use { it.write(bytes) }
                }
            }
            val status = connection.responseCode
            if (status == 307 && path.startsWith("/guest/moments/") && path.contains("/preview?"))
                return connection.getHeaderField("Location") ?: throw IOException("Missing preview")
            if (status == 204) return Unit
            if (status !in 200..299) throw connection.apiError(status)
            if (output != null) {
                connection.inputStream.use { it.copyTo(output) }
                return Unit
            }
            val result = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
            if (issued != null) {
                val values = connection.headerFields.entries.filter { it.key.equals("Set-Cookie", true) }
                    .flatMap { it.value }.flatMap { HttpCookie.parse(it) }
                    .filter { it.isHttpOnly && !it.hasExpired() }
                val value = values.joinToString("; ") { it.name + "=" + it.value }.ifEmpty {
                    throw IOException("Missing session")
                }
                issued(value)
            }
            return if (path.startsWith("/guest/")) result else result.get("data")
        } finally {
            connection.disconnect()
        }
    }

    fun postAuth(operation: String, data: JSONObject) =
        send("/auth/$operation", "POST", data) as JSONObject

    fun login(email: String, password: String, remember: Boolean) {
        val data = body("email" to email, "password" to password, "remember" to remember)
        beginSession("sessions", data, remember, session.revision())
    }

    fun exchangeLink(token: String, remember: Boolean, revision: Long) {
        beginSession("magic-link-exchanges", body("token" to token), remember, revision)
    }

    @Synchronized fun attachExchangedAccount(id: String): Boolean {
        allowAutoRestore = false
        owner = id.takeIf(session::current)
        return owner != null
    }

    private fun beginSession(operation: String, data: JSONObject, remember: Boolean, revision: Long) {
        synchronized(this) { allowAutoRestore = false }
        if (session.revision() != revision) throw ApiError("", 401)
        var issued: String? = null
        val response = send("/auth/$operation", "POST", data) { issued = it } as JSONObject
        if (!response.getBoolean("authenticated")) throw IOException()
        owner = session.replace(issued ?: throw IOException("Missing session"), remember, revision)
    }

    // Pin one cookie for the entire operation, including both legs of logout.
    private fun <T> authenticated(id: String, call: (String) -> T): T {
        val cookie = session.read(id) ?: throw ApiError("", 401)
        if (accountId != id) throw ApiError("", 401)
        return try {
            call(cookie)
        } catch (error: ApiError) {
            if (error.sessionExpired) session.clear(id)
            throw error
        }
    }

    fun downloadArtifact(id: String, output: java.io.OutputStream) {
        download("/jobs/${UUID.fromString(id)}/artifact", output)
    }

    fun downloadRecipientQr(workspaceId: String, recipientId: String, output: java.io.OutputStream) {
        download("/workspaces/${UUID.fromString(workspaceId)}/invitation-recipients/" +
            "${UUID.fromString(recipientId)}/qr?format=png", output)
    }

    fun downloadInvitationMedia(workspaceId: String, mediaId: String, output: java.io.OutputStream) =
        download("/workspaces/${UUID.fromString(workspaceId)}/invitation-media/${UUID.fromString(mediaId)}", output)

    private fun download(path: String, output: java.io.OutputStream) {
        val account = requestId()
        authenticated(account) { cookie ->
            send(path, cookie = cookie, output = output)
        }
        if (accountId != account) throw ApiError("", 401)
    }

    private class Upload(val name: String, val bytes: ByteArray)

    fun upload(path: String, filename: String, bytes: ByteArray, key: String): JSONObject {
        require(bytes.size in 1..5_242_880)
        return transfer(path, "POST", null, null, key, Upload(filename, bytes)) as JSONObject
    }

    /** Pin the same identity across CSRF acquisition and the operation. Only
     * an explicit CSRF rejection allows a second transmission. */
    fun fetch(path: String, method: String = "GET", data: JSONObject? = null,
              version: Int? = null, key: String? = null): Any =
        transfer(path, method, data, version, key, null)

    fun patchFeatureFlag(id: String, data: JSONObject, version: Int, key: String, proof: String): JSONObject {
        require(proof.isNotBlank())
        return transfer("/platform/feature-flags/${UUID.fromString(id)}", "PATCH", data, version, key, null, proof) as JSONObject
    }

    fun suspendAccess(path: String, data: JSONObject, version: Int, key: String, proof: String): Any {
        require(path.startsWith("/platform/") && path.endsWith("/suspend") && proof.isNotBlank())
        return transfer(path, "POST", data, version, key, null, proof)
    }

    private fun transfer(path: String, method: String, data: JSONObject?, version: Int?,
                         key: String?, upload: Upload?, stepUp: String? = null): Any {
        require(path.startsWith("/") && !path.startsWith("//") && !path.contains("/../"))
        val id = requestId()
        val result = authenticated(id) { cookie ->
            if (method == "GET") return@authenticated send(path, cookie = cookie)
            require(method in setOf("POST", "PUT", "PATCH", "DELETE"))
            fun submit(): Any {
                if (accountId != id) throw ApiError("", 401)
                val token = (send("/auth/csrf", cookie = cookie) as JSONObject).getString("token")
                if (accountId != id) throw ApiError("", 401)
                return send(path, method, data, cookie, token, version, key, upload, stepUp = stepUp)
            }
            try {
                submit()
            } catch (error: ApiError) {
                if (error.status != 403 || error.code != "CSRF_TOKEN_INVALID") throw error
                submit()
            }
        }
        if (accountId != id) throw ApiError("", 401)
        return result
    }

    fun accountAccess(selected: String? = null): AccountAccess {
        val id = requestId()
        val access = authenticated(id) { cookie ->
            val rows = send("/workspaces", cookie = cookie) as JSONArray
            val events = WorkspaceSummary.parseList(rows)
            if (accountId != id) throw ApiError("", 401)
            val me = send("/me", cookie = cookie) as JSONObject
            val index = events.indexOfFirst { it.id == selected }
            if (index < 0 || events[index].status != "active") return@authenticated AccountAccess.resolve(me, events)
            // Only bootstrap runs in the selected workspace context. Its effective grants
            // include subscription limits and the current membership overrides.
            if (accountId != id) throw ApiError("", 401)
            val bootstrap = try {
                send("/workspaces/${events[index].id}/bootstrap", cookie = cookie) as JSONObject
            } catch (error: ApiError) {
                if (error.status !in listOf(403, 404)) throw error
                return@authenticated AccountAccess.resolve(me, events.filterIndexed { i, _ -> i != index })
            }
            val workspace = bootstrap.getJSONObject("workspace")
            check(workspace.getString("id") == selected)
            val membership = bootstrap.getJSONObject("membership")
            val row = rows.getJSONObject(index)
            for (key in listOf("title", "eventType", "eventDate", "status")) row.put(key, workspace.get(key))
            row.put("role", membership.getString("roleTemplate"))
            row.put("capabilities", membership.getJSONArray("capabilities"))
            AccountAccess.resolve(me, WorkspaceSummary.parseList(rows))
        }
        if (accountId != id) throw ApiError("", 401)
        return access
    }

    fun logout() {
        val id = accountId ?: throw ApiError("", 401)
        authenticated(id) { cookie ->
            for (attempt in 0..1) {
                if (accountId != id) throw ApiError("", 401)
                val token = (send("/auth/csrf", cookie = cookie) as JSONObject).getString("token")
                if (accountId != id) throw ApiError("", 401)
                try {
                    send("/auth/session", "DELETE", cookie = cookie, token = token)
                    break
                } catch (problem: ApiError) {
                    if (attempt != 0 || problem.status != 403 || problem.code != "CSRF_TOKEN_INVALID") throw problem
                }
            }
        }
        session.clear(id)
    }

    fun publicLink(path: String, method: String = "GET", data: JSONObject? = null, key: String? = null): Any {
        require((path.startsWith("/guest/") || path.startsWith("/team-invitations/")) &&
            !path.contains("/../") && method in setOf("GET", "POST", "PUT", "PATCH", "DELETE"))
        return send(path, method, data, key = key)
    }

    fun guestInvitationMedia(id: String, token: String, output: java.io.OutputStream) {
        send("/guest/invitation-media/${UUID.fromString(id)}?token=" + android.net.Uri.encode(token), output = output)
    }

    fun guestQr(token: String, output: java.io.OutputStream) {
        send("/guest/check-in/credential/qr?token=" + android.net.Uri.encode(token), output = output)
    }

    fun guestPreview(momentId: String, token: String): String =
        send("/guest/moments/${android.net.Uri.encode(momentId)}/preview?token=" + android.net.Uri.encode(token)) as String

    fun invitation(token: String) = send("/guest/invitation?token=" +
        android.net.Uri.encode(token)) as JSONObject
}
