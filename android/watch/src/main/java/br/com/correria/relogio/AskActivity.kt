package br.com.correria.relogio

import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import android.speech.RecognizerIntent
import android.view.View
import android.view.WindowManager
import br.com.correria.app.Voice
import java.util.UUID

/** A pergunta falada: a voz do relógio vira texto, e a resposta da Conversa aparece curta e pode ser ouvida. O que muda alguma coisa espera o Sim. */
class AskActivity : WatchActivity() {
    private var question = ""
    private var requestId = ""
    private var change = "" // o código do que o Sim e o Não respondem
    private var answer: Answer? = null
    private var isWaiting = false
    private var isSpeaking = false
    private var error = ""
    private var voice: Voice? = null
    private val hasSpeaker by lazy { packageManager.hasSystemFeature(PackageManager.FEATURE_AUDIO_OUTPUT) }

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        if (saved == null && !demo) listen()
    }

    override fun onStop() {
        voice?.stop()
        super.onStop()
    }

    override fun onDestroy() {
        voice?.close()
        super.onDestroy()
    }

    private fun listen() {
        voice?.stop()
        error = ""
        val i = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "pt-BR").putExtra(RecognizerIntent.EXTRA_PROMPT, "O que você quer saber?")
        try {
            @Suppress("DEPRECATION")
            startActivityForResult(i, LISTEN)
        } catch (_: ActivityNotFoundException) {
            error = "Este relógio não tem o reconhecimento de voz. Instale o do Google pela Play Store do relógio."
            render()
        }
    }

    @Deprecated("O Android ainda pede este")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        @Suppress("DEPRECATION")
        super.onActivityResult(requestCode, resultCode, data)
        val said = data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull().orEmpty().trim()
        if (requestCode == LISTEN && resultCode == RESULT_OK && said.isNotEmpty()) send(said)
    }

    private fun send(text: String, forChange: String = "") {
        voice?.stop()
        question = text
        change = forChange
        requestId = UUID.randomUUID().toString()
        submit()
    }

    private fun submit() {
        isWaiting = true
        answer = null
        setScreenAwake(true)
        val current = requestId
        source.ask(question, requestId, change) { r ->
            if (current == requestId && !isDestroyed) {
                isWaiting = false
                answer = r
                setScreenAwake(false)
                onChanged()
                page.scrollTo(0, 0)
            }
        }
        render()
    }

    override fun views(): List<View> {
        val answer = answer
        val list = mutableListOf<View>(ui.clock(), ui.title("Perguntar"))
        if (error.isNotEmpty()) list += ui.text(error, colorId = R.color.danger)
        if (question.isNotEmpty()) list += ui.text(question, 14f)
        if (isWaiting) {
            list += ui.text("Pensando…", 16f, R.color.text)
            return list
        }
        if (answer != null) {
            list += ui.text(answer.text, 16f, if (answer.isError) R.color.danger else R.color.text)
            if (answer.hasMore) list += ui.text("O resto está na Conversa, no celular.", 14f)
            if (answer.change.isNotEmpty()) {
                list += ui.button("Sim", R.drawable.ic_check, primary = true) { send("Sim", answer.change) }
                list += ui.button("Não", R.drawable.ic_no) { send("Não", answer.change) }
            }
            if (answer.isError) list += ui.button("Tentar de novo", R.drawable.ic_retry) { submit() }
            else if (hasSpeaker) list += if (isSpeaking) ui.button("Parar", R.drawable.ic_stop) { voice?.stop() } else ui.button("Ouvir", R.drawable.ic_listen) { speak(answer.text) }
        }
        if (demo) for (p in listOf(Demo.ASK_TODAY, Demo.ASK_CREATE)) list += ui.button(p, R.drawable.ic_mic) { send(p) }
        else list += ui.button(if (answer == null) "Falar" else "Outra pergunta", R.drawable.ic_mic) { listen() }
        return list
    }

    private fun speak(text: String) {
        isSpeaking = true
        setScreenAwake(true)
        (voice ?: Voice(this).also { voice = it }).speak(text) {
            isSpeaking = false
            setScreenAwake(isWaiting)
            if (!isDestroyed) render()
        }
        render()
    }

    /** O relógio apaga a tela em segundos: enquanto a resposta vem ou é falada, não. */
    private fun setScreenAwake(isOn: Boolean) = if (isOn) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

    private companion object {
        const val LISTEN = 1
    }
}
