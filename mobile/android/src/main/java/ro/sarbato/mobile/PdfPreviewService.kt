package ro.sarbato.mobile

import android.app.Service
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.pdf.PdfRenderer
import android.os.*
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.TimeUnit
import kotlin.math.roundToInt

// The renderer receives only a read-only descriptor, never the API session or picker URI.
class PdfPreviewService : Service() {
    private val worker = HandlerThread("pdf-preview")
    private lateinit var endpoint: Messenger

    override fun onCreate() {
        super.onCreate()
        worker.start()
        endpoint = Messenger(Handler(worker.looper) { request ->
            val receiver = request.replyTo ?: return@Handler true
            val result = runCatching {
                val source = request.obj as ParcelFileDescriptor
                source.use {
                    PdfRenderer(it).use { renderer ->
                        renderer.openPage(0).use { page ->
                            val scale = 440.0 / maxOf(1, page.width, page.height)
                            val image = Bitmap.createBitmap((page.width * scale).roundToInt().coerceAtLeast(1),
                                (page.height * scale).roundToInt().coerceAtLeast(1), Bitmap.Config.ARGB_8888)
                            image.eraseColor(Color.WHITE)
                            page.render(image, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                            image
                        }
                    }
                }
            }.getOrNull()
            runCatching { receiver.send(Message.obtain(null, 1, result)) }
            true
        })
    }

    override fun onBind(intent: Intent): IBinder = endpoint.binder
    override fun onDestroy() {
        worker.quit()
        super.onDestroy()
    }
}

// Call only from a workspace request thread. A broken or encrypted document
// leaves the form usable, including providers whose descriptors cannot seek.
internal fun Context.renderFirstPage(source: ParcelFileDescriptor): Bitmap {
    check(Looper.myLooper() != Looper.getMainLooper())
    val service = Intent(this, PdfPreviewService::class.java)
    val replies = ArrayBlockingQueue<Result<Bitmap>>(1)
    val callback = Messenger(Handler(Looper.getMainLooper()) { message ->
        replies.offer(runCatching { message.obj as Bitmap })
        true
    })
    val connection = object : ServiceConnection {
        override fun onServiceConnected(name: ComponentName, binder: IBinder) {
            runCatching {
                Messenger(binder).send(Message.obtain(null, 1, source).apply { replyTo = callback })
            }.onFailure { replies.offer(Result.failure(it)) }
        }
        override fun onServiceDisconnected(name: ComponentName) {
            replies.offer(Result.failure(IllegalStateException()))
        }
        override fun onBindingDied(name: ComponentName) = onServiceDisconnected(name)
        override fun onNullBinding(name: ComponentName) = onServiceDisconnected(name)
    }
    check(bindService(service, connection, Context.BIND_AUTO_CREATE))
    try {
        return requireNotNull(replies.poll(8, TimeUnit.SECONDS)).getOrThrow()
    } finally {
        unbindService(connection)
    }
}
