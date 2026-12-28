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
class Compartilhar : Activity() {
    override fun onCreate(guardado: Bundle?) {
        super.onCreate(guardado)
        if (guardado != null) return finish()
        if (Guarda(this).endereco.isEmpty()) return fim("Entre no site primeiro, e compartilhe de novo.", Intent(this, Principal::class.java))
        val arquivos = arquivos(intent)
        rede.execute { if (arquivos.isNotEmpty()) foto(arquivos) else texto() }
    }

    @Suppress("DEPRECATION")
    private fun arquivos(i: Intent): List<Uri> =
        (if (i.action == Intent.ACTION_SEND_MULTIPLE) i.getParcelableArrayListExtra<Uri>(Intent.EXTRA_STREAM).orEmpty() else listOfNotNull(i.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)))
            .filter { it.scheme == "content" && it.authority != "$packageName.arquivos" } // um arquivo daqui de dentro não é de quem compartilhou

    private fun foto(l: List<Uri>) {
        val certo = Compartilhados.guardar(this, l)
        fim(if (certo) "" else "Não consegui abrir o arquivo. Compartilhe de novo.", if (certo) Intent(this, Principal::class.java).setAction(Principal.COMPARTILHADO) else null)
    }

    private fun texto() {
        val t = intent.getStringExtra(Intent.EXTRA_TEXT).orEmpty().trim()
        val link = Regex("https?://\\S+").matches(t)
        val d = JSONObject().put(if (link) "url" else "texto", t).put("titulo", intent.getStringExtra(Intent.EXTRA_SUBJECT).orEmpty())
        val r = try {
            Site(this).pedir("aparelho/mandar", d)
        } catch (e: IOException) {
            registro("compartilhar: o site não respondeu", e)
            return fim("Sem ligação com o site. Compartilhe de novo.")
        }
        when {
            r.status == 401 -> fim("Entre de novo no site, e compartilhe outra vez.", Intent(this, Principal::class.java))
            !r.certo -> fim(r.erro)
            r.corpo.optBoolean("avisos") -> fim("Mandado para o CorrerIA") // o aviso dele pergunta onde guardar
            else -> fim("", Intent(this, Principal::class.java).setAction(Principal.ABRIR).putExtra("lugar", "/correria/celular"))
        }
    }

    private fun fim(dizer: String, abrir: Intent? = null) = runOnUiThread {
        if (dizer.isNotEmpty()) Toast.makeText(this, dizer, Toast.LENGTH_LONG).show()
        abrir?.let { startActivity(it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
        finish()
    }
}

/** As fotos e os PDFs que esperam a Conversa abrir. */
object Compartilhados {
    private const val CABE = 25 * 1024 * 1024
    private fun pasta(ctx: Context) = File(ctx.cacheDir, "compartilhado")

    fun guardar(ctx: Context, l: List<Uri>): Boolean = try {
        pasta(ctx).deleteRecursively()
        pasta(ctx).mkdirs()
        for ((n, u) in l.take(6).withIndex()) {
            val tipo = ctx.contentResolver.getType(u).orEmpty()
            if (!tipo.startsWith("image/") && tipo != "application/pdf") continue
            val dados = (ctx.contentResolver.openInputStream(u) ?: throw IOException("não abriu")).use { de ->
                val cabe = ByteArrayOutputStream()
                val parte = ByteArray(64 * 1024)
                while (true) {
                    val veio = de.read(parte)
                    if (veio < 0) break
                    cabe.write(parte, 0, veio)
                    if (cabe.size() > CABE) throw IOException("grande demais")
                }
                cabe.toByteArray()
            }
            File(pasta(ctx), "$n.json").writeText(JSONObject().put("nome", nome(ctx, u) ?: "arquivo").put("tipo", tipo).put("dados", Base64.encodeToString(dados, Base64.NO_WRAP)).toString())
        }
        tem(ctx)
    } catch (e: Exception) { // o outro aplicativo pode ter tirado o arquivo, ou a permissão dele
        registro("compartilhar: o arquivo não abriu", e)
        false
    }

    private fun nome(ctx: Context, u: Uri) = ctx.contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null }

    fun tem(ctx: Context) = !pasta(ctx).list().isNullOrEmpty()

    /** Entrega uma vez só. */
    fun pegar(ctx: Context): JSONArray {
        val l = pasta(ctx).listFiles().orEmpty().sortedBy { it.name }.map { JSONObject(it.readText()) }
        pasta(ctx).deleteRecursively()
        return JSONArray(l)
    }
}

/** O toque num aviso que leva a uma página de fora, como o mapa: o aviso sai da tela e ela abre no navegador. */
class ParaFora : Activity() {
    override fun onCreate(guardado: Bundle?) {
        super.onCreate(guardado)
        getSystemService(NotificationManager::class.java).cancel(intent.getStringExtra("tag"), 1)
        runCatching { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(intent.getStringExtra("lugar"))).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
        finish()
    }
}
