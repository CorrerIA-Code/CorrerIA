package br.com.correria.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.AlarmManager
import android.app.AppOpsManager
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.BroadcastReceiver
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import android.location.LocationRequest
import android.os.BatteryManager
import android.os.Build
import android.os.Process
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.util.UUID

/** O que os apps podem usar deste celular. Tudo nasce desligado, e só vai ao site o que a pessoa liga (Contar.kt). O id é o do site/app/lib/aparelho.js. */
enum class Item(val id: String, val nome: String, val frase: String, val icone: Int) {
    POSICAO("posicao", "Localização", "A casa sabe quando você sai e quando chega.", R.drawable.ic_lugar),
    BATERIA("bateria", "Bateria", "O CorrerIA mostra a bateria deste celular e avisa à noite quando ela está acabando.", R.drawable.ic_bateria),
    DESPERTADOR("despertador", "Despertador", "O CorrerIA confere à noite se o despertador de amanhã está ligado.", R.drawable.ic_despertador),
    SAUDE("saude", "Peso, pressão e febre", "O CronologIA guarda as medidas que chegam ao Conexão Saúde.", R.drawable.ic_saude),
    COMPRAS("compras", "Compras do cartão", "O GerencIA anota a compra quando chega o aviso do banco. Você marca quais bancos.", R.drawable.ic_cartao),
    APPS("apps", "Aplicativos usados", "O InventarIA acha novidades dos aplicativos que você usa.", R.drawable.ic_apps),
}

object Celular {
    private const val POR_VEZ = 8 // avisos do banco num pedido: o site aceita até 16 KB
    private const val USOS_POR_VEZ = 60
    private const val MAX_COMPRAS = 60
    private var ultimaPosicao: Location? = null // só na memória

    fun ligados(ctx: Context): Set<Item> = Guarda(ctx).conta.let { c -> Item.entries.filter { it.id in c }.toSet() }

    fun ligar(ctx: Context, item: Item) {
        val g = Guarda(ctx)
        if (item == Item.APPS) g.ultimoApp = System.currentTimeMillis()
        if (item == Item.COMPRAS) g.ultimaCompra = System.currentTimeMillis()
        g.conta += item.id
        if (item == Item.POSICAO) acompanhar(ctx)
        Envio.agora(ctx)
    }

    fun desligar(ctx: Context, item: Item) {
        val g = Guarda(ctx)
        g.conta -= item.id
        if (item == Item.COMPRAS) g.compras = ""
        if (item == Item.POSICAO) {
            ultimaPosicao = null
            acompanhar(ctx)
        }
        Envio.agora(ctx)
    }

