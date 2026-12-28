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
class Baixar(private val tela: Activity, private val site: Site, private val abrirPagina: (String) -> Unit) {
    private val nomes = mutableMapOf<String, String>() // o endereço → o nome que está no link
    private var ultimo = "" to 0L

    fun nome(url: String, nome: String) {
        nomes[url] = nome
    }

    fun baixar(url: String) {
        val agora = System.currentTimeMillis()
        if (ultimo.first == url && agora - ultimo.second < 2000) return // o mesmo toque chega pelo link e pela janela nova
        ultimo = url to agora
        val doLink = nomes.remove(url).orEmpty()
        rede.execute {
            try {
                if (Endereco.doSite(Demonstracao.ORIGEM, url)) return@execute daDemonstracao(url, doLink)
                val l = site.ligacao(url)
                try {
                    val tipo = l.contentType.orEmpty().substringBefore(';').trim()
                    if (l.responseCode != 200) throw IOException("status ${l.responseCode}")
                    if (tipo == "text/html" && l.getHeaderField("Content-Disposition") == null) return@execute tela.runOnUiThread { abrirPagina(url) }
                    l.inputStream.use { guardar(nomeDe(l.getHeaderField("Content-Disposition"), doLink, url, tipo), tipo, it) }
                } finally {
                    l.disconnect()
                }
            } catch (e: IOException) {
                naoDeu(e)
            }
        }
    }

    private fun daDemonstracao(url: String, doLink: String) {
        val r = Demonstracao.responder(tela, Uri.parse(url))
        if (r.statusCode != 200) throw IOException("status ${r.statusCode}")
        r.data.use { guardar(nomeDe(null, doLink, url, r.mimeType), r.mimeType, it) }
    }

    fun guardar(nome: String, tipo: String, dados: ByteArray) = rede.execute {
        try {
            guardar(nomeDe(null, nome, "", tipo), tipo, dados.inputStream())
        } catch (e: IOException) {
            naoDeu(e)
        }
    }

    private fun naoDeu(e: IOException) {
        registro("baixar: não deu", e)
        dizer("Não consegui baixar o arquivo. Tente de novo.")
    }

    private fun dizer(t: String) = tela.runOnUiThread { Toast.makeText(tela, t, Toast.LENGTH_LONG).show() }

    private fun guardar(nome: String, tipo: String, dados: InputStream) {
        val de = tela.contentResolver
        val mime = tipo.ifEmpty { MimeTypeMap.getSingleton().getMimeTypeFromExtension(nome.substringAfterLast('.', "").lowercase()) ?: "application/octet-stream" }
        val v = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, nome)
            put(MediaStore.Downloads.MIME_TYPE, mime)
            put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val onde = de.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v) ?: throw IOException("sem lugar")
        try {
            (de.openOutputStream(onde) ?: throw IOException("sem lugar")).use { dados.copyTo(it) }
        } catch (e: IOException) {
            de.delete(onde, null, null)
            throw e
        }
        de.update(onde, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
        dizer("Salvo em Downloads: $nome")
        tela.runOnUiThread { abrir(onde, mime) }
    }

    private fun abrir(onde: Uri, mime: String) {
        // sem um aplicativo que abra este tipo, fica só o recado de onde está
        runCatching { tela.startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(onde, mime).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)) }
    }

    companion object {
        private val NOME_UTF8 = Regex("filename\\*\\s*=\\s*utf-8''([^;]+)", RegexOption.IGNORE_CASE)
        private val NOME = Regex("filename\\s*=\\s*(?:\"([^\"]*)\"|([^;]+))", RegexOption.IGNORE_CASE)

        /** O nome do arquivo: o que o site diz, o que está no link ou o fim do endereço. Sem pastas nem letras que o Android recusa. */
        fun nomeDe(disposicao: String?, doLink: String, url: String, tipo: String): String {
            val dito = disposicao?.let { d -> NOME_UTF8.find(d)?.let { decodificar(it.groupValues[1].trim()) } ?: NOME.find(d)?.let { it.groupValues[1].ifEmpty { it.groupValues[2].trim() } } }.orEmpty()
            val fim = decodificar(url.substringBefore('?').substringBefore('#').substringAfterLast('/', ""))
            val nome = listOf(dito, doLink, fim, "arquivo").first { it.isNotBlank() }.replace(Regex("[\\\\/:*?\"<>|\\p{Cntrl}]"), "_").trim('.', ' ').ifEmpty { "arquivo" }.takeLast(120)
            return if (nome.contains('.') || tipo != "application/pdf") nome else "$nome.pdf"
        }

        private fun decodificar(t: String) = runCatching { URLDecoder.decode(t.replace("+", "%2B"), "UTF-8") }.getOrDefault(t)
    }
}
