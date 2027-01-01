package ai.foster.app

import android.content.Context
import android.util.Log
import org.json.JSONObject
import java.io.BufferedInputStream
import java.io.BufferedOutputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.InputStream
import java.io.OutputStream
import java.net.InetAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.URLDecoder
import java.nio.charset.StandardCharsets
import java.util.concurrent.Executors

/**
 * Lightweight loopback-only HTTP/1.1 server bound strictly to 127.0.0.1 on a free port.
 * Serves the exact unmodified Foster.ai web assets and handles all API routes on-device.
 */
class LocalHttpServer(
    private val context: Context,
    private val db: UserDatabase,
    private val engine: ModelEngine
) {
    private var serverSocket: ServerSocket? = null
    private val executor = Executors.newCachedThreadPool()

    @Volatile
    private var running = false

    val port: Int
        get() = serverSocket?.localPort ?: -1

    fun start(): Int {
        val ss = ServerSocket(0, 50, InetAddress.getByName("127.0.0.1"))
        serverSocket = ss
        running = true
        executor.execute {
            while (running) {
                try {
                    val client = ss.accept()
                    executor.execute { handleClient(client) }
                } catch (e: Exception) {
                    if (running) Log.e(TAG, "Accept error", e)
                }
            }
        }
        Log.i(TAG, "Listening on http://127.0.0.1:${ss.localPort}")
        return ss.localPort
    }

    fun stop() {
        running = false
        try {
            serverSocket?.close()
        } catch (_: Exception) {
        }
        executor.shutdownNow()
    }

    private fun handleClient(socket: Socket) {
        socket.soTimeout = 30000
        socket.use { s ->
            try {
                val input = BufferedInputStream(s.getInputStream(), 16 * 1024)
                val output = BufferedOutputStream(s.getOutputStream(), 16 * 1024)

                val requestLine = readAsciiLine(input) ?: return
                val parts = requestLine.split(' ')
                if (parts.size < 2) {
                    writeJson(output, 400, JSONObject().put("message", "Bad request"))
                    return
                }
                val method = parts[0].uppercase()
                val rawTarget = parts[1]
                val path = rawTarget.substringBefore('?')

                val headers = LinkedHashMap<String, String>()
                while (true) {
                    val line = readAsciiLine(input) ?: break
                    if (line.isEmpty()) break
                    val colon = line.indexOf(':')
                    if (colon > 0) {
                        headers[line.substring(0, colon).trim().lowercase()] =
                            line.substring(colon + 1).trim()
                    }
                }

                val contentLength = headers["content-length"]?.toLongOrNull() ?: 0L
                val contentType = headers["content-type"] ?: ""

                route(method, path, contentLength, contentType, input, output)
                output.flush()
            } catch (_: Exception) {
                // Client disconnected or aborted (normal for AbortController in webcam.js)
            }
        }
    }

    private fun route(
        method: String,
        path: String,
        contentLength: Long,
        contentType: String,
        input: InputStream,
        output: OutputStream
    ) {
        // Static assets (unmodified copies from code/web and code/model/hand_landmarker.task)
        if (method == "GET" || method == "HEAD") {
            when {
                path == "/" -> {
                    serveAsset(output, "web/index.html", "text/html; charset=utf-8", method == "HEAD")
                    return
                }
                path == "/logo.png" -> {
                    serveAsset(output, "web/logo.png", "image/png", method == "HEAD")
                    return
                }
                path == "/webcam.js" -> {
                    serveAsset(output, "web/webcam.js", "application/javascript; charset=utf-8", method == "HEAD")
                    return
                }
                path == "/webcam-hand.task" -> {
                    serveAsset(output, "models/hand_landmarker.task", "application/octet-stream", method == "HEAD")
                    return
                }
                path.startsWith("/tracker/") -> {
                    val rel = path.removePrefix("/tracker/")
                    if (rel.contains("..") || rel.startsWith("/") || rel.contains("\\")) {
                        writeJson(output, 403, JSONObject().put("message", "Forbidden"))
                        return
                    }
                    serveAsset(output, "web/tracker/$rel", guessMime(rel), method == "HEAD")
                    return
                }
            }
        }

        // REST API endpoints (1:1 parity with code/api/api.py)
        when {
            method == "GET" && path == "/api/status" -> {
                writeJson(output, 200, engine.statusJson())
            }
            method == "GET" && path == "/api/users/count" -> {
                val (code, body) = db.userCount()
                writeJson(output, code, body)
            }
            method == "GET" && path.startsWith("/api/users/stats/") -> {
                val encoded = path.removePrefix("/api/users/stats/")
                val username = URLDecoder.decode(encoded, "UTF-8")
                val (code, body) = db.userStats(username)
                writeJson(output, code, body)
            }
            method == "GET" && path == "/api/users/all" -> {
                val (code, body) = db.allUsers()
                writeJson(output, code, body)
            }
            method == "POST" && path == "/api/auth/signup" -> {
                val json = readJsonBody(input, contentLength)
                val username = json.optString("username", "").trim()
                val password = json.optString("password", "").trim()
                if (username.isEmpty() || password.isEmpty()) {
                    writeJson(output, 400, JSONObject().put("success", false).put("message", "Username and password are required."))
                    return
                }
                val (code, body) = db.signup(username, password)
                writeJson(output, code, body)
            }
            method == "POST" && path == "/api/auth/login" -> {
                val json = readJsonBody(input, contentLength)
                val username = json.optString("username", "").trim()
                val password = json.optString("password", "").trim()
                if (username.isEmpty() || password.isEmpty()) {
                    writeJson(output, 400, JSONObject().put("success", false).put("message", "Username and password are required."))
                    return
                }
                val (code, body) = db.login(username, password)
                writeJson(output, code, body)
            }
            method == "POST" && path == "/api/predict/image" -> {
                if (contentLength <= 0L || contentLength > MAX_IMAGE_UPLOAD_BYTES) {
                    writeJson(output, 413, JSONObject().put("success", false).put("message", "Invalid upload size."))
                    return
                }
                val boundary = extractBoundary(contentType)
                if (boundary == null) {
                    writeJson(output, 400, JSONObject().put("success", false).put("message", "Expected multipart form data."))
                    return
                }
                val body = readExactBytes(input, contentLength.toInt())
                val parts = parseMultipart(body, boundary)
                val images = parts.filter { it.name == "images" }.map { it.data }
                val username = parts.firstOrNull { it.name == "username" }
                    ?.data?.toString(StandardCharsets.UTF_8)?.trim().orEmpty()
                val (code, resp) = engine.predictImages(images)
                if (code == 200 && username.isNotEmpty()) {
                    db.incrementStats(username, "image")
                }
                writeJson(output, code, resp)
            }
            method == "POST" && path == "/api/predict/video" -> {
                if (contentLength <= 0L || contentLength > MAX_VIDEO_UPLOAD_BYTES) {
                    writeJson(output, 413, JSONObject().put("success", false).put("message", "Video upload too large (max 100 MB)."))
                    return
                }
                val boundary = extractBoundary(contentType)
                if (boundary == null) {
                    writeJson(output, 400, JSONObject().put("success", false).put("message", "Expected multipart form data."))
                    return
                }
                val tempBody = File.createTempFile("foster_upload_", ".bin", context.cacheDir)
                var tempVideo: File? = null
                try {
                    streamToFile(input, contentLength, tempBody)
                    val parsed = parseMultipartFromBytes(tempBody.readBytes(), boundary)
                    val videoPart = parsed.firstOrNull { it.name == "video" }
                    if (videoPart == null) {
                        writeJson(output, 400, JSONObject().put("success", false).put("message", "No video file provided."))
                        return
                    }
                    val username = parsed.firstOrNull { it.name == "username" }
                        ?.data?.toString(StandardCharsets.UTF_8)?.trim().orEmpty()
                    val ext = videoPart.filename?.substringAfterLast('.', "mp4")?.lowercase()
                        ?.takeIf { it in setOf("mp4", "mov", "avi", "mkv", "webm") } ?: "mp4"
                    tempVideo = File.createTempFile("foster_vid_", ".$ext", context.cacheDir)
                    tempVideo.writeBytes(videoPart.data)
                    tempBody.delete()

                    val (code, resp) = engine.predictVideo(tempVideo)
                    if (code == 200 && username.isNotEmpty()) {
                        db.incrementStats(username, "video")
                    }
                    writeJson(output, code, resp)
                } finally {
                    tempBody.delete()
                    tempVideo?.delete()
                }
            }
            method == "POST" && path.startsWith("/api/webcam/") -> {
                val mode = path.removePrefix("/api/webcam/")
                if (mode != "letters" && mode != "words" && mode != "track") {
                    writeJson(output, 404, JSONObject().put("message", "Unknown webcam mode"))
                    return
                }
                if (contentLength <= 0L || contentLength > MAX_WEBCAM_UPLOAD_BYTES) {
                    writeJson(output, 413, JSONObject().put("message", "Invalid camera upload size"))
                    return
                }
                val boundary = extractBoundary(contentType)
                if (boundary == null) {
                    writeJson(output, 400, JSONObject().put("message", "Invalid camera frame"))
                    return
                }
                val body = readExactBytes(input, contentLength.toInt())
                val parts = parseMultipart(body, boundary)
                val frames = parts.filter { it.name == "frame" }.map { it.data }
                val (code, resp) = engine.predictWebcam(mode, frames)
                writeJson(output, code, resp)
            }
            else -> {
                writeJson(output, 404, JSONObject().put("message", "Not found"))
            }
        }
    }

    private fun serveAsset(output: OutputStream, assetPath: String, mime: String, headOnly: Boolean) {
        val bytes = try {
            context.assets.open(assetPath).use { it.readBytes() }
        } catch (_: Exception) {
            writeJson(output, 404, JSONObject().put("message", "Asset not found"))
            return
        }
        val header = buildString {
            append("HTTP/1.1 200 OK\r\n")
            append("Content-Type: ").append(mime).append("\r\n")
            append("Content-Length: ").append(bytes.size).append("\r\n")
            append("Cache-Control: no-cache\r\n")
            append("Connection: close\r\n\r\n")
        }
        output.write(header.toByteArray(StandardCharsets.ISO_8859_1))
        if (!headOnly) {
            output.write(bytes)
        }
    }

    private fun writeJson(output: OutputStream, status: Int, body: JSONObject) {
        val bytes = body.toString().toByteArray(StandardCharsets.UTF_8)
        val reason = when (status) {
            200 -> "OK"
            400 -> "Bad Request"
            401 -> "Unauthorized"
            403 -> "Forbidden"
            404 -> "Not Found"
            409 -> "Conflict"
            413 -> "Payload Too Large"
            503 -> "Service Unavailable"
            else -> "Internal Server Error"
        }
        val header = buildString {
            append("HTTP/1.1 ").append(status).append(' ').append(reason).append("\r\n")
            append("Content-Type: application/json; charset=utf-8\r\n")
            append("Content-Length: ").append(bytes.size).append("\r\n")
            append("Cache-Control: no-store\r\n")
            append("Connection: close\r\n\r\n")
        }
        output.write(header.toByteArray(StandardCharsets.ISO_8859_1))
        output.write(bytes)
    }

    private fun readJsonBody(input: InputStream, contentLength: Long): JSONObject {
        if (contentLength <= 0L || contentLength > 1_000_000L) return JSONObject()
        val text = readExactBytes(input, contentLength.toInt()).toString(StandardCharsets.UTF_8)
        return try {
            JSONObject(text)
        } catch (_: Exception) {
            JSONObject()
        }
    }

    private fun readAsciiLine(input: InputStream): String? {
        val baos = ByteArrayOutputStream(128)
        var gotAny = false
        while (true) {
            val b = input.read()
            if (b == -1) return if (gotAny) baos.toString("ISO-8859-1") else null
            gotAny = true
            if (b == '\n'.code) break
            if (b != '\r'.code) baos.write(b)
        }
        return baos.toString("ISO-8859-1")
    }

    private fun readExactBytes(input: InputStream, length: Int): ByteArray {
        val out = ByteArray(length)
        var offset = 0
        while (offset < length) {
            val read = input.read(out, offset, length - offset)
            if (read == -1) break
            offset += read
        }
        return if (offset == length) out else out.copyOf(offset)
    }

    private fun streamToFile(input: InputStream, length: Long, target: File) {
        target.outputStream().use { fos ->
            val buf = ByteArray(16 * 1024)
            var remaining = length
            while (remaining > 0) {
                val toRead = minOf(buf.size.toLong(), remaining).toInt()
                val n = input.read(buf, 0, toRead)
                if (n == -1) break
                fos.write(buf, 0, n)
                remaining -= n
            }
        }
    }

    private fun extractBoundary(contentType: String): String? {
        if (!contentType.lowercase().contains("multipart/form-data")) return null
        val match = BOUNDARY_REGEX.find(contentType) ?: return null
        return match.groupValues[1].trim('"')
    }

    private data class MultipartPart(val name: String, val filename: String?, val data: ByteArray)

    private fun parseMultipartFromBytes(body: ByteArray, boundary: String): List<MultipartPart> =
        parseMultipart(body, boundary)

    private fun parseMultipart(body: ByteArray, boundary: String): List<MultipartPart> {
        val delim = ("--$boundary").toByteArray(StandardCharsets.ISO_8859_1)
        val headerSep = "\r\n\r\n".toByteArray(StandardCharsets.ISO_8859_1)
        val parts = mutableListOf<MultipartPart>()

        var pos = indexOfBytes(body, delim, 0)
        while (pos >= 0) {
            var start = pos + delim.size
            if (start + 2 <= body.size && body[start] == '-'.code.toByte() && body[start + 1] == '-'.code.toByte()) {
                break // closing boundary
            }
            if (start + 2 <= body.size && body[start] == '\r'.code.toByte() && body[start + 1] == '\n'.code.toByte()) {
                start += 2
            }
            val headerEnd = indexOfBytes(body, headerSep, start)
            if (headerEnd < 0) break

            val headerStr = String(body, start, headerEnd - start, StandardCharsets.UTF_8)
            val dataStart = headerEnd + headerSep.size
            val nextBoundary = indexOfBytes(body, delim, dataStart)
            if (nextBoundary < 0) break

            var dataEnd = nextBoundary
            if (dataEnd >= dataStart + 2 &&
                body[dataEnd - 2] == '\r'.code.toByte() &&
                body[dataEnd - 1] == '\n'.code.toByte()
            ) {
                dataEnd -= 2
            }

            val nameMatch = NAME_REGEX.find(headerStr)
            if (nameMatch != null) {
                val filename = FILENAME_REGEX.find(headerStr)?.groupValues?.get(1)
                parts.add(MultipartPart(nameMatch.groupValues[1], filename, body.copyOfRange(dataStart, dataEnd)))
            }
            pos = nextBoundary
        }
        return parts
    }

    private fun indexOfBytes(haystack: ByteArray, needle: ByteArray, fromIndex: Int): Int {
        if (needle.isEmpty() || fromIndex > haystack.size - needle.size) return -1
        val first = needle[0]
        val maxStart = haystack.size - needle.size
        var i = fromIndex
        while (i <= maxStart) {
            if (haystack[i] == first) {
                var matched = true
                for (j in 1 until needle.size) {
                    if (haystack[i + j] != needle[j]) {
                        matched = false
                        break
                    }
                }
                if (matched) return i
            }
            i++
        }
        return -1
    }

    private fun guessMime(path: String): String = when (path.substringAfterLast('.', "").lowercase()) {
        "html" -> "text/html; charset=utf-8"
        "js", "mjs" -> "application/javascript; charset=utf-8"
        "wasm" -> "application/wasm"
        "css" -> "text/css; charset=utf-8"
        "json" -> "application/json; charset=utf-8"
        "png" -> "image/png"
        "jpg", "jpeg" -> "image/jpeg"
        "svg" -> "image/svg+xml"
        else -> "application/octet-stream"
    }

    companion object {
        private const val TAG = "FosterHttpServer"
        private const val MAX_WEBCAM_UPLOAD_BYTES = 4_000_000L
        private const val MAX_IMAGE_UPLOAD_BYTES = 50_000_000L
        private const val MAX_VIDEO_UPLOAD_BYTES = 60_000_000L
        private val BOUNDARY_REGEX = Regex("boundary=([^;\\s]+)", RegexOption.IGNORE_CASE)
        private val NAME_REGEX = Regex("name=\"([^\"]+)\"", RegexOption.IGNORE_CASE)
        private val FILENAME_REGEX = Regex("filename=\"([^\"]*)\"", RegexOption.IGNORE_CASE)
    }
}
