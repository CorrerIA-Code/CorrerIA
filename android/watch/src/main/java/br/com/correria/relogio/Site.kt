package br.com.correria.relogio

import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/** O site respondeu que não, com a frase para a pessoa. status 0: quem respondeu não foi o CorrerIA (o túnel, uma página de entrada). */
class SiteRefusal(val status: Int, message: String) : Exception(message)

/** Os pedidos do relógio ao site, com a chave dele. */
class Site(private val address: String, private val key: String = "") {
    /** Sem rede, levanta IOException. O corpo só vai em POST. */
    @Throws(IOException::class, SiteRefusal::class)
    fun request(route: String, d: JSONObject? = null, timeout: Int = 30_000): JSONObject {
        val connection = URL("$address/correria/-/api/relogio/$route").openConnection() as HttpURLConnection
        try {
            connection.connectTimeout = 15_000
            connection.readTimeout = timeout
            connection.instanceFollowRedirects = false // a chave não segue para outro endereço
            connection.useCaches = false
            connection.setRequestProperty("User-Agent", "CorrerIA-relogio/1")
            if (key.isNotEmpty()) connection.setRequestProperty("Authorization", "Bearer $key")
            if (d != null) {
                connection.requestMethod = "POST"
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json")
                connection.outputStream.use { it.write(d.toString().toByteArray()) }
            }
            val status = connection.responseCode
            val body = (if (status < 400) connection.inputStream else connection.errorStream)?.use { it.readBytes().decodeToString() }.orEmpty()
            val reply = runCatching { JSONObject(body) }.getOrNull()
            if (status == 200 && reply != null) return reply
            throw if (reply != null) SiteRefusal(status, reply.optString("erro").ifEmpty { NO_ANSWER }) else SiteRefusal(0, NO_ANSWER)
        } finally {
            connection.disconnect()
        }
    }

    companion object {
        const val NO_ANSWER = "O site não respondeu ao relógio. Abra-o no celular e confira."
    }
}
