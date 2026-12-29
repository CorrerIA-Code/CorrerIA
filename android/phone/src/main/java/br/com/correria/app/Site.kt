package br.com.correria.app

import android.content.Context
import android.os.Build
import android.webkit.CookieManager
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/** Os pedidos do aplicativo ao site, com a sessão em que a pessoa entrou pela tela. */
class Site(ctx: Context) {
    class Resposta(val status: Int, val corpo: JSONObject) {
        val certo get() = status == 200
        val erro get() = corpo.optString("erro").ifEmpty { "Algo deu errado no site. Tente de novo." }
    }

    val guarda = Guarda(ctx)
    val origem get() = guarda.endereco

    fun ligacao(url: String): HttpURLConnection = (URL(url).openConnection() as HttpURLConnection).apply {
        connectTimeout = 10_000
        readTimeout = 20_000
        instanceFollowRedirects = false
        setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android ${Build.VERSION.RELEASE}) CorrerIA/1")
        if (Endereco.doSite(origem, url)) {
            setRequestProperty("Origin", origem) // o site só aceita o que vem dele mesmo
            CookieManager.getInstance().getCookie(url)?.let { setRequestProperty("Cookie", it) }
        }
    }

    /** Um pedido à API do site. Sem rede, levanta IOException. */
    @Throws(IOException::class)
    fun pedir(rota: String, d: JSONObject? = null): Resposta {
        if (origem.isEmpty()) throw IOException("sem endereço")
        val l = ligacao("$origem/correria/-/api/$rota")
        try {
            if (d != null) {
                l.requestMethod = "POST"
                l.doOutput = true
                l.setRequestProperty("Content-Type", "application/json")
                l.outputStream.use { it.write(d.toString().toByteArray()) }
            }
            val status = l.responseCode
            val corpo = (if (status < 400) l.inputStream else l.errorStream)?.use { it.readBytes().decodeToString() }.orEmpty()
            return Resposta(status, runCatching { JSONObject(corpo) }.getOrDefault(JSONObject()))
        } finally {
            l.disconnect()
        }
    }

    companion object {
        /** Neste endereço há um site do CorrerIA? Sem resposta, levanta IOException. */
        @Throws(IOException::class)
        fun existe(origem: String): Boolean {
            val l = URL("$origem/correria/-/receive-notices.js").openConnection() as HttpURLConnection
            l.connectTimeout = 10_000
            l.readTimeout = 10_000
            l.instanceFollowRedirects = false
            try {
                return l.responseCode != 404 // uma porta de entrada na frente do site pode responder outra coisa: a pessoa passa por ela na tela
            } finally {
                l.disconnect()
            }
        }
    }
}
