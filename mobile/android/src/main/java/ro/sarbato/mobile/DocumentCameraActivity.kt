package ro.sarbato.mobile

import android.Manifest
import android.app.Activity
import android.app.Application
import android.content.pm.PackageManager
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.MediaStore
import android.view.WindowInsets
import android.view.WindowManager
import android.widget.FrameLayout
import java.lang.ref.WeakReference

// Only EntryActivity allocates and consumes the pending destination. No URI grants
// to external camera apps and no persistent permission to the photo library.
class DocumentCameraActivity : Activity() {
    internal companion object {
        const val THEME = "ro.sarbato.mobile.documentCameraTheme"
    }

    private enum class Phase { PREVIEW, WRITING, SAVED, FAILED }

    // Retained only in this process. No view, activity callback, file contents or account
    // identifier goes into savedInstanceState. EntryActivity still owns deletion of the row.
    private class Capture(val destination: Uri, val account: String, val revision: Long) {
        private var screen: WeakReference<DocumentCameraActivity>? = null
        @Volatile private var cancelled = false
        var phase = Phase.PREVIEW
            private set

        fun valid(sessions: SessionStore) =
            !cancelled && sessions.current(account) && sessions.revision() == revision

        fun attach(activity: DocumentCameraActivity) {
            screen = WeakReference(activity)
        }

        fun detach(activity: DocumentCameraActivity) {
            if (screen?.get() === activity) screen = null
        }

        fun cancel() {
            cancelled = true
            screen = null
        }

        fun save(app: Application, bytes: ByteArray) {
            check(phase == Phase.PREVIEW)
            phase = Phase.WRITING
            // Independent of the camera worker. Never open a second stream on rotation.
            val writer = Thread({
                val success = try {
                    val sessions = SessionStore(app)
                    val resolver = app.contentResolver
                    check(valid(sessions))
                    check(resolver.query(destination, arrayOf(MediaStore.MediaColumns.IS_PENDING), null, null, null)
                        ?.use { it.moveToFirst() && it.getInt(0) == 1 } == true)
                    check(valid(sessions))
                    requireNotNull(resolver.openOutputStream(destination, "wt")).use { stream ->
                        check(valid(sessions))
                        stream.write(bytes)
                    }
                    valid(sessions)
                } catch (_: Exception) {
                    false
                } finally {
                    bytes.fill(0)
                }
                app.mainExecutor.execute {
                    if (!cancelled) {
                        phase = if (success) Phase.SAVED else Phase.FAILED
                        screen?.get()?.openIfVisible()
                    }
                }
            }, "Sarbato-Document-JPEG")
            try {
                writer.start()
            } catch (_: Exception) {
                bytes.fill(0)
                phase = Phase.FAILED
                screen?.get()?.openIfVisible()
            }
        }
    }

