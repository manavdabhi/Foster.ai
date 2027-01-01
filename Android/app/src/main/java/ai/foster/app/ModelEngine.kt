package ai.foster.app

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.media.MediaMetadataRetriever
import android.util.Log
import androidx.exifinterface.media.ExifInterface
import com.google.ai.edge.litert.Accelerator
import com.google.ai.edge.litert.CompiledModel
import com.google.ai.edge.litert.TensorBuffer
import com.google.mediapipe.framework.image.BitmapImageBuilder
import com.google.mediapipe.tasks.core.BaseOptions
import com.google.mediapipe.tasks.vision.core.RunningMode
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarker
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.File
import kotlin.math.max
import kotlin.math.roundToInt
import kotlin.math.sqrt

class ModelEngine(private val context: Context) {

    private var cnnModel: CompiledModel? = null
    private var cnnInputs: List<TensorBuffer> = emptyList()
    private var cnnOutputs: List<TensorBuffer> = emptyList()
    private var cnnClasses: List<String> = emptyList()

    private var lstmModel: CompiledModel? = null
    private var lstmInputs: List<TensorBuffer> = emptyList()
    private var lstmOutputs: List<TensorBuffer> = emptyList()
    private var lstmClasses: List<String> = emptyList()

    private var handLandmarker: HandLandmarker? = null

    private var letterModel: WebcamClassifier? = null
    private var wordModel: WebcamClassifier? = null

    private val cnnLock = Any()
    private val lstmLock = Any()
    private val mpLock = Any()

    @Synchronized
    fun initialize() {
        val assets = context.assets
        val cpuOptions = CompiledModel.Options(Accelerator.CPU).apply {
            this.cpuOptions = CompiledModel.CpuOptions(numThreads = 4)
        }

        // 1. CNN Alphabet Model (96x96 RGB float32 [0..255] -> 29 classes) via LiteRT CompiledModel
        try {
            val model = CompiledModel.create(assets, "models/asl_alphabet_upgraded.tflite", cpuOptions)
            cnnInputs = model.createInputBuffers()
            cnnOutputs = model.createOutputBuffers()
            cnnModel = model
            cnnClasses = loadStringList("models/class_names.json")
            runCnn(FloatArray(96 * 96 * 3))
            Log.i(TAG, "CNN loaded (${cnnClasses.size} classes)")
        } catch (e: Exception) {
            Log.e(TAG, "Error loading CNN model", e)
        }

        // 2. LSTM Video Model (1x30x126 float32 -> 20 classes) via LiteRT CompiledModel
        try {
            val model = CompiledModel.create(assets, "models/wlasl20_lstm.tflite", cpuOptions)
            lstmInputs = model.createInputBuffers()
            lstmOutputs = model.createOutputBuffers()
            lstmModel = model
            lstmClasses = loadStringList("models/wlasl20_class_names.json")
            runLstm(FloatArray(30 * 126))
            Log.i(TAG, "LSTM loaded (${lstmClasses.size} classes)")
        } catch (e: Exception) {
            Log.e(TAG, "Error loading LSTM model", e)
        }

        // 3. MediaPipe Hand Landmarker
        try {
            val baseOptions = BaseOptions.builder()
                .setModelAssetPath("models/hand_landmarker.task")
                .build()
            val options = HandLandmarker.HandLandmarkerOptions.builder()
                .setBaseOptions(baseOptions)
                .setRunningMode(RunningMode.IMAGE)
                .setNumHands(2)
                .setMinHandDetectionConfidence(0.5f)
                .setMinHandPresenceConfidence(0.5f)
                .setMinTrackingConfidence(0.5f)
                .build()
            handLandmarker = HandLandmarker.createFromOptions(context, options)
            Log.i(TAG, "MediaPipe Hand Landmarker initialized")
        } catch (e: Exception) {
            Log.e(TAG, "Error initializing MediaPipe", e)
        }

        // 4. Webcam MLP models (letters & words)
        try {
            letterModel = WebcamClassifier.load(assets, "models/webcam_letters.json")
            wordModel = WebcamClassifier.load(assets, "models/webcam_words.json")
            Log.i(TAG, "Webcam MLP models loaded")
        } catch (e: Exception) {
            Log.e(TAG, "Error loading webcam models", e)
        }
    }

