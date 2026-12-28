package br.com.correria.relogio

import android.content.Context
import android.content.SharedPreferences
import org.json.JSONArray
import org.json.JSONObject

/** O que o relógio guarda, na área que só este aplicativo abre e fora do backup do Android. A chave só abre as rotas do relógio (site/app/lib/relogio.js). */
class Guarda(ctx: Context) {
    private val p: SharedPreferences = ctx.applicationContext.getSharedPreferences("relogio", Context.MODE_PRIVATE)

    val endereco get() = p.getString("endereco", "").orEmpty()
    val chave get() = p.getString("chave", "").orEmpty()
    val nome get() = p.getString("nome", "").orEmpty()

    /** Uma frase para a pessoa, à espera da tela. */
    var recado: String
        get() = p.getString("recado", "").orEmpty()
        set(v) = p.edit().putString("recado", v).apply()

    val fila get() = runCatching { JSONArray(p.getString("fila", "[]")) }.getOrDefault(JSONArray())

    /** O último que chegou; null antes do primeiro. */
    fun tela(rota: String): JSONObject? = p.getString("tela-$rota", null)?.let { runCatching { JSONObject(it) }.getOrNull() }

    fun chegou(rota: String, t: JSONObject) = p.edit().putString("tela-$rota", t.toString()).apply()

    /** A tela e o botão mexem na fila enquanto ela vai: um de cada vez. */
    fun mudarFila(f: (JSONArray) -> JSONArray) = synchronized(TRAVA) { p.edit().putString("fila", f(fila).toString()).apply() }

    /** O relógio passa a ser desta pessoa, e nada do que havia fica. */
    fun ligar(endereco: String, chave: String, nome: String) = synchronized(TRAVA) { p.edit().clear().putString("endereco", endereco).putString("chave", chave).putString("nome", nome).commit() }

    fun limpar(recado: String = "") = synchronized(TRAVA) { p.edit().clear().putString("recado", recado).commit() }

    private companion object {
        val TRAVA = Any()
    }
}
