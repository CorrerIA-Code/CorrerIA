package br.com.correria.relogio

import android.view.HapticFeedbackConstants
import android.view.View
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** O dia da pessoa ou a lista de compras. O toque marca, e no que está feito volta atrás. */
class Lista : Base() {
    private val rota by lazy { intent.getStringExtra(ROTA) ?: HOJE }
    private var buscando = false
    private var erro = ""
    private var recado = ""

    override fun onStart() {
        super.onStart()
        buscar()
    }

    override fun onStop() {
        recado = ""
        super.onStop()
    }

    private fun buscar() {
        buscando = true
        fonte.atualizar(rota) {
            buscando = false
            erro = it
            Casa.mudou()
        }
        desenhar()
    }

    override fun aoMudar() {
        val novo = if (demo) "" else casa.guarda.recado
        if (novo.isNotEmpty() && casa.ligado) {
            recado = novo
            casa.guarda.recado = ""
            pagina.post { pagina.smoothScrollTo(0, 0) } // a frase fica no alto
        }
        super.aoMudar()
    }

    override fun filhos(): List<View> {
        val t = fonte.tela(rota)
        val fora = erro == Casa.SEM_REDE
        val l = mutableListOf<View>(v.hora(), v.titulo(t?.titulo ?: if (rota == HOJE) "Hoje" else "Lista de compras"))
        val frase = when {
            recado.isNotEmpty() -> recado
            erro.isEmpty() -> ""
            !fora -> erro
            t == null -> "Sem rede. Deixe o relógio perto do celular ou ligue o Wi-Fi dele."
            else -> "Sem rede. A lista é ${quando(t.chegou)}."
        }
        if (frase.isNotEmpty()) l += v.texto(frase, c = R.color.perigo)
        if (t == null && buscando) l += v.texto("Carregando…")
        t?.avisos?.forEach { l += v.texto(it, c = R.color.perigo) }
        if (!t?.vazio.isNullOrEmpty()) l += v.texto(t.vazio)
        for (g in t?.grupos.orEmpty()) {
            l += v.grupo(g.titulo)
            for (i in g.itens) l += v.linha(i, if (rota == HOJE) "Feito" else "Comprado") { tocar(i) }
        }
        if (!demo && !buscando) l += v.botao(if (erro.isEmpty()) "Atualizar" else "Tentar de novo", R.drawable.ic_de_novo) { buscar() }
        return l
    }

    private fun tocar(i: Item) {
        recado = ""
        pagina.performHapticFeedback(HapticFeedbackConstants.CONFIRM)
        fonte.tocar(rota, i.id, !i.feito)
    }

    companion object {
        /** De quando é o que está na tela: «das 14:05», ou com o dia quando não é de hoje. */
        fun quando(ms: Long, hoje: LocalDate = LocalDate.now(), fuso: ZoneId = ZoneId.systemDefault()): String {
            val d = Instant.ofEpochMilli(ms).atZone(fuso)
            return d.format(DateTimeFormatter.ofPattern(if (d.toLocalDate() == hoje) "'das' HH:mm" else "'de' dd/MM 'às' HH:mm"))
        }
    }
}
