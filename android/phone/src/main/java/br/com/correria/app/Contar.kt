package br.com.correria.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.ComponentName
import android.content.Intent
import android.graphics.drawable.Drawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.window.OnBackInvokedDispatcher

/** O que os apps usam deste celular: uma chave para cada coisa, com para que serve. Tudo nasce desligado. */
class Contar : Activity() {
    private lateinit var v: Visual
    private lateinit var raiz: FrameLayout
    private var espera: Item? = null // a pessoa foi à tela do Android permitir este
    private var bancos = false // na lista dos bancos
    private val faltou = mutableMapOf<Item, String>()

    override fun onCreate(guardado: Bundle?) {
        super.onCreate(guardado)
        if (Guarda(this).endereco.isEmpty()) { // o atalho do ícone, antes de escrever o endereço
            startActivity(Intent(this, Principal::class.java))
            return finish()
        }
        v = Visual(this)
        raiz = FrameLayout(this)
        setContentView(raiz)
        v.foraDasBarras(raiz)
        espera = guardado?.getString("espera")?.let(Item::valueOf)
        bancos = guardado?.getBoolean("bancos") == true
        if (Build.VERSION.SDK_INT >= 33) onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, ::voltar)
    }

    override fun onSaveInstanceState(d: Bundle) {
        super.onSaveInstanceState(d)
        d.putString("espera", espera?.name)
        d.putBoolean("bancos", bancos)
    }

    @SuppressLint("GestureBackNavigation") // do Android 13 em diante, quem atende é o registerOnBackInvokedCallback
    @Deprecated("Até o Android 12")
    override fun onBackPressed() = voltar()

    private fun voltar() {
        if (!bancos) return finish()
        bancos = false
        desenhar()
    }

    override fun onResume() {
        super.onResume()
        if (isFinishing) return
        espera?.let {
            espera = null
            if (Celular.pode(this, it)) ligou(it) else faltou[it] = RESTRITA
        }
        desenhar()
    }

    private fun desenhar() = ScreenReader.keepPlace(raiz) {
        val rolou = raiz.getChildAt(0)?.scrollY ?: 0
        raiz.removeAllViews()
        raiz.addView(if (bancos) listaDeBancos() else tudo())
        raiz.getChildAt(0).run { post { scrollTo(0, rolou) } }
    }

    private fun alto(titulo: String) = LinearLayout(this).apply {
        gravity = Gravity.CENTER_VERTICAL
        addView(v.voltar(::voltar))
        addView(v.titulo(titulo, 30f).apply { layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = v.dp(12) } })
    }

    private fun tudo(): View {
        val dentro = v.coluna(alto(getString(R.string.o_que_usam)), v.texto("Só sai deste celular o que você ligar aqui, e só para o seu site.", 16f), vao = 14)
        if (Guarda(this).comHA && Celular.temAppDoHA(this)) v.por(dentro, v.texto("O aplicativo do Home Assistant também está neste celular. Deixe desligado aqui o que ele já conta.", 16f), 8)
        val ligados = Celular.ligados(this)
        val naBase = Guarda(this).baseHA // onde cada um está vem do Home Assistant, e daqui não chegaria aos apps
        for (i in Item.entries) if (i != Item.POSICAO || !naBase) v.por(dentro, cartao(i, i in ligados), 18)
        if (naBase) v.por(dentro, v.texto("A localização vem do aplicativo do Home Assistant.", 16f), 18)
        return v.pagina(dentro)
    }

    private fun cartao(i: Item, ligado: Boolean): View {
        val chave = v.chave(i.nome, ligado).apply { setOnClickListener { if (isChecked) ligar(i) else desligar(i) } }
        val linha = LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            addView(v.quadro(i.icone))
            addView(v.texto(i.nome, 17f, R.color.texto, 600).apply { layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = v.dp(12); marginEnd = v.dp(12) } })
            addView(chave)
        }
        val c = v.cartao(linha, v.texto(i.frase), vao = 10)
        val erro = faltou[i] ?: if (ligado && !Celular.pode(this, i)) "O Android tirou a permissão. Desligue e ligue de novo." else ""
        if (erro.isNotEmpty()) v.por(c, v.texto(erro, 15f, R.color.perigo), 12)
        if (faltou[i] == RESTRITA || faltou[i] == NEGOU) v.por(c, v.botao("Informações do app", R.drawable.ic_info, fazer = ::informacoes), 12)
        if (i == Item.POSICAO && ligado && erro.isEmpty() && !Celular.tem(this, Manifest.permission.ACCESS_BACKGROUND_LOCATION)) {
            v.por(c, v.texto("Com o aplicativo fechado, a localização para. Escolha «Permitir o tempo todo».", 15f, R.color.perigo), 12)
            v.por(c, v.botao("Permitir o tempo todo", R.drawable.ic_lugar) { requestPermissions(arrayOf(Manifest.permission.ACCESS_BACKGROUND_LOCATION), SEMPRE) }, 12)
        }
        if (i == Item.COMPRAS && ligado && erro.isEmpty()) {
            val n = Guarda(this).bancos.size
            if (n == 0) v.por(c, v.texto("Escolha pelo menos um banco.", 15f, R.color.perigo), 12)
            v.por(c, v.botao(if (n == 0) "Escolher os bancos" else "Escolher os bancos · $n", R.drawable.ic_cartao) {
                bancos = true
                desenhar()
            }, 12)
        }
        return c
    }

    // ---- ligar e desligar
    private fun ligar(i: Item) {
        faltou.clear()
        when {
            i == Item.SAUDE && Build.VERSION.SDK_INT < 34 -> faltou[i] = "Precisa do Android 14 ou mais novo."
            i == Item.POSICAO && !Celular.tem(this, Manifest.permission.ACCESS_FINE_LOCATION) -> return requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION), i.ordinal)
            i == Item.SAUDE && Build.VERSION.SDK_INT >= 34 && !Celular.pode(this, i) -> return requestPermissions((Saude.MEDIDAS + Saude.FECHADO).toTypedArray(), i.ordinal)
            Celular.pode(this, i) -> ligou(i)
            i == Item.COMPRAS -> return pedirNoAndroid(i, Intent(Settings.ACTION_NOTIFICATION_LISTENER_DETAIL_SETTINGS).putExtra(Settings.EXTRA_NOTIFICATION_LISTENER_COMPONENT_NAME, ComponentName(this, Bancos::class.java).flattenToString()))
            i == Item.APPS -> return pedirNoAndroid(i, Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS, Uri.fromParts("package", packageName, null)))
        }
        desenhar()
    }

    private fun ligou(i: Item) {
        faltou.remove(i)
        Celular.ligar(this, i)
    }

    private fun desligar(i: Item) {
        faltou.clear()
        Celular.desligar(this, i)
        desenhar()
    }

    /** Estas duas permissões ficam numa tela do Android: a pessoa vai lá e volta. */
    private fun pedirNoAndroid(i: Item, tela: Intent) {
        espera = i
        try {
            startActivity(tela)
        } catch (_: ActivityNotFoundException) {
            startActivity(Intent(if (i == Item.APPS) Settings.ACTION_USAGE_ACCESS_SETTINGS else Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
        }
    }

    private fun informacoes() = startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)))

    override fun onRequestPermissionsResult(codigo: Int, pedidas: Array<String>, respostas: IntArray) {
        if (codigo == SEMPRE) Celular.acompanhar(this)
        else Item.entries.getOrNull(codigo)?.let {
            if (Celular.pode(this, it)) {
                ligou(it)
                if (it == Item.POSICAO && !Celular.tem(this, Manifest.permission.ACCESS_BACKGROUND_LOCATION)) requestPermissions(arrayOf(Manifest.permission.ACCESS_BACKGROUND_LOCATION), SEMPRE)
            } else faltou[it] = NEGOU
        }
        desenhar()
    }

    // ---- os bancos
    private class App(val pacote: String, val nome: String, val icone: Drawable)

    private fun listaDeBancos(): View {
        val dentro = v.coluna(alto("Os bancos"), v.texto("O CorrerIA lê só os avisos dos aplicativos marcados.", 16f), vao = 14)
        rede.execute {
            val pm = packageManager
            val marcados = Guarda(this).bancos
            val l = pm.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0).map { it.activityInfo.applicationInfo }
                .distinctBy { it.packageName }.filter { it.packageName != packageName }.map { App(it.packageName, it.loadLabel(pm).toString(), it.loadIcon(pm)) }
                .sortedWith(compareBy({ it.pacote !in marcados }, { it.nome.lowercase() }))
            runOnUiThread { if (bancos && !isDestroyed) for (a in l) v.por(dentro, linha(a, a.pacote in marcados), 8) }
        }
        return v.pagina(dentro)
    }

    private fun linha(a: App, marcado: Boolean): View = LinearLayout(this).apply {
        var sim = marcado
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = v.dp(56)
        setPadding(v.dp(12), v.dp(8), v.dp(12), v.dp(8))
        addView(ImageView(context).apply {
            setImageDrawable(a.icone)
            layoutParams = LinearLayout.LayoutParams(v.dp(28), v.dp(28))
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        })
        addView(v.texto(a.nome, 16f, R.color.texto, 500).apply { layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = v.dp(10); marginEnd = v.dp(10) } })
        val certo = v.icone(R.drawable.ic_certo, R.color.marca_texto)
        addView(certo)
        fun pintar() {
            background = if (sim) v.caixa(v.cor(R.color.marca) and 0x00FFFFFF or 0x33000000, v.cor(R.color.marca)) else v.caixa(v.cor(R.color.cartao), v.cor(R.color.borda))
            certo.visibility = if (sim) View.VISIBLE else View.INVISIBLE
            isSelected = sim
        }
        v.papelDeBotao(this, a.nome)
        setOnClickListener {
            sim = !sim
            val g = Guarda(this@Contar)
            g.bancos = if (sim) g.bancos + a.pacote else g.bancos - a.pacote
            pintar()
        }
        pintar()
    }

    private companion object {
        const val SEMPRE = 100
        const val NEGOU = "O Android não deixou. Abra as Informações do app, toque em Permissões e permita."
        const val RESTRITA = "O Android não deixou. Se ele falou em configuração restrita, abra as Informações do app, toque nos três pontos do alto e em «Permitir configurações restritas». Depois ligue aqui de novo."
    }
}