    @Suppress("DEPRECATION") // o unsafeCheckOpNoThrow vale em todos os Androids daqui
    /** O Android deixa? Uma permissão pode ser tirada a qualquer hora, nas configurações dele. */
    fun pode(ctx: Context, item: Item): Boolean = when (item) {
        Item.POSICAO -> tem(ctx, Manifest.permission.ACCESS_COARSE_LOCATION)
        Item.BATERIA, Item.DESPERTADOR -> true
        Item.SAUDE -> Build.VERSION.SDK_INT >= 34 && Saude.MEDIDAS.any { tem(ctx, it) }
        Item.COMPRAS -> ctx.getSystemService(NotificationManager::class.java).isNotificationListenerAccessGranted(ComponentName(ctx, Bancos::class.java))
        Item.APPS -> ctx.getSystemService(AppOpsManager::class.java).unsafeCheckOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), ctx.packageName) == AppOpsManager.MODE_ALLOWED
    }

    /** O aplicativo do Home Assistant também está neste celular: o que os dois contam (ou avisam) pode vir em dobro. */
    fun temAppDoHA(ctx: Context) = listOf("io.homeassistant.companion.android", "io.homeassistant.companion.android.minimal").any { p -> runCatching { ctx.packageManager.getApplicationInfo(p, 0).enabled }.getOrDefault(false) }

    fun tem(ctx: Context, permissao: String) = ctx.checkSelfPermission(permissao) == PackageManager.PERMISSION_GRANTED

    // ---- a localização
    /** O Android avisa quando o celular muda de lugar, mesmo com o aplicativo fechado (poucas vezes por hora, para a bateria durar). */
    @SuppressLint("MissingPermission")
    fun acompanhar(ctx: Context) {
        val lm = ctx.getSystemService(LocationManager::class.java)
        val aviso = PendingIntent.getBroadcast(ctx, 0, Intent(ctx, LugarMudou::class.java), PendingIntent.FLAG_MUTABLE or PendingIntent.FLAG_UPDATE_CURRENT) // o Android põe a posição dentro dele
        lm.removeUpdates(aviso)
        if (Item.POSICAO !in ligados(ctx) || !pode(ctx, Item.POSICAO) || Guarda(ctx).baseHA) return
        val de = listOf(LocationManager.FUSED_PROVIDER, LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER).firstOrNull { lm.hasProvider(it) } ?: return
        val pedido = LocationRequest.Builder(5 * 60_000L).setMinUpdateIntervalMillis(60_000L).setMinUpdateDistanceMeters(50f).setQuality(LocationRequest.QUALITY_BALANCED_POWER_ACCURACY).build()
        lm.requestLocationUpdates(de, pedido, aviso)
    }

    fun posicao(ctx: Context, l: Location) {
        if (l.time > (ultimaPosicao?.time ?: 0)) ultimaPosicao = l
        Envio.agora(ctx)
    }

    @SuppressLint("MissingPermission")
    private fun posicaoDeAgora(ctx: Context): Location? {
        val lm = ctx.getSystemService(LocationManager::class.java)
        val achadas = runCatching { lm.getProviders(true).mapNotNull { lm.getLastKnownLocation(it) } }.getOrDefault(emptyList())
        return (achadas + listOfNotNull(ultimaPosicao)).maxByOrNull { it.time }
    }

    // ---- o aviso do banco
    /** Um aviso de um banco marcado: fica guardado até o site receber. */
    @Synchronized
    fun compra(ctx: Context, pacote: String, titulo: String, texto: String, quando: Long) {
        val g = Guarda(ctx)
        val em = maxOf(quando, g.ultimaCompra + 1) // a hora só cresce: o site não anota duas vezes o que for mandado de novo
        g.ultimaCompra = em
        val l = lista(g.compras)
        l.put(JSONObject().put("pacote", pacote).put("titulo", titulo.take(200)).put("texto", texto.take(600)).put("em", em))
        while (l.length() > MAX_COMPRAS) l.remove(0)
        g.compras = l.toString()
        Envio.agora(ctx)
    }

    @Synchronized
    private fun compraFoi(g: Guarda, ate: Long) {
        val l = lista(g.compras)
        while (l.length() > 0 && l.getJSONObject(0).getLong("em") <= ate) l.remove(0)
        g.compras = if (l.length() > 0) l.toString() else ""
    }

    private fun lista(t: String) = runCatching { JSONArray(t) }.getOrDefault(JSONArray())

    // ---- o que se manda
    private fun bateria(ctx: Context): JSONObject? {
        val i = ctx.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED)) ?: return null
        val nivel = i.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        val de = i.getIntExtra(BatteryManager.EXTRA_SCALE, 100)
        if (nivel < 0 || de <= 0) return null
        val estado = when (i.getIntExtra(BatteryManager.EXTRA_STATUS, 0)) {
            BatteryManager.BATTERY_STATUS_CHARGING -> "charging"
            BatteryManager.BATTERY_STATUS_FULL -> "full"
            BatteryManager.BATTERY_STATUS_NOT_CHARGING -> "not_charging"
            else -> "discharging"
        }
        return JSONObject().put("nivel", nivel * 100 / de).put("estado", estado)
    }

    private fun despertador(ctx: Context): JSONObject {
        val a = ctx.getSystemService(AlarmManager::class.java).nextAlarmClock ?: return JSONObject()
        return JSONObject().put("em", a.triggerTime).put("app", a.showIntent?.creatorPackage.orEmpty())
    }

    /** Os aplicativos abertos desde a última vez, um por linha, sem repetir o que continuou na tela. */
    private fun apps(ctx: Context, desde: Long): List<JSONObject> {
        val e = ctx.getSystemService(UsageStatsManager::class.java).queryEvents(desde + 1, System.currentTimeMillis())
        val l = mutableListOf<JSONObject>()
        val um = UsageEvents.Event()
        while (e.hasNextEvent()) {
            e.getNextEvent(um)
            if (um.eventType != UsageEvents.Event.ACTIVITY_RESUMED || um.packageName == l.lastOrNull()?.getString("pacote")) continue
            l += JSONObject().put("pacote", um.packageName).put("nome", nomeDo(ctx, um.packageName)).put("em", um.timeStamp)
        }
        return l
    }

    fun nomeDo(ctx: Context, pacote: String): String = ctx.packageManager.let { pm -> runCatching { pm.getApplicationInfo(pacote, 0).loadLabel(pm).toString() }.getOrDefault("") }

    /** Manda tudo o que está ligado. false: não deu, e vale tentar de novo. */
    fun mandar(ctx: Context): Boolean {
        val g = Guarda(ctx)
        if (g.endereco.isEmpty() || g.saiu) return true
        if (g.marca.isEmpty()) g.marca = UUID.randomUUID().toString()
        for (vez in 0 until 10) {
            val conta = ligados(ctx).filter { pode(ctx, it) && !(it == Item.POSICAO && g.baseHA) }
            if (conta.isEmpty() && !g.contou) return true
            val d = JSONObject().put("marca", g.marca).put("conta", JSONArray(conta.map { it.id }))
            if (vez == 0) {
                if (Item.BATERIA in conta) d.put("bateria", bateria(ctx))
                if (Item.DESPERTADOR in conta) d.put("despertador", despertador(ctx))
                if (Item.POSICAO in conta) posicaoDeAgora(ctx)?.let { d.put("posicao", JSONObject().put("lat", it.latitude).put("lon", it.longitude).put("precisao", if (it.hasAccuracy()) it.accuracy.toDouble() else 0.0).put("em", it.time)) }
                if (Item.SAUDE in conta && Build.VERSION.SDK_INT >= 34) d.put("saude", Saude.ler(ctx))
            }
            val compras = if (Item.COMPRAS in conta) lista(g.compras).let { l -> (0 until minOf(l.length(), POR_VEZ)).map(l::getJSONObject) } else emptyList()
            val usos = if (Item.APPS in conta) apps(ctx, g.ultimoApp).take(USOS_POR_VEZ) else emptyList()
            d.put("avisos", JSONArray(compras)).put("apps", JSONArray(usos))
            val r = try {
                Site(ctx).pedir("aparelho", d)
            } catch (e: IOException) {
                registro("celular: o site não respondeu", e)
                return false
            }
            if (r.status == 401) {
                Avisos.entrarDeNovo(ctx)
                return true
            }
            if (!r.certo) {
                registro("celular: o site recusou (${r.status})")
                return r.status < 500
            }
            g.contou = conta.isNotEmpty()
            compras.lastOrNull()?.let { compraFoi(g, it.getLong("em")) }
            usos.lastOrNull()?.let { g.ultimoApp = it.getLong("em") }
            if (compras.size < POR_VEZ && usos.size < USOS_POR_VEZ) return true
        }
        return true
    }
}

class LugarMudou : BroadcastReceiver() {
    @Suppress("DEPRECATION")
    override fun onReceive(ctx: Context, i: Intent) {
        i.getParcelableExtra<Location>(LocationManager.KEY_LOCATION_CHANGED)?.let { Celular.posicao(ctx, it) }
    }
}

/** O despertador mudou, o celular ligou de novo ou o aplicativo foi atualizado. */
class Mudou : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        if (i.action != AlarmManager.ACTION_NEXT_ALARM_CLOCK_CHANGED) Celular.acompanhar(ctx)
        if (Celular.ligados(ctx).isNotEmpty()) Envio.agora(ctx)
    }
}
