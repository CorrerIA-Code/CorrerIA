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

/** A casa inventada, que vai dentro do aplicativo (assets/demo): abre sem internet, e nada sai do celular. */
object Demo {
    /** O endereço que o Google reserva para as páginas de dentro de um aplicativo: outro site para o navegador, com os dados separados. */
    const val ORIGIN = "https://appassets.androidplatform.net"
    const val START = "$ORIGIN/"

    /** Uma página só daqui, que apaga o que a página guardou e segue para o começo: no WebView antigo, só ela alcança o localStorage. */
    const val FRESH_START = "$ORIGIN/-/fresh-start"
    const val CLEAR_SCRIPT = "localStorage.clear(), sessionStorage.clear()"
    private const val FRESH_START_PAGE = """<!doctype html><script>(async () => {
      try {
        $CLEAR_SCRIPT;
        for (const d of await indexedDB.databases()) indexedDB.deleteDatabase(d.name);
        for (const c of await caches.keys()) await caches.delete(c);
      } catch {}
      location.replace("/");
    })()</script>"""
    private const val FOLDER = "demo"
    private const val LOCAL_ONLY = "default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob:; form-action 'self'; frame-ancestors 'self'"
    private val TYPES = mapOf("html" to "text/html", "js" to "text/javascript", "mjs" to "text/javascript", "json" to "application/json", "svg" to "image/svg+xml", "woff" to "font/woff", "woff2" to "font/woff2", "webmanifest" to "application/manifest+json")

    /** O que a página pede: um arquivo da pasta ou, no endereço de uma tela, o index.html mais perto dele. O resto não existe. */
    fun respond(ctx: Context, u: Uri, method: String = "GET"): WebResourceResponse {
        val path = u.path.orEmpty().trim('/')
        if (u.toString() == FRESH_START) return response("text/html", FRESH_START_PAGE.byteInputStream())
        val found = if (method != "GET" || !SiteAddress.isFromSite(ORIGIN, u.toString()) || ".." in path.split('/')) null
        else openAsset(ctx, path)?.let { path to it } ?: pagesFor(path).firstNotNullOfOrNull { t -> openAsset(ctx, t)?.let { t to it } }
        val (name, data) = found ?: return WebResourceResponse("text/plain", "utf-8", 404, "Not Found", emptyMap(), "".byteInputStream())
        return response(typeOf(name), data)
    }

    private fun response(type: String, data: InputStream) = WebResourceResponse(type, "utf-8", 200, "OK", mapOf("Content-Security-Policy" to LOCAL_ONLY, "Cache-Control" to "no-store"), data)

    /** correria/economia/lista → correria/economia/lista/index.html, correria/economia/index.html, correria/index.html, index.html. */
    fun pagesFor(path: String): List<String> =
        if ('.' in path.substringAfterLast('/')) emptyList() else generateSequence(path) { if (it.isEmpty()) null else it.substringBeforeLast('/', "") }.map { "$it/index.html".trimStart('/') }.toList()

    fun typeOf(name: String): String = name.substringAfterLast('.', "").lowercase().let { TYPES[it] ?: MimeTypeMap.getSingleton().getMimeTypeFromExtension(it) ?: "application/octet-stream" }

    private fun openAsset(ctx: Context, path: String): InputStream? = try {
        ctx.assets.open("$FOLDER/$path")
    } catch (_: IOException) {
        null
    }

    /** Apaga o que a demonstração guardou, e só dela. */
    @SuppressLint("RequiresFeature")
    fun clear(then: () -> Unit = {}) {
        if (WebViewFeature.isFeatureSupported(WebViewFeature.DELETE_BROWSING_DATA)) {
            WebStorageCompat.deleteBrowsingDataForSite(WebStorage.getInstance(), ORIGIN) { then() }
            return
        }
        WebStorage.getInstance().deleteOrigin(ORIGIN)
        val cookies = CookieManager.getInstance()
        for (x in cookies.getCookie(ORIGIN).orEmpty().split(';')) if ('=' in x) cookies.setCookie(ORIGIN, "${x.substringBefore('=').trim()}=; Max-Age=0; Path=/")
        then()
    }
}
