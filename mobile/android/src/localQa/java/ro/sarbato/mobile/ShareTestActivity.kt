package ro.sarbato.mobile

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.os.Bundle
import android.os.PersistableBundle
import android.os.SystemClock
import android.system.ErrnoException
import android.system.Os
import android.system.OsConstants
import android.system.StructPollfd
import android.widget.Button
import java.io.File
import java.io.FileDescriptor

/** Test sender for ACTION_SEND. Never include a real link in a shell argument or clipboard. */
class ShareTestActivity : Activity() {
    private var clipboardCase: String? = null

    // DUMP-only localQa fixture. No URI, token or text from an Intent or FIFO enters the clipboard.
    private fun syntheticClipboard(mode: String): Boolean {
        val manager = getSystemService(ClipboardManager::class.java) ?: return false
        if (mode == "empty") return !manager.hasPrimaryClip()
        val sample = mode.removePrefix("clear-")
        val label = "Sarbato localQa M030 " + sample
        val marker = "M030paste_" + "Xa7-".repeat(8) + "Q"
        val origin = "http://127.0.0.1:3000"
        val value = when (sample) {
            "negative" -> "-12,34"
            "exponent" -> "1e3"
            "valid" -> "$origin/magic-link?token=$marker"
            "invalid" -> "$origin/magic-link?token=$marker&unexpected=1"
            "other" -> "$origin/verify-email?token=$marker&email=probe%40example.test"
            else -> return false
        }
        fun ownsClip(): Boolean {
            if (manager.primaryClipDescription?.label?.toString() != label) return false
            val clip = manager.primaryClip ?: return false
            return clip.description.label?.toString() == label && clip.itemCount == 1 &&
                clip.getItemAt(0).text?.toString() == value
        }
        if (mode.startsWith("clear-")) {
            if (!manager.hasPrimaryClip()) return true
            if (!ownsClip()) return false
            manager.clearPrimaryClip()
            return !manager.hasPrimaryClip()
        }
        if (manager.hasPrimaryClip()) return false
        val clip = ClipData.newPlainText(label, value)
        clip.description.extras = PersistableBundle().apply {
            putBoolean("android.content.extra.IS_SENSITIVE", true)
        }
        manager.setPrimaryClip(clip)
        return ownsClip()
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus) return
        val mode = clipboardCase ?: return
        clipboardCase = null
        val ok = runCatching { syntheticClipboard(mode) }.getOrDefault(false)
        setContentView(Button(this).apply {
            isAllCaps = false
            text = if (ok) "M030 OK" else "M030 STOP"
            setOnClickListener { finish() }
        })
    }

    private fun readLink(descriptor: FileDescriptor): String? {
        val poll = StructPollfd().apply {
            fd = descriptor
            events = OsConstants.POLLIN.toShort()
        }
        val fds = arrayOf(poll)
        // Allow for a slow activity launch and producer, without restarting the timeout per chunk.
        val deadline = SystemClock.elapsedRealtime() + 20_000
        val bytes = ByteArray(2048 + 1) // ASCII link plus LF
        var used = 0
        try {
            while (used < bytes.size) {
                val remaining = deadline - SystemClock.elapsedRealtime()
                if (remaining <= 0) return null
                val count = try {
                    if (Os.poll(fds, remaining.toInt()) != 1 ||
                        (poll.revents.toInt() and OsConstants.POLLIN) == 0) return null
                    Os.read(descriptor, bytes, used, bytes.size - used)
                } catch (error: ErrnoException) {
                    if (error.errno == OsConstants.EINTR || error.errno == OsConstants.EAGAIN) continue
                    throw error
                }
                if (count <= 0) return null
                for (i in used until used + count) {
                    if (bytes[i] == 10.toByte()) {
                        if (i == 0 || i != used + count - 1) return null
                        return String(bytes, 0, i, Charsets.US_ASCII)
                    }
                }
                used += count
            }
            return null
        } finally {
            bytes.fill(0)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState != null) return finish()
        if (intent.hasExtra("m030")) {
            clipboardCase = intent.getStringExtra("m030").orEmpty()
            return
        }
        val allowResume = intent.getBooleanExtra("allowResume", false)
        val path = File(cacheDir, "m007-link.fifo")
        Thread({
            val line = runCatching {
                path.delete()
                Os.mkfifo(path.path, 0x180)
                val fd = Os.open(path.path, OsConstants.O_RDWR or OsConstants.O_NONBLOCK or OsConstants.O_NOFOLLOW, 0)
                try {
                    readLink(fd)
                } finally {
                    Os.close(fd)
                }
            }.getOrNull()
            path.delete()
            runOnUiThread {
                if (line != null && !isDestroyed && !isFinishing) {
                    startActivity(Intent(Intent.ACTION_SEND).apply {
                        setClass(this@ShareTestActivity, VerificationLinkActivity::class.java)
                        type = "text/plain"
                        putExtra(Intent.EXTRA_TEXT, line)
                        addFlags(Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS)
                        if (!allowResume) addFlags(Intent.FLAG_ACTIVITY_NO_HISTORY)
                    })
                }
                finish()
            }
        }, "qa-share").start()
    }
}
