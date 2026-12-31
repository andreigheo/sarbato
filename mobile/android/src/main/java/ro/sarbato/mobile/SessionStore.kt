package ro.sarbato.mobile

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.io.IOException
import java.security.KeyStore
import java.util.UUID
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Retain only the server-issued session when requested. Passwords never enter this store. */
internal class SessionStore(context: Context) {
    private val preferences = context.getSharedPreferences("access", Context.MODE_PRIVATE)
    private val alias = "sarbato.session.v1"

    // All activities share one session. Never hold this lock during network or Keystore calls.
    private companion object {
        val lock = Any()
        val keyLock = Any()
        var generation = 0L
        var transientId: String? = null
        var transientCookie: String? = null
    }

    val persistentId: String?
        get() = synchronized(lock) {
            if (!preferences.contains("session")) return@synchronized null
            // Legacy ciphertext has no ID. Assign one locally, never from a saved Activity.
            preferences.getString("sessionId", null) ?: UUID.randomUUID().toString().also {
                preferences.edit().putString("sessionId", it).apply()
            }
        }

    val currentId: String? get() = synchronized(lock) { transientId ?: persistentId }
    fun exists() = persistentId != null
    fun hasSession() = synchronized(lock) { transientId != null || persistentId != null }
    fun revision() = synchronized(lock) { generation }
    fun current(id: String) = synchronized(lock) { id == (transientId ?: persistentId) }

    fun clear(id: String) {
        synchronized(lock) {
            if (!current(id)) return
            transientId = null
            transientCookie = null
            preferences.edit().remove("session").remove("sessionId").apply()
            generation++
        }
    }

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(alias, null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance("AES", "AndroidKeyStore").apply {
            init(KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
        }.generateKey()
    }

    private fun encrypt(cookie: String, id: String): String {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, synchronized(keyLock) { key() })
        cipher.updateAAD(id.toByteArray())
        val data = cipher.iv + cipher.doFinal(cookie.toByteArray())
        return "v2:" + Base64.encodeToString(data, Base64.NO_WRAP)
    }

    fun replace(cookie: String, remember: Boolean, expected: Long): String {
        val id = UUID.randomUUID().toString()
        val encoded = if (remember) encrypt(cookie, id) else null
        synchronized(lock) {
            if (generation != expected) throw IOException("Session changed")
            val previousId = preferences.getString("sessionId", null)
            val previous = preferences.getString("session", null)
            // A null value removes the key. Both fields change in a single transaction.
            if (!preferences.edit().putString("session", encoded)
                    .putString("sessionId", if (remember) id else null).commit()) {
                // SharedPreferences can publish to memory even when the disk write fails.
                preferences.edit().putString("session", previous).putString("sessionId", previousId).apply()
                throw IOException("Session storage failed")
            }
            transientId = if (remember) null else id
            transientCookie = if (remember) null else cookie
            generation++
        }
        return id
    }

    fun read(id: String): String? {
        val encoded = synchronized(lock) {
            if (id == transientId) return transientCookie
            if (id != persistentId) return null
            preferences.getString("session", null) ?: return null
        }
        val cookie = runCatching {
            val data = Base64.decode(encoded.removePrefix("v2:"), Base64.NO_WRAP)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, synchronized(keyLock) { key() }, GCMParameterSpec(128, data, 0, 12))
            if (encoded.startsWith("v2:")) cipher.updateAAD(id.toByteArray())
            String(cipher.doFinal(data, 12, data.size - 12), Charsets.UTF_8)
        }.onFailure { clear(id) }.getOrNull()
        return cookie?.takeIf { current(id) }
    }

}
