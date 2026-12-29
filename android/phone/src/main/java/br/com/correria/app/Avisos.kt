package br.com.correria.app

import android.Manifest
import android.app.BroadcastOptions
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.drawable.Icon
import android.net.Uri
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.util.UUID

/**
 * Os avisos do site neste celular, com o aplicativo fechado. Quem entrega é o serviço de avisos do Google que já está no celular (o mesmo do
 * Chrome), pelo distribuidor do UnifiedPush embutido aqui: sem conta, sem projeto no Google e sem nada ligado o tempo todo. O site manda como
 * manda a um navegador (site/app/lib/notices.js), e o que chega é aberto aqui (Cifra.kt) e mostrado como o site/app/www/notices.js mostra.
 */
object Avisos {
    private const val DISTRIBUIDOR = "org.unifiedpush.android.distributor"
    private const val NORMAIS = "avisos"
    private const val ALTOS = "importantes"
    private const val QUIETOS = "quietos"
    private const val ESPERA = 30_000L
    const val BLOQUEADO = "O Android está bloqueando os avisos. Segure o ícone do CorrerIA, abra as Informações do app, permita as notificações e ligue aqui."
    private const val SEM_GOOGLE = "Este celular não tem os serviços do Google, e os avisos chegam por eles."
    private const val NAO_LIGOU = "Não consegui ligar os avisos. Confira a internet e tente de novo."

    private var pronto: ((String?) -> Unit)? = null // quem pediu para ligar e espera a resposta

    fun canais(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannels(
            listOf(
                NotificationChannel(NORMAIS, "Avisos", NotificationManager.IMPORTANCE_DEFAULT),
                NotificationChannel(ALTOS, "Avisos importantes", NotificationManager.IMPORTANCE_HIGH),
                NotificationChannel(QUIETOS, "Avisos sem som", NotificationManager.IMPORTANCE_LOW),
            )
        )
    }

    fun permitidos(ctx: Context): Boolean = ctx.getSystemService(NotificationManager::class.java).areNotificationsEnabled() &&
        (Build.VERSION.SDK_INT < 33 || ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED)

    // ---- ligar e desligar
    /** Pede um lugar de entrega ao serviço do Google e conta ao site. diz(null): ligado; diz(frase): o que houve. */
    fun ligar(ctx: Context, chaveDoSite: String, diz: (String?) -> Unit) {
        val g = Guarda(ctx)
        if (g.publica.isEmpty()) guardar(g, Cifra.novas())
        if (g.registro.isEmpty() || g.chaveDoSite != chaveDoSite) g.registro = UUID.randomUUID().toString()
        g.chaveDoSite = chaveDoSite
        pronto?.invoke(NAO_LIGOU)
        pronto = { erro ->
            pronto = null
            diz(erro)
        }
        val esta = pronto
        naTela.postDelayed({ if (pronto === esta) esta?.invoke(NAO_LIGOU) }, ESPERA)
        val pedido = Intent("$DISTRIBUIDOR.REGISTER").setPackage(ctx.packageName).putExtra("token", g.registro).putExtra("vapid", chaveDoSite)
            .putExtra("pi", PendingIntent.getBroadcast(ctx, 0, Intent().setPackage(ctx.packageName), PendingIntent.FLAG_IMMUTABLE)) // prova de quem pede, antes do Android 14
        mandar(ctx, pedido)
    }

    private fun mandar(ctx: Context, i: Intent) {
        if (Build.VERSION.SDK_INT >= 34) ctx.sendBroadcast(i, null, BroadcastOptions.makeBasic().setShareIdentityEnabled(true).toBundle()) else ctx.sendBroadcast(i)
    }

    fun desligar(ctx: Context) {
        val g = Guarda(ctx)
        val registro = g.registro
        g.avisos = false
        g.registro = ""
        g.entrega = ""
        if (registro.isNotEmpty()) mandar(ctx, Intent("$DISTRIBUIDOR.UNREGISTER").setPackage(ctx.packageName).putExtra("token", registro))
    }

