package br.com.correria.app

import java.net.URI

/** O endereço do site, escrito pela pessoa. */
object SiteAddress {
    private val SCHEME = Regex("^[a-zA-Z][a-zA-Z0-9+.-]*://")
    private val ORIGIN = Regex("^(https?)://([^/?#\\\\@]+)(?=[/?#]|$)", RegexOption.IGNORE_CASE)

    /** O que a pessoa escreveu → a origem («https://casa.exemplo»); null quando não é um endereço que serve. Só https, menos no localhost do teste. */
    fun normalize(text: String): String? {
        val t = text.trim()
        val full = if (SCHEME.containsMatchIn(t)) t else if (t.startsWith("localhost", true)) "http://$t" else "https://$t"
        val u = runCatching { URI(full) }.getOrNull() ?: return null
        val host = u.host?.lowercase() ?: return null
        val scheme = u.scheme.lowercase()
        val isLocal = host == "localhost"
        if (scheme != "https" && !(isLocal && scheme == "http")) return null
        if (u.userInfo != null || (!isLocal && !host.contains('.'))) return null
        return "$scheme://$host" + if (u.port == -1 || (scheme == "https" && u.port == 443)) "" else ":${u.port}"
    }

    fun originOf(url: String): String? {
        val (scheme, host) = (ORIGIN.find(url) ?: return null).destructured
        val e = scheme.lowercase()
        return "$e://" + host.lowercase().removeSuffix(if (e == "https") ":443" else ":80")
    }

    /** O endereço é do site da pessoa? */
    fun isFromSite(origin: String, url: String): Boolean = origin.isNotEmpty() && originOf(url) == origin
}
