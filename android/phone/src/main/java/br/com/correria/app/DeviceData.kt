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

/** O que os apps podem usar deste celular. Tudo nasce desligado, e só vai ao site o que a pessoa liga (DeviceDataActivity.kt). O id é o do site/app/lib/device.js. */
enum class Item(val id: String, val label: String, val description: String, val icon: Int) {
    LOCATION("posicao", "Localização", "A casa sabe quando você sai e quando chega.", R.drawable.ic_place),
    BATTERY("bateria", "Bateria", "O CorrerIA mostra a bateria deste celular e avisa à noite quando ela está acabando.", R.drawable.ic_battery),
    ALARM("despertador", "Despertador", "O CorrerIA confere à noite se o despertador de amanhã está ligado.", R.drawable.ic_alarm),
    HEALTH("saude", "Peso, pressão e febre", "O CronologIA guarda as medidas que chegam ao Conexão Saúde.", R.drawable.ic_health),
    PURCHASES("compras", "Compras do cartão", "O GerencIA anota a compra quando chega o aviso do banco. Você marca quais bancos.", R.drawable.ic_card),
    APPS("apps", "Aplicativos usados", "O InventarIA acha novidades dos aplicativos que você usa.", R.drawable.ic_apps),
}

object DeviceData {
    private const val PURCHASES_PER_SEND = 8 // avisos do banco num pedido: o site aceita até 16 KB
    private const val USES_PER_SEND = 60
    private const val MAX_PURCHASES = 5_000 // só um defeito chega lá: as compras esperam a internet até o site receber
    private var lastLocation: Location? = null // só na memória

    fun enabled(ctx: Context): Set<Item> = Store(ctx).reported.let { c -> Item.entries.filter { it.id in c }.toSet() }

    fun enable(ctx: Context, item: Item) {
        val store = Store(ctx)
        if (item == Item.APPS) store.lastAppUse = System.currentTimeMillis()
        if (item == Item.PURCHASES) store.lastPurchase = System.currentTimeMillis()
        store.reported += item.id
        if (item == Item.LOCATION) trackLocation(ctx)
        Envio.sendNow(ctx)
    }

    fun disable(ctx: Context, item: Item) {
        val store = Store(ctx)
        store.reported -= item.id
        if (item == Item.PURCHASES) store.purchases = ""
        if (item == Item.LOCATION) {
            lastLocation = null
            trackLocation(ctx)
        }
        Envio.sendNow(ctx)
    }