    /** O site abriu: quem já recebia aqui continua recebendo, também depois de entrar de novo. */
    fun conferir(ctx: Context, chaveDoSite: String) {
        val g = Guarda(ctx)
        if (!g.avisos || !permitidos(ctx)) return
        if (g.entrega.isEmpty() || g.chaveDoSite != chaveDoSite) return ligar(ctx, chaveDoSite) { it?.let(::registro) }
        rede.execute {
            val r = runCatching { Site(ctx).pedir("avisos/ligar", JSONObject().put("assinatura", assinatura(g)).put("deNovo", true)) }.getOrNull()
            if (r != null && r.certo && !r.corpo.optBoolean("ligado", true)) desligar(ctx) // entrou outra pessoa, que não ligou os avisos aqui
        }
    }

    private fun assinatura(g: Guarda) = JSONObject().put("endpoint", g.entrega).put("keys", JSONObject().put("p256dh", g.publica).put("auth", g.segredo))

    private fun guardar(g: Guarda, c: Chaves) {
        g.publica = Cifra.b64(c.publica)
        g.privada = Cifra.b64(c.privada)
        g.segredo = Cifra.b64(c.segredo)
    }

    /** O serviço do Google disse para onde mandar: na hora de ligar, ou depois, quando ele troca o lugar. */
    internal fun entrega(ctx: Context, onde: String, fim: () -> Unit) {
        val g = Guarda(ctx)
        if (!g.avisos && pronto == null) return fim() // desligado enquanto o Google respondia
        g.entrega = onde
        rede.execute {
            val erro = try {
                Site(ctx).pedir("avisos/ligar", JSONObject().put("assinatura", assinatura(g))).let { if (it.certo) null else it.erro }
            } catch (e: IOException) {
                registro("avisos: o site não respondeu", e)
                NAO_LIGOU
            }
            if (erro == null) g.avisos = true
            naTela.post { pronto?.invoke(erro) }
            fim()
        }
    }

    internal fun naoDeu(porQue: String) {
        registro("avisos: o registro não deu: $porQue")
        pronto?.invoke(if (porQue == "ACTION_REQUIRED") SEM_GOOGLE else NAO_LIGOU)
    }

    // ---- mostrar
    /** O que chegou, ainda cifrado. */
    internal fun chegou(ctx: Context, corpo: ByteArray) {
        val g = Guarda(ctx)
        try {
            mostrar(ctx, JSONObject(Cifra.abrir(corpo, Chaves(Cifra.deB64(g.publica), Cifra.deB64(g.privada), Cifra.deB64(g.segredo))).decodeToString()))
        } catch (e: Exception) {
            registro("avisos: um aviso não abriu", e)
        }
    }

    fun mostrar(ctx: Context, d: JSONObject) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        if (d.has("tira")) return nm.cancel(d.getString("tira"), 1)
        val tag = d.optString("tag").ifEmpty { UUID.randomUUID().toString() }
        d.put("tag", tag)
        val canal = if (d.optBoolean("quieto")) QUIETOS else if (d.optBoolean("alto")) ALTOS else NORMAIS
        val texto = d.optString("texto")
        val b = Notification.Builder(ctx, canal).setSmallIcon(R.drawable.ic_aviso).setColor(ctx.getColor(R.color.marca)).setContentTitle(d.optString("titulo").ifEmpty { "CorrerIA" })
            .setContentText(texto).setStyle(Notification.BigTextStyle().bigText(texto)).setShowWhen(true).setAutoCancel(true)
            .setOngoing(d.optBoolean("fica")).setOnlyAlertOnce(d.optBoolean("umaVez")).setContentIntent(abre(ctx, tag, "", d.optString("abre")))
        val acoes = d.optJSONArray("acoes") ?: JSONArray()
        for (n in 0 until acoes.length()) {
            val a = acoes.getJSONObject(n)
            val toque = if (a.optString("abre").isNotEmpty()) abre(ctx, tag, "$n", a.getString("abre")) else {
                val i = Intent(ctx, BotaoTocado::class.java).setData(Uri.fromParts("botao", tag, "$n")).putExtra("aviso", d.toString()).putExtra("qual", n)
                PendingIntent.getBroadcast(ctx, 0, i, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            }
            b.addAction(Notification.Action.Builder(null as Icon?, a.optString("nome"), toque).setAuthenticationRequired(a.optBoolean("confere")).build())
        }
        nm.notify(tag, 1, b.build())
    }

