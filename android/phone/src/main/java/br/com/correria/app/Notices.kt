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
 * manda a um navegador (site/app/lib/notices.js), e o que chega é aberto aqui (NoticeCipher.kt) e mostrado como o site/app/www/notices.js mostra.
 */
object Notices {
    private const val DISTRIBUTOR = "org.unifiedpush.android.distributor"
    private const val NORMAL = "avisos"
    private const val IMPORTANT = "importantes"
    private const val QUIET = "quietos"
    private const val TIMEOUT = 30_000L
    const val BLOCKED = "O Android está bloqueando os avisos. Segure o ícone do CorrerIA, abra as Informações do app, permita as notificações e ligue aqui."
    private const val NO_GOOGLE = "Este celular não tem os serviços do Google, e os avisos chegam por eles."
    private const val NOT_ENABLED = "Não consegui ligar os avisos. Confira a internet e tente de novo."

    private var enableCallback: ((String?) -> Unit)? = null // quem pediu para ligar e espera a resposta

    fun createChannels(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannels(
            listOf(
                NotificationChannel(NORMAL, "Avisos", NotificationManager.IMPORTANCE_DEFAULT),
                NotificationChannel(IMPORTANT, "Avisos importantes", NotificationManager.IMPORTANCE_HIGH),
                NotificationChannel(QUIET, "Avisos sem som", NotificationManager.IMPORTANCE_LOW),
            )
        )
    }

    fun areAllowed(ctx: Context): Boolean = ctx.getSystemService(NotificationManager::class.java).areNotificationsEnabled() &&
        (Build.VERSION.SDK_INT < 33 || ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED)

    // ---- ligar e desligar
    /** Pede um lugar de entrega ao serviço do Google e conta ao site. report(null): ligado; report(frase): o que houve. */
    fun enable(ctx: Context, siteKey: String, report: (String?) -> Unit) {
        val store = Store(ctx)
        if (store.publicKey.isEmpty()) saveKeys(store, NoticeCipher.newKeys())
        if (store.registration.isEmpty() || store.siteKey != siteKey) store.registration = UUID.randomUUID().toString()
        store.siteKey = siteKey
        enableCallback?.invoke(NOT_ENABLED)
        enableCallback = { error ->
            enableCallback = null
            report(error)
        }
        val current = enableCallback
        mainThread.postDelayed({ if (enableCallback === current) current?.invoke(NOT_ENABLED) }, TIMEOUT)
        val request = Intent("$DISTRIBUTOR.REGISTER").setPackage(ctx.packageName).putExtra("token", store.registration).putExtra("vapid", siteKey)
            .putExtra("pi", PendingIntent.getBroadcast(ctx, 0, Intent().setPackage(ctx.packageName), PendingIntent.FLAG_IMMUTABLE)) // prova de quem pede, antes do Android 14
        broadcast(ctx, request)
    }

    private fun broadcast(ctx: Context, i: Intent) {
        if (Build.VERSION.SDK_INT >= 34) ctx.sendBroadcast(i, null, BroadcastOptions.makeBasic().setShareIdentityEnabled(true).toBundle()) else ctx.sendBroadcast(i)
    }

    fun disable(ctx: Context) {
        val store = Store(ctx)
        val registration = store.registration
        store.noticesEnabled = false
        store.registration = ""
        store.endpoint = ""
        if (registration.isNotEmpty()) broadcast(ctx, Intent("$DISTRIBUTOR.UNREGISTER").setPackage(ctx.packageName).putExtra("token", registration))
    }

    /** O site abriu: quem já recebia aqui continua recebendo, também depois de entrar de novo. */
    fun recheck(ctx: Context, siteKey: String) {
        val store = Store(ctx)
        if (!store.noticesEnabled || !areAllowed(ctx)) return
        if (store.endpoint.isEmpty() || store.siteKey != siteKey) return enable(ctx, siteKey) { it?.let(::logWarning) }
        ioExecutor.execute {
            val r = runCatching { Site(ctx).request("avisos/ligar", JSONObject().put("assinatura", subscription(store)).put("deNovo", true)) }.getOrNull()
            if (r != null && r.isOk && !r.body.optBoolean("ligado", true)) disable(ctx) // entrou outra pessoa, que não ligou os avisos aqui
        }
    }

