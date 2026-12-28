package br.com.correria.app

import android.annotation.SuppressLint
import android.content.Context
import android.net.Uri
import android.webkit.CookieManager
import android.webkit.MimeTypeMap
import android.webkit.WebResourceResponse
import android.webkit.WebStorage
import androidx.webkit.WebStorageCompat
import androidx.webkit.WebViewFeature
import java.io.IOException
import java.io.InputStream

/** A casa inventada, que vai dentro do aplicativo (assets/demonstracao): abre sem internet, e nada sai do celular. */
object Demonstracao {
    /** O endereço que o Google reserva para as páginas de dentro de um aplicativo: outro site para o navegador, com os dados separados. */
    const val ORIGEM = "https://appassets.androidplatform.net"
    const val COMECO = "$ORIGEM/"

    /** Uma página só daqui, que apaga o que a página guardou e segue para o começo: no WebView antigo, só ela alcança o localStorage. */
    const val DO_ZERO = "$ORIGEM/-/do-zero"
    const val APAGAR = "localStorage.clear(), sessionStorage.clear()"
    private const val PAGINA_DO_ZERO = """<!doctype html><script>(async () => {
      try {
        $APAGAR;
        for (const d of await indexedDB.databases()) indexedDB.deleteDatabase(d.name);
        for (const c of await caches.keys()) await caches.delete(c);
      } catch {}
      location.replace("/");
    })()</script>"""
    private const val PASTA = "demonstracao"
    private const val SO_DAQUI = "default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob:; form-action 'self'; frame-ancestors 'self'"
    private val TIPOS = mapOf("html" to "text/html", "js" to "text/javascript", "mjs" to "text/javascript", "json" to "application/json", "svg" to "image/svg+xml", "woff" to "font/woff", "woff2" to "font/woff2", "webmanifest" to "application/manifest+json")

    /** O que a página pede: um arquivo da pasta ou, no endereço de uma tela, o index.html mais perto dele. O resto não existe. */
    fun responder(ctx: Context, u: Uri, metodo: String = "GET"): WebResourceResponse {
        val caminho = u.path.orEmpty().trim('/')
        if (u.toString() == DO_ZERO) return resposta("text/html", PAGINA_DO_ZERO.byteInputStream())
        val achou = if (metodo != "GET" || !Endereco.doSite(ORIGEM, u.toString()) || ".." in caminho.split('/')) null
        else abre(ctx, caminho)?.let { caminho to it } ?: telas(caminho).firstNotNullOfOrNull { t -> abre(ctx, t)?.let { t to it } }
        val (nome, dados) = achou ?: return WebResourceResponse("text/plain", "utf-8", 404, "Not Found", emptyMap(), "".byteInputStream())
        return resposta(tipo(nome), dados)
    }

    private fun resposta(tipo: String, dados: InputStream) = WebResourceResponse(tipo, "utf-8", 200, "OK", mapOf("Content-Security-Policy" to SO_DAQUI, "Cache-Control" to "no-store"), dados)

    /** correria/economia/lista → correria/economia/lista/index.html, correria/economia/index.html, correria/index.html, index.html. */
    fun telas(caminho: String): List<String> =
        if ('.' in caminho.substringAfterLast('/')) emptyList() else generateSequence(caminho) { if (it.isEmpty()) null else it.substringBeforeLast('/', "") }.map { "$it/index.html".trimStart('/') }.toList()

    fun tipo(nome: String): String = nome.substringAfterLast('.', "").lowercase().let { TIPOS[it] ?: MimeTypeMap.getSingleton().getMimeTypeFromExtension(it) ?: "application/octet-stream" }

    private fun abre(ctx: Context, caminho: String): InputStream? = try {
        ctx.assets.open("$PASTA/$caminho")
    } catch (_: IOException) {
        null
    }

    /** Apaga o que a demonstração guardou, e só dela. */
    @SuppressLint("RequiresFeature")
    fun limpar(depois: () -> Unit = {}) {
        if (WebViewFeature.isFeatureSupported(WebViewFeature.DELETE_BROWSING_DATA)) {
            WebStorageCompat.deleteBrowsingDataForSite(WebStorage.getInstance(), ORIGEM) { depois() }
            return
        }
        WebStorage.getInstance().deleteOrigin(ORIGEM)
        val c = CookieManager.getInstance()
        for (x in c.getCookie(ORIGEM).orEmpty().split(';')) if ('=' in x) c.setCookie(ORIGEM, "${x.substringBefore('=').trim()}=; Max-Age=0; Path=/")
        depois()
    }
}
