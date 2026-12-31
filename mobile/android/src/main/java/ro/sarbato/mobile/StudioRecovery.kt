package ro.sarbato.mobile

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import android.widget.Toast
import org.json.JSONObject
import java.io.File
import java.util.UUID
import java.util.concurrent.Executors
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Read only after confirming the account, membership and site with the server. */
internal class StudioRecovery(flow: WorkspaceFlow) {
    private val context = flow.activity.applicationContext
    private val scope = "studio-v1-${UUID.fromString(flow.access.identity.userId)}-${UUID.fromString(flow.event.id)}"
    private val file = AtomicFile(File(context.noBackupFilesDir,scope))
    private companion object {
        const val alias = "sarbato.studio.v1"
        val io = Executors.newSingleThreadExecutor()
        fun key(): SecretKey {
            val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
            return store.getKey(alias,null) as? SecretKey ?: KeyGenerator.getInstance("AES","AndroidKeyStore").apply {
                init(KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
            }.generateKey()
        }
    }

    fun read() = io.submit<Result<JSONObject?>> {
        runCatching {
            if (!file.baseFile.exists()) return@runCatching null
            val bytes = file.readFully()
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE,key(),GCMParameterSpec(128,bytes,0,12))
            cipher.updateAAD(scope.toByteArray())
            JSONObject(String(cipher.doFinal(bytes,12,bytes.size - 12), Charsets.UTF_8))
        }
    }.get()

    fun clear() { io.execute { file.delete() } }

    fun save(draft: JSONObject, version: Int?) {
        val content = body("version" to (version ?: 0),"draft" to draft).toString().toByteArray()
        io.execute {
            runCatching {
                val cipher = Cipher.getInstance("AES/GCM/NoPadding")
                cipher.init(Cipher.ENCRYPT_MODE,key())
                cipher.updateAAD(scope.toByteArray())
                val bytes = cipher.iv + cipher.doFinal(content)
                val out = file.startWrite()
                try {
                    out.write(bytes)
                    file.finishWrite(out)
                } catch (failure: Exception) {
                    file.failWrite(out)
                    throw failure
                }
            }.onFailure {
                android.os.Handler(context.mainLooper).post {
                    Toast.makeText(context,"Copia locală nu a putut fi păstrată. Salvează schița pe server.",Toast.LENGTH_LONG).show()
                }
            }
        }
    }
}
