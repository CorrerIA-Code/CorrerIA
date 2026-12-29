package br.com.correria.relogio

import android.content.Context
import android.content.SharedPreferences
import org.json.JSONArray
import org.json.JSONObject

/** O que o relógio guarda, na área que só este aplicativo abre e fora do backup do Android. A chave só abre as rotas do relógio (site/app/lib/watch.js). */
class Store(ctx: Context) {
    private val prefs: SharedPreferences = ctx.applicationContext.getSharedPreferences("relogio", Context.MODE_PRIVATE)

    val address get() = prefs.getString("endereco", "").orEmpty()
    val key get() = prefs.getString("chave", "").orEmpty()
    val name get() = prefs.getString("nome", "").orEmpty()

    /** Uma frase para a pessoa, à espera da tela. */
    var message: String
        get() = prefs.getString("recado", "").orEmpty()
        set(value) = prefs.edit().putString("recado", value).apply()

    val queue get() = runCatching { JSONArray(prefs.getString("fila", "[]")) }.getOrDefault(JSONArray())

    /** O último que chegou; null antes do primeiro. */
    fun screen(route: String): JSONObject? = prefs.getString("tela-$route", null)?.let { runCatching { JSONObject(it) }.getOrNull() }

    fun saveScreen(route: String, screen: JSONObject) = prefs.edit().putString("tela-$route", screen.toString()).apply()

    /** A tela e o botão mexem na fila enquanto ela vai: um de cada vez. */
    fun updateQueue(change: (JSONArray) -> JSONArray) = synchronized(LOCK) { prefs.edit().putString("fila", change(queue).toString()).apply() }

    /** O relógio passa a ser desta pessoa, e nada do que havia fica. */
    fun link(address: String, key: String, name: String) = synchronized(LOCK) { prefs.edit().clear().putString("endereco", address).putString("chave", key).putString("nome", name).commit() }

    fun clear(message: String = "") = synchronized(LOCK) { prefs.edit().clear().putString("recado", message).commit() }

    private companion object {
        val LOCK = Any()
    }
}
