package br.com.correria.app

import android.content.Context
import android.os.Bundle
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import java.util.Locale

/** A resposta da Conversa em voz alta, com a voz do celular. acabou: o último pedaço terminou, falhou ou foi calado. */
class Voz(ctx: Context) {
    private var pronta: Boolean? = null // null: a voz do celular está abrindo
    private var espera: (() -> Unit)? = null
    private var acabou: (() -> Unit)? = null
    private var ultimo = ""
    private var vez = 0
    private val tts: TextToSpeech = TextToSpeech(ctx.applicationContext) { naTela.post { abriu(it == TextToSpeech.SUCCESS) } }

    init {
        tts.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(id: String) = Unit
            override fun onDone(id: String) = fim(id)

            @Deprecated("O Android ainda pede este")
            override fun onError(id: String) = fim(id)
        })
    }

    private fun fim(id: String) {
        naTela.post { if (id == ultimo) terminar() }
    }

    private fun terminar() {
        ultimo = ""
        val f = acabou
        acabou = null
        f?.invoke()
    }

    private fun abriu(certo: Boolean) {
        pronta = certo
        if (certo && tts.setLanguage(Locale.forLanguageTag("pt-BR")) < TextToSpeech.LANG_AVAILABLE) tts.defaultVoice?.let { tts.voice = it } // sem a voz em português, a que o celular usa
        espera?.invoke()
        espera = null
    }

    /** Cala o que estava falando e fala. */
    fun falar(texto: String, acabou: () -> Unit) {
        calar()
        this.acabou = acabou
        if (pronta == null) espera = { dizer(texto) } else dizer(texto)
    }

    private fun dizer(texto: String) {
        val partes = if (pronta == true) partir(texto, TextToSpeech.getMaxSpeechInputLength()) else emptyList()
        if (partes.isEmpty()) return terminar()
        vez++
        ultimo = "$vez ${partes.lastIndex}"
        for ((n, p) in partes.withIndex()) if (tts.speak(p, if (n == 0) TextToSpeech.QUEUE_FLUSH else TextToSpeech.QUEUE_ADD, Bundle.EMPTY, "$vez $n") != TextToSpeech.SUCCESS) return terminar()
    }

    fun calar() {
        espera = null
        ultimo = "" // o que o Android disser do que estava falando não vale mais
        if (pronta == true) tts.stop()
        terminar()
    }

    fun fechar() {
        calar()
        tts.shutdown()
    }

    companion object {
        /** O texto em pedaços que a voz aceita: no fim de uma frase; se não der, entre duas palavras. */
        fun partir(texto: String, cabe: Int): List<String> {
            val l = mutableListOf<String>()
            var resto = texto.trim()
            while (resto.length > cabe) {
                val alto = resto.substring(0, cabe)
                val corte = (alto.indexOfLast { it in ".!?;\n" } + 1).takeIf { it > cabe / 2 } ?: alto.lastIndexOf(' ').takeIf { it > 0 } ?: cabe
                l += resto.substring(0, corte).trim()
                resto = resto.substring(corte).trim()
            }
            if (resto.isNotEmpty()) l += resto
            return l.filter { it.isNotEmpty() }
        }
    }
}