    /** O toque: um lugar do site abre no aplicativo; uma página de fora, no navegador. */
    private fun abre(ctx: Context, tag: String, botao: String, lugar: String): PendingIntent {
        val i = Intent(ctx, if (Endereco.origem(lugar) != null) ParaFora::class.java else Principal::class.java).setAction(Principal.ABRIR)
            .putExtra("lugar", lugar.ifEmpty { "/correria" }).putExtra("tag", tag).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        // o número separa um aviso do outro e cada botão dele
        return PendingIntent.getActivity(ctx, "$tag $botao".hashCode(), i, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    }

    /** A pessoa tocou num botão que responde ao app. Sem resposta do site, o aviso volta e diz. */
    internal fun tocou(ctx: Context, d: JSONObject, qual: Int, fim: () -> Unit) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.cancel(d.getString("tag"), 1)
        rede.execute {
            val r = runCatching { Site(ctx).pedir("avisos/tocou", JSONObject().put("acao", d.getJSONArray("acoes").getJSONObject(qual).getString("acao")).put("tag", d.getString("tag"))) }.getOrNull()
            if (r == null || !r.certo) {
                val semSessao = r?.status == 401
                val volta = JSONObject(d.toString()).put("titulo", "A resposta não foi").put("texto", "${if (semSessao) "Entre de novo no site." else "Sem ligação com o site."} ${d.optString("texto")}".trim())
                if (semSessao) volta.put("acoes", JSONArray())
                mostrar(ctx, volta)
            }
            fim()
        }
    }

    /** A sessão acabou sem a pessoa sair, e os apps ficaram sem o que ela escolheu: um aviso só. */
    fun entrarDeNovo(ctx: Context) {
        val g = Guarda(ctx)
        if (g.pediuEntrar || g.saiu) return
        g.pediuEntrar = true
        mostrar(ctx, JSONObject().put("tag", "entrar").put("titulo", "Entre de novo no site").put("texto", "Os módulos pararam de receber o que você escolheu deste celular.").put("abre", "/correria"))
    }

    fun entrou(ctx: Context) {
        val g = Guarda(ctx)
        g.saiu = false
        if (!g.pediuEntrar) return
        g.pediuEntrar = false
        ctx.getSystemService(NotificationManager::class.java).cancel("entrar", 1)
    }
}

/** O que o distribuidor diz: o lugar de entrega, o que não deu e cada aviso. */
class AvisoChegou : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        if (i.getStringExtra("token") != Guarda(ctx).registro) return // de um registro de antes
        when (i.action?.substringAfterLast('.')) {
            "NEW_ENDPOINT" -> i.getStringExtra("endpoint")?.let { onde ->
                val espera = goAsync()
                Avisos.entrega(ctx, onde) { espera.finish() }
            }
            "REGISTRATION_FAILED" -> Avisos.naoDeu(i.getStringExtra("reason").orEmpty())
            "UNREGISTERED" -> Guarda(ctx).entrega = "" // o Google desfez o registro: ao abrir o site, ele é refeito
            "MESSAGE" -> i.getByteArrayExtra("bytesMessage")?.let { Avisos.chegou(ctx, it) }
        }
    }
}

class BotaoTocado : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        val espera = goAsync()
        Avisos.tocou(ctx, JSONObject(i.getStringExtra("aviso").orEmpty()), i.getIntExtra("qual", 0)) { espera.finish() }
    }
}
