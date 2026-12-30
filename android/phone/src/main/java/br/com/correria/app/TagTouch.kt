package br.com.correria.app

import android.app.Activity
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.nfc.NdefMessage
import android.nfc.NfcAdapter
import android.os.Bundle
import android.widget.Toast
import org.json.JSONObject
import java.util.concurrent.Executors

/** Uma etiqueta do CorrerIA encostada fora do Ler agora, com o aplicativo aberto ou fechado: o site diz o que ela fez, ou qual lugar abrir. */
class TagTouch : Activity() {
    private var over = false

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        val code = codeOf(intent)
        if (saved != null || code == null || TagReader.justRead(code)) return finish()
        val store = Store(this)
        if (store.address.isEmpty()) return end("Entre no site primeiro, e encoste de novo.", Intent(this, MainActivity::class.java))
        val touch = Touches.add(this, code, store.person)
        mainThread.postDelayed({ show(TouchReply.Later, touch) }, PATIENCE)
        Touches.send(this, touch.id) { reply -> runOnUiThread { show(reply, touch) } }
    }

    private fun show(reply: TouchReply, touch: Touch) {
        if (over && reply !is TouchReply.Say) return
        val store = Store(this)
        when (reply) {
            is TouchReply.Say -> {
                store.places -= touch.code
                end(reply.text)
            }
            is TouchReply.Open -> {
                store.places += touch.code
                end("", Intent(this, MainActivity::class.java).setAction(MainActivity.OPEN).putExtra("lugar", reply.place))
            }
            TouchReply.Later -> if (touch.code in store.places) {
                Touches.forget(this, touch.id) // um lugar que se abrisse sozinho daqui a uma hora só atrapalharia
                end("Sem ligação com o site. Encoste de novo quando ela voltar.")
            } else {
                end("Sem ligação com o site. O toque vai sozinho quando ela voltar.")
            }
            TouchReply.SignIn -> end("Entre de novo no site. O toque vai em seguida.", Intent(this, MainActivity::class.java))
            TouchReply.Done -> end("")
        }
    }

    private fun end(say: String, open: Intent? = null) {
        if (say.isNotEmpty()) Toast.makeText(applicationContext, say, Toast.LENGTH_LONG).show()
        if (over) return
        over = true
        open?.let { startActivity(it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
        finish()
    }

    companion object {
        private const val PATIENCE = 6_000L // esta tela é transparente e fica por cima da que a pessoa usa

        @Suppress("DEPRECATION")
        fun codeOf(i: Intent): String? {
            if (i.action != NfcAdapter.ACTION_NDEF_DISCOVERED) return null
            val message = i.getParcelableArrayExtra(NfcAdapter.EXTRA_NDEF_MESSAGES)?.firstOrNull() as? NdefMessage
            val record = message?.records?.firstOrNull() ?: return null
            return TagCode.from(record.toMimeType().orEmpty(), record.payload)
        }
    }
}

/** Os toques deste celular: uma fila só, e um envio de cada vez. */
object Touches {
    private val line = Executors.newSingleThreadExecutor()

    @Volatile
    private var made: TouchQueue? = null

    private fun queue(ctx: Context): TouchQueue = made ?: synchronized(this) {
        made ?: Site(ctx.applicationContext).let { site ->
            TouchQueue({ site.store.touches }, { site.store.touches = it }, { touch, age -> post(site, touch, age) }, System::currentTimeMillis)
        }.also { made = it }
    }

    private fun post(site: Site, touch: Touch, age: Long): TouchReply {
        val r = site.request("etiqueta", JSONObject().put("codigo", touch.code).put("toque", touch.id).put("idade_ms", age).put("pessoa", touch.person))
        return TouchReply.from(r.status, r.body.optString("titulo"), r.body.optString("frase"), r.body.optString("lugar"), r.body.optBoolean("nada"))
    }

    fun add(ctx: Context, code: String, person: String): Touch = queue(ctx).add(code, person)

    fun forget(ctx: Context, id: String) = queue(ctx).remove(id)

    fun flush(ctx: Context, current: String = "", then: (TouchReply) -> Unit) {
        val app = ctx.applicationContext
        line.execute { then(queue(app).flush(Store(app).person, current)) }
    }

    /** Manda o que espera; sem ligação, o Android tenta de novo quando ela voltar. */
    fun send(ctx: Context, current: String = "", then: (TouchReply) -> Unit = {}) {
        val app = ctx.applicationContext
        flush(app, current) { reply ->
            if (reply == TouchReply.Later) TouchSender.schedule(app)
            then(reply)
            if (reply == TouchReply.Later) Notices.askHomeNetwork(app)
        }
    }

    fun resume(ctx: Context) {
        if (!queue(ctx).isEmpty()) TouchSender.schedule(ctx)
    }
}

/** Os toques que ficaram sem internet vão quando a rede volta, também depois de o celular reiniciar. */
class TouchSender : JobService() {
    override fun onStartJob(p: JobParameters): Boolean {
        Touches.flush(this) { reply -> jobFinished(p, reply == TouchReply.Later) }
        return true
    }

    override fun onStopJob(p: JobParameters) = true

    companion object {
        private const val JOB = 3 // o 1 e o 2 são do Envio

        fun schedule(ctx: Context) {
            val job = JobInfo.Builder(JOB, ComponentName(ctx, TouchSender::class.java)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).build()
            ctx.getSystemService(JobScheduler::class.java).schedule(job)
        }
    }
}
