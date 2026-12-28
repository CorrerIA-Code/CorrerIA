package br.com.correria.app

import java.net.URI

/** O endereço do site, escrito pela pessoa. */
object Endereco {
    private val ESQUEMA = Regex("^[a-zA-Z][a-zA-Z0-9+.-]*://")
    private val ORIGEM = Regex("^(https?)://([^/?#\\\\@]+)(?=[/?#]|$)", RegexOption.IGNORE_CASE)

    /** O que a pessoa escreveu → a origem («https://casa.exemplo»); null quando não é um endereço que serve. Só https, menos no localhost do teste. */
    fun limpar(texto: String): String? {
        val t = texto.trim()
        val inteiro = if (ESQUEMA.containsMatchIn(t)) t else if (t.startsWith("localhost", true)) "http://$t" else "https://$t"
        val u = runCatching { URI(inteiro) }.getOrNull() ?: return null
        val nome = u.host?.lowercase() ?: return null
        val esquema = u.scheme.lowercase()
        val local = nome == "localhost"
        if (esquema != "https" && !(local && esquema == "http")) return null
        if (u.userInfo != null || (!local && !nome.contains('.'))) return null
        return "$esquema://$nome" + if (u.port == -1 || (esquema == "https" && u.port == 443)) "" else ":${u.port}"
    }

    fun origem(url: String): String? {
        val (esquema, casa) = (ORIGEM.find(url) ?: return null).destructured
        val e = esquema.lowercase()
        return "$e://" + casa.lowercase().removeSuffix(if (e == "https") ":443" else ":80")
    }

    /** O endereço é do site da pessoa? */
    fun doSite(origem: String, url: String): Boolean = origem.isNotEmpty() && origem(url) == origem
}
