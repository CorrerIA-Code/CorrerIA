package br.com.correria.relogio

import br.com.correria.app.naTela
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

/** A casa inventada: sem rede, sem conta, e com o que a pessoa marcou só até o aplicativo fechar. */
object Demonstracao : Fonte {
    const val TEM_HOJE = "O que eu tenho hoje?"
    const val CRIAR = "Crie a tarefa de comprar pilhas para hoje"
    private const val PILHAS = "Comprar pilhas"
    private val telas = mutableMapOf<String, JSONObject>()

    override val ia = true

    fun recomecar() {
        val hoje = LocalDate.now()
        val dia = hoje.format(DateTimeFormatter.ofPattern("EEEE dd/MM", Locale.forLanguageTag("pt-BR"))).replace("-feira", "")
        telas[HOJE] = tela("Hoje, $dia", "Compromissos" to listOf(item("", "Dentista", "15:00 · Rua das Flores, 10"), item("", "Reunião da escola", "19:00")),
            "Remédios" to listOf(item("cronologia|1", "Vitamina D", "08:00 · 2 gotas", feito = true), item("cronologia|2", "Colírio", "20:00")),
            "Rotinas" to listOf(item("cronologia|3", "Regar as plantas", "manhã")),
            "Tarefas" to listOf(item("resolvia|1", "Trocar a lâmpada do corredor", "venceu ontem · Casa", tom = "perigo"), item("resolvia|2", "Ligar para o síndico", "14:30 · Casa")))
        telas[COMPRAS] = tela("Lista de compras", "Para comprar" to listOf(item("economia|1", "2 × Arroz 5 kg"), item("economia|2", "Leite integral"), item("economia|3", "Banana"), item("economia|4", "Sabão em pó")),
            "Já comprado" to listOf(item("economia|5", "Café", feito = true)))
    }

    private fun tela(titulo: String, vararg grupos: Pair<String, List<JSONObject>>) = JSONObject().put("titulo", titulo).put("dia", LocalDate.now().toString()).put("chegou", System.currentTimeMillis())
        .put("grupos", JSONArray(grupos.map { (t, l) -> JSONObject().put("titulo", t).put("itens", JSONArray(l)) }))

    private fun item(id: String, nome: String, detalhe: String = "", feito: Boolean = false, tom: String = "") =
        JSONObject().put("id", id).put("nome", nome).put("detalhe", detalhe).put("feito", feito).put("tom", tom).put("pode", id.isNotEmpty()).put("volta", id.isNotEmpty())

    override fun tela(rota: String): Tela {
        if (telas.isEmpty()) recomecar()
        return Tela.ler(telas.getValue(rota), JSONArray(), rota)
    }

    override fun atualizar(rota: String, pronto: (String) -> Unit) {
        naTela.post { pronto("") }
    }

    override fun tocar(rota: String, id: String, feito: Boolean) {
        telas[rota] = Tela.marcar(telas.getValue(rota), id, feito)
        Casa.mudou()
    }

    override fun perguntar(texto: String, pedido: String, mudanca: String, pronto: (Resposta) -> Unit) {
        val r = responder(texto, mudanca)
        naTela.postDelayed({ pronto(r) }, 600)
    }

    fun responder(texto: String, mudanca: String): Resposta = when {
        mudanca.isNotEmpty() && texto == "Sim" -> {
            criar()
            Resposta("Feito. A tarefa está na lista Casa.")
        }
        mudanca.isNotEmpty() -> Resposta("Certo, nada mudou.")
        texto == CRIAR -> Resposta("Vou criar a tarefa «$PILHAS» na lista Casa, para hoje.", mudanca = "pilhas")
        else -> Resposta("Hoje você tem dentista às 15h e a reunião da escola às 19h.")
    }

    private fun criar() {
        tela(HOJE)
        val nova = JSONObject(telas.getValue(HOJE).toString())
        val tarefas = nova.getJSONArray("grupos").getJSONObject(3).getJSONArray("itens")
        if (Tela.lista(tarefas).none { it.optString("nome") == PILHAS }) tarefas.put(item("resolvia|3", PILHAS, "Casa"))
        telas[HOJE] = nova
        Casa.mudou()
    }
}
