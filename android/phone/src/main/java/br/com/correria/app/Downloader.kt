package br.com.correria.app

import android.app.Activity
import android.content.ContentValues
import android.content.Intent
import android.net.Uri
import android.provider.MediaStore
import android.webkit.MimeTypeMap
import android.widget.Toast
import java.io.IOException
import java.io.InputStream
import java.net.URLDecoder

/** Um arquivo do site (o PDF de um relatório, um anexo, um backup) vai para a pasta Downloads do celular, e abre. */
class Downloader(private val activity: Activity, private val site: Site, private val openPage: (String) -> Unit) {
    private val names = mutableMapOf<String, String>() // o endereço → o nome que está no link
    private var last = "" to 0L

    fun rememberName(url: String, name: String) {
        names[url] = name
    }

    fun download(url: String) {
        val now = System.currentTimeMillis()
        if (last.first == url && now - last.second < 2000) return // o mesmo toque chega pelo link e pela janela nova
        last = url to now
        val linkName = names.remove(url).orEmpty()
        ioExecutor.execute {
            try {
                if (SiteAddress.isFromSite(Demo.ORIGIN, url)) return@execute fromDemo(url, linkName)
                val connection = site.openConnection(url)
                try {
                    val type = connection.contentType.orEmpty().substringBefore(';').trim()
                    if (connection.responseCode != 200) throw IOException("status ${connection.responseCode}")
                    if (type == "text/html" && connection.getHeaderField("Content-Disposition") == null) return@execute activity.runOnUiThread { openPage(url) }
                    connection.inputStream.use { save(fileName(connection.getHeaderField("Content-Disposition"), linkName, url, type), type, it) }
                } finally {
                    connection.disconnect()
                }
            } catch (e: IOException) {
                onFailure(e)
            }
        }
    }

    private fun fromDemo(url: String, linkName: String) {
        val r = Demo.respond(activity, Uri.parse(url))
        if (r.statusCode != 200) throw IOException("status ${r.statusCode}")
        r.data.use { save(fileName(null, linkName, url, r.mimeType), r.mimeType, it) }
    }

    fun save(name: String, type: String, data: ByteArray) = ioExecutor.execute {
        try {
            save(fileName(null, name, "", type), type, data.inputStream())
        } catch (e: IOException) {
            onFailure(e)
        }
    }

    private fun onFailure(e: IOException) {
        logWarning("baixar: não deu", e)
        toast("Não consegui baixar o arquivo. Tente de novo.")
    }

    private fun toast(t: String) = activity.runOnUiThread { Toast.makeText(activity, t, Toast.LENGTH_LONG).show() }

    private fun save(name: String, type: String, data: InputStream) {
        val resolver = activity.contentResolver
        val mime = type.ifEmpty { MimeTypeMap.getSingleton().getMimeTypeFromExtension(name.substringAfterLast('.', "").lowercase()) ?: "application/octet-stream" }
        val values = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, name)
            put(MediaStore.Downloads.MIME_TYPE, mime)
            put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: throw IOException("sem lugar")
        try {
            (resolver.openOutputStream(uri) ?: throw IOException("sem lugar")).use { data.copyTo(it) }
        } catch (e: IOException) {
            resolver.delete(uri, null, null)
            throw e
        }
        resolver.update(uri, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
        toast("Salvo em Downloads: $name")
        activity.runOnUiThread { openFile(uri, mime) }
    }

    private fun openFile(uri: Uri, mime: String) {
        // sem um aplicativo que abra este tipo, fica só o recado de onde está
        runCatching { activity.startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(uri, mime).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)) }
    }

    companion object {
        private val UTF8_NAME = Regex("filename\\*\\s*=\\s*utf-8''([^;]+)", RegexOption.IGNORE_CASE)
        private val NAME = Regex("filename\\s*=\\s*(?:\"([^\"]*)\"|([^;]+))", RegexOption.IGNORE_CASE)

        /** O nome do arquivo: o que o site diz, o que está no link ou o fim do endereço. Sem pastas nem letras que o Android recusa. */
        fun fileName(disposition: String?, linkName: String, url: String, type: String): String {
            val stated = disposition?.let { d -> UTF8_NAME.find(d)?.let { decode(it.groupValues[1].trim()) } ?: NAME.find(d)?.let { it.groupValues[1].ifEmpty { it.groupValues[2].trim() } } }.orEmpty()
            val lastPart = decode(url.substringBefore('?').substringBefore('#').substringAfterLast('/', ""))
            val name = listOf(stated, linkName, lastPart, "arquivo").first { it.isNotBlank() }.replace(Regex("[\\\\/:*?\"<>|\\p{Cntrl}]"), "_").trim('.', ' ').ifEmpty { "arquivo" }.takeLast(120)
            return if (name.contains('.') || type != "application/pdf") name else "$name.pdf"
        }

        private fun decode(t: String) = runCatching { URLDecoder.decode(t.replace("+", "%2B"), "UTF-8") }.getOrDefault(t)
    }
}
