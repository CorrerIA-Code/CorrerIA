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
    class Reply(val status: Int, val body: JSONObject) {
        val isOk get() = status == 200
        val error get() = body.optString("erro").ifEmpty { "Algo deu errado no site. Tente de novo." }
    }

    val store = Store(ctx)
    val origin get() = store.address

    fun openConnection(url: String): HttpURLConnection = (URL(url).openConnection() as HttpURLConnection).apply {
        connectTimeout = 10_000
        readTimeout = 20_000
        instanceFollowRedirects = false
        setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android ${Build.VERSION.RELEASE}) CorrerIA/1")
        if (SiteAddress.isFromSite(origin, url)) {
            setRequestProperty("Origin", origin) // o site só aceita o que vem dele mesmo
            CookieManager.getInstance().getCookie(url)?.let { setRequestProperty("Cookie", it) }
        }
    }

    /** Um pedido à API do site. Sem rede, levanta IOException. */
    @Throws(IOException::class)
    fun request(route: String, d: JSONObject? = null): Reply {
        if (origin.isEmpty()) throw IOException("sem endereço")
        val connection = openConnection("$origin/correria/-/api/$route")
        try {
            if (d != null) {
                connection.requestMethod = "POST"
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json")
                connection.outputStream.use { it.write(d.toString().toByteArray()) }
            }
            val status = connection.responseCode
            val body = (if (status < 400) connection.inputStream else connection.errorStream)?.use { it.readBytes().decodeToString() }.orEmpty()
            return Reply(status, runCatching { JSONObject(body) }.getOrDefault(JSONObject()))
        } finally {
            connection.disconnect()
        }
    }

    companion object {
        /** Neste endereço há um site do CorrerIA? Sem resposta, levanta IOException. */
        @Throws(IOException::class)
        fun exists(origin: String): Boolean {
            val connection = URL("$origin/correria/-/receive-notices.js").openConnection() as HttpURLConnection
            connection.connectTimeout = 10_000
            connection.readTimeout = 10_000
            connection.instanceFollowRedirects = false
            try {
                return connection.responseCode != 404 // uma porta de entrada na frente do site pode responder outra coisa: a pessoa passa por ela na tela
            } finally {
                connection.disconnect()
            }
        }
    }
}