    private val sessions by lazy { SessionStore(applicationContext) }
    private var capture: Capture? = null
    private var controls: DocumentCameraView? = null
    private var camera: DocumentCamera? = null
    private var resumed = false
    private var requested = false
    private var denied = false
    private var takingPhoto = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setResult(RESULT_CANCELED)
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
        @Suppress("DEPRECATION")
        val output = intent.getParcelableExtra<Uri>(MediaStore.EXTRA_OUTPUT)
        val retained = lastNonConfigurationInstance as? Capture
        val account = sessions.currentId
        if (output == null || output.scheme != "content" || output.authority != MediaStore.AUTHORITY ||
            account == null || savedInstanceState != null && retained == null ||
            retained != null && (retained.destination != output || !retained.valid(sessions))) {
            retained?.cancel()
            finish()
            return
        }
        capture = retained ?: Capture(output, account, sessions.revision())
        if (retained != null && retained.phase != Phase.PREVIEW)
            window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        requested = savedInstanceState?.getBoolean("requested") == true
        denied = savedInstanceState?.getBoolean("denied") == true
        val parent = FrameLayout(this)
        setContentView(parent)
        window.insetsController?.hide(WindowInsets.Type.statusBars())
        window.isNavigationBarContrastEnforced = false
        parent.setOnApplyWindowInsetsListener { view, insets ->
            val safe = insets.getInsets(WindowInsets.Type.navigationBars() or WindowInsets.Type.displayCutout())
            view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
            insets
        }
        parent.post {
            if (isFinishing || isDestroyed) return@post
            val view = DocumentCameraView(this, { finish() }, { camera?.torch(it) }, {
                val active = camera
                if (active != null && resumed && !takingPhoto && currentSession()) {
                    takingPhoto = true
                    controls?.busy()
                    active.capture()
                }
            })
            controls = view
            parent.setBackgroundColor(view.surfaceColor)
            parent.addView(view.root, -1, -1)
            openIfVisible()
        }
    }

    override fun onRetainNonConfigurationInstance(): Any? = capture

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putBoolean("requested", requested)
        outState.putBoolean("denied", denied)
        super.onSaveInstanceState(outState)
    }

    private fun currentSession(): Boolean {
        if (isFinishing || isDestroyed) return false
        if (capture?.valid(sessions) == true) return true
        capture?.cancel()
        finish()
        return false
    }

    private fun openIfVisible() {
        if (!resumed || camera != null || !currentSession()) return
        val pending = capture ?: return
        if (pending.phase == Phase.SAVED) {
            setResult(RESULT_OK)
            finish()
            return
        }
        val view = controls ?: return
        if (pending.phase == Phase.WRITING) {
            view.busy()
            return
        }
        if (pending.phase == Phase.FAILED) {
            view.unavailable("Fotografia nu a putut fi salvată. Revino la Documente și încearcă din nou.")
            return
        }
        val available = runCatching {
            val manager = requireNotNull(getSystemService(CameraManager::class.java))
            manager.cameraIdList.any { id ->
                manager.getCameraCharacteristics(id)[CameraCharacteristics.LENS_FACING] == CameraCharacteristics.LENS_FACING_BACK
            }
        }.getOrDefault(false)
        if (!available) {
            view.unavailable("Camera nu este disponibilă. Poți alege o imagine din Documente.")
            return
        }
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            if (!requested) {
                requested = true
                requestPermissions(arrayOf(Manifest.permission.CAMERA), 211)
            } else if (denied) {
                view.unavailable("Accesul la cameră este oprit. Poți alege o imagine din Documente.")
            }
            return
        }
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        view.busy()
        view.preview.alpha = 1f
        lateinit var device: DocumentCamera
        device = DocumentCamera(this, view.preview, onReady = { torch ->
            if (device === camera && resumed && currentSession()) view.ready(torch)
        }, onCaptured = { bytes ->
            if (device === camera && resumed && currentSession()) {
                camera = null
                takingPhoto = false
                view.preview.alpha = 0f
                pending.save(application, bytes)
            } else bytes.fill(0)
        }, onFailure = {
            if (device === camera && resumed && currentSession()) {
                takingPhoto = false
                device.close()
                camera = null
                view.unavailable("Camera nu este disponibilă. Poți alege o imagine din Documente.")
            }
        })
        camera = device
        device.start()
    }

    override fun onRequestPermissionsResult(code: Int, permissions: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(code, permissions, results)
        if (code != 211) return
        denied = results.singleOrNull() != PackageManager.PERMISSION_GRANTED
        openIfVisible()
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        capture?.attach(this)
        openIfVisible()
    }

    override fun onPause() {
        resumed = false
        capture?.detach(this)
        controls?.preview?.alpha = 0f
        val previous = camera
        camera = null
        previous?.close()
        // Only a shutter request without JPEG bytes is cancelled on pause.
        if (takingPhoto && !isFinishing) finish()
        if (isFinishing) capture?.cancel()
        super.onPause()
    }

    override fun onDestroy() {
        capture?.detach(this)
        if (!isChangingConfigurations) capture?.cancel()
        super.onDestroy()
    }
}
