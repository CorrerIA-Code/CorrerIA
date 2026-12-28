package br.com.correria.relogio

import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import android.speech.RecognizerIntent
import android.view.View
import android.view.WindowManager
import br.com.correria.app.Voz
import java.util.UUID

/** A pergunta falada: a voz do relógio vira texto, e a resposta da Conversa aparece curta e pode ser ouvida. O que muda alguma coisa espera o Sim. */
class Perguntar : Base() {
    private var pergunta = ""
    private var pedido = ""
    private var mudanca = "" // o código do que o Sim e o Não respondem
    private var resposta: Resposta? = null
    private var esperando = false
    private var falando = false
    private var erro = ""
    private var voz: Voz? = null
    private val temSom by lazy { packageManager.hasSystemFeature(PackageManager.FEATURE_AUDIO_OUTPUT) }

    override fun onCreate(estado: Bundle?) {
        super.onCreate(estado)
        if (estado == null && !demo) ouvir()
    }

    override fun onStop() {
        voz?.calar()
        super.onStop()
    }

    override fun onDestroy() {
        voz?.fechar()
        super.onDestroy()
    }

    private fun ouvir() {
        voz?.calar()
        erro = ""
        val i = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "pt-BR").putExtra(RecognizerIntent.EXTRA_PROMPT, "O que você quer saber?")
        try {
            @Suppress("DEPRECATION")
            startActivityForResult(i, OUVIR)
        } catch (_: ActivityNotFoundException) {
            erro = "Este relógio não tem o reconhecimento de voz. Instale o do Google pela Play Store do relógio."
            desenhar()
        }
    }

    @Deprecated("O Android ainda pede este")
    override fun onActivityResult(qual: Int, deu: Int, i: Intent?) {
        @Suppress("DEPRECATION")
        super.onActivityResult(qual, deu, i)
        val dito = i?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull().orEmpty().trim()
        if (qual == OUVIR && deu == RESULT_OK && dito.isNotEmpty()) mandar(dito)
    }

    private fun mandar(texto: String, doQue: String = "") {
        voz?.calar()
        pergunta = texto
        mudanca = doQue
        pedido = UUID.randomUUID().toString()
        pedir()
    }

    private fun pedir() {
        esperando = true
        resposta = null
        acesa(true)
        val este = pedido
        fonte.perguntar(pergunta, pedido, mudanca) { r ->
            if (este == pedido && !isDestroyed) {
                esperando = false
                resposta = r
                acesa(false)
                aoMudar()
                pagina.scrollTo(0, 0)
            }
        }
        desenhar()
    }

    override fun filhos(): List<View> {
        val r = resposta
        val l = mutableListOf<View>(v.hora(), v.titulo("Perguntar"))
        if (erro.isNotEmpty()) l += v.texto(erro, c = R.color.perigo)
        if (pergunta.isNotEmpty()) l += v.texto(pergunta, 14f)
        if (esperando) {
            l += v.texto("Pensando…", 16f, R.color.texto)
            return l
        }
        if (r != null) {
            l += v.texto(r.texto, 16f, if (r.erro) R.color.perigo else R.color.texto)
            if (r.mais) l += v.texto("O resto está na Conversa, no celular.", 14f)
            if (r.mudanca.isNotEmpty()) {
                l += v.botao("Sim", R.drawable.ic_certo, principal = true) { mandar("Sim", r.mudanca) }
                l += v.botao("Não", R.drawable.ic_nao) { mandar("Não", r.mudanca) }
            }
            if (r.erro) l += v.botao("Tentar de novo", R.drawable.ic_de_novo) { pedir() }
            else if (temSom) l += if (falando) v.botao("Parar", R.drawable.ic_parar) { voz?.calar() } else v.botao("Ouvir", R.drawable.ic_ouvir) { falar(r.texto) }
        }
        if (demo) for (p in listOf(Demonstracao.TEM_HOJE, Demonstracao.CRIAR)) l += v.botao(p, R.drawable.ic_falar) { mandar(p) }
        else l += v.botao(if (r == null) "Falar" else "Outra pergunta", R.drawable.ic_falar) { ouvir() }
        return l
    }

    private fun falar(texto: String) {
        falando = true
        acesa(true)
        (voz ?: Voz(this).also { voz = it }).falar(texto) {
            falando = false
            acesa(esperando)
            if (!isDestroyed) desenhar()
        }
        desenhar()
    }

    /** O relógio apaga a tela em segundos: enquanto a resposta vem ou é falada, não. */
    private fun acesa(sim: Boolean) = if (sim) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

    private companion object {
        const val OUVIR = 1
    }
}
