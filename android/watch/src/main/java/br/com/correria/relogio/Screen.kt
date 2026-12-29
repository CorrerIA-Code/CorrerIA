package br.com.correria.relogio

import org.json.JSONArray
import org.json.JSONObject

/** Um compromisso, um remédio, uma tarefa ou um produto. canTap: o toque marca ou volta atrás. isWaiting: o toque está parado, sem rede. */
class Item(val id: String, val name: String, val detail: String, val isDone: Boolean, val canTap: Boolean, val isAlert: Boolean, val isWaiting: Boolean)

class Group(val title: String, val items: List<Item>)

/** O dia ou a lista de compras, como o CorrerIA mandou (apps/correria/app/integrations/watch_app.py), com os toques que esperam a rede por cima. */
class Screen(val title: String, val day: String, val receivedAt: Long, val groups: List<Group>, val notices: List<String>, val emptyText: String) {
    companion object {
        /** isStalled: a fila não está indo. */
        fun parse(j: JSONObject, queue: JSONArray, route: String, isStalled: Boolean = false): Screen {
            val taps = objects(queue).filter { it.optString("rota") == route && it.optString("dia") == j.optString("dia") }.associate { it.optString("id") to it.optBoolean("feito") }
            return Screen(j.optString("titulo"), j.optString("dia"), j.optLong("chegou"), objects(j.optJSONArray("grupos")).map { g ->
                Group(g.optString("titulo"), objects(g.optJSONArray("itens")).map { i ->
                    val id = i.optString("id")
                    val isDone = taps[id] ?: i.optBoolean("feito")
                    // o que se desmarca pode ser marcado de novo; o feito só volta atrás se o app dele deixa
                    val canTap = if (isDone == i.optBoolean("feito")) i.optBoolean("pode") else !isDone || i.optBoolean("volta")
                    Item(id, i.optString("nome"), i.optString("detalhe"), isDone, canTap && id.isNotEmpty(), i.optString("tom").isNotEmpty(), isStalled && id in taps)
                })
            }, j.optJSONArray("avisos").let { a -> List(a?.length() ?: 0) { a!!.optString(it) } }, j.optString("vazio"))
        }

        /** A mesma tela com o item como ficou. */
        fun mark(j: JSONObject, id: String, isDone: Boolean) = JSONObject(j.toString()).also { updated ->
            for (g in objects(updated.optJSONArray("grupos"))) for (i in objects(g.optJSONArray("itens"))) if (i.optString("id") == id && i.optBoolean("feito") != isDone) {
                i.put("feito", isDone).put("pode", !isDone || i.optBoolean("volta")).put("tom", "")
            }
        }

        fun objects(a: JSONArray?): List<JSONObject> = List(a?.length() ?: 0) { a!!.optJSONObject(it) }.filterNotNull()
    }
}

/** Os toques que o site não recebeu: [{rota, id, feito, dia}]. Cada um diz como o item fica, nunca «troque»: mandar duas vezes dá no mesmo. */
object TapQueue {
    /** Um item tem um toque só, o último. */
    fun add(queue: JSONArray, route: String, id: String, isDone: Boolean, day: String): JSONArray =
        JSONArray(Screen.objects(queue).filterNot { it.optString("rota") == route && it.optString("id") == id } + JSONObject().put("rota", route).put("id", id).put("feito", isDone).put("dia", day))

    /** Tira o que o site respondeu; se a pessoa tocou de novo enquanto ele ia, o de agora fica. */
    fun remove(queue: JSONArray, sent: JSONObject): JSONArray = JSONArray(Screen.objects(queue).filterNot { it.toString() == sent.toString() })
}