    fun statusJson(): JSONObject {
        val webcamClasses = JSONObject()
        letterModel?.let { webcamClasses.put("letters", JSONArray(it.labels)) }
        wordModel?.let { webcamClasses.put("words", JSONArray(it.labels)) }

        return JSONObject()
            .put("status", "online")
            .put("version", "2.2.0")
            .put("cnn_model_loaded", cnnModel != null)
            .put("lstm_model_loaded", lstmModel != null)
            .put("mediapipe_loaded", handLandmarker != null)
            .put("webcam_ready", letterModel != null && wordModel != null && handLandmarker != null)
            .put("webcam_classes", webcamClasses)
            .put("cnn_classes", JSONArray(cnnClasses))
            .put("lstm_classes", JSONArray(lstmClasses))
    }

    fun predictImages(images: List<ByteArray>): Pair<Int, JSONObject> {
        if (cnnModel == null) {
            return 500 to JSONObject()
                .put("success", false)
                .put("message", "CNN model not loaded on server.")
        }
        if (images.isEmpty()) {
            return 400 to JSONObject()
                .put("success", false)
                .put("message", "No images provided.")
        }

        val chars = StringBuilder()
        var decodedCount = 0

        for (raw in images) {
            val bitmap = decodeOrientedBitmap(raw) ?: continue
            val scaled = if (bitmap.width == 96 && bitmap.height == 96) {
                bitmap
            } else {
                Bitmap.createScaledBitmap(bitmap, 96, 96, true).also {
                    if (it !== bitmap) bitmap.recycle()
                }
            }
            val input = bitmapToFloatRgbArray(scaled)
            scaled.recycle()

            val probs = runCnn(input)
            decodedCount++
            val idx = argMax(probs)
            val label = if (idx < cnnClasses.size) cnnClasses[idx] else idx.toString()
            when (label.lowercase()) {
                "space" -> chars.append(' ')
                "del" -> if (chars.isNotEmpty()) chars.deleteCharAt(chars.length - 1)
                "nothing" -> Unit
                else -> chars.append(label)
            }
        }

        if (decodedCount == 0) {
            return 400 to JSONObject()
                .put("success", false)
                .put("message", "Could not decode any valid images.")
        }

        return 200 to JSONObject()
            .put("success", true)
            .put("prediction", chars.toString())
            .put("count", images.size)
    }

    fun predictVideo(videoFile: File): Pair<Int, JSONObject> {
        val landmarker = handLandmarker
        if (lstmModel == null || landmarker == null) {
            return 500 to JSONObject()
                .put("success", false)
                .put("message", "LSTM Model or MediaPipe Landmarker not loaded.")
        }

        val retriever = MediaMetadataRetriever()
        return try {
            retriever.setDataSource(videoFile.absolutePath)
            val durationMs = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)
                ?.toLongOrNull() ?: 0L
            val frameCountMeta = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_FRAME_COUNT)
                ?.toIntOrNull() ?: 0

            val sequence = Array(30) { FloatArray(126) }
            var framesProcessed = 0
            var framesWithHands = 0

            if (frameCountMeta > 0 && android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.P) {
                val targetFrames = if (frameCountMeta <= 30) {
                    IntArray(frameCountMeta) { it }
                } else {
                    IntArray(30) { i -> ((i.toLong() * (frameCountMeta - 1)) / 29L).toInt() }
                }
                for (i in targetFrames.indices) {
                    val bmp = retriever.getFrameAtIndex(targetFrames[i]) ?: continue
                    val argb = ensureArgb8888(bmp)
                    if (argb !== bmp) bmp.recycle()
                    val (kp, hasHands) = detectVideoKeypoints(landmarker, argb)
                    argb.recycle()
                    if (hasHands) framesWithHands++
                    sequence[framesProcessed++] = kp
                    if (framesProcessed >= 30) break
                }
            } else {
                val totalUs = max(durationMs, 1000L) * 1000L
                val sampleCount = 30
                for (i in 0 until sampleCount) {
                    val timeUs = (totalUs * i) / max(sampleCount - 1, 1)
                    val bmp = retriever.getFrameAtTime(timeUs, MediaMetadataRetriever.OPTION_CLOSEST) ?: continue
                    val argb = ensureArgb8888(bmp)
                    if (argb !== bmp) bmp.recycle()
                    val (kp, hasHands) = detectVideoKeypoints(landmarker, argb)
                    argb.recycle()
                    if (hasHands) framesWithHands++
                    sequence[framesProcessed++] = kp
                }
            }

