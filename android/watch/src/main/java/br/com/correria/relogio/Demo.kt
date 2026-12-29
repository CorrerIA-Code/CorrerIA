package br.com.correria.relogio

import br.com.correria.app.mainThread
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

/** A casa inventada: sem rede, sem conta, e com o que a pessoa marcou só até o aplicativo fechar. */
object Demo : Source {
    const val ASK_TODAY = "O que eu tenho hoje?"
    const val ASK_CREATE = "Crie a tarefa de comprar pilhas para hoje"
    private const val BATTERIES = "Comprar pilhas"
    private val screens = mutableMapOf<String, JSONObject>()

    override val hasAi = true

    fun reset() {
        val today = LocalDate.now()
        val dayName = today.format(DateTimeFormatter.ofPattern("EEEE dd/MM", Locale.forLanguageTag("pt-BR"))).replace("-feira", "")
        screens[TODAY] = buildScreen("Hoje, $dayName", "Compromissos" to listOf(buildItem("", "Dentista", "15:00 · Rua das Flores, 10"), buildItem("", "Reunião da escola", "19:00")),
            "Remédios" to listOf(buildItem("cronologia|1", "Vitamina D", "08:00 · 2 gotas", isDone = true), buildItem("cronologia|2", "Colírio", "20:00")),
            "Rotinas" to listOf(buildItem("cronologia|3", "Regar as plantas", "manhã")),
            "Tarefas" to listOf(buildItem("resolvia|1", "Trocar a lâmpada do corredor", "venceu ontem · Casa", tone = "perigo"), buildItem("resolvia|2", "Ligar para o síndico", "14:30 · Casa")))
        screens[SHOPPING] = buildScreen("Lista de compras", "Para comprar" to listOf(buildItem("economia|1", "2 × Arroz 5 kg"), buildItem("economia|2", "Leite integral"), buildItem("economia|3", "Banana"), buildItem("economia|4", "Sabão em pó")),
            "Já comprado" to listOf(buildItem("economia|5", "Café", isDone = true)))
    }

    private fun buildScreen(title: String, vararg groups: Pair<String, List<JSONObject>>) = JSONObject().put("titulo", title).put("dia", LocalDate.now().toString()).put("chegou", System.currentTimeMillis())
        .put("grupos", JSONArray(groups.map { (t, l) -> JSONObject().put("titulo", t).put("itens", JSONArray(l)) }))

    private fun buildItem(id: String, name: String, detail: String = "", isDone: Boolean = false, tone: String = "") =
        JSONObject().put("id", id).put("nome", name).put("detalhe", detail).put("feito", isDone).put("tom", tone).put("pode", id.isNotEmpty()).put("volta", id.isNotEmpty())

    override fun screen(route: String): Screen {
        if (screens.isEmpty()) reset()
        return Screen.parse(screens.getValue(route), JSONArray(), route)
    }

    override fun refresh(route: String, whenDone: (String) -> Unit) {
        mainThread.post { whenDone("") }
    }

    override fun tap(route: String, id: String, isDone: Boolean) {
        screens[route] = Screen.mark(screens.getValue(route), id, isDone)
        Home.notifyChange()
    }

    override fun ask(text: String, requestId: String, change: String, whenDone: (Answer) -> Unit) {
        val r = answer(text, change)
        mainThread.postDelayed({ whenDone(r) }, 600)
    }

    fun answer(text: String, change: String): Answer = when {
        change.isNotEmpty() && text == "Sim" -> {
            createTask()
            Answer("Feito. A tarefa está na lista Casa.")
        }
        change.isNotEmpty() -> Answer("Certo, nada mudou.")
        text == ASK_CREATE -> Answer("Vou criar a tarefa «$BATTERIES» na lista Casa, para hoje.", change = "pilhas")
        else -> Answer("Hoje você tem dentista às 15h e a reunião da escola às 19h.")
    }

    private fun createTask() {
        screen(TODAY)
        val updated = JSONObject(screens.getValue(TODAY).toString())
        val tasks = updated.getJSONArray("grupos").getJSONObject(3).getJSONArray("itens")
        if (Screen.objects(tasks).none { it.optString("nome") == BATTERIES }) tasks.put(buildItem("resolvia|3", BATTERIES, "Casa"))
        screens[TODAY] = updated
        Home.notifyChange()
    }
}
