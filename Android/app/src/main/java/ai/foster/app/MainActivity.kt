package ai.foster.app

import android.Manifest
import android.annotation.SuppressLint
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.speech.tts.TextToSpeech
import android.util.Base64
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import java.util.Locale
import java.util.concurrent.Executors

class MainActivity : AppCompatActivity(), TextToSpeech.OnInitListener {

    private lateinit var webView: WebView
    private lateinit var db: UserDatabase
    private lateinit var engine: ModelEngine
    private lateinit var server: LocalHttpServer
    private var tts: TextToSpeech? = null
    private var ttsReady = false

    private val bgExecutor = Executors.newSingleThreadExecutor()
    private var pendingFileCallback: ValueCallback<Array<Uri>>? = null
    private var pendingPermissionRequest: PermissionRequest? = null

    private val fileChooserLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        val callback = pendingFileCallback ?: return@registerForActivityResult
        pendingFileCallback = null
        val uris = if (result.resultCode == RESULT_OK) {
            val data = result.data
            when {
                data?.clipData != null -> {
                    val clip = data.clipData!!
                    Array(clip.itemCount) { i -> clip.getItemAt(i).uri }
                }
                data?.data != null -> arrayOf(data.data!!)
                else -> null
            }
        } else {
            null
        }
        callback.onReceiveValue(uris)
    }

    private val cameraPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        val req = pendingPermissionRequest ?: return@registerForActivityResult
        pendingPermissionRequest = null
        if (granted) {
            req.grant(req.resources)
        } else {
            req.deny()
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        window.statusBarColor = Color.parseColor("#070B12")
        window.navigationBarColor = Color.parseColor("#070B12")

        webView = WebView(this).apply {
            setBackgroundColor(Color.parseColor("#070B12"))
        }
        setContentView(webView)

        ViewCompat.setOnApplyWindowInsetsListener(webView) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            insets
        }

        tts = TextToSpeech(this, this)

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            mediaPlaybackRequiresUserGesture = false
            allowFileAccess = false
            allowContentAccess = true
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            cacheMode = WebSettings.LOAD_DEFAULT
            useWideViewPort = true
            loadWithOverviewMode = true
        }

        webView.addJavascriptInterface(AndroidTtsBridge(), "FosterAndroidTTS")

        webView.webViewClient = object : WebViewClient() {
            override fun onPageStarted(view: WebView?, url: String?, favicon: android.graphics.Bitmap?) {
                super.onPageStarted(view, url, favicon)
                injectSpeechPolyfill()
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                injectSpeechPolyfill()
            }
        }

        webView.webChromeClient = object : WebChromeClient() {
            override fun onPermissionRequest(request: PermissionRequest) {
                runOnUiThread {
                    val needsCamera = request.resources.contains(PermissionRequest.RESOURCE_VIDEO_CAPTURE)
                    if (!needsCamera) {
                        request.deny()
                        return@runOnUiThread
                    }
                    if (ContextCompat.checkSelfPermission(this@MainActivity, Manifest.permission.CAMERA)
                        == PackageManager.PERMISSION_GRANTED
                    ) {
                        request.grant(request.resources)
                    } else {
                        pendingPermissionRequest?.deny()
                        pendingPermissionRequest = request
                        cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
                    }
                }
            }

            override fun onShowFileChooser(
                webView: WebView?,
                filePathCallback: ValueCallback<Array<Uri>>,
                fileChooserParams: FileChooserParams
            ): Boolean {
                pendingFileCallback?.onReceiveValue(null)
                pendingFileCallback = filePathCallback
                return try {
                    val mimeTypes = fileChooserParams.acceptTypes
                        .flatMap { it.split(',') }
                        .map { it.trim() }
                        .filter { it.contains('/') }
                        .distinct()
                    val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
                        addCategory(Intent.CATEGORY_OPENABLE)
                        if (mimeTypes.size == 1) {
                            type = mimeTypes[0]
                        } else if (mimeTypes.size > 1) {
                            type = "*/*"
                            putExtra(Intent.EXTRA_MIME_TYPES, mimeTypes.toTypedArray())
                        } else {
                            type = "*/*"
                        }
                        if (fileChooserParams.mode == FileChooserParams.MODE_OPEN_MULTIPLE) {
                            putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                        }
                    }
                    fileChooserLauncher.launch(Intent.createChooser(intent, "Choose file"))
                    true
                } catch (_: Exception) {
                    pendingFileCallback = null
                    filePathCallback.onReceiveValue(null)
                    false
                }
            }
        }

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (webView.canGoBack()) {
                    webView.goBack()
                } else {
                    isEnabled = false
                    onBackPressedDispatcher.onBackPressed()
                }
            }
        })

        // Show exact same loading screen design as launcher.py while loading on-device AI models
        webView.loadDataWithBaseURL(null, buildLoadingHtml(), "text/html", "UTF-8", null)

        db = UserDatabase(this)
        engine = ModelEngine(this)
        server = LocalHttpServer(this, db, engine)

        bgExecutor.execute {
            try {
                engine.initialize()
                val port = server.start()
                runOnUiThread {
                    webView.loadUrl("http://127.0.0.1:$port/")
                }
            } catch (e: Exception) {
                val msg = e.message ?: "Unknown startup error"
                runOnUiThread {
                    webView.loadDataWithBaseURL(null, buildErrorHtml(msg), "text/html", "UTF-8", null)
                }
            }
        }
    }

    override fun onInit(status: Int) {
        if (status == TextToSpeech.SUCCESS) {
            tts?.language = Locale.US
            ttsReady = true
        }
    }

    private fun injectSpeechPolyfill() {
        // Inject Web Speech API shim ONLY when missing (Android WebView lacks window.speechSynthesis)
        val js = """
            (function() {
              if (!('speechSynthesis' in window) && window.FosterAndroidTTS) {
                window.SpeechSynthesisUtterance = function(text) {
                  this.text = String(text || '');
                  this.rate = 1.0;
                  this.pitch = 1.0;
                  this.lang = 'en-US';
                };
                window.speechSynthesis = {
                  speak: function(u) {
                    if (u && u.text) window.FosterAndroidTTS.speak(String(u.text), Number(u.rate || 0.9));
                  },
                  cancel: function() { window.FosterAndroidTTS.cancel(); },
                  pause: function() {},
                  resume: function() {},
                  getVoices: function() { return []; }
                };
              }
            })();
        """.trimIndent()
        webView.evaluateJavascript(js, null)
    }

    private inner class AndroidTtsBridge {
        @JavascriptInterface
        fun speak(text: String, rate: Float) {
            if (!ttsReady) return
            runOnUiThread {
                tts?.setSpeechRate(rate.coerceIn(0.4f, 2.0f))
                tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "foster_tts")
            }
        }

        @JavascriptInterface
        fun cancel() {
            runOnUiThread {
                tts?.stop()
            }
        }
    }

    private fun logoDataUri(): String {
        return try {
            val bytes = assets.open("web/logo.png").use { it.readBytes() }
            "data:image/png;base64," + Base64.encodeToString(bytes, Base64.NO_WRAP)
        } catch (_: Exception) {
            ""
        }
    }

    private fun buildSplashPage(body: String): String {
        return """
            <!DOCTYPE html><html><head><meta charset="utf-8">
            <meta name="viewport" content="width=device-width,initial-scale=1.0">
            <style>
            html,body{margin:0;height:100%;background:#070B12;color:#F1F5F9;font-family:system-ui,sans-serif;overflow:hidden}
            body{display:flex;align-items:center;justify-content:center;
            background:radial-gradient(700px 460px at 25% 0%,rgba(16,185,129,.18),transparent 60%),radial-gradient(640px 460px at 100% 100%,rgba(56,189,248,.14),transparent 60%),#070B12}
            .box{text-align:center;max-width:720px;padding:24px}
            img{width:120px;height:120px;animation:float 3s ease-in-out infinite}
            h1{font-size:40px;margin:14px 0 2px;font-weight:700;letter-spacing:-.5px}
            h1 span{background:linear-gradient(120deg,#34D399,#10B981 45%,#38BDF8);-webkit-background-clip:text;color:transparent}
            .tag{color:#10B981;font-size:12px;font-weight:700;letter-spacing:.25em;text-transform:uppercase}
            .msg{color:#94A3B8;margin-top:28px;font-size:15px}
            .bar{width:260px;height:4px;border-radius:4px;background:rgba(148,163,184,.15);margin:14px auto 0;overflow:hidden}
            .bar i{display:block;width:40%;height:100%;border-radius:4px;background:linear-gradient(90deg,#10B981,#38BDF8);animation:slide 1.4s ease-in-out infinite}
            pre{text-align:left;background:#0E1524;border:1px solid #1E293B;border-radius:10px;padding:12px;color:#FDA4AF;font-size:12px;max-height:260px;overflow:auto;white-space:pre-wrap}
            @keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}
            @keyframes slide{0%{transform:translateX(-110%)}100%{transform:translateX(260%)}}
            </style></head><body><div class="box">
            <img src="${logoDataUri()}" alt=""><h1>Foster<span>.ai</span></h1><div class="tag">ASL to text &amp; speech</div>
            $body</div></body></html>
        """.trimIndent()
    }

    private fun buildLoadingHtml(): String =
        buildSplashPage("""<div class="msg">Loading the AI models&hellip; this takes a few seconds.</div><div class="bar"><i></i></div>""")

    private fun buildErrorHtml(reason: String): String {
        val safe = reason.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return buildSplashPage("""<div class="msg" style="color:#FB7185">Foster.ai could not start.</div><pre>$safe</pre>""")
    }

    override fun onDestroy() {
        pendingFileCallback?.onReceiveValue(null)
        pendingPermissionRequest?.deny()
        server.stop()
        engine.close()
        tts?.stop()
        tts?.shutdown()
        bgExecutor.shutdownNow()
        super.onDestroy()
    }
}