            if (framesWithHands == 0) {
                return 200 to JSONObject()
                    .put("success", true)
                    .put("dominant_sign", "")
                    .put("confidence", 0.0)
                    .put("frames_processed", framesProcessed)
                    .put("frames_with_hands", 0)
                    .put("message", "No hands were detected in this video.")
            }

            val flatSequence = FloatArray(30 * 126)
            for (t in 0 until 30) {
                System.arraycopy(sequence[t], 0, flatSequence, t * 126, 126)
            }
            val res = runLstm(flatSequence)
            val predIdx = argMax(res)
            val confidence = res[predIdx].toDouble()
            val dominantSign = if (confidence > 0.4 && predIdx < lstmClasses.size) {
                lstmClasses[predIdx]
            } else {
                ""
            }

            200 to JSONObject()
                .put("success", true)
                .put("dominant_sign", dominantSign)
                .put("confidence", Math.round(confidence * 10000.0) / 10000.0)
                .put("frames_processed", 30)
                .put("frames_with_hands", framesWithHands)
        } catch (e: Exception) {
            Log.e(TAG, "Video prediction error", e)
            500 to JSONObject()
                .put("success", false)
                .put("error", e.message ?: "Video processing failed")
        } finally {
            try {
                retriever.release()
            } catch (_: Exception) {
            }
        }
    }

    fun predictWebcam(mode: String, frames: List<ByteArray>): Pair<Int, JSONObject> {
        if (mode != "letters" && mode != "words" && mode != "track") {
            return 404 to JSONObject().put("message", "Unknown webcam mode")
        }
        val landmarker = handLandmarker
        val lModel = letterModel
        val wModel = wordModel
        if (landmarker == null || lModel == null || wModel == null) {
            return 503 to JSONObject().put("message", "Webcam models unavailable. Check the server log.")
        }
        val validCount = if (mode != "words") frames.size == 1 else frames.size in 6..16
        if (!validCount) {
            return 400 to JSONObject().put("message", "Invalid frame count")
        }

        val wordHands = mutableListOf<Array<Array<DoubleArray>>>()

        for (raw in frames) {
            val rgb = decodeCameraFrame(raw) ?: return 400 to JSONObject().put("message", "Invalid camera frame")
            if (rgb.width > 960 || rgb.height > 960) {
                rgb.recycle()
                return 413 to JSONObject().put("message", "Camera frame too large")
            }

            val origW = rgb.width.toDouble()
            val origH = rgb.height.toDouble()
            val border = if (mode == "letters") (minOf(rgb.width, rgb.height) * 0.3).roundToInt() else 0
            val attempts = if (mode == "letters") listOf(false, true) else listOf(false)

            var originalLines: JSONArray? = null
            var lastLines = JSONArray()

            try {
                for (padded in attempts) {
                    val bitmap = if (!padded) {
                        rgb
                    } else {
                        val paddedBmp = Bitmap.createBitmap(
                            rgb.width + border * 2,
                            rgb.height + border * 2,
                            Bitmap.Config.ARGB_8888
                        )
                        val canvas = Canvas(paddedBmp)
                        canvas.drawColor(Color.BLACK)
                        canvas.drawBitmap(rgb, border.toFloat(), border.toFloat(), null)
                        paddedBmp
                    }
                    val pixW = bitmap.width.toDouble()
                    val pixH = bitmap.height.toDouble()
                    val offset = if (padded) border.toDouble() else 0.0

                    val result = synchronized(mpLock) {
                        val mpImage = BitmapImageBuilder(bitmap).build()
                        landmarker.detect(mpImage)
                    }
                    if (padded) bitmap.recycle()

                    val points = Array(2) { Array(21) { DoubleArray(3) } }
                    val filled = BooleanArray(2)
                    val lines = JSONArray()
                    var lastSide = 0

                    val handsLm = result.landmarks()
                    val handednessList = result.handednesses()
                    for (index in handsLm.indices) {
                        val rawIdx = handednessList.getOrNull(index)?.firstOrNull()?.index() ?: 0
                        var side = if (rawIdx == 0 || rawIdx == 1) rawIdx else 0
                        if (filled[side]) side = 1 - side
                        filled[side] = true
                        lastSide = side

                        val handArr = JSONArray()
                        val lms = handsLm[index]
                        for (j in 0 until 21) {
                            val lm = lms[j]
                            val x = lm.x().toDouble()
                            val y = lm.y().toDouble()
                            val z = lm.z().toDouble()
                            points[side][j][0] = x
                            points[side][j][1] = y
                            points[side][j][2] = z
                            val px = (x * pixW - offset) / origW
                            val py = (y * pixH - offset) / origH
                            handArr.put(JSONArray().put(px).put(py))
                        }
                        lines.put(handArr)
                    }

                    lastLines = lines

                    if (mode == "track") {
                        return 200 to JSONObject().put("landmarks", lines)
                    }
                    if (mode == "words") {
                        if (lines.length() > 0) wordHands.add(points)
                        break
                    }
                    if (lines.length() > 1) {
                        return 200 to JSONObject()
                            .put("label", JSONObject.NULL)
                            .put("landmarks", lines)
                            .put("message", "Use one hand for letters.")
                    }
                    if (lines.length() > 0) {
                        val guess = lModel.classifyLetters(points[lastSide])
                        if (guess.label != null) {
                            return 200 to JSONObject()
                                .put("label", guess.label)
                                .put("confidence", guess.confidence)
                                .put("landmarks", lines)
                        }
                        if (!padded) originalLines = lines
                    }
                }
            } finally {
                rgb.recycle()
            }

            if (mode == "letters") {
                val chosen = if (lastLines.length() > 0) lastLines else (originalLines ?: JSONArray())
                return 200 to JSONObject()
                    .put("label", JSONObject.NULL)
                    .put("landmarks", chosen)
                    .put("message", "Hold one hand steady with every finger in view.")
            }
        }

        if (wordHands.size < max(6, frames.size / 2)) {
            return 200 to JSONObject()
                .put("label", JSONObject.NULL)
                .put("message", "Keep your hands in view and try again.")
        }
        val guess = wModel.classifyWords(wordHands.toTypedArray())
        return 200 to JSONObject()
            .put("label", guess.label ?: JSONObject.NULL)
            .put("confidence", guess.confidence)
    }

    private fun detectVideoKeypoints(landmarker: HandLandmarker, bitmap: Bitmap): Pair<FloatArray, Boolean> {
        val result = synchronized(mpLock) {
            landmarker.detect(BitmapImageBuilder(bitmap).build())
        }
        val lh = FloatArray(63)
        val rh = FloatArray(63)
        var hasHands = false
        val handsLm = result.landmarks()
        val handednessList = result.handednesses()
        if (handsLm.isNotEmpty()) {
            hasHands = true
            for (idx in handsLm.indices) {
                val category = handednessList.getOrNull(idx)?.firstOrNull()?.categoryName() ?: continue
                val lms = handsLm[idx]
                // Match api.py exact mapping: 'Right' -> lh (0..62), 'Left' -> rh (63..125)
                val target = when (category) {
                    "Right" -> lh
                    "Left" -> rh
                    else -> continue
                }
                for (j in 0 until 21) {
                    target[j * 3] = lms[j].x()
                    target[j * 3 + 1] = lms[j].y()
                    target[j * 3 + 2] = lms[j].z()
                }
            }
        }
        val kp = FloatArray(126)
        System.arraycopy(lh, 0, kp, 0, 63)
        System.arraycopy(rh, 0, kp, 63, 63)
        normalizeLandmarks(kp)
        return kp to hasHands
    }

    private fun normalizeLandmarks(kp: FloatArray) {
        for (start in intArrayOf(0, 63)) {
            var nonZero = false
            for (i in 0 until 63) {
                if (kp[start + i] != 0f) {
                    nonZero = true
                    break
                }
            }
            if (!nonZero) continue
            val wx = kp[start]
            val wy = kp[start + 1]
            val wz = kp[start + 2]
            for (j in 0 until 21) {
                kp[start + j * 3] -= wx
                kp[start + j * 3 + 1] -= wy
                kp[start + j * 3 + 2] -= wz
            }
            val nx = kp[start + 9 * 3].toDouble()
            val ny = kp[start + 9 * 3 + 1].toDouble()
            val nz = kp[start + 9 * 3 + 2].toDouble()
            val scale = sqrt(nx * nx + ny * ny + nz * nz)
            if (scale > 1e-6) {
                val inv = (1.0 / scale).toFloat()
                for (i in 0 until 63) {
                    kp[start + i] *= inv
                }
            }
        }
    }

    private fun runCnn(input: FloatArray): FloatArray {
        synchronized(cnnLock) {
            val model = cnnModel ?: error("CNN model not loaded")
            cnnInputs[0].writeFloat(input)
            model.run(cnnInputs, cnnOutputs)
            return cnnOutputs[0].readFloat()
        }
    }

    private fun runLstm(input: FloatArray): FloatArray {
        synchronized(lstmLock) {
            val model = lstmModel ?: error("LSTM model not loaded")
            lstmInputs[0].writeFloat(input)
            model.run(lstmInputs, lstmOutputs)
            return lstmOutputs[0].readFloat()
        }
    }

    private fun bitmapToFloatRgbArray(bitmap: Bitmap): FloatArray {
        val arr = FloatArray(96 * 96 * 3)
        val pixels = IntArray(96 * 96)
        bitmap.getPixels(pixels, 0, 96, 0, 0, 96, 96)
        var pos = 0
        for (px in pixels) {
            arr[pos++] = ((px shr 16) and 0xFF).toFloat()
            arr[pos++] = ((px shr 8) and 0xFF).toFloat()
            arr[pos++] = (px and 0xFF).toFloat()
        }
        return arr
    }

    private fun decodeOrientedBitmap(bytes: ByteArray): Bitmap? {
        val opts = BitmapFactory.Options().apply { inPreferredConfig = Bitmap.Config.ARGB_8888 }
        val bmp = BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts) ?: return null
        val orientation = try {
            ExifInterface(ByteArrayInputStream(bytes))
                .getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)
        } catch (_: Exception) {
            ExifInterface.ORIENTATION_NORMAL
        }
        val degrees = when (orientation) {
            ExifInterface.ORIENTATION_ROTATE_90 -> 90f
            ExifInterface.ORIENTATION_ROTATE_180 -> 180f
            ExifInterface.ORIENTATION_ROTATE_270 -> 270f
            else -> 0f
        }
        if (degrees == 0f) return bmp
        val matrix = Matrix().apply { postRotate(degrees) }
        val rotated = Bitmap.createBitmap(bmp, 0, 0, bmp.width, bmp.height, matrix, true)
        if (rotated !== bmp) bmp.recycle()
        return rotated
    }

    private fun decodeCameraFrame(bytes: ByteArray): Bitmap? {
        val opts = BitmapFactory.Options().apply { inPreferredConfig = Bitmap.Config.ARGB_8888 }
        val bmp = BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts) ?: return null
        return ensureArgb8888(bmp).also { if (it !== bmp) bmp.recycle() }
    }

    private fun ensureArgb8888(bmp: Bitmap): Bitmap {
        return if (bmp.config == Bitmap.Config.ARGB_8888) bmp else bmp.copy(Bitmap.Config.ARGB_8888, false)
    }

    private fun loadStringList(path: String): List<String> {
        val text = context.assets.open(path).bufferedReader().use { it.readText() }
        val arr = JSONArray(text)
        return List(arr.length()) { arr.getString(it) }
    }

    private fun argMax(arr: FloatArray): Int {
        var best = 0
        for (i in 1 until arr.size) {
            if (arr[i] > arr[best]) best = i
        }
        return best
    }

    fun close() {
        synchronized(cnnLock) {
            cnnInputs.forEach { runCatching { it.close() } }
            cnnOutputs.forEach { runCatching { it.close() } }
            cnnInputs = emptyList()
            cnnOutputs = emptyList()
            cnnModel?.close()
            cnnModel = null
        }
        synchronized(lstmLock) {
            lstmInputs.forEach { runCatching { it.close() } }
            lstmOutputs.forEach { runCatching { it.close() } }
            lstmInputs = emptyList()
            lstmOutputs = emptyList()
            lstmModel?.close()
            lstmModel = null
        }
        synchronized(mpLock) {
            handLandmarker?.close()
            handLandmarker = null
        }
    }

    companion object {
        private const val TAG = "FosterModelEngine"
    }
}
