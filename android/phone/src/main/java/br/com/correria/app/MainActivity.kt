package br.com.correria.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.NotificationManager
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Bitmap
import android.net.ConnectivityManager
import android.net.Network
import android.net.Uri
import android.net.http.SslError
import android.os.Build
import android.os.Bundle
import android.os.Message
import android.print.PrintAttributes
import android.print.PrintManager
import android.provider.MediaStore
import android.text.InputType
import android.view.KeyEvent
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.view.inputmethod.EditorInfo
import android.webkit.CookieManager
import android.webkit.GeolocationPermissions
import android.webkit.PermissionRequest
import android.webkit.RenderProcessGoneDetail
import android.webkit.SslErrorHandler
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebStorage
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.Toast
import android.window.OnBackInvokedDispatcher
import androidx.core.content.FileProvider
import androidx.webkit.JavaScriptReplyProxy
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException

/** O site em tela cheia. O endereço é escrito na primeira vez. */
@SuppressLint("RequiresFeature") // o canal só existe depois da conferência do createWebView()
class MainActivity : Activity() {
    private lateinit var ui: ViewKit
    private lateinit var site: Site
    private lateinit var root: FrameLayout
    private lateinit var downloader: Downloader
    internal var web: WebView? = null
    private var overlay: View? = null // a tela do endereço, a de sem rede ou o vídeo em tela cheia
    private var overlayName = "" // qual delas
    private var videoCallback: WebChromeClient.CustomViewCallback? = null
    private var shellChannel: JavaScriptReplyProxy? = null // a página dos apps está aberta e ouvindo
    private var hasFailed = false
    private var wantedUrl = "" // o que a página abre assim que o site estiver ao alcance
    private var offlineReason = NO_LINK
    @Volatile
    private var demo = false // na casa inventada de dentro do aplicativo
    private val origin get() = if (demo) Demo.ORIGIN else site.origin
    private val voice by lazy { Voice(this).also { hasVoice = true } }
    private var hasVoice = false
    private var tags: TagReader? = null // o Ler agora de uma etiqueta de encostar
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private var photo: Uri? = null
    private var printView: WebView? = null // a página que está indo para a impressora
    private var demoBar: View? = null // «Demonstração», com o Sair
    private val permissionCallbacks = mutableMapOf<Int, () -> Unit>()
    private var lastRequest = 10
    private val networkCallback = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(n: Network) = runOnUiThread { if (overlayName == OFFLINE_SCREEN) retry(ask = false) }
    }

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        ui = ViewKit(this)
        site = Site(this)
        downloader = Downloader(this, site) { web?.loadUrl(it) }
        root = FrameLayout(this)
        setContentView(root)
        ui.keepOffBars(root)
        if (Build.VERSION.SDK_INT >= 33) onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, ::goBack)
        getSystemService(ConnectivityManager::class.java).registerDefaultNetworkCallback(networkCallback)
        File(cacheDir, "fotos").deleteRecursively()
        if (saved?.getBoolean("demo") == true) return openDemo()
        val previousUrl = saved?.getString("url")
        if (site.origin.isEmpty()) return showAddressScreen()
        if (previousUrl != null && SiteAddress.isFromSite(site.origin, previousUrl)) openPage(previousUrl) else handleIntent(intent)
    }

    override fun onNewIntent(i: Intent) {
        super.onNewIntent(i)
        if (site.origin.isNotEmpty()) handleIntent(i)
    }

    override fun onResume() {
        super.onResume()
        if (overlayName == OFFLINE_SCREEN && offlineReason == HOME_NETWORK && HomeNetwork.isOpen(this)) retry() // a pessoa permitiu nas Informações do app
    }

    override fun onSaveInstanceState(d: Bundle) {
        super.onSaveInstanceState(d)
        d.putString("url", web?.url)
        d.putBoolean("demo", demo)
    }

    override fun onDestroy() {
        getSystemService(ConnectivityManager::class.java).unregisterNetworkCallback(networkCallback)
        if (hasVoice) voice.close()
        tags?.cancel()
        printView?.destroy()
        web?.destroy()
        web = null
        super.onDestroy()
    }

    override fun onConfigurationChanged(c: Configuration) {
        super.onConfigurationChanged(c)
        // o claro e o escuro mudaram: o site troca sozinho, e as telas daqui são feitas de novo
        ui.keepOffBars(root)
        web?.setBackgroundColor(ui.colorOf(R.color.background))
        if (demo) showDemoBar()
        if (overlayName == ADDRESS_SCREEN) showAddressScreen((overlay?.findViewWithTag<EditText>("address"))?.text?.toString())
        if (overlayName == OFFLINE_SCREEN) showOffline()
    }

    /** O que abriu o aplicativo: o ícone, o toque num aviso, o Compartilhar ou o atalho do endereço. */
    private fun handleIntent(i: Intent) {
        if (demo && i.action in setOf(OPEN, SHARED, CHANGE_ADDRESS)) closeDemo()
        when (i.action) {
            OPEN -> {
                i.getStringExtra("tag")?.let { getSystemService(NotificationManager::class.java).cancel(it, 1) }
                val place = i.getStringExtra("lugar").orEmpty().takeIf { it.startsWith("/correria") } ?: "/correria"
                if (shellChannel == null) openPage(site.origin + place) else reachSite { if (it) tellShell(JSONObject().put("avisa", "abrir").put("lugar", place)) else showOffline(HOME_NETWORK) }
            }
            SHARED -> if (shellChannel != null) tellShell(JSONObject().put("avisa", "compartilhado")) else openPage("${site.origin}/correria")
            CHANGE_ADDRESS -> {
                if (web == null) openPage("${site.origin}/correria")
                showAddressScreen()
            }
            else -> if (web == null) openPage("${site.origin}/correria")
        }
    }

    // ---- o Voltar do Android
    @SuppressLint("GestureBackNavigation") // do Android 13 em diante, quem atende é o registerOnBackInvokedCallback
    @Deprecated("Até o Android 12")
    override fun onBackPressed() = goBack()

    private fun goBack() {
        val w = web
        when {
            videoCallback != null -> closeVideo()
            overlayName == ADDRESS_SCREEN && w != null -> if (hasFailed) showOffline() else hideOverlay()
            overlayName == ADDRESS_SCREEN && site.origin.isNotEmpty() -> { // veio da demonstração
                hideOverlay()
                openPage("${site.origin}/correria")
            }
            overlayName.isEmpty() && w?.canGoBack() == true -> w.goBack()
            demo -> leaveDemo()
            else -> moveTaskToBack(true)
        }
    }

    // ---- as telas daqui
    private fun showOverlay(name: String, view: View) {
        hideOverlay()
        overlayName = name
        overlay = view
        root.addView(view, FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT)
        web?.visibility = View.INVISIBLE
    }

    private fun hideOverlay() {
        overlay?.let(root::removeView)
        overlay = null
        overlayName = ""
        web?.visibility = View.VISIBLE
    }

    private fun showAddressScreen(typed: String? = null) {
        val field = EditText(this).apply {
            tag = "address"
            setText(typed ?: site.origin.removePrefix("https://"))
            hint = "casa.exemplo.com"
            textSize = 16f
            setTextColor(ui.colorOf(R.color.text))
            setHintTextColor(ui.colorOf(R.color.text_muted))
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
            imeOptions = EditorInfo.IME_ACTION_GO
            minimumHeight = ui.dp(50)
            setPadding(ui.dp(14), ui.dp(10), ui.dp(14), ui.dp(10))
            background = ui.box(ui.colorOf(R.color.card), ui.colorOf(R.color.border))
        }
        val label = LinearLayout(this).apply {
            gravity = android.view.Gravity.CENTER_VERTICAL
            addView(ui.icon(R.drawable.ic_link, R.color.brand_text, 18))
            addView(ui.text("Endereço do site", 15f, R.color.text, 500).apply {
                labelFor = View.generateViewId().also { field.id = it }
                setPadding(ui.dp(8), 0, 0, 0)
            })
        }
        val error = ui.text("", 15f, R.color.danger).apply {
            visibility = View.GONE
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        val appInfo = ui.button("Informações do app", R.drawable.ic_info) { openAppInfo() }
        lateinit var enterButton: View
        fun say(t: String) {
            error.text = t
            error.visibility = if (t.isEmpty()) View.GONE else View.VISIBLE
            appInfo.visibility = if (t == HOME_NETWORK) View.VISIBLE else View.GONE
        }
        fun submit() {
            val t = field.text.toString()
            val origin = SiteAddress.normalize(t) ?: return say(if (t.trim().startsWith("http://", true)) "O endereço precisa começar com https." else "Escreva o endereço do site, como casa.exemplo.com.")
            say("")
            enterButton.isEnabled = false
            enterButton.alpha = .5f
            fun conclude(problem: String) {
                enterButton.isEnabled = true
                enterButton.alpha = 1f
                if (problem.isEmpty()) onSiteChosen(origin) else say(problem)
            }
            reachSite(origin) { isOpen ->
                if (isOpen) ioExecutor.execute { problemAt(origin).let { runOnUiThread { conclude(it) } } } else conclude(HOME_NETWORK)
            }
        }
        enterButton = ui.button("Entrar", R.drawable.ic_check, primary = true) { submit() }
        field.setOnEditorActionListener { _, action, key ->
            val isSubmit = action == EditorInfo.IME_ACTION_GO || key?.keyCode == KeyEvent.KEYCODE_ENTER
            if (isSubmit && key?.action != KeyEvent.ACTION_UP) submit()
            isSubmit
        }
        val card = ui.card(label, field, error, appInfo, enterButton, gap = 8)
        say("")
        (enterButton.layoutParams as LinearLayout.LayoutParams).topMargin = ui.dp(14)
        if (site.origin.isNotEmpty()) ui.append(card, ui.button("Cancelar", R.drawable.ic_back) { goBack() }, 8)
        val logo = ImageView(this).apply {
            setImageResource(R.drawable.logo)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        val content = ui.column(logo, centerText(ui.title("CorrerIA")), card, ui.button("Ver a demonstração", R.drawable.ic_view) { startDemo() }, gap = 18)
        showOverlay(ADDRESS_SCREEN, ui.page(content, centered = true))
    }

    /** "" quando o site do CorrerIA responde neste endereço; a frase quando não. */
    private fun problemAt(origin: String): String = try {
        if (Site.exists(origin)) "" else "Neste endereço não está o site do CorrerIA. Confira o que você escreveu."
    } catch (_: IOException) {
        "Não consegui abrir este endereço. Confira a internet e o que você escreveu."
    }

    private fun centerText(t: android.widget.TextView) = t.apply { textAlignment = View.TEXT_ALIGNMENT_CENTER }

    /** O endereço certo: outro site começa do zero, sem nada do de antes. */
    private fun onSiteChosen(origin: String) {
        if (origin == site.origin) {
            hideOverlay()
            return retry()
        }
        if (site.origin.isEmpty()) return startSite(origin)
        val store = site.store
        sendExecutor.execute {
            // o site de antes esquece este celular; se ele não responde, a sessão de lá acaba sozinha
            runCatching {
                if (store.hasReported) site.request("aparelho", JSONObject().put("marca", store.deviceId).put("conta", JSONArray()))
                site.request("sair", JSONObject())
            }
            runOnUiThread {
                forgetSite()
                startSite(origin)
            }
        }
    }

    private fun forgetSite() {
        Notices.disable(this)
        CookieManager.getInstance().removeAllCookies(null)
        WebStorage.getInstance().deleteAllData()
        closePage()
    }

    /** A página aberta sai da tela e da memória. */
    private fun closePage() {
        web?.let {
            root.removeView(it)
            it.destroy()
        }
        web = null
        shellChannel = null
        hasFailed = false
        setScreenAwake(false)
    }

    // ---- a demonstração: a casa inventada de dentro do aplicativo, sem site, sem conta e sem internet
    private fun startDemo() {
        closePage()
        demo = true
        Demo.clear { if (demo) openDemo(Demo.FRESH_START) }
    }

    private fun openDemo(url: String = Demo.START) {
        demo = true
        hideOverlay()
        showDemoBar()
        openPage(url)
    }

    private fun showDemoBar() {
        demoBar?.let(root::removeView)
        val bar = LinearLayout(this).apply {
            gravity = android.view.Gravity.CENTER_VERTICAL
            setPadding(ui.dp(16), 0, ui.dp(8), 0)
            setBackgroundColor(ui.colorOf(R.color.card))
            addView(ui.text("Demonstração, com dados inventados", 14f, R.color.text, 500), LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            addView(ui.button("Sair", R.drawable.ic_exit) { leaveDemo() })
        }
        demoBar = bar
        root.addView(bar, if (web == null) -1 else 1, FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, ui.dp(DEMO_BAR_HEIGHT)))
    }

    private fun leaveDemo() {
        closeDemo()
        showAddressScreen()
    }

    private fun closeDemo() {
        val w = web
        web = null
        w?.let(root::removeView)
        // o que ela guardou sai com ela aberta, e o resto, depois de fechada
        w?.evaluateJavascript(Demo.CLEAR_SCRIPT) {
            w.destroy()
            Demo.clear()
        }
        closePage()
        demo = false
        demoBar?.let(root::removeView)
        demoBar = null
        hideOverlay()
    }

    private fun startSite(origin: String) {
        site.store.clear()
        site.store.address = origin
        DeviceData.trackLocation(this)
        Envio.schedule(this)
        hideOverlay()
        openPage("$origin/correria")
    }

    private fun showOffline(reason: String = offlineReason) {
        offlineReason = reason
        val icon = ui.icon(R.drawable.ic_offline, R.color.brand_text, 48)
        val content = ui.column(
            icon, centerText(ui.title("Sem ligação com o site", 28f)), centerText(ui.text(reason, 16f)),
            ui.button("Tentar de novo", R.drawable.ic_retry, primary = true) { retry() }, ui.button("Trocar o endereço", R.drawable.ic_link) { showAddressScreen() }, gap = 12,
        )
        if (reason == HOME_NETWORK) ui.append(content, ui.button("Informações do app", R.drawable.ic_info) { openAppInfo() }, 12)
        (icon.layoutParams as LinearLayout.LayoutParams).gravity = android.view.Gravity.CENTER_HORIZONTAL
        showOverlay(OFFLINE_SCREEN, ui.page(content, centered = true))
    }

    /** ask: false quando quem tenta de novo não é a pessoa. A janela do Android não aparece sozinha. */
    private fun retry(ask: Boolean = true) {
        if (web == null) return openPage("$origin/correria")
        reachSite(ask = ask) { isOpen ->
            when {
                isOpen -> web?.let {
                    hasFailed = false
                    offlineReason = NO_LINK
                    if (it.url == null) it.loadUrl(wantedUrl) else it.reload()
                }
                ask -> showOffline(HOME_NETWORK)
            }
        }
    }

    // ---- o site
    private fun openPage(url: String) {
        if (web == null) web = createWebView()
        wantedUrl = url
        reachSite { isOpen ->
            if (isOpen) web?.loadUrl(wantedUrl) else {
                hasFailed = true
                offlineReason = HOME_NETWORK
                if (overlayName != ADDRESS_SCREEN) showOffline()
            }
        }
    }

    /** O Android deixa chegar ao site? Quando ele está na rede da casa, a pessoa permite antes (HomeNetwork.kt). */
    private fun reachSite(address: String = origin, ask: Boolean = true, then: (Boolean) -> Unit) {
        if (demo || HomeNetwork.isOpen(this)) return then(true)
        ioExecutor.execute {
            val isBlocked = HomeNetwork.isBlocked(this, address)
            runOnUiThread {
                when {
                    isDestroyed -> Unit
                    isBlocked && ask -> askPermissions(listOf(HomeNetwork.PERMISSION)) { then(HomeNetwork.isOpen(this)) }
                    else -> then(!isBlocked)
                }
            }
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun createWebView(): WebView {
        val w = WebView(this)
        w.setBackgroundColor(ui.colorOf(R.color.background))
        w.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false
            javaScriptCanOpenWindowsAutomatically = true
            setSupportMultipleWindows(true)
            allowFileAccess = false
            allowContentAccess = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            blockNetworkLoads = demo // da demonstração, nada sai
            // sem a marca do WebView: com ela, um app pede uma foto por vez, como no aplicativo do Home Assistant
            userAgentString = "${userAgentString.replace("; wv", "")} CorrerIA/${packageManager.getPackageInfo(packageName, 0).versionName}"
        }
        w.webViewClient = PageClient()
        w.webChromeClient = WindowClient()
        w.setDownloadListener { url, _, _, _, _ -> if (SiteAddress.isFromSite(origin, url)) downloader.download(url) else openOutside(Uri.parse(url)) }
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER) && WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
            // o canal e o script só existem nas páginas do site, também no quadro de cada app: uma página de fora não fala com o aplicativo
            WebViewCompat.addWebMessageListener(w, "correriaCanal", setOf(origin)) { _, m, _, isMainFrame, channel -> runCatching { JSONObject(m.data.orEmpty()) }.getOrNull()?.let { onPageRequest(it, isMainFrame, channel) } }
            WebViewCompat.addDocumentStartJavaScript(w, assets.open("page.js").use { it.readBytes().decodeToString() }, setOf(origin))
        } else Toast.makeText(this, "Atualize o Android System WebView na loja: sem isso, os avisos não funcionam.", Toast.LENGTH_LONG).show()
        root.addView(w, 0, FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT).apply { if (demo) topMargin = ui.dp(DEMO_BAR_HEIGHT) })
        return w
    }

    private fun tellShell(d: JSONObject) {
        shellChannel?.postMessage(d.toString())
    }

    /** O que a página pede (site/app/www/android-app.js e assets/page.js). */
    private fun onPageRequest(d: JSONObject, isMainFrame: Boolean, channel: JavaScriptReplyProxy) {
        fun reply(r: JSONObject = JSONObject()) = runOnUiThread { runCatching { channel.postMessage(r.put("n", d.opt("n")).toString()) } } // a página pode ter fechado
        val action = d.optString("fazer")
        if (demo && action == "endereco") return leaveDemo()
        if (demo && action !in ALLOWED_IN_DEMO) return reply(JSONObject().put("erro", "Isto não funciona na demonstração."))
        when (action) {
            "ligar" -> askPermissions(if (Build.VERSION.SDK_INT >= 33) listOf(Manifest.permission.POST_NOTIFICATIONS) else emptyList()) {
                if (!Notices.areAllowed(this)) reply(JSONObject().put("erro", Notices.BLOCKED))
                else Notices.enable(this, d.optString("chave")) { error -> reply(JSONObject().put("erro", error)) }
            }
            "desligar" -> {
                Notices.disable(this)
                reply()
            }
            "conferir" -> {
                onSignedIn(d.optString("pessoa"))
                site.store.hasHomeAssistant = d.optBoolean("ha")
                if (site.store.baseInHomeAssistant != d.optBoolean("baseHA")) {
                    site.store.baseInHomeAssistant = d.optBoolean("baseHA")
                    DeviceData.trackLocation(this)
                }
                Notices.recheck(this, d.optString("chave"))
                reply()
            }
            "saiu" -> {
                site.store.signedOut = true
                reply()
            }
            "escolher" -> {
                startActivity(Intent(this, DeviceDataActivity::class.java))
                reply()
            }
            "endereco" -> {
                showAddressScreen()
                reply()
            }
            "compartilhado" -> {
                if (isMainFrame) shellChannel = channel
                ioExecutor.execute { reply(JSONObject().put("arquivos", if (isMainFrame) SharedFiles.take(this) else JSONArray())) }
            }
            "dizer" -> {
                Toast.makeText(this, d.optString("texto"), Toast.LENGTH_LONG).show()
                reply()
            }
            "falar" -> voice.speak(d.optString("texto")) { runCatching { channel.postMessage(JSONObject().put("avisa", "calou").put("vez", d.optInt("vez")).toString()) } }
            "calar" -> if (hasVoice) voice.stop()
            // sem o código, a página só pergunta se este aplicativo fala com o relógio
            "relogio" -> if (d.optString("codigo").isEmpty()) reply(JSONObject().put("fala", true)) else ioExecutor.execute {
                val error = WatchLink.link(this, site.origin, d.optString("codigo"))
                reply(if (error.isEmpty()) JSONObject() else JSONObject().put("erro", error))
            }
            "ler-etiqueta" -> tagReader().read(d) { reply(it) }
            "parar-etiqueta" -> {
                tags?.cancel()
                reply()
            }
            "ajuste-nfc" -> {
                tagReader().openSettings()
                reply()
            }
            "tem-ha" -> reply(JSONObject().put("tem", DeviceData.hasHomeAssistantApp(this)))
            "partilhar" -> shareText(d)
            "acesa" -> setScreenAwake(d.optBoolean("sim"))
            "imprimir" -> print(d)
            "nome" -> downloader.rememberName(d.optString("url"), d.optString("nome"))
            "guardar" -> downloader.save(d.optString("nome"), d.optString("tipo"), android.util.Base64.decode(d.optString("dados"), android.util.Base64.DEFAULT))
        }
    }

    private fun tagReader() = tags ?: TagReader(this).also { tags = it }

    /** Alguém entrou no site por aqui. O que o celular conta foi escolhido por uma pessoa: para outra, começa desligado. */
    private fun onSignedIn(person: String) {
        val store = site.store
        CookieManager.getInstance().flush() // a sessão vale também com o aplicativo fechado
        if (store.person != person) {
            if (store.person.isNotEmpty()) for (i in DeviceData.enabled(this)) DeviceData.disable(this, i)
            if (store.person.isNotEmpty()) store.banks = emptySet()
            store.person = person
        }
        Notices.onSignedIn(this)
        if (store.reported.isNotEmpty()) Envio.sendNow(this)
        Touches.send(this) // os que esperavam a pessoa entrar; os de outra saem da fila
    }

    /** O Compartilhar de um app, no do Android (a lista de compras para alguém, por exemplo). */
    private fun shareText(d: JSONObject) {
        val text = listOf(d.optString("text"), d.optString("url")).filter { it.isNotBlank() }.joinToString("\n").ifEmpty { d.optString("title") }
        startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_SUBJECT, d.optString("title")).putExtra(Intent.EXTRA_TEXT, text), null))
    }

    private fun setScreenAwake(isOn: Boolean) = if (isOn) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

    /** O Imprimir de um app: a página como está, numa folha à parte, na impressão do Android. */
    private fun print(d: JSONObject) {
        val page = WebView(this)
        val title = d.optString("titulo").ifBlank { "CorrerIA" }
        page.settings.blockNetworkLoads = demo
        page.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(w: WebView, r: WebResourceRequest) = if (demo) Demo.respond(this@MainActivity, r.url, r.method) else null

            override fun onPageFinished(w: WebView, url: String) {
                getSystemService(PrintManager::class.java).print(title, w.createPrintDocumentAdapter(title), PrintAttributes.Builder().build())
            }

            override fun onRenderProcessGone(w: WebView, d: RenderProcessGoneDetail) = true.also { w.destroy() }
        }
        printView?.destroy()
        printView = page
        page.loadDataWithBaseURL(d.optString("de").takeIf { SiteAddress.isFromSite(origin, it) } ?: origin, d.optString("html"), "text/html", "utf-8", null)
    }

    private fun openOutside(u: Uri) {
        if (u.scheme?.lowercase() !in OUTSIDE_SCHEMES) return
        try {
            startActivity(Intent(Intent.ACTION_VIEW, u).addCategory(Intent.CATEGORY_BROWSABLE))
        } catch (_: ActivityNotFoundException) {
            Toast.makeText(this, "Nenhum aplicativo deste celular abre este link.", Toast.LENGTH_LONG).show()
        }
    }

    private inner class PageClient : WebViewClient() {
        override fun shouldInterceptRequest(w: WebView, r: WebResourceRequest) = if (demo) Demo.respond(this@MainActivity, r.url, r.method) else null

        override fun shouldOverrideUrlLoading(w: WebView, r: WebResourceRequest): Boolean {
            if (SiteAddress.isFromSite(origin, r.url.toString()) || (!r.isForMainFrame && r.url.scheme == "https")) return false
            openOutside(r.url)
            return true
        }

        override fun onPageStarted(w: WebView, url: String, i: Bitmap?) {
            shellChannel = null
            setScreenAwake(false)
        }

        override fun onPageFinished(w: WebView, url: String) {
            if (!hasFailed && overlayName == OFFLINE_SCREEN) hideOverlay()
        }

        override fun onReceivedError(w: WebView, r: WebResourceRequest, e: WebResourceError) {
            if (!r.isForMainFrame) return
            hasFailed = true
            if (overlayName == ADDRESS_SCREEN) return
            showOffline(NO_LINK)
            reachSite(ask = false) { isOpen -> if (!isOpen && overlayName == OFFLINE_SCREEN) showOffline(HOME_NETWORK) } // o celular chegou em casa com a página aberta
        }

        @SuppressLint("WebViewClientOnReceivedSslError")
        override fun onReceivedSslError(w: WebView, h: SslErrorHandler, e: SslError) {
            h.cancel()
            if (!SiteAddress.isFromSite(origin, e.url)) return
            hasFailed = true
            if (overlayName != ADDRESS_SCREEN) showOffline("O site não provou que é ele: o certificado do endereço não vale.")
        }

        override fun onRenderProcessGone(w: WebView, d: RenderProcessGoneDetail): Boolean {
            val url = w.url
            root.removeView(w)
            w.destroy()
            web = null
            shellChannel = null
            openPage(url?.takeIf { SiteAddress.isFromSite(origin, it) } ?: "$origin/correria")
            return true
        }
    }

    private inner class WindowClient : WebChromeClient() {
        /** Uma janela nova: o que é de fora vai ao navegador; um lugar do site abre aqui; um arquivo do site é baixado. */
        override fun onCreateWindow(w: WebView, isDialog: Boolean, isUserGesture: Boolean, m: Message): Boolean {
            val relay = WebView(this@MainActivity)
            relay.webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(p: WebView, r: WebResourceRequest): Boolean {
                    val url = r.url.toString()
                    when {
                        !SiteAddress.isFromSite(origin, url) -> openOutside(r.url)
                        r.url.path.orEmpty().startsWith("/correria") -> openPage(url)
                        else -> downloader.download(url)
                    }
                    p.post { p.destroy() }
                    return true
                }

                override fun onRenderProcessGone(p: WebView, d: RenderProcessGoneDetail) = true.also { p.destroy() }
            }
            (m.obj as WebView.WebViewTransport).webView = relay
            m.sendToTarget()
            return true
        }

        override fun onPermissionRequest(r: PermissionRequest) {
            if (ProtectedMedia.isAllowed(origin, web?.url.orEmpty(), r.origin.toString(), r.resources)) return r.grant(r.resources)
            val wanted = r.resources.mapNotNull {
                when (it) {
                    PermissionRequest.RESOURCE_VIDEO_CAPTURE -> it to Manifest.permission.CAMERA
                    PermissionRequest.RESOURCE_AUDIO_CAPTURE -> it to Manifest.permission.RECORD_AUDIO
                    else -> null
                }
            }
            if (!SiteAddress.isFromSite(origin, r.origin.toString()) || wanted.isEmpty()) return r.deny()
            askPermissions(wanted.map { it.second }) {
                val granted = wanted.filter { DeviceData.hasPermission(this@MainActivity, it.second) }.map { it.first }
                if (granted.isEmpty()) r.deny() else r.grant(granted.toTypedArray())
            }
        }

        override fun onGeolocationPermissionsShowPrompt(from: String, c: GeolocationPermissions.Callback) {
            if (!SiteAddress.isFromSite(origin, from)) return c.invoke(from, false, false)
            askPermissions(listOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)) { c.invoke(from, DeviceData.hasPermission(this@MainActivity, Manifest.permission.ACCESS_COARSE_LOCATION), false) }
        }

        override fun onShowFileChooser(w: WebView, c: ValueCallback<Array<Uri>>, p: FileChooserParams): Boolean {
            fileCallback?.onReceiveValue(null)
            fileCallback = c
            val acceptsImage = p.acceptTypes.any { it.isEmpty() || it.startsWith("image/") || it == "*/*" } || p.acceptTypes.isEmpty()
            if (!acceptsImage) chooseFile(p, null) else askPermissions(listOf(Manifest.permission.CAMERA)) { chooseFile(p, if (DeviceData.hasPermission(this@MainActivity, Manifest.permission.CAMERA)) camera() else null) }
            return true
        }

        override fun onShowCustomView(view: View, c: CustomViewCallback) {
            showOverlay(VIDEO_SCREEN, view)
            view.contentDescription = "Tela cheia" // o que o leitor de tela diz ao chegar nela
            view.keepScreenOn = true
            videoCallback = c
            window.insetsController?.run {
                systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                hide(WindowInsets.Type.systemBars())
            }
        }

        override fun onHideCustomView() = closeVideo()
    }

    private fun closeVideo() {
        val c = videoCallback ?: return
        videoCallback = null
        hideOverlay()
        window.insetsController?.show(WindowInsets.Type.systemBars())
        c.onCustomViewHidden()
    }

    // ---- a câmera, os arquivos e as permissões
    private fun camera(): Intent {
        val file = File(cacheDir, "fotos").apply { mkdirs() }.let { File(it, "foto-${System.currentTimeMillis()}.jpg") }
        photo = FileProvider.getUriForFile(this, "$packageName.arquivos", file)
        return Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, photo).addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    private fun chooseFile(p: WebChromeClient.FileChooserParams, camera: Intent?) {
        val types = p.acceptTypes.filter { it.contains('/') }
        val picker = Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType(types.singleOrNull() ?: "*/*")
        if (types.size > 1) picker.putExtra(Intent.EXTRA_MIME_TYPES, types.toTypedArray())
        if (p.mode == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE) picker.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
        val chooser = if (camera != null && p.isCaptureEnabled) camera else Intent.createChooser(picker, null).apply { if (camera != null) putExtra(Intent.EXTRA_INITIAL_INTENTS, arrayOf(camera)) }
        try {
            startActivityForResult(chooser, FILE_REQUEST)
        } catch (_: ActivityNotFoundException) {
            fileCallback?.onReceiveValue(null)
            fileCallback = null
        }
    }

    @Deprecated("O do Activity")
    override fun onActivityResult(requestCode: Int, resultCode: Int, d: Intent?) {
        if (requestCode != FILE_REQUEST) return
        val several = d?.clipData?.let { c -> (0 until c.itemCount).mapNotNull { c.getItemAt(it).uri } }.orEmpty()
        val uris = if (resultCode != RESULT_OK) emptyList() else several.ifEmpty { listOfNotNull(d?.data ?: photo) }
        fileCallback?.onReceiveValue(uris.takeIf { it.isNotEmpty() }?.toTypedArray())
        fileCallback = null
        photo = null
    }

    /** Pede o que falta ao Android e segue: quem chamou confere o que a pessoa deixou. */
    private fun askPermissions(permissions: List<String>, then: () -> Unit) {
        val missing = permissions.filter { !DeviceData.hasPermission(this, it) }
        if (missing.isEmpty()) return then()
        val n = ++lastRequest
        permissionCallbacks[n] = then
        requestPermissions(missing.toTypedArray(), n)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<String>, results: IntArray) {
        permissionCallbacks.remove(requestCode)?.invoke()
    }

    companion object {
        const val OPEN = "br.com.correria.app.ABRIR"
        const val SHARED = "br.com.correria.app.COMPARTILHADO"
        const val CHANGE_ADDRESS = "br.com.correria.app.ENDERECO"
        private const val ADDRESS_SCREEN = "address"
        private const val OFFLINE_SCREEN = "offline"
        private const val VIDEO_SCREEN = "video"
        private const val NO_LINK = "Confira a internet e tente de novo."
        const val HOME_NETWORK = "O Android não deixou o CorrerIA abrir o seu site, que está na rede da casa. Toque em Informações do app, abra Permissões e permita os Dispositivos por perto."
        private const val FILE_REQUEST = 1
        private const val DEMO_BAR_HEIGHT = 58 // a altura da faixa da demonstração
        private val ALLOWED_IN_DEMO = setOf("dizer", "falar", "calar", "nome", "guardar", "partilhar", "acesa", "imprimir")
        private val OUTSIDE_SCHEMES = setOf("https", "http", "mailto", "tel", "sms", "geo", "whatsapp", "market")
    }
}