    private fun subscription(store: Store) = JSONObject().put("endpoint", store.endpoint).put("keys", JSONObject().put("p256dh", store.publicKey).put("auth", store.secret))

    private fun saveKeys(store: Store, keys: NoticeKeys) {
        store.publicKey = NoticeCipher.toBase64(keys.publicKey)
        store.privateKey = NoticeCipher.toBase64(keys.privateKey)
        store.secret = NoticeCipher.toBase64(keys.secret)
    }

    /** O serviço do Google disse para onde mandar: na hora de ligar, ou depois, quando ele troca o lugar. */
    internal fun onEndpoint(ctx: Context, endpoint: String, done: () -> Unit) {
        val store = Store(ctx)
        if (!store.noticesEnabled && enableCallback == null) return done() // desligado enquanto o Google respondia
        store.endpoint = endpoint
        ioExecutor.execute {
            val error = try {
                Site(ctx).request("avisos/ligar", JSONObject().put("assinatura", subscription(store))).let { if (it.isOk) null else it.error }
            } catch (e: IOException) {
                logWarning("avisos: o site não respondeu", e)
                NOT_ENABLED
            }
            if (error == null) store.noticesEnabled = true
            mainThread.post { enableCallback?.invoke(error) }
            done()
        }
    }

    internal fun onFailure(reason: String) {
        logWarning("avisos: o registro não deu: $reason")
        enableCallback?.invoke(if (reason == "ACTION_REQUIRED") NO_GOOGLE else NOT_ENABLED)
    }

    // ---- mostrar
    /** O que chegou, ainda cifrado. */
    internal fun onMessage(ctx: Context, body: ByteArray) {
        val store = Store(ctx)
        try {
            show(ctx, JSONObject(NoticeCipher.decrypt(body, NoticeKeys(NoticeCipher.fromBase64(store.publicKey), NoticeCipher.fromBase64(store.privateKey), NoticeCipher.fromBase64(store.secret))).decodeToString()))
        } catch (e: Exception) {
            logWarning("avisos: um aviso não abriu", e)
        }
    }

    fun show(ctx: Context, d: JSONObject) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        if (d.has("tira")) return nm.cancel(d.getString("tira"), 1)
        val tag = d.optString("tag").ifEmpty { UUID.randomUUID().toString() }
        d.put("tag", tag)
        val channel = if (d.optBoolean("quieto")) QUIET else if (d.optBoolean("alto")) IMPORTANT else NORMAL
        val text = d.optString("texto")
        val builder = Notification.Builder(ctx, channel).setSmallIcon(R.drawable.ic_notice).setColor(ctx.getColor(R.color.brand)).setContentTitle(d.optString("titulo").ifEmpty { "CorrerIA" })
            .setContentText(text).setStyle(Notification.BigTextStyle().bigText(text)).setShowWhen(true).setAutoCancel(true)
            .setOngoing(d.optBoolean("fica")).setOnlyAlertOnce(d.optBoolean("umaVez")).setContentIntent(openIntent(ctx, tag, "", d.optString("abre")))
        val actions = d.optJSONArray("acoes") ?: JSONArray()
        for (n in 0 until actions.length()) {
            val action = actions.getJSONObject(n)
            val tap = if (action.optString("abre").isNotEmpty()) openIntent(ctx, tag, "$n", action.getString("abre")) else {
                val intent = Intent(ctx, BotaoTocado::class.java).setData(Uri.fromParts("botao", tag, "$n")).putExtra("aviso", d.toString()).putExtra("qual", n)
                PendingIntent.getBroadcast(ctx, 0, intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            }
            builder.addAction(Notification.Action.Builder(null as Icon?, action.optString("nome"), tap).setAuthenticationRequired(action.optBoolean("confere")).build())
        }
        nm.notify(tag, 1, builder.build())
    }

