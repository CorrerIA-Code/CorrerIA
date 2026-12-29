package br.com.correria.app

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.nfc.FormatException
import android.nfc.NdefMessage
import android.nfc.NdefRecord
import android.nfc.NfcAdapter
import android.nfc.Tag
import android.nfc.tech.Ndef
import android.nfc.tech.NdefFormatable
import android.nfc.tech.TagTechnology
import android.os.SystemClock
import android.provider.Settings
import org.json.JSONObject
import java.io.IOException

/** O Ler agora de uma tela do site: a próxima etiqueta encostada vem para cá, e a que está em branco sai gravada. */
class TagReader(private val activity: Activity) : NfcAdapter.ReaderCallback {
    private class Wait(val known: Set<String>, val replace: String, val answer: (JSONObject) -> Unit)

    private val adapter: NfcAdapter? = NfcAdapter.getDefaultAdapter(activity) // null: celular sem NFC

    @Volatile
    private var wait: Wait? = null

    @Volatile
    private var taken = "" // a que já tinha outra coisa, à espera do Gravar por cima
    private val giveUp = Runnable { stop() }
    private val release = Runnable { if (wait == null) runCatching { adapter?.disableReaderMode(activity) }.onFailure { logWarning("o NFC não soltou", it) } }

    /** d: {conhece: [códigos], trocar}. Responde {codigo}, {estado: "outra", "desligado" ou "sem-nfc"}, {erro} ou, com nenhuma em 1 minuto, {}. */
    fun read(d: JSONObject, answer: (JSONObject) -> Unit) {
        stop()
        val nfc = adapter ?: return answer(state("sem-nfc"))
        if (!nfc.isEnabled) return answer(state("desligado"))
        val codes = d.optJSONArray("conhece")
        val known = if (codes == null) emptySet<String>() else (0 until codes.length()).map { codes.optString(it) }.toSet()
        wait = Wait(known, if (d.optBoolean("trocar")) taken else "", answer)
        mainThread.removeCallbacks(release)
        nfc.enableReaderMode(activity, this, FLAGS, null)
        mainThread.postDelayed(giveUp, WAIT)
    }

    fun cancel() {
        stop()
        mainThread.removeCallbacks(release)
        release.run()
    }

    private fun stop() {
        val was = take() ?: return
        mainThread.removeCallbacks(giveUp)
        mainThread.post(release)
        was.answer(JSONObject())
    }

    @Synchronized
    private fun take(): Wait? = wait.also { wait = null }

    /** O Android chama fora da tela, e a gravação leva um instante. */
    override fun onTagDiscovered(tag: Tag) {
        val was = take() ?: return
        mainThread.removeCallbacks(giveUp)
        val answer = try {
            TagLinker.link(NfcChip(tag), was.known, was.replace)
        } catch (e: SecurityException) { // o Android recusa uma etiqueta que já saiu; sem resposta, a tela ficaria esperando
            logWarning("a etiqueta não foi lida", e)
            TagAnswer.Failed(TagLinker.MOVED)
        }
        taken = if (answer is TagAnswer.Taken) answer.chip else ""
        if (answer is TagAnswer.Ready) lastRead = answer.code to SystemClock.elapsedRealtime()
        runCatching { adapter?.ignore(tag, APART, null, null) }
        mainThread.removeCallbacks(release)
        // com a pergunta do Gravar por cima na tela, o que está na etiqueta não pode abrir outro aplicativo
        mainThread.postDelayed(release, if (answer is TagAnswer.Taken) WAIT else QUIET)
        was.answer(
            when (answer) {
                is TagAnswer.Ready -> JSONObject().put("codigo", answer.code)
                is TagAnswer.Taken -> state("outra")
                is TagAnswer.Failed -> JSONObject().put("erro", answer.why)
            },
        )
    }

    fun openSettings() {
        try {
            activity.startActivity(Intent(Settings.ACTION_NFC_SETTINGS))
        } catch (e: ActivityNotFoundException) {
            logWarning("o ajuste do NFC não abriu", e)
            activity.startActivity(Intent(Settings.ACTION_SETTINGS))
        }
    }

    private fun state(name: String) = JSONObject().put("estado", name)

    companion object {
        private const val WAIT = 60_000L // o mesmo minuto do Ler agora das telas
        private const val QUIET = 3_000L
        private const val APART = 1_000
        private const val AGAIN = 5_000L
        private const val FLAGS = NfcAdapter.FLAG_READER_NFC_A or NfcAdapter.FLAG_READER_NFC_B or NfcAdapter.FLAG_READER_NFC_F or NfcAdapter.FLAG_READER_NFC_V

        @Volatile
        private var lastRead: Pair<String, Long> = "" to 0L

        /** Com o celular ainda em cima da etiqueta que uma tela acabou de ler, o Android a entrega outra vez: isso não é um toque. */
        fun justRead(code: String): Boolean = lastRead.first == code && SystemClock.elapsedRealtime() - lastRead.second < AGAIN
    }
}

private class NfcChip(tag: Tag) : TagChip {
    private val ndef: Ndef? = Ndef.get(tag)
    private val blank: NdefFormatable? = NdefFormatable.get(tag)
    override val id: String = tag.id.joinToString("") { "%02x".format(it) }
    override val content: TagContent? =
        ndef?.cachedNdefMessage?.records?.firstOrNull()?.takeIf { it.tnf != NdefRecord.TNF_EMPTY }?.let { TagContent(it.toMimeType().orEmpty(), it.payload) }
    override val writable: Boolean = ndef?.isWritable ?: (blank != null)
    override val capacity: Int = ndef?.maxSize ?: Int.MAX_VALUE

    override fun write(code: String) {
        val message = NdefMessage(NdefRecord.createMime(TagCode.MIME, code.toByteArray()))
        val chip: TagTechnology = ndef ?: blank ?: throw IOException("sem NDEF")
        try {
            chip.connect()
            if (ndef != null) ndef.writeNdefMessage(message) else blank?.format(message)
        } catch (e: FormatException) {
            throw failed(e)
        } catch (e: SecurityException) { // a etiqueta saiu e outra entrou
            throw failed(e)
        } catch (e: IOException) {
            throw failed(e)
        } finally {
            runCatching { chip.close() }
        }
    }

    private fun failed(e: Exception): IOException {
        logWarning("a etiqueta não foi gravada", e)
        return e as? IOException ?: IOException(e)
    }
}
