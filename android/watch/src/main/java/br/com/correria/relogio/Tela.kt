package br.com.correria.relogio

import org.json.JSONArray
import org.json.JSONObject

/** Um compromisso, um remédio, uma tarefa ou um produto. pode: o toque marca ou volta atrás. espera: o toque está parado, sem rede. */
class Item(val id: String, val nome: String, val detalhe: String, val feito: Boolean, val pode: Boolean, val alerta: Boolean, val espera: Boolean)

class Grupo(val titulo: String, val itens: List<Item>)

/** O dia ou a lista de compras, como o CorrerIA mandou (apps/correria/app/relogio.py), com os toques que esperam a rede por cima. */
class Tela(val titulo: String, val dia: String, val chegou: Long, val grupos: List<Grupo>, val avisos: List<String>, val vazio: String) {
    companion object {
        /** parada: a fila não está indo. */
        fun ler(j: JSONObject, fila: JSONArray, rota: String, parada: Boolean = false): Tela {
            val toques = lista(fila).filter { it.optString("rota") == rota && it.optString("dia") == j.optString("dia") }.associate { it.optString("id") to it.optBoolean("feito") }
            return Tela(j.optString("titulo"), j.optString("dia"), j.optLong("chegou"), lista(j.optJSONArray("grupos")).map { g ->
                Grupo(g.optString("titulo"), lista(g.optJSONArray("itens")).map { i ->
                    val id = i.optString("id")
                    val feito = toques[id] ?: i.optBoolean("feito")
                    // o que se desmarca pode ser marcado de novo; o feito só volta atrás se o app dele deixa
                    val pode = if (feito == i.optBoolean("feito")) i.optBoolean("pode") else !feito || i.optBoolean("volta")
                    Item(id, i.optString("nome"), i.optString("detalhe"), feito, pode && id.isNotEmpty(), i.optString("tom").isNotEmpty(), parada && id in toques)
                })
            }, j.optJSONArray("avisos").let { a -> List(a?.length() ?: 0) { a!!.optString(it) } }, j.optString("vazio"))
        }

        /** A mesma tela com o item como ficou. */
        fun marcar(j: JSONObject, id: String, feito: Boolean) = JSONObject(j.toString()).also { nova ->
            for (g in lista(nova.optJSONArray("grupos"))) for (i in lista(g.optJSONArray("itens"))) if (i.optString("id") == id && i.optBoolean("feito") != feito) {
                i.put("feito", feito).put("pode", !feito || i.optBoolean("volta")).put("tom", "")
            }
        }

        fun lista(a: JSONArray?): List<JSONObject> = List(a?.length() ?: 0) { a!!.optJSONObject(it) }.filterNotNull()
    }
}

/** Os toques que o site não recebeu: [{rota, id, feito, dia}]. Cada um diz como o item fica, nunca «troque»: mandar duas vezes dá no mesmo. */
object Fila {
    /** Um item tem um toque só, o último. */
    fun por(fila: JSONArray, rota: String, id: String, feito: Boolean, dia: String): JSONArray =
        JSONArray(Tela.lista(fila).filterNot { it.optString("rota") == rota && it.optString("id") == id } + JSONObject().put("rota", rota).put("id", id).put("feito", feito).put("dia", dia))

    /** Tira o que o site respondeu; se a pessoa tocou de novo enquanto ele ia, o de agora fica. */
    fun tirar(fila: JSONArray, foi: JSONObject): JSONArray = JSONArray(Tela.lista(fila).filterNot { it.toString() == foi.toString() })
}
