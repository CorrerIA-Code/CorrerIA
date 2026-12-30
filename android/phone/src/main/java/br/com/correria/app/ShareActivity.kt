package br.com.correria.app

import android.app.Activity
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.util.Base64
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException

/** O Compartilhar do Android: um link ou um texto vai para o CorrerIA, que pergunta onde guardar; uma foto ou um PDF abre na Conversa. */
class ShareActivity : Activity() {
    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        if (saved != null) return finish()
        if (Store(this).address.isEmpty()) return end("Entre no site primeiro, e compartilhe de novo.", Intent(this, MainActivity::class.java))
        val files = filesIn(intent)
        ioExecutor.execute { if (files.isNotEmpty()) shareFiles(files) else shareText() }
    }

    @Suppress("DEPRECATION")
    private fun filesIn(i: Intent): List<Uri> =
        (if (i.action == Intent.ACTION_SEND_MULTIPLE) i.getParcelableArrayListExtra<Uri>(Intent.EXTRA_STREAM).orEmpty() else listOfNotNull(i.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)))
            .filter { it.scheme == "content" && it.authority != "$packageName.arquivos" } // um arquivo daqui de dentro não é de quem compartilhou

    private fun shareFiles(uris: List<Uri>) {
        val saved = SharedFiles.save(this, uris)
        val message = when {
            saved == 0 -> "Não consegui abrir o arquivo. Compartilhe de novo."
            saved < uris.size -> "Foram $saved de ${uris.size} arquivos. Compartilhe os outros depois."
            else -> ""
        }
        end(message, if (saved > 0) Intent(this, MainActivity::class.java).setAction(MainActivity.SHARED) else null)
    }

    private fun shareText() {
        val text = intent.getStringExtra(Intent.EXTRA_TEXT).orEmpty().trim()
        val isLink = Regex("https?://\\S+").matches(text)
        val d = JSONObject().put(if (isLink) "url" else "texto", text).put("titulo", intent.getStringExtra(Intent.EXTRA_SUBJECT).orEmpty())
        val r = try {
            Site(this).request("aparelho/mandar", d)
        } catch (e: IOException) {
            logWarning("compartilhar: o site não respondeu", e)
            Notices.askHomeNetwork(this)
            return end("Sem ligação com o site. Compartilhe de novo.")
        }
        when {
            r.status == 401 -> end("Entre de novo no site, e compartilhe outra vez.", Intent(this, MainActivity::class.java))
            !r.isOk -> end(r.error)
            r.body.optBoolean("avisos") -> end("Mandado para o CorrerIA") // o aviso dele pergunta onde guardar
            else -> end("", Intent(this, MainActivity::class.java).setAction(MainActivity.OPEN).putExtra("lugar", "/correria/celular"))
        }
    }

    private fun end(message: String, next: Intent? = null) = runOnUiThread {
        if (message.isNotEmpty()) Toast.makeText(this, message, Toast.LENGTH_LONG).show()
        next?.let { startActivity(it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
        finish()
    }
}

/** As fotos e os PDFs que esperam a Conversa abrir. */
object SharedFiles {
    private const val MAX_BYTES = 60 * 1024 * 1024 // de todos juntos: eles passam pela memória do celular
    private fun folder(ctx: Context) = File(ctx.cacheDir, "compartilhado")

    /** Quantos foram. Fica de fora o que não é foto nem PDF, o que não abre e o que passa do MAX_BYTES; quem compartilhou fica sabendo. */
    fun save(ctx: Context, uris: List<Uri>): Int {
        folder(ctx).deleteRecursively()
        folder(ctx).mkdirs()
        var saved = 0
        var left = MAX_BYTES
        for (u in uris) {
            try {
                val type = ctx.contentResolver.getType(u).orEmpty()
                if (!type.startsWith("image/") && type != "application/pdf") continue
                val data = read(ctx, u, left)
                File(folder(ctx), saved.toString().padStart(4, '0') + ".json").writeText(JSONObject().put("nome", nameOf(ctx, u) ?: "arquivo").put("tipo", type).put("dados", Base64.encodeToString(data, Base64.NO_WRAP)).toString())
                left -= data.size
                saved++
            } catch (e: Exception) { // o outro aplicativo pode ter tirado o arquivo, ou a permissão dele
                logWarning("compartilhar: o arquivo não abriu", e)
            }
        }
        return saved
    }

    private fun read(ctx: Context, u: Uri, most: Int): ByteArray = (ctx.contentResolver.openInputStream(u) ?: throw IOException("não abriu")).use { input ->
        val buffer = ByteArrayOutputStream()
        val chunk = ByteArray(64 * 1024)
        while (true) {
            val count = input.read(chunk)
            if (count < 0) break
            buffer.write(chunk, 0, count)
            if (buffer.size() > most) throw IOException("grande demais")
        }
        buffer.toByteArray()
    }

    private fun nameOf(ctx: Context, u: Uri) = ctx.contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null }

    /** Entrega uma vez só. */
    fun take(ctx: Context): JSONArray {
        val files = folder(ctx).listFiles().orEmpty().sortedBy { it.name }.map { JSONObject(it.readText()) }
        folder(ctx).deleteRecursively()
        return JSONArray(files)
    }
}

/** O toque num aviso que leva a uma página de fora, como o mapa: o aviso sai da tela e ela abre no navegador. */
class OutsideLinkActivity : Activity() {
    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        getSystemService(NotificationManager::class.java).cancel(intent.getStringExtra("tag"), 1)
        runCatching { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(intent.getStringExtra("lugar"))).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
        finish()
    }
}
