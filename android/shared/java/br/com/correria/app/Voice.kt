package br.com.correria.app

import android.content.Context
import android.os.Bundle
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import java.util.Locale

/** A resposta da Conversa em voz alta, com a voz do celular. whenDone: o último pedaço terminou, falhou ou foi calado. */
class Voice(ctx: Context) {
    private var isReady: Boolean? = null // null: a voz do celular está abrindo
    private var pending: (() -> Unit)? = null
    private var whenDone: (() -> Unit)? = null
    private var lastId = ""
    private var turn = 0
    private val tts: TextToSpeech = TextToSpeech(ctx.applicationContext) { mainThread.post { onOpened(it == TextToSpeech.SUCCESS) } }

    init {
        tts.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(id: String) = Unit
            override fun onDone(id: String) = onEnd(id)

            @Deprecated("O Android ainda pede este")
            override fun onError(id: String) = onEnd(id)
        })
    }

    private fun onEnd(id: String) {
        mainThread.post { if (id == lastId) finish() }
    }

    private fun finish() {
        lastId = ""
        val callback = whenDone
        whenDone = null
        callback?.invoke()
    }

    private fun onOpened(ok: Boolean) {
        isReady = ok
        if (ok && tts.setLanguage(Locale.forLanguageTag("pt-BR")) < TextToSpeech.LANG_AVAILABLE) tts.defaultVoice?.let { tts.voice = it } // sem a voz em português, a que o celular usa
        pending?.invoke()
        pending = null
    }

    /** Cala o que estava falando e fala. */
    fun speak(text: String, whenDone: () -> Unit) {
        stop()
        this.whenDone = whenDone
        if (isReady == null) pending = { say(text) } else say(text)
    }

    private fun say(text: String) {
        val parts = if (isReady == true) split(text, TextToSpeech.getMaxSpeechInputLength()) else emptyList()
        if (parts.isEmpty()) return finish()
        turn++
        lastId = "$turn ${parts.lastIndex}"
        for ((n, part) in parts.withIndex()) if (tts.speak(part, if (n == 0) TextToSpeech.QUEUE_FLUSH else TextToSpeech.QUEUE_ADD, Bundle.EMPTY, "$turn $n") != TextToSpeech.SUCCESS) return finish()
    }

    fun stop() {
        pending = null
        lastId = "" // o que o Android disser do que estava falando não vale mais
        if (isReady == true) tts.stop()
        finish()
    }

    fun close() {
        stop()
        tts.shutdown()
    }

    companion object {
        /** O texto em pedaços que a voz aceita: no fim de uma frase; se não der, entre duas palavras. */
        fun split(text: String, limit: Int): List<String> {
            val pieces = mutableListOf<String>()
            var rest = text.trim()
            while (rest.length > limit) {
                val head = rest.substring(0, limit)
                val cut = (head.indexOfLast { it in ".!?;\n" } + 1).takeIf { it > limit / 2 } ?: head.lastIndexOf(' ').takeIf { it > 0 } ?: limit
                pieces += rest.substring(0, cut).trim()
                rest = rest.substring(cut).trim()
            }
            if (rest.isNotEmpty()) pieces += rest
            return pieces.filter { it.isNotEmpty() }
        }
    }
}