    /** O toque: um lugar do site abre no aplicativo; uma página de fora, no navegador. */
    private fun openIntent(ctx: Context, tag: String, button: String, place: String): PendingIntent {
        val intent = Intent(ctx, if (SiteAddress.originOf(place) != null) OutsideLinkActivity::class.java else MainActivity::class.java).setAction(MainActivity.OPEN)
            .putExtra("lugar", place.ifEmpty { "/correria" }).putExtra("tag", tag).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        // o número separa um aviso do outro e cada botão dele
        return PendingIntent.getActivity(ctx, "$tag $button".hashCode(), intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    }

    /** A pessoa tocou num botão que responde ao app. Sem resposta do site, o aviso volta e diz. */
    internal fun onButtonTapped(ctx: Context, d: JSONObject, which: Int, done: () -> Unit) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.cancel(d.getString("tag"), 1)
        ioExecutor.execute {
            val r = runCatching { Site(ctx).request("avisos/tocou", JSONObject().put("acao", d.getJSONArray("acoes").getJSONObject(which).getString("acao")).put("tag", d.getString("tag"))) }.getOrNull()
            if (r == null) askHomeNetwork(ctx)
            if (r == null || !r.isOk) {
                val signedOut = r?.status == 401
                val retry = JSONObject(d.toString()).put("titulo", "A resposta não foi").put("texto", "${if (signedOut) "Entre de novo no site." else "Sem ligação com o site."} ${d.optString("texto")}".trim())
                if (signedOut) retry.put("acoes", JSONArray())
                show(ctx, retry)
            }
            done()
        }
    }

    /** A sessão acabou sem a pessoa sair, e os apps ficaram sem o que ela escolheu: um aviso só. */
    fun askSignIn(ctx: Context) {
        val store = Store(ctx)
        if (store.askedSignIn || store.signedOut) return
        store.askedSignIn = true
        show(ctx, JSONObject().put("tag", "entrar").put("titulo", "Entre de novo no site").put("texto", "Os módulos pararam de receber o que você escolheu deste celular.").put("abre", "/correria"))
    }

    /** Com o aplicativo fechado, o Android não pergunta nada à pessoa: um aviso só, e o toque abre a tela que pede a permissão. Quem chama não é a tela. */
    fun askHomeNetwork(ctx: Context) {
        val store = Store(ctx)
        if (store.askedHomeNetwork || !HomeNetwork.isBlocked(ctx, store.address)) return
        store.askedHomeNetwork = true
        show(ctx, JSONObject().put("tag", "rede").put("titulo", "O Android pede uma permissão").put("texto", "O seu site está na rede da casa. Toque aqui e permita os Dispositivos por perto.").put("abre", "/correria"))
    }

    fun onSignedIn(ctx: Context) {
        val store = Store(ctx)
        store.signedOut = false
        if (HomeNetwork.isOpen(ctx)) store.askedHomeNetwork = false
        if (!store.askedSignIn) return
        store.askedSignIn = false
        ctx.getSystemService(NotificationManager::class.java).cancel("entrar", 1)
    }
}

/** O que o distribuidor diz: o lugar de entrega, o que não deu e cada aviso. O nome da classe já está registrado no Android: não muda. */
class AvisoChegou : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        if (i.getStringExtra("token") != Store(ctx).registration) return // de um registro de antes
        when (i.action?.substringAfterLast('.')) {
            "NEW_ENDPOINT" -> i.getStringExtra("endpoint")?.let { endpoint ->
                val pending = goAsync()
                Notices.onEndpoint(ctx, endpoint) { pending.finish() }
            }
            "REGISTRATION_FAILED" -> Notices.onFailure(i.getStringExtra("reason").orEmpty())
            "UNREGISTERED" -> Store(ctx).endpoint = "" // o Google desfez o registro: ao abrir o site, ele é refeito
            "MESSAGE" -> i.getByteArrayExtra("bytesMessage")?.let { Notices.onMessage(ctx, it) }
        }
    }
}

/** O botão de um aviso que está na tela guarda o nome da classe: não muda. */
class BotaoTocado : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        val pending = goAsync()
        Notices.onButtonTapped(ctx, JSONObject(i.getStringExtra("aviso").orEmpty()), i.getIntExtra("qual", 0)) { pending.finish() }
    }
}
