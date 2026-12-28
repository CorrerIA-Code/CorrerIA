package br.com.correria.relogio

import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/** O site respondeu que não, com a frase para a pessoa. status 0: quem respondeu não foi o CorrerIA (o túnel, uma página de entrada). */
class Recusa(val status: Int, frase: String) : Exception(frase)

/** Os pedidos do relógio ao site, com a chave dele. */
class Site(private val endereco: String, private val chave: String = "") {
    /** Sem rede, levanta IOException. O corpo só vai em POST. */
    @Throws(IOException::class, Recusa::class)
    fun pedir(rota: String, d: JSONObject? = null, espera: Int = 30_000): JSONObject {
        val l = URL("$endereco/correria/-/api/relogio/$rota").openConnection() as HttpURLConnection
        try {
            l.connectTimeout = 15_000
            l.readTimeout = espera
            l.instanceFollowRedirects = false // a chave não segue para outro endereço
            l.useCaches = false
            l.setRequestProperty("User-Agent", "CorrerIA-relogio/1")
            if (chave.isNotEmpty()) l.setRequestProperty("Authorization", "Bearer $chave")
            if (d != null) {
                l.requestMethod = "POST"
                l.doOutput = true
                l.setRequestProperty("Content-Type", "application/json")
                l.outputStream.use { it.write(d.toString().toByteArray()) }
            }
            val status = l.responseCode
            val corpo = (if (status < 400) l.inputStream else l.errorStream)?.use { it.readBytes().decodeToString() }.orEmpty()
            val r = runCatching { JSONObject(corpo) }.getOrNull()
            if (status == 200 && r != null) return r
            throw if (r != null) Recusa(status, r.optString("erro").ifEmpty { FORA }) else Recusa(0, FORA)
        } finally {
            l.disconnect()
        }
    }

    companion object {
        const val FORA = "O site não respondeu ao relógio. Abra-o no celular e confira."
    }
}
