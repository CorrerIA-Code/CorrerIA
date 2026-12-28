package br.com.correria.relogio

import android.content.Context
import android.os.Build
import br.com.correria.app.Endereco
import br.com.correria.app.naTela
import br.com.correria.app.registro
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.CopyOnWriteArraySet
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

const val HOJE = "hoje"
const val COMPRAS = "compras"

/** A resposta da Conversa. mais: o resto está no celular. mudanca: o código do que espera o Sim. erro: não chegou, e dá para tentar de novo. */
class Resposta(val texto: String, val mais: Boolean = false, val mudanca: String = "", val erro: Boolean = false)

/** De onde vêm o dia, a lista e as respostas: a casa da pessoa (Casa) ou a inventada (Demonstracao). */
interface Fonte {
    /** Dá para perguntar: Usar IA está ligado. */
    val ia: Boolean

    /** O último que chegou, com os toques por cima; null antes do primeiro. */
    fun tela(rota: String): Tela?

    /** Busca de novo. pronto: "" quando chegou; a frase do que houve quando não. */
    fun atualizar(rota: String, pronto: (String) -> Unit)
    fun tocar(rota: String, id: String, feito: Boolean)

    /** pedido: o mesmo ao tentar de novo, para a pergunta não ser feita duas vezes. */
    fun perguntar(texto: String, pedido: String, mudanca: String, pronto: (Resposta) -> Unit)
}

/** O relógio ligado ao site da pessoa. */
class Casa(ctx: Context) : Fonte {
    private val app = ctx.applicationContext
    val guarda = Guarda(app)
    val ligado get() = guarda.chave.isNotEmpty()
    private val site get() = Site(guarda.endereco, guarda.chave)

    override val ia get() = guarda.tela(HOJE)?.optBoolean("ia", true) ?: true

    override fun tela(rota: String) = guarda.tela(rota)?.let { Tela.ler(it, guarda.fila, rota, parada) }

    override fun atualizar(rota: String, pronto: (String) -> Unit) = rede.execute {
        val erro = tentar {
            mandar()
            val chave = guarda.chave
            val t = site.pedir(rota).put("chegou", System.currentTimeMillis())
            if (guarda.chave == chave) guarda.chegou(rota, t) // o relógio pode ter mudado de pessoa enquanto a resposta vinha
        }
        naTela.post { pronto(erro) }
    }

    override fun tocar(rota: String, id: String, feito: Boolean) {
        val dia = guarda.tela(rota)?.optString("dia").orEmpty()
        guarda.mudarFila { Fila.por(it, rota, id, feito, dia) }
        mudou()
        rede.execute {
            if (tentar { mandar() }.isNotEmpty() && guarda.fila.length() > 0) Depois.agendar(app)
            mudou()
        }
    }

    /** Os toques que esperam, um de cada vez. O site fora do ar é como a falta de rede: o que falta continua na fila. */
    @Throws(IOException::class, Recusa::class)
    fun mandar() {
        while (true) {
            val t = guarda.fila.optJSONObject(0) ?: break
            val rota = t.optString("rota")
            try {
                site.pedir(if (rota == HOJE) "feito" else "comprei", JSONObject().put("id", t.optString("id")).put("feito", t.optBoolean("feito")).put("dia", t.optString("dia")))
                guarda.tela(rota)?.let { if (it.optString("dia") == t.optString("dia")) guarda.chegou(rota, Tela.marcar(it, t.optString("id"), t.optBoolean("feito"))) }
            } catch (e: Recusa) {
                parada = e.status !in 400..499
                if (parada || e.status == 401) throw e
                guarda.recado = e.message.orEmpty()
            } catch (e: IOException) {
                parada = true
                throw e
            }
            guarda.mudarFila { Fila.tirar(it, t) }
        }
        parada = false
    }

    /** "" quando deu; a frase quando não. A chave que não vale mais tira a pessoa do relógio, com o que ele guardava dela. */
    fun tentar(f: () -> Unit): String = try {
        f()
        ""
    } catch (e: Recusa) {
        registro("o site respondeu ${e.status}")
        if (e.status == 401 && ligado) {
            guarda.limpar(e.message.orEmpty())
            mudou()
        }
        e.message.orEmpty()
    } catch (e: IOException) {
        registro("sem ligação com o site", e)
        SEM_REDE
    }

    override fun perguntar(texto: String, pedido: String, mudanca: String, pronto: (Resposta) -> Unit) = conversa.execute {
        var r: JSONObject? = null
        val erro = tentar { r = site.pedir("perguntar", JSONObject().put("texto", texto).put("pedido", pedido).apply { if (mudanca.isNotEmpty()) put("mudanca", mudanca) }, 180_000) }
        val veio = r?.let { Resposta(it.optString("texto"), it.optBoolean("mais"), it.optString("mudanca")) } ?: Resposta(if (erro == SEM_REDE) "A resposta não chegou." else erro, erro = true)
        naTela.post { pronto(veio) }
    }

    /** O que o celular mandou, {site, codigo}: o código vira a chave deste relógio. Quem chama não é a tela. */
    fun ligar(dados: ByteArray) {
        val d = runCatching { JSONObject(dados.decodeToString()) }.getOrNull() ?: return
        val endereco = Endereco.limpar(d.optString("site")) ?: return
        val antes = if (ligado) site else null
        naTela.post { ligando = true }
        mudou()
        val erro = tentar {
            val r = Site(endereco).pedir("entrar", JSONObject().put("codigo", d.optString("codigo")).put("aparelho", Build.MODEL))
            guarda.ligar(endereco, r.optString("chave").ifEmpty { throw Recusa(0, Site.FORA) }, r.optString("nome"))
            antes?.runCatching { pedir("sair", JSONObject()) } // a chave de antes não fica para trás
        }
        if (erro.isNotEmpty()) guarda.recado = erro
        naTela.post { ligando = false }
        mudou()
    }

    companion object {
        const val SEM_REDE = "Sem rede"

        /** Os toques e as listas, na ordem. */
        val rede: ExecutorService = Executors.newSingleThreadExecutor()
        private val conversa: ExecutorService = Executors.newCachedThreadPool()

        /** O celular mandou o código, e o site ainda não respondeu. */
        var ligando = false
            private set

        /** O último toque não foi: os que estão na fila esperam a rede. */
        @Volatile
        private var parada = false
        val ouvintes = CopyOnWriteArraySet<() -> Unit>()

        fun mudou() {
            naTela.post { for (o in ouvintes) o() }
        }
    }
}
