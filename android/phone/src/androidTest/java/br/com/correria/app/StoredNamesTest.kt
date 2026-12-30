package br.com.correria.app

import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ShortcutManager
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import kotlin.reflect.KMutableProperty0

/** Os nomes que já estão gravados no celular de quem instalou. Com outro, a pessoa perde o ícone da tela inicial, uma permissão ou o que o aplicativo guardou. */
@RunWith(AndroidJUnit4::class)
class StoredNamesTest : PhoneTestBase() {
    private fun full(name: String) = "${ctx.packageName}.$name"

    @Test
    fun whatAndroidStoredByComponent() {
        val pm = ctx.packageManager
        val info = pm.getPackageInfo(ctx.packageName, PackageManager.GET_ACTIVITIES or PackageManager.GET_RECEIVERS or PackageManager.GET_SERVICES)
        val names = info.activities.orEmpty().map { it.name } + info.receivers.orEmpty().map { it.name } + info.services.orEmpty().map { it.name }
        for (name in listOf("Principal", "Contar", "ParaQueSaude", "Compartilhar", "TagTouch", "ParaFora", "AvisoChegou", "BotaoTocado", "Mudou", "LugarMudou", "Envio", "TouchSender", "Bancos")) assertTrue(name, full(name) in names)
        assertEquals("o ícone", full("Principal"), pm.getLaunchIntentForPackage(ctx.packageName)?.component?.className)
        val send = Intent(Intent.ACTION_SEND).setType("text/plain").setPackage(ctx.packageName)
        assertEquals("o Compartilhar", listOf(full("Compartilhar")), pm.queryIntentActivities(send, 0).map { it.activityInfo.name })
        assertEquals("os atalhos do ícone", listOf("contar", "endereco"), ctx.getSystemService(ShortcutManager::class.java).manifestShortcuts.map { it.id }.sorted())
        assertEquals("os canais dos avisos", listOf("avisos", "importantes", "quietos"), nm.notificationChannels.map { it.id }.filter { it in listOf("avisos", "importantes", "quietos") }.sorted())
        assertNotNull("os arquivos", pm.resolveContentProvider(full("arquivos"), 0))
    }

    /** O que a versão de antes gravou, lido pelo Store de agora; e o que ele grava, na mesma chave. */
    private fun <T> assertStored(key: String, property: KMutableProperty0<T>, before: T, after: T) {
        val prefs = ctx.getSharedPreferences("correria", Context.MODE_PRIVATE)
        prefs.edit().apply {
            when (before) {
                is String -> putString(key, before)
                is Boolean -> putBoolean(key, before)
                is Long -> putLong(key, before)
                is Set<*> -> putStringSet(key, before.map { "$it" }.toSet())
            }
        }.commit()
        assertEquals(key, before, property.get())
        property.set(after)
        assertEquals(key, after, prefs.all[key])
    }

    @Test
    fun whatTheAppStoredByKey() {
        for ((key, property) in listOf(
            "endereco" to store::address, "pessoa" to store::person, "marca" to store::deviceId, "registro" to store::registration, "chaveDoSite" to store::siteKey, "entrega" to store::endpoint,
            "publica" to store::publicKey, "privada" to store::privateKey, "segredo" to store::secret, "compras" to store::purchases, "touches" to store::touches,
        )) assertStored(key, property, "de antes", "de agora")
        for ((key, property) in listOf(
            "saiu" to store::signedOut, "comHA" to store::hasHomeAssistant, "baseHA" to store::baseInHomeAssistant, "pediuEntrar" to store::askedSignIn, "askedHomeNetwork" to store::askedHomeNetwork, "avisos" to store::noticesEnabled, "contou" to store::hasReported,
        )) assertStored(key, property, true, false)
        for ((key, property) in listOf("ultimaCompra" to store::lastPurchase, "ultimoApp" to store::lastAppUse)) assertStored(key, property, 5L, 7L)
        for ((key, property) in listOf("conta" to store::reported, "bancos" to store::banks, "places" to store::places)) assertStored(key, property, setOf("a"), setOf("a", "b"))
        store.clear()
        assertEquals("o que cada item da lista grava", listOf("posicao", "bateria", "despertador", "saude", "compras", "apps"), Item.entries.map { it.id })
    }
}
