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
@SuppressLint("RequiresFeature") // o canal só existe depois da conferência do criar()
class Principal : Activity() {
    private lateinit var v: Visual
    private lateinit var site: Site
    private lateinit var raiz: FrameLayout
    private lateinit var baixar: Baixar
    internal var web: WebView? = null
    private var porCima: View? = null // a tela do endereço, a de sem rede ou o vídeo em tela cheia
    private var qual = "" // qual delas
    private var fechaVideo: WebChromeClient.CustomViewCallback? = null
    private var canalDaCasca: JavaScriptReplyProxy? = null // a página dos apps está aberta e ouvindo
    private var falhou = false
    @Volatile
    private var demo = false // na casa inventada de dentro do aplicativo
    private val origem get() = if (demo) Demonstracao.ORIGEM else site.origem
    private val voz by lazy { Voz(this).also { temVoz = true } }
    private var temVoz = false
    private var tags: TagReader? = null // o Ler agora de uma etiqueta de encostar
    private var arquivo: ValueCallback<Array<Uri>>? = null
    private var foto: Uri? = null
    private var impressao: WebView? = null // a página que está indo para a impressora
    private var faixa: View? = null // «Demonstração», com o Sair
    private val esperam = mutableMapOf<Int, () -> Unit>()
    private var pedidos = 10
    private val redeVoltou = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(n: Network) = runOnUiThread { if (qual == SEM_REDE) deNovo() }
    }

    override fun onCreate(guardado: Bundle?) {
        super.onCreate(guardado)
        v = Visual(this)
        site = Site(this)
        baixar = Baixar(this, site) { web?.loadUrl(it) }
        raiz = FrameLayout(this)
        setContentView(raiz)
        v.foraDasBarras(raiz)
        if (Build.VERSION.SDK_INT >= 33) onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, ::voltar)
        getSystemService(ConnectivityManager::class.java).registerDefaultNetworkCallback(redeVoltou)
        File(cacheDir, "fotos").deleteRecursively()
        if (guardado?.getBoolean("demo") == true) return abrirDemonstracao()
        val antes = guardado?.getString("url")
        if (site.origem.isEmpty()) return telaDoEndereco()
        if (antes != null && Endereco.doSite(site.origem, antes)) abrir(antes) else veio(intent)
    }

    override fun onNewIntent(i: Intent) {
        super.onNewIntent(i)
        if (site.origem.isNotEmpty()) veio(i)
    }

    override fun onSaveInstanceState(d: Bundle) {
        super.onSaveInstanceState(d)
        d.putString("url", web?.url)
        d.putBoolean("demo", demo)
    }

    override fun onDestroy() {
        getSystemService(ConnectivityManager::class.java).unregisterNetworkCallback(redeVoltou)
        if (temVoz) voz.fechar()
        tags?.cancel()
        impressao?.destroy()
        web?.destroy()
        web = null
        super.onDestroy()
    }

    override fun onConfigurationChanged(c: Configuration) {
        super.onConfigurationChanged(c)
        // o claro e o escuro mudaram: o site troca sozinho, e as telas daqui são feitas de novo
        v.foraDasBarras(raiz)
        web?.setBackgroundColor(v.cor(R.color.fundo))
        if (demo) porFaixa()
        if (qual == ENDERECO) telaDoEndereco((porCima?.findViewWithTag<EditText>("endereco"))?.text?.toString())
        if (qual == SEM_REDE) semRede()
    }

    /** O que abriu o aplicativo: o ícone, o toque num aviso, o Compartilhar ou o atalho do endereço. */
    private fun veio(i: Intent) {
        if (demo && i.action in setOf(ABRIR, COMPARTILHADO, TROCAR)) fecharDemonstracao()
        when (i.action) {
            ABRIR -> {
                i.getStringExtra("tag")?.let { getSystemService(NotificationManager::class.java).cancel(it, 1) }
                val lugar = i.getStringExtra("lugar").orEmpty().takeIf { it.startsWith("/correria") } ?: "/correria"
                if (canalDaCasca != null) dizerACasca(JSONObject().put("avisa", "abrir").put("lugar", lugar)) else abrir(site.origem + lugar)
            }
            COMPARTILHADO -> if (canalDaCasca != null) dizerACasca(JSONObject().put("avisa", "compartilhado")) else abrir("${site.origem}/correria")
            TROCAR -> {
                if (web == null) abrir("${site.origem}/correria")
                telaDoEndereco()
            }
            else -> if (web == null) abrir("${site.origem}/correria")
        }
    }

    // ---- o Voltar do Android
    @SuppressLint("GestureBackNavigation") // do Android 13 em diante, quem atende é o registerOnBackInvokedCallback
    @Deprecated("Até o Android 12")
    override fun onBackPressed() = voltar()

    private fun voltar() {
        val w = web
        when {
            fechaVideo != null -> fecharVideo()
            qual == ENDERECO && w != null -> if (falhou) semRede() else tirarDeCima()
            qual == ENDERECO && site.origem.isNotEmpty() -> { // veio da demonstração
                tirarDeCima()
                abrir("${site.origem}/correria")
            }
            qual.isEmpty() && w?.canGoBack() == true -> w.goBack()
            demo -> sairDaDemonstracao()
            else -> moveTaskToBack(true)
        }
    }

    // ---- as telas daqui
    private fun porEmCima(nome: String, tela: View) {
        tirarDeCima()
        qual = nome
        porCima = tela
        raiz.addView(tela, FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT)
        web?.visibility = View.INVISIBLE
    }

    private fun tirarDeCima() {
        porCima?.let(raiz::removeView)
        porCima = null
        qual = ""
        web?.visibility = View.VISIBLE
    }

    private fun telaDoEndereco(escrito: String? = null) {
        val campo = EditText(this).apply {
            tag = "endereco"
            setText(escrito ?: site.origem.removePrefix("https://"))
            hint = "casa.exemplo.com"
            textSize = 16f
            setTextColor(v.cor(R.color.texto))
            setHintTextColor(v.cor(R.color.fraco))
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
            imeOptions = EditorInfo.IME_ACTION_GO
            minimumHeight = v.dp(50)
            setPadding(v.dp(14), v.dp(10), v.dp(14), v.dp(10))
            background = v.caixa(v.cor(R.color.cartao), v.cor(R.color.borda))
        }
        val nome = LinearLayout(this).apply {
            gravity = android.view.Gravity.CENTER_VERTICAL
            addView(v.icone(R.drawable.ic_link, R.color.marca_texto, 18))
            addView(v.texto("Endereço do site", 15f, R.color.texto, 500).apply {
                labelFor = View.generateViewId().also { campo.id = it }
                setPadding(v.dp(8), 0, 0, 0)
            })
        }
        val erro = v.texto("", 15f, R.color.perigo).apply {
            visibility = View.GONE
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        lateinit var entrar: View
        fun dizer(t: String) {
            erro.text = t
            erro.visibility = if (t.isEmpty()) View.GONE else View.VISIBLE
        }
        fun ir() {
            val t = campo.text.toString()
            val origem = Endereco.limpar(t) ?: return dizer(if (t.trim().startsWith("http://", true)) "O endereço precisa começar com https." else "Escreva o endereço do site, como casa.exemplo.com.")
            dizer("")
            entrar.isEnabled = false
            entrar.alpha = .5f
            rede.execute {
                val falta = try {
                    if (Site.existe(origem)) "" else "Neste endereço não está o site do CorrerIA. Confira o que você escreveu."
                } catch (_: IOException) {
                    "Não consegui abrir este endereço. Confira a internet e o que você escreveu."
                }
                runOnUiThread {
                    entrar.isEnabled = true
                    entrar.alpha = 1f
                    if (falta.isEmpty()) escolheu(origem) else dizer(falta)
                }
            }
        }
        entrar = v.botao("Entrar", R.drawable.ic_certo, principal = true) { ir() }
        campo.setOnEditorActionListener { _, acao, tecla ->
            val sim = acao == EditorInfo.IME_ACTION_GO || tecla?.keyCode == KeyEvent.KEYCODE_ENTER
            if (sim && tecla?.action != KeyEvent.ACTION_UP) ir()
            sim
        }
        val cartao = v.cartao(nome, campo, erro, entrar, vao = 8)
        (entrar.layoutParams as LinearLayout.LayoutParams).topMargin = v.dp(14)
        if (site.origem.isNotEmpty()) v.por(cartao, v.botao("Cancelar", R.drawable.ic_voltar) { voltar() }, 8)
        val marca = ImageView(this).apply {
            setImageResource(R.drawable.marca)
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        val dentro = v.coluna(marca, noCentro(v.titulo("CorrerIA")), cartao, v.botao("Ver a demonstração", R.drawable.ic_ver) { verDemonstracao() }, vao = 18)
        porEmCima(ENDERECO, v.pagina(dentro, noMeio = true))
    }

    private fun noCentro(t: android.widget.TextView) = t.apply { textAlignment = View.TEXT_ALIGNMENT_CENTER }

    /** O endereço certo: outro site começa do zero, sem nada do de antes. */
    private fun escolheu(origem: String) {
        if (origem == site.origem) {
            tirarDeCima()
            return deNovo()
        }
        if (site.origem.isEmpty()) return comecar(origem)
        val g = site.guarda
        fila.execute {
            // o site de antes esquece este celular; se ele não responde, a sessão de lá acaba sozinha
            runCatching {
                if (g.contou) site.pedir("aparelho", JSONObject().put("marca", g.marca).put("conta", JSONArray()))
                site.pedir("sair", JSONObject())
            }
            runOnUiThread {
                esquecer()
                comecar(origem)
            }
        }
    }

    private fun esquecer() {
        Avisos.desligar(this)
        CookieManager.getInstance().removeAllCookies(null)
        WebStorage.getInstance().deleteAllData()
        fechar()
    }

    /** A página aberta sai da tela e da memória. */
    private fun fechar() {
        web?.let {
            raiz.removeView(it)
            it.destroy()
        }
        web = null
        canalDaCasca = null
        falhou = false
        acesa(false)
    }

    // ---- a demonstração: a casa inventada de dentro do aplicativo, sem site, sem conta e sem internet
    private fun verDemonstracao() {
        fechar()
        demo = true
        Demonstracao.limpar { if (demo) abrirDemonstracao(Demonstracao.DO_ZERO) }
    }

    private fun abrirDemonstracao(url: String = Demonstracao.COMECO) {
        demo = true
        tirarDeCima()
        porFaixa()
        abrir(url)
    }

    private fun porFaixa() {
        faixa?.let(raiz::removeView)
        val linha = LinearLayout(this).apply {
            gravity = android.view.Gravity.CENTER_VERTICAL
            setPadding(v.dp(16), 0, v.dp(8), 0)
            setBackgroundColor(v.cor(R.color.cartao))
            addView(v.texto("Demonstração, com dados inventados", 14f, R.color.texto, 500), LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            addView(v.botao("Sair", R.drawable.ic_sair) { sairDaDemonstracao() })
        }
        faixa = linha
        raiz.addView(linha, if (web == null) -1 else 1, FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, v.dp(FAIXA)))
    }

    private fun sairDaDemonstracao() {
        fecharDemonstracao()
        telaDoEndereco()
    }

    private fun fecharDemonstracao() {
        val w = web
        web = null
        w?.let(raiz::removeView)
        // o que ela guardou sai com ela aberta, e o resto, depois de fechada
        w?.evaluateJavascript(Demonstracao.APAGAR) {
            w.destroy()
            Demonstracao.limpar()
        }
        fechar()
        demo = false
        faixa?.let(raiz::removeView)
        faixa = null
        tirarDeCima()
    }

    private fun comecar(origem: String) {
        site.guarda.limpar()
        site.guarda.endereco = origem
        Celular.acompanhar(this)
        Envio.ligar(this)
        tirarDeCima()
        abrir("$origem/correria")
    }

    private fun semRede(porQue: String = "Confira a internet e tente de novo.") {
        val icone = v.icone(R.drawable.ic_sem_rede, R.color.marca_texto, 48)
        val dentro = v.coluna(
            icone, noCentro(v.titulo("Sem ligação com o site", 28f)), noCentro(v.texto(porQue, 16f)),
            v.botao("Tentar de novo", R.drawable.ic_de_novo, principal = true, fazer = ::deNovo), v.botao("Trocar o endereço", R.drawable.ic_link) { telaDoEndereco() }, vao = 12,
        )
        (icone.layoutParams as LinearLayout.LayoutParams).gravity = android.view.Gravity.CENTER_HORIZONTAL
        porEmCima(SEM_REDE, v.pagina(dentro, noMeio = true))
    }

    private fun deNovo() {
        val w = web ?: return abrir("$origem/correria")
        falhou = false
        if (w.url == null) w.loadUrl("$origem/correria") else w.reload()
    }

    // ---- o site
    private fun abrir(url: String) {
        (web ?: criar().also { web = it }).loadUrl(url)
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun criar(): WebView {
        val w = WebView(this)
        w.setBackgroundColor(v.cor(R.color.fundo))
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
        w.webViewClient = Paginas()
        w.webChromeClient = Janelas()
        w.setDownloadListener { url, _, _, _, _ -> if (Endereco.doSite(origem, url)) baixar.baixar(url) else fora(Uri.parse(url)) }
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER) && WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
            // o canal e o script só existem nas páginas do site, também no quadro de cada app: uma página de fora não fala com o aplicativo
            WebViewCompat.addWebMessageListener(w, "correriaCanal", setOf(origem)) { _, m, _, principal, canal -> runCatching { JSONObject(m.data.orEmpty()) }.getOrNull()?.let { pediu(it, principal, canal) } }
            WebViewCompat.addDocumentStartJavaScript(w, assets.open("pagina.js").use { it.readBytes().decodeToString() }, setOf(origem))
        } else Toast.makeText(this, "Atualize o Android System WebView na loja: sem isso, os avisos não funcionam.", Toast.LENGTH_LONG).show()
        raiz.addView(w, 0, FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT).apply { if (demo) topMargin = v.dp(FAIXA) })
        return w
    }

    private fun dizerACasca(d: JSONObject) {
        canalDaCasca?.postMessage(d.toString())
    }

    /** O que a página pede (site/app/www/android-app.js e assets/pagina.js). */
    private fun pediu(d: JSONObject, principal: Boolean, canal: JavaScriptReplyProxy) {
        fun diz(r: JSONObject = JSONObject()) = runOnUiThread { runCatching { canal.postMessage(r.put("n", d.opt("n")).toString()) } } // a página pode ter fechado
        val fazer = d.optString("fazer")
        if (demo && fazer == "endereco") return sairDaDemonstracao()
        if (demo && fazer !in NA_DEMONSTRACAO) return diz(JSONObject().put("erro", "Isto não funciona na demonstração."))
        when (fazer) {
            "ligar" -> pedirPermissoes(if (Build.VERSION.SDK_INT >= 33) listOf(Manifest.permission.POST_NOTIFICATIONS) else emptyList()) {
                if (!Avisos.permitidos(this)) diz(JSONObject().put("erro", Avisos.BLOQUEADO))
                else Avisos.ligar(this, d.optString("chave")) { erro -> diz(JSONObject().put("erro", erro)) }
            }
            "desligar" -> {
                Avisos.desligar(this)
                diz()
            }
            "conferir" -> {
                entrou(d.optString("pessoa"))
                site.guarda.comHA = d.optBoolean("ha")
                if (site.guarda.baseHA != d.optBoolean("baseHA")) {
                    site.guarda.baseHA = d.optBoolean("baseHA")
                    Celular.acompanhar(this)
                }
                Avisos.conferir(this, d.optString("chave"))
                diz()
            }
            "saiu" -> {
                site.guarda.saiu = true
                diz()
            }
            "escolher" -> {
                startActivity(Intent(this, Contar::class.java))
                diz()
            }
            "endereco" -> {
                telaDoEndereco()
                diz()
            }
            "compartilhado" -> {
                if (principal) canalDaCasca = canal
                rede.execute { diz(JSONObject().put("arquivos", if (principal) Compartilhados.pegar(this) else JSONArray())) }
            }
            "dizer" -> {
                Toast.makeText(this, d.optString("texto"), Toast.LENGTH_LONG).show()
                diz()
            }
            "falar" -> voz.falar(d.optString("texto")) { runCatching { canal.postMessage(JSONObject().put("avisa", "calou").put("vez", d.optInt("vez")).toString()) } }
            "calar" -> if (temVoz) voz.calar()
            // sem o código, a página só pergunta se este aplicativo fala com o relógio
            "relogio" -> if (d.optString("codigo").isEmpty()) diz(JSONObject().put("fala", true)) else rede.execute {
                val erro = Relogio.ligar(this, site.origem, d.optString("codigo"))
                diz(if (erro.isEmpty()) JSONObject() else JSONObject().put("erro", erro))
            }
            "ler-etiqueta" -> tagReader().read(d) { diz(it) }
            "parar-etiqueta" -> {
                tags?.cancel()
                diz()
            }
            "ajuste-nfc" -> {
                tagReader().openSettings()
                diz()
            }
            "tem-ha" -> diz(JSONObject().put("tem", Celular.temAppDoHA(this)))
            "partilhar" -> partilhar(d)
            "acesa" -> acesa(d.optBoolean("sim"))
            "imprimir" -> imprimir(d)
            "nome" -> baixar.nome(d.optString("url"), d.optString("nome"))
            "guardar" -> baixar.guardar(d.optString("nome"), d.optString("tipo"), android.util.Base64.decode(d.optString("dados"), android.util.Base64.DEFAULT))
        }
    }

    private fun tagReader() = tags ?: TagReader(this).also { tags = it }

    /** Alguém entrou no site por aqui. O que o celular conta foi escolhido por uma pessoa: para outra, começa desligado. */
    private fun entrou(pessoa: String) {
        val g = site.guarda
        CookieManager.getInstance().flush() // a sessão vale também com o aplicativo fechado
        if (g.pessoa != pessoa) {
            if (g.pessoa.isNotEmpty()) for (i in Celular.ligados(this)) Celular.desligar(this, i)
            if (g.pessoa.isNotEmpty()) g.bancos = emptySet()
            g.pessoa = pessoa
        }
        Avisos.entrou(this)
        if (g.conta.isNotEmpty()) Envio.agora(this)
        Touches.send(this) // os que esperavam a pessoa entrar; os de outra saem da fila
    }

    /** O Compartilhar de um app, no do Android (a lista de compras para alguém, por exemplo). */
    private fun partilhar(d: JSONObject) {
        val texto = listOf(d.optString("text"), d.optString("url")).filter { it.isNotBlank() }.joinToString("\n").ifEmpty { d.optString("title") }
        startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_SUBJECT, d.optString("title")).putExtra(Intent.EXTRA_TEXT, texto), null))
    }

    private fun acesa(sim: Boolean) = if (sim) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

    /** O Imprimir de um app: a página como está, numa folha à parte, na impressão do Android. */
    private fun imprimir(d: JSONObject) {
        val folha = WebView(this)
        val titulo = d.optString("titulo").ifBlank { "CorrerIA" }
        folha.settings.blockNetworkLoads = demo
        folha.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(w: WebView, r: WebResourceRequest) = if (demo) Demonstracao.responder(this@Principal, r.url, r.method) else null

            override fun onPageFinished(w: WebView, url: String) {
                getSystemService(PrintManager::class.java).print(titulo, w.createPrintDocumentAdapter(titulo), PrintAttributes.Builder().build())
            }

            override fun onRenderProcessGone(w: WebView, d: RenderProcessGoneDetail) = true.also { w.destroy() }
        }
        impressao?.destroy()
        impressao = folha
        folha.loadDataWithBaseURL(d.optString("de").takeIf { Endereco.doSite(origem, it) } ?: origem, d.optString("html"), "text/html", "utf-8", null)
    }

    private fun fora(u: Uri) {
        if (u.scheme?.lowercase() !in FORA) return
        try {
            startActivity(Intent(Intent.ACTION_VIEW, u).addCategory(Intent.CATEGORY_BROWSABLE))
        } catch (_: ActivityNotFoundException) {
            Toast.makeText(this, "Nenhum aplicativo deste celular abre este link.", Toast.LENGTH_LONG).show()
        }
    }

    private inner class Paginas : WebViewClient() {
        override fun shouldInterceptRequest(w: WebView, r: WebResourceRequest) = if (demo) Demonstracao.responder(this@Principal, r.url, r.method) else null

        override fun shouldOverrideUrlLoading(w: WebView, r: WebResourceRequest): Boolean {
            if (Endereco.doSite(origem, r.url.toString()) || (!r.isForMainFrame && r.url.scheme == "https")) return false
            fora(r.url)
            return true
        }

        override fun onPageStarted(w: WebView, url: String, i: Bitmap?) {
            canalDaCasca = null
            acesa(false)
        }

        override fun onPageFinished(w: WebView, url: String) {
            if (!falhou && qual == SEM_REDE) tirarDeCima()
        }

        override fun onReceivedError(w: WebView, r: WebResourceRequest, e: WebResourceError) {
            if (!r.isForMainFrame) return
            falhou = true
            if (qual != ENDERECO) semRede()
        }

        @SuppressLint("WebViewClientOnReceivedSslError")
        override fun onReceivedSslError(w: WebView, h: SslErrorHandler, e: SslError) {
            h.cancel()
            if (!Endereco.doSite(origem, e.url)) return
            falhou = true
            if (qual != ENDERECO) semRede("O site não provou que é ele: o certificado do endereço não vale.")
        }

        override fun onRenderProcessGone(w: WebView, d: RenderProcessGoneDetail): Boolean {
            val url = w.url
            raiz.removeView(w)
            w.destroy()
            web = null
            canalDaCasca = null
            abrir(url?.takeIf { Endereco.doSite(origem, it) } ?: "$origem/correria")
            return true
        }
    }

    private inner class Janelas : WebChromeClient() {
        /** Uma janela nova: o que é de fora vai ao navegador; um lugar do site abre aqui; um arquivo do site é baixado. */
        override fun onCreateWindow(w: WebView, dialogo: Boolean, gesto: Boolean, m: Message): Boolean {
            val passagem = WebView(this@Principal)
            passagem.webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(p: WebView, r: WebResourceRequest): Boolean {
                    val url = r.url.toString()
                    when {
                        !Endereco.doSite(origem, url) -> fora(r.url)
                        r.url.path.orEmpty().startsWith("/correria") -> abrir(url)
                        else -> baixar.baixar(url)
                    }
                    p.post { p.destroy() }
                    return true
                }

                override fun onRenderProcessGone(p: WebView, d: RenderProcessGoneDetail) = true.also { p.destroy() }
            }
            (m.obj as WebView.WebViewTransport).webView = passagem
            m.sendToTarget()
            return true
        }

        override fun onPermissionRequest(r: PermissionRequest) {
            if (ProtectedMedia.isAllowed(origem, web?.url.orEmpty(), r.origin.toString(), r.resources)) return r.grant(r.resources)
            val quer = r.resources.mapNotNull {
                when (it) {
                    PermissionRequest.RESOURCE_VIDEO_CAPTURE -> it to Manifest.permission.CAMERA
                    PermissionRequest.RESOURCE_AUDIO_CAPTURE -> it to Manifest.permission.RECORD_AUDIO
                    else -> null
                }
            }
            if (!Endereco.doSite(origem, r.origin.toString()) || quer.isEmpty()) return r.deny()
            pedirPermissoes(quer.map { it.second }) {
                val pode = quer.filter { Celular.tem(this@Principal, it.second) }.map { it.first }
                if (pode.isEmpty()) r.deny() else r.grant(pode.toTypedArray())
            }
        }

        override fun onGeolocationPermissionsShowPrompt(de: String, c: GeolocationPermissions.Callback) {
            if (!Endereco.doSite(origem, de)) return c.invoke(de, false, false)
            pedirPermissoes(listOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)) { c.invoke(de, Celular.tem(this@Principal, Manifest.permission.ACCESS_COARSE_LOCATION), false) }
        }

        override fun onShowFileChooser(w: WebView, c: ValueCallback<Array<Uri>>, p: FileChooserParams): Boolean {
            arquivo?.onReceiveValue(null)
            arquivo = c
            val imagem = p.acceptTypes.any { it.isEmpty() || it.startsWith("image/") || it == "*/*" } || p.acceptTypes.isEmpty()
            if (!imagem) escolherArquivo(p, null) else pedirPermissoes(listOf(Manifest.permission.CAMERA)) { escolherArquivo(p, if (Celular.tem(this@Principal, Manifest.permission.CAMERA)) camera() else null) }
            return true
        }

        override fun onShowCustomView(tela: View, c: CustomViewCallback) {
            porEmCima(VIDEO, tela)
            tela.contentDescription = "Tela cheia" // o que o leitor de tela diz ao chegar nela
            tela.keepScreenOn = true
            fechaVideo = c
            window.insetsController?.run {
                systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                hide(WindowInsets.Type.systemBars())
            }
        }

        override fun onHideCustomView() = fecharVideo()
    }

    private fun fecharVideo() {
        val c = fechaVideo ?: return
        fechaVideo = null
        tirarDeCima()
        window.insetsController?.show(WindowInsets.Type.systemBars())
        c.onCustomViewHidden()
    }

    // ---- a câmera, os arquivos e as permissões
    private fun camera(): Intent {
        val onde = File(cacheDir, "fotos").apply { mkdirs() }.let { File(it, "foto-${System.currentTimeMillis()}.jpg") }
        foto = FileProvider.getUriForFile(this, "$packageName.arquivos", onde)
        return Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, foto).addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    private fun escolherArquivo(p: WebChromeClient.FileChooserParams, camera: Intent?) {
        val tipos = p.acceptTypes.filter { it.contains('/') }
        val escolher = Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType(tipos.singleOrNull() ?: "*/*")
        if (tipos.size > 1) escolher.putExtra(Intent.EXTRA_MIME_TYPES, tipos.toTypedArray())
        if (p.mode == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE) escolher.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
        val abrir = if (camera != null && p.isCaptureEnabled) camera else Intent.createChooser(escolher, null).apply { if (camera != null) putExtra(Intent.EXTRA_INITIAL_INTENTS, arrayOf(camera)) }
        try {
            startActivityForResult(abrir, ARQUIVO)
        } catch (_: ActivityNotFoundException) {
            arquivo?.onReceiveValue(null)
            arquivo = null
        }
    }

    @Deprecated("O do Activity")
    override fun onActivityResult(codigo: Int, resultado: Int, d: Intent?) {
        if (codigo != ARQUIVO) return
        val varios = d?.clipData?.let { c -> (0 until c.itemCount).mapNotNull { c.getItemAt(it).uri } }.orEmpty()
        val veio = if (resultado != RESULT_OK) emptyList() else varios.ifEmpty { listOfNotNull(d?.data ?: foto) }
        arquivo?.onReceiveValue(veio.takeIf { it.isNotEmpty() }?.toTypedArray())
        arquivo = null
        foto = null
    }

    /** Pede o que falta ao Android e segue: quem chamou confere o que a pessoa deixou. */
    private fun pedirPermissoes(quais: List<String>, depois: () -> Unit) {
        val faltam = quais.filter { !Celular.tem(this, it) }
        if (faltam.isEmpty()) return depois()
        val n = ++pedidos
        esperam[n] = depois
        requestPermissions(faltam.toTypedArray(), n)
    }

    override fun onRequestPermissionsResult(codigo: Int, pedidas: Array<String>, respostas: IntArray) {
        esperam.remove(codigo)?.invoke()
    }

    companion object {
        const val ABRIR = "br.com.correria.app.ABRIR"
        const val COMPARTILHADO = "br.com.correria.app.COMPARTILHADO"
        const val TROCAR = "br.com.correria.app.ENDERECO"
        private const val ENDERECO = "endereco"
        private const val SEM_REDE = "sem rede"
        private const val VIDEO = "video"
        private const val ARQUIVO = 1
        private const val FAIXA = 58 // a altura da faixa da demonstração
        private val NA_DEMONSTRACAO = setOf("dizer", "falar", "calar", "nome", "guardar", "partilhar", "acesa", "imprimir")
        private val FORA = setOf("https", "http", "mailto", "tel", "sms", "geo", "whatsapp", "market")
    }
}