    @Suppress("DEPRECATION") // o unsafeCheckOpNoThrow vale em todos os Androids daqui
    /** O Android deixa? Uma permissão pode ser tirada a qualquer hora, nas configurações dele. */
    fun isAllowed(ctx: Context, item: Item): Boolean = when (item) {
        Item.LOCATION -> hasPermission(ctx, Manifest.permission.ACCESS_COARSE_LOCATION)
        Item.BATTERY, Item.ALARM -> true
        Item.HEALTH -> Build.VERSION.SDK_INT >= 34 && HealthData.READ_PERMISSIONS.any { hasPermission(ctx, it) }
        Item.PURCHASES -> ctx.getSystemService(NotificationManager::class.java).isNotificationListenerAccessGranted(ComponentName(ctx, Bancos::class.java))
        Item.APPS -> ctx.getSystemService(AppOpsManager::class.java).unsafeCheckOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), ctx.packageName) == AppOpsManager.MODE_ALLOWED
    }

    /** O aplicativo do Home Assistant também está neste celular: o que os dois contam (ou avisam) pode vir em dobro. */
    fun hasHomeAssistantApp(ctx: Context) = listOf("io.homeassistant.companion.android", "io.homeassistant.companion.android.minimal").any { p -> runCatching { ctx.packageManager.getApplicationInfo(p, 0).enabled }.getOrDefault(false) }

    fun hasPermission(ctx: Context, permission: String) = ctx.checkSelfPermission(permission) == PackageManager.PERMISSION_GRANTED

    // ---- a localização
    /** O Android avisa quando o celular muda de lugar, mesmo com o aplicativo fechado (poucas vezes por hora, para a bateria durar). */
    @SuppressLint("MissingPermission")
    fun trackLocation(ctx: Context) {
        val lm = ctx.getSystemService(LocationManager::class.java)
        val pending = PendingIntent.getBroadcast(ctx, 0, Intent(ctx, LugarMudou::class.java), PendingIntent.FLAG_MUTABLE or PendingIntent.FLAG_UPDATE_CURRENT) // o Android põe a posição dentro dele
        lm.removeUpdates(pending)
        if (Item.LOCATION !in enabled(ctx) || !isAllowed(ctx, Item.LOCATION) || Store(ctx).baseInHomeAssistant) return
        val provider = listOf(LocationManager.FUSED_PROVIDER, LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER).firstOrNull { lm.hasProvider(it) } ?: return
        val request = LocationRequest.Builder(5 * 60_000L).setMinUpdateIntervalMillis(60_000L).setMinUpdateDistanceMeters(50f).setQuality(LocationRequest.QUALITY_BALANCED_POWER_ACCURACY).build()
        lm.requestLocationUpdates(provider, request, pending)
    }

    fun onLocation(ctx: Context, location: Location) {
        if (location.time > (lastLocation?.time ?: 0)) lastLocation = location
        Envio.sendNow(ctx)
    }

    @SuppressLint("MissingPermission")
    private fun currentLocation(ctx: Context): Location? {
        val lm = ctx.getSystemService(LocationManager::class.java)
        val found = runCatching { lm.getProviders(true).mapNotNull { lm.getLastKnownLocation(it) } }.getOrDefault(emptyList())
        return (found + listOfNotNull(lastLocation)).maxByOrNull { it.time }
    }

    // ---- o aviso do banco
    /** Um aviso de um banco marcado: fica guardado até o site receber. */
    @Synchronized
    fun addPurchase(ctx: Context, packageName: String, title: String, text: String, postedAt: Long) {
        val store = Store(ctx)
        val at = maxOf(postedAt, store.lastPurchase + 1) // a hora só cresce: o site não anota duas vezes o que for mandado de novo
        store.lastPurchase = at
        val list = parseList(store.purchases)
        list.put(JSONObject().put("pacote", packageName).put("titulo", title.take(200)).put("texto", text.take(600)).put("em", at))
        while (list.length() > MAX_PURCHASES) list.remove(0)
        store.purchases = list.toString()
        Envio.sendNow(ctx)
    }

    @Synchronized
    private fun removeSent(store: Store, until: Long) {
        val list = parseList(store.purchases)
        while (list.length() > 0 && list.getJSONObject(0).getLong("em") <= until) list.remove(0)
        store.purchases = if (list.length() > 0) list.toString() else ""
    }

    private fun parseList(t: String) = runCatching { JSONArray(t) }.getOrDefault(JSONArray())

    // ---- o que se manda
    private fun battery(ctx: Context): JSONObject? {
        val status = ctx.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED)) ?: return null
        val level = status.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        val scale = status.getIntExtra(BatteryManager.EXTRA_SCALE, 100)
        if (level < 0 || scale <= 0) return null
        val state = when (status.getIntExtra(BatteryManager.EXTRA_STATUS, 0)) {
            BatteryManager.BATTERY_STATUS_CHARGING -> "charging"
            BatteryManager.BATTERY_STATUS_FULL -> "full"
            BatteryManager.BATTERY_STATUS_NOT_CHARGING -> "not_charging"
            else -> "discharging"
        }
        return JSONObject().put("nivel", level * 100 / scale).put("estado", state)
    }

    private fun alarm(ctx: Context): JSONObject {
        val next = ctx.getSystemService(AlarmManager::class.java).nextAlarmClock ?: return JSONObject()
        return JSONObject().put("em", next.triggerTime).put("app", next.showIntent?.creatorPackage.orEmpty())
    }

    /** Os aplicativos abertos desde a última vez, um por linha, sem repetir o que continuou na tela. */
    private fun appUses(ctx: Context, since: Long): List<JSONObject> {
        val events = ctx.getSystemService(UsageStatsManager::class.java).queryEvents(since + 1, System.currentTimeMillis())
        val uses = mutableListOf<JSONObject>()
        val event = UsageEvents.Event()
        while (events.hasNextEvent()) {
            events.getNextEvent(event)
            if (event.eventType != UsageEvents.Event.ACTIVITY_RESUMED || event.packageName == uses.lastOrNull()?.getString("pacote")) continue
            uses += JSONObject().put("pacote", event.packageName).put("nome", appName(ctx, event.packageName)).put("em", event.timeStamp)
        }
        return uses
    }

    fun appName(ctx: Context, packageName: String): String = ctx.packageManager.let { pm -> runCatching { pm.getApplicationInfo(packageName, 0).loadLabel(pm).toString() }.getOrDefault("") }

    /** Manda tudo o que está ligado. false: não deu, e vale tentar de novo. */
    fun send(ctx: Context): Boolean {
        val store = Store(ctx)
        if (store.address.isEmpty() || store.signedOut) return true
        if (store.deviceId.isEmpty()) store.deviceId = UUID.randomUUID().toString()
        for (round in 0 until 10) {
            val items = enabled(ctx).filter { isAllowed(ctx, it) && !(it == Item.LOCATION && store.baseInHomeAssistant) }
            if (items.isEmpty() && !store.hasReported) return true
            val d = JSONObject().put("marca", store.deviceId).put("conta", JSONArray(items.map { it.id }))
            if (round == 0) {
                if (Item.BATTERY in items) d.put("bateria", battery(ctx))
                if (Item.ALARM in items) d.put("despertador", alarm(ctx))
                if (Item.LOCATION in items) currentLocation(ctx)?.let { d.put("posicao", JSONObject().put("lat", it.latitude).put("lon", it.longitude).put("precisao", if (it.hasAccuracy()) it.accuracy.toDouble() else 0.0).put("em", it.time)) }
                if (Item.HEALTH in items && Build.VERSION.SDK_INT >= 34) d.put("saude", HealthData.read(ctx))
            }
            val purchases = if (Item.PURCHASES in items) parseList(store.purchases).let { l -> (0 until minOf(l.length(), PURCHASES_PER_SEND)).map(l::getJSONObject) } else emptyList()
            val uses = if (Item.APPS in items) appUses(ctx, store.lastAppUse).take(USES_PER_SEND) else emptyList()
            d.put("avisos", JSONArray(purchases)).put("apps", JSONArray(uses))
            val r = try {
                Site(ctx).request("aparelho", d)
            } catch (e: IOException) {
                logWarning("celular: o site não respondeu", e)
                Notices.askHomeNetwork(ctx)
                return false
            }
            if (r.status == 401) {
                Notices.askSignIn(ctx)
                return true
            }
            if (!r.isOk) {
                logWarning("celular: o site recusou (${r.status})")
                return r.status < 500
            }
            store.hasReported = items.isNotEmpty()
            purchases.lastOrNull()?.let { removeSent(store, it.getLong("em")) }
            uses.lastOrNull()?.let { store.lastAppUse = it.getLong("em") }
            if (purchases.size < PURCHASES_PER_SEND && uses.size < USES_PER_SEND) return true
        }
        return true
    }
}

/** O pedido da localização guarda o nome da classe: não muda. */
class LugarMudou : BroadcastReceiver() {
    @Suppress("DEPRECATION")
    override fun onReceive(ctx: Context, i: Intent) {
        i.getParcelableExtra<Location>(LocationManager.KEY_LOCATION_CHANGED)?.let { DeviceData.onLocation(ctx, it) }
    }
}

/** O despertador mudou, o celular ligou de novo ou o aplicativo foi atualizado. O nome da classe já está registrado no Android: não muda. */
class Mudou : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        if (i.action != AlarmManager.ACTION_NEXT_ALARM_CLOCK_CHANGED) DeviceData.trackLocation(ctx)
        if (DeviceData.enabled(ctx).isNotEmpty()) Envio.sendNow(ctx)
    }
}
