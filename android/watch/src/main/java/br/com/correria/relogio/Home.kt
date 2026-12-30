package br.com.correria.relogio

import android.content.Context
import android.os.Build
import br.com.correria.app.HomeNetwork
import br.com.correria.app.SiteAddress
import br.com.correria.app.mainThread
import br.com.correria.app.logWarning
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.CopyOnWriteArraySet
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

const val TODAY = "hoje"
const val SHOPPING = "compras"

/** A resposta da Conversa. hasMore: o resto está no celular. change: o código do que espera o Sim. isError: não chegou, e dá para tentar de novo. */
class Answer(val text: String, val hasMore: Boolean = false, val change: String = "", val isError: Boolean = false)

/** De onde vêm o dia, a lista e as respostas: a casa da pessoa (Home) ou a inventada (Demo). */
interface Source {
    /** Dá para perguntar: Usar IA está ligado. */
    val hasAi: Boolean

    /** O último que chegou, com os toques por cima; null antes do primeiro. */
    fun screen(route: String): Screen?

    /** Busca de novo. whenDone: "" quando chegou; a frase do que houve quando não. */
    fun refresh(route: String, whenDone: (String) -> Unit)
    fun tap(route: String, id: String, isDone: Boolean)

    /** requestId: o mesmo ao tentar de novo, para a pergunta não ser feita duas vezes. */
    fun ask(text: String, requestId: String, change: String, whenDone: (Answer) -> Unit)
}

/** O relógio ligado ao site da pessoa. */
class Home(ctx: Context) : Source {
    private val app = ctx.applicationContext
    val store = Store(app)
    val isLinked get() = store.key.isNotEmpty()
    private val site get() = Site(store.address, store.key)

    override val hasAi get() = store.screen(TODAY)?.optBoolean("ia", true) ?: true

    override fun screen(route: String) = store.screen(route)?.let { Screen.parse(it, store.queue, route, isStalled) }

    override fun refresh(route: String, whenDone: (String) -> Unit) = siteExecutor.execute {
        val error = attempt {
            sendTaps()
            val key = store.key
            val t = site.request(route).put("chegou", System.currentTimeMillis())
            if (store.key == key) store.saveScreen(route, t) // o relógio pode ter mudado de pessoa enquanto a resposta vinha
        }
        mainThread.post { whenDone(error) }
    }

    override fun tap(route: String, id: String, isDone: Boolean) {
        val day = store.screen(route)?.optString("dia").orEmpty()
        store.updateQueue { TapQueue.add(it, route, id, isDone, day) }
        notifyChange()
        siteExecutor.execute {
            if (attempt { sendTaps() }.isNotEmpty() && store.queue.length() > 0) Depois.schedule(app)
            notifyChange()
        }
    }

    /** Os toques que esperam, um de cada vez. O site fora do ar é como a falta de rede: o que falta continua na fila. */
    @Throws(IOException::class, SiteRefusal::class)
    fun sendTaps() {
        while (true) {
            val t = store.queue.optJSONObject(0) ?: break
            val route = t.optString("rota")
            try {
                site.request(if (route == TODAY) "feito" else "comprei", JSONObject().put("id", t.optString("id")).put("feito", t.optBoolean("feito")).put("dia", t.optString("dia")))
                store.screen(route)?.let { if (it.optString("dia") == t.optString("dia")) store.saveScreen(route, Screen.mark(it, t.optString("id"), t.optBoolean("feito"))) }
            } catch (e: SiteRefusal) {
                isStalled = e.status !in 400..499
                if (isStalled || e.status == 401) throw e
                store.message = e.message.orEmpty()
            } catch (e: IOException) {
                isStalled = true
                throw e
            }
            store.updateQueue { TapQueue.remove(it, t) }
        }
        isStalled = false
    }

    /** "" quando deu; a frase quando não. A chave que não vale mais tira a pessoa do relógio, com o que ele guardava dela. */
    fun attempt(address: String = store.address, block: () -> Unit): String = try {
        if (HomeNetwork.isBlocked(app, address)) {
            isStalled = true
            HOME_NETWORK
        } else {
            block()
            ""
        }
    } catch (e: SiteRefusal) {
        logWarning("o site respondeu ${e.status}")
        if (e.status == 401 && isLinked) {
            store.clear(e.message.orEmpty())
            notifyChange()
        }
        e.message.orEmpty()
    } catch (e: IOException) {
        logWarning("sem ligação com o site", e)
        OFFLINE
    }

    override fun ask(text: String, requestId: String, change: String, whenDone: (Answer) -> Unit) = askExecutor.execute {
        var r: JSONObject? = null
        val isError = attempt { r = site.request("perguntar", JSONObject().put("texto", text).put("pedido", requestId).apply { if (change.isNotEmpty()) put("mudanca", change) }, 180_000) }
        val answer = r?.let { Answer(it.optString("texto"), it.optBoolean("mais"), it.optString("mudanca")) } ?: Answer(if (isError == OFFLINE) "A resposta não chegou." else isError, isError = true)
        mainThread.post { whenDone(answer) }
    }

    /** O que o celular mandou, {site, codigo}: o código vira a chave deste relógio. Quem chama não é a tela. */
    fun link(data: ByteArray) {
        val d = runCatching { JSONObject(data.decodeToString()) }.getOrNull() ?: return
        val address = SiteAddress.normalize(d.optString("site")) ?: return
        if (HomeNetwork.isBlocked(app, address)) { // a MainActivity pergunta à pessoa, e o resumeLink segue daqui
            waitingLink = data
            return notifyChange()
        }
        val previous = if (isLinked) site else null
        mainThread.post { isLinking = true }
        notifyChange()
        val error = attempt(address) {
            val r = Site(address).request("entrar", JSONObject().put("codigo", d.optString("codigo")).put("aparelho", Build.MODEL))
            store.link(address, r.optString("chave").ifEmpty { throw SiteRefusal(0, Site.NO_ANSWER) }, r.optString("nome"))
            previous?.runCatching { request("sair", JSONObject()) } // a chave de antes não fica para trás
        }
        if (error.isNotEmpty()) store.message = error
        mainThread.post { isLinking = false }
        notifyChange()
    }

    /** A pessoa respondeu à permissão da rede da casa: o que o celular mandou segue, ou a frase diz o que falta. */
    fun resumeLink() {
        val data = waitingLink ?: return
        waitingLink = null
        if (HomeNetwork.isOpen(app)) return siteExecutor.execute { link(data) }
        store.message = HOME_NETWORK
        notifyChange()
    }

    companion object {
        const val OFFLINE = "Sem rede"
        const val HOME_NETWORK = "O Android não deixou o CorrerIA falar com a rede da casa. Nas configurações do relógio, abra o aplicativo CorrerIA e permita os Dispositivos por perto."

        /** O que o celular mandou de um site na rede da casa, à espera da permissão. O código vale por 5 minutos. */
        @Volatile
        var waitingLink: ByteArray? = null
            private set

        /** Os toques e as listas, na ordem. */
        val siteExecutor: ExecutorService = Executors.newSingleThreadExecutor()
        private val askExecutor: ExecutorService = Executors.newCachedThreadPool()

        /** O celular mandou o código, e o site ainda não respondeu. */
        var isLinking = false
            private set

        /** O último toque não foi: os que estão na fila esperam a rede. */
        @Volatile
        private var isStalled = false
        val listeners = CopyOnWriteArraySet<() -> Unit>()

        fun notifyChange() {
            mainThread.post { for (o in listeners) o() }
        }
    }
}
