package ro.sarbato.mobile

import android.Manifest
import android.app.Activity
import android.app.Application
import android.content.pm.PackageManager
import android.graphics.ImageFormat
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.hardware.camera2.CameraCaptureSession
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraDevice
import android.hardware.camera2.CameraManager
import android.hardware.camera2.CaptureFailure
import android.hardware.camera2.CaptureRequest
import android.hardware.camera2.params.OutputConfiguration
import android.hardware.camera2.params.SessionConfiguration
import android.hardware.display.DisplayManager
import android.media.ImageReader
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Size
import android.view.Surface
import android.view.TextureView
import java.util.concurrent.Executors
import kotlin.math.abs

/** One foreground capture. Hand off the JPEG on main before any pause can close this session. */
internal class DocumentCamera(
    private val activity: Activity,
    private val preview: TextureView,
    private val onReady: (torchAvailable: Boolean) -> Unit,
    private val onCaptured: (ByteArray) -> Unit,
    private val onFailure: () -> Unit
) : TextureView.SurfaceTextureListener, DisplayManager.DisplayListener {
    private data class Lens(
        val id: String, val orientation: Int, val stream: Size, val jpeg: Size,
        val flash: Boolean, val continuousFocus: Boolean
    )

    // State and Camera2 callbacks belong to main. Opening and configuring can block.
    // The main executor remains available to close a late device even after the worker stops.
    private val main = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private val displays = activity.getSystemService(DisplayManager::class.java)
    private var started = false
    @Volatile private var closed = false
    private var opening = false
    private var ready = false
    private var light = false
    private var capturing = false
    private var device: CameraDevice? = null
    private var session: CameraCaptureSession? = null
    private var surface: Surface? = null
    private var reader: ImageReader? = null
    private lateinit var lens: Lens
    private val deadline = Runnable { fail() }

    // Also release if the activity is covered by a translucent window and never stops.
    private val lifecycle = object : Application.ActivityLifecycleCallbacks {
        override fun onActivityPaused(activity: Activity) = close()
        override fun onActivityDestroyed(activity: Activity) = close()
        override fun onActivityCreated(activity: Activity, savedInstanceState: Bundle?) = Unit
        override fun onActivityStarted(activity: Activity) = Unit
        override fun onActivityResumed(activity: Activity) = Unit
        override fun onActivityStopped(activity: Activity) = Unit
        override fun onActivitySaveInstanceState(activity: Activity, outState: Bundle) = Unit
    }

    private fun fail() {
        if (closed) return
        close()
        onFailure()
    }

    private fun runCamera(action: () -> Unit) {
        if (closed) return
        try {
            action()
        } catch (_: Exception) {
            fail()
        }
    }

    private fun background(action: () -> Unit) {
        worker.execute {
            try {
                if (!closed) action()
            } catch (_: Exception) {
                main.post { fail() }
            }
        }
    }

    fun start() {
        if (started || closed) return
        started = true
        runCamera {
            check(!activity.isFinishing && !activity.isDestroyed)
            check(activity.checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED)
            activity.registerActivityLifecycleCallbacks(lifecycle)
            displays?.registerDisplayListener(this, main)
            main.postDelayed(deadline, 15_000)
            preview.surfaceTextureListener = this
            if (preview.isAvailable) open()
        }
    }

    fun close() {
        if (closed) return
        closed = true
        main.removeCallbacks(deadline)
        if (started) {
            activity.unregisterActivityLifecycleCallbacks(lifecycle)
            displays?.unregisterDisplayListener(this)
            if (preview.surfaceTextureListener === this) preview.surfaceTextureListener = null
        }
        runCatching { session?.close() }
        runCatching { device?.close() }
        runCatching { reader?.close() }
        runCatching { surface?.release() }
        session = null
        device = null
        reader = null
        surface = null
        worker.shutdownNow()
    }

    private fun choose(manager: CameraManager): Lens {
        fun Size.area() = width.toLong() * height
        fun Size.aspect() = width.toDouble() / height
        for (id in manager.cameraIdList) {
            val info = manager.getCameraCharacteristics(id)
            if (info[CameraCharacteristics.LENS_FACING] != CameraCharacteristics.LENS_FACING_BACK) continue
            val map = info[CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP] ?: continue
            val angle = info[CameraCharacteristics.SENSOR_ORIENTATION] ?: continue
            val stills = map.getOutputSizes(ImageFormat.JPEG)?.filter { it.area() <= 12_500_000 } ?: continue
            // The scan editor decodes at most 2048 pixels on its long side.
            val jpeg = stills.filter { maxOf(it.width, it.height) <= 2560 }.maxByOrNull { it.area() }
                ?: stills.minByOrNull { it.area() } ?: continue
            val stream = map.getOutputSizes(SurfaceTexture::class.java)
                ?.filter { maxOf(it.width, it.height) <= 1920 && minOf(it.width, it.height) <= 1080 }
                ?.minWithOrNull(compareBy<Size> { abs(it.aspect() - jpeg.aspect()) }.thenByDescending { it.area() })
                ?: continue
            val modes = info[CameraCharacteristics.CONTROL_AF_AVAILABLE_MODES]
            return Lens(id, angle, stream, jpeg, info[CameraCharacteristics.FLASH_INFO_AVAILABLE] == true,
                modes?.contains(CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE) == true)
        }
        error("Camera din spate nu este disponibilă.")
    }

    private fun open() {
        if (closed || opening) return
        opening = true
        background {
            val manager = requireNotNull(activity.getSystemService(CameraManager::class.java))
            val selected = choose(manager)
            if (!closed && activity.checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
                manager.openCamera(selected.id, activity.mainExecutor, object : CameraDevice.StateCallback() {
                    override fun onOpened(camera: CameraDevice) {
                        if (closed) return camera.close()
                        lens = selected
                        device = camera
                        runCamera { configure(camera) }
                    }
                    override fun onDisconnected(camera: CameraDevice) = lost(camera)
                    override fun onError(camera: CameraDevice, error: Int) = lost(camera)
                    private fun lost(camera: CameraDevice) {
                        if (device !== camera) camera.close()
                        fail()
                    }
                })
            } else main.post { fail() }
        }
    }

    private fun configure(camera: CameraDevice) {
        val texture = requireNotNull(preview.surfaceTexture)
        texture.setDefaultBufferSize(lens.stream.width, lens.stream.height)
        transform()
        val target = Surface(texture)
        surface = target
        val images = ImageReader.newInstance(lens.jpeg.width, lens.jpeg.height, ImageFormat.JPEG, 2)
        reader = images
        images.setOnImageAvailableListener({ source -> runCamera { receive(source) } }, main)
        val outputs = listOf(OutputConfiguration(target), OutputConfiguration(images.surface))
        val callback = object : CameraCaptureSession.StateCallback() {
            override fun onConfigured(configured: CameraCaptureSession) {
                if (closed) return configured.close()
                session = configured
                runCamera { repeatPreview() }
            }
            override fun onConfigureFailed(configured: CameraCaptureSession) {
                configured.close()
                fail()
            }
        }
        val config = SessionConfiguration(SessionConfiguration.SESSION_REGULAR, outputs, activity.mainExecutor, callback)
        background { camera.createCaptureSession(config) }
    }

    private fun rotation() = when (preview.display?.rotation) {
        Surface.ROTATION_90 -> 90
        Surface.ROTATION_180 -> 180
        Surface.ROTATION_270 -> 270
        else -> 0
    }

    private fun transform() {
        if (closed || !::lens.isInitialized || preview.width <= 0 || preview.height <= 0) return
        val w = preview.width.toFloat()
        val h = preview.height.toFloat()
        val display = rotation()
        // TextureView already presents the buffer in the sensor's natural display orientation.
        // Undo its non-uniform stretch, fill the viewport, then compensate for display rotation.
        val swap = lens.orientation % 180 != 0
        val naturalW = if (swap) lens.stream.height else lens.stream.width
        val naturalH = if (swap) lens.stream.width else lens.stream.height
        val scale = if (display % 180 == 0) maxOf(w / naturalW, h / naturalH)
            else maxOf(h / naturalW, w / naturalH)
        preview.setTransform(Matrix().apply {
            setScale(naturalW * scale / w, naturalH * scale / h, w / 2, h / 2)
            postRotate(-display.toFloat(), w / 2, h / 2)
        })
    }

    private fun request(still: Boolean): CaptureRequest {
        val template = if (still) CameraDevice.TEMPLATE_STILL_CAPTURE else CameraDevice.TEMPLATE_PREVIEW
        return requireNotNull(device).createCaptureRequest(template).apply {
            addTarget(if (still) requireNotNull(reader).surface else requireNotNull(surface))
            if (lens.continuousFocus) set(CaptureRequest.CONTROL_AF_MODE, CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE)
            if (lens.flash) {
                set(CaptureRequest.CONTROL_AE_MODE, CaptureRequest.CONTROL_AE_MODE_ON)
                set(CaptureRequest.FLASH_MODE, if (light) CaptureRequest.FLASH_MODE_TORCH else CaptureRequest.FLASH_MODE_OFF)
            }
            if (still) {
                set(CaptureRequest.JPEG_ORIENTATION, (lens.orientation - rotation() + 360) % 360)
                set(CaptureRequest.JPEG_QUALITY, 92.toByte())
            }
        }.build()
    }

    private fun repeatPreview() {
        requireNotNull(session).setRepeatingRequest(request(false), null, main)
    }

    fun torch(enabled: Boolean) {
        if (closed || !ready || capturing || !lens.flash || light == enabled) return
        light = enabled
        runCamera { repeatPreview() }
    }

    fun capture() {
        if (closed || !ready || capturing) return
        capturing = true
        main.postDelayed(deadline, 15_000)
        runCamera {
            requireNotNull(session).capture(request(true), object : CameraCaptureSession.CaptureCallback() {
                override fun onCaptureFailed(session: CameraCaptureSession, request: CaptureRequest, failure: CaptureFailure) = fail()
                override fun onCaptureSequenceAborted(session: CameraCaptureSession, sequenceId: Int) = fail()
            }, main)
        }
    }

    private fun receive(source: ImageReader) {
        if (!capturing) return
        val bytes = requireNotNull(source.acquireNextImage()).use { image ->
            val buffer = image.planes.single().buffer
            check(buffer.hasRemaining())
            ByteArray(buffer.remaining()).also { buffer.get(it) }
        }
        // A late disconnect or capture timeout must not cancel an image already received.
        close()
        onCaptured(bytes)
    }

    override fun onSurfaceTextureAvailable(texture: SurfaceTexture, width: Int, height: Int) = open()
    override fun onSurfaceTextureSizeChanged(texture: SurfaceTexture, width: Int, height: Int) = transform()
    override fun onSurfaceTextureUpdated(texture: SurfaceTexture) {
        if (!closed && !ready && session != null) {
            ready = true
            main.removeCallbacks(deadline)
            onReady(lens.flash)
        }
    }
    override fun onSurfaceTextureDestroyed(texture: SurfaceTexture): Boolean {
        fail()
        return true
    }
    override fun onDisplayChanged(displayId: Int) {
        if (displayId == preview.display?.displayId) transform()
    }
    override fun onDisplayAdded(displayId: Int) = Unit
    override fun onDisplayRemoved(displayId: Int) = Unit
}
