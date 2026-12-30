package br.com.correria.relogio

import android.app.Activity
import android.app.Instrumentation
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.SystemClock
import android.speech.RecognizerIntent
import android.view.InputDevice
import android.view.MotionEvent
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import br.com.correria.app.HomeNetwork
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.util.regex.Pattern

@RunWith(AndroidJUnit4::class)
class WatchTest : WatchTestBase() {
    @Test
    fun phoneLinksTheWatch() {
        openApp()
        find(By.textStartsWith("No aplicativo do celular"))
        shot("1-link")
        deliver(linkCode())
        find(By.desc("Lista de compras"))
        shot("2-start")
        assertEquals("Ana", home.store.name)
        assertTrue(home.store.key.matches(Regex("[\\w-]{43}")))
        // outro código, com o relógio já ligado: a chave de antes sai do site
        val before = home.store.key
        deliver(linkCode())
        assertTrue(home.isLinked && home.store.key != before)
        assertEquals("a de antes não abre mais nada", 401, runCatching { Site(SITE, before).request(TODAY) }.exceptionOrNull().let { (it as SiteRefusal).status })
        // o código usado e o que não existe: a frase, e a ligação de antes continua
        val key = home.store.key
        deliver("codigo-que-nao-existe")
        assertEquals(key, home.store.key)
        assertTrue(home.store.message.isNotEmpty())
    }

    @Test
    fun whatIsNotTheSiteDoesNotLink() {
        openApp()
        for (site in listOf("http://casa.exemplo", "javascript:alert(1)", "", "https://ana:1234@casa.exemplo")) deliver("x", site)
        home.link("não é json".toByteArray())
        assertFalse(home.isLinked)
        deliver("codigo-que-nao-existe")
        assertFalse(home.isLinked)
        find(By.text(home.store.message))
        shot("3-wrong-code")
    }

    /** Para o emulador, o computador é o 10.0.2.2, um endereço de dentro de casa. Do Android 17 em diante, o relógio pergunta antes de falar com ele. */
    @Test
    fun siteAtHomeAsksFirst() {
        assumeTrue("antes do Android 17, nada barra", Build.VERSION.SDK_INT >= 37)
        val address = "https://10.0.2.2:8123"
        assertTrue(HomeNetwork.isBlocked(ctx, address))
        assertFalse(HomeNetwork.isBlocked(ctx, SITE))
        openApp()
        deliver("x", address)
        find(By.text(DENY)).click()
        find(By.text(Home.HOME_NETWORK))
        shot("19-home-network-denied")
        deliver("x", address)
        find(By.text(ALLOW)).click()
        waitUntil("a permissão") { HomeNetwork.isOpen(ctx) }
        waitUntil("a tentativa de ligar", 40_000) { home.store.message == Home.OFFLINE } // o computador do teste não tem https
    }

    @Test
    fun dayWithDoneAndUndo() {
        signIn()
        openApp()
        tap("Hoje")
        find(By.text("Hoje, segunda 02/11"))
        find(By.text("Dentista"))
        shot("4-today")
        tap("Colírio")
        waitUntil("o Feito no app") { "[\"cronologia_marcar_feito\",{\"id\":\"m2\"}]" in received() }
        assertTrue(read("Colírio") { contentDescription.endsWith("Feito") })
        find(By.text("Desfazer"))
        shot("5-done")
        tap("Colírio")
        waitUntil("o Desfazer no app") { "\"feito\":false" in received() }
        assertFalse(read("Colírio") { contentDescription.endsWith("Feito") })
        // a tarefa também, e ela continua na tela depois de atualizar
        tap("Trocar a lâmpada")
        waitUntil("a tarefa no app") { "resolvia_concluir_tarefa" in received() }
        tap("Atualizar")
        assertTrue(read("Trocar a lâmpada") { contentDescription.endsWith("Feito") })
        // o compromisso só se vê
        val before = received()
        assertFalse(read("Dentista") { isClickable })
        tap("Dentista")
        Thread.sleep(1000)
        assertEquals(before, received())
        assertNull("nada de dinheiro", ui.findObject(By.textContains("R$")))
    }

    @Test
    fun shoppingList() {
        signIn()
        openApp()
        tap("Lista de compras")
        tap("2 × Arroz 5 kg")
        waitUntil("o comprado no app") { "economia_comprei" in received() }
        assertTrue(read("2 × Arroz") { contentDescription.endsWith("Comprado") })
        shot("6-shopping")
        tap("2 × Arroz 5 kg")
        waitUntil("o desfazer no app") { "desfazer" in received() }
        assertFalse(read("2 × Arroz") { contentDescription.endsWith("Comprado") })
    }

    @Test
    fun baseInHomeAssistant() {
        setMode("ha")
        signIn("Beto")
        openApp()
        tap("Hoje")
        find(By.text("Futebol"))
        shot("7-with-home-assistant")
        scrollToTop()
        assertFalse("o que é da Ana não aparece", "Dentista" in home.store.screen(TODAY).toString())
        tap("Remédio do Beto")
        waitUntil("o Feito no app") { "\"m4\"" in received() }
        // com a base no site e o Home Assistant só para os aparelhos
        setMode("devices")
        signIn("Ana")
        assertTrue("Dentista" in Site(home.store.address, home.store.key).request(TODAY).toString())
    }

    @Test
    fun moduleThatDidNotAnswerIsNamed() {
        signIn()
        control("refuse", JSONObject().put("app", "resolvia"), 8126)
        openApp()
        tap("Hoje")
        find(By.text("Dentista"))
        scrollToTop()
        find(By.textContains("não respondeu"))
        shot("8-module-missing")
        // o app recusa o toque: a frase, e o item volta a como estava
        control("refuse", JSONObject().put("app", "marcar"), 8126)
        tap("Colírio")
        find(By.textStartsWith("Diga quem fez"))
        assertEquals(0, home.store.queue.length())
        assertFalse(read("Colírio") { contentDescription.contains("Feito") })
    }

    @Test
    fun offlineShowsTheLastAndDoneWaits() {
        signIn()
        openApp()
        tap("Hoje")
        find(By.text("Dentista"))
        control("take-down")
        tap("Atualizar")
        scrollToTop()
        find(By.textStartsWith("Sem rede. A lista é das"))
        shot("9-offline")
        tap("Colírio")
        find(By.text("Vai quando a rede voltar"))
        shot("10-waiting")
        assertEquals("[]", received())
        control("bring-up")
        ui.executeShellCommand("cmd jobscheduler run -f ${ctx.packageName} 1") // o Android chama sozinho quando a rede volta; aqui ela nunca caiu
        waitUntil("o Feito que esperou", 40_000) { received() == "[[\"cronologia_marcar_feito\",{\"id\":\"m2\"}]]" }
        waitUntil("a fila vazia") { home.store.queue.length() == 0 }
        assertTrue(read("Colírio") { contentDescription.endsWith("Feito") })
    }

    @Test
    fun signedOutOfTheSiteLeavesTheWatch() {
        signIn()
        openApp()
        tap("Hoje")
        find(By.text("Dentista"))
        control("clear-sessions")
        tap("Atualizar")
        find(By.textStartsWith("Este relógio saiu da casa"))
        shot("11-signed-out")
        assertFalse(home.isLinked)
        assertNull("nada da pessoa fica no relógio", home.store.screen(TODAY))
    }

    /** A voz do relógio é do Google: aqui o teste responde no lugar dela. */
    private fun saying(text: String, f: () -> Unit) {
        val voice = object : Instrumentation.ActivityMonitor() {
            override fun onStartActivity(i: Intent) = if (i.action != RecognizerIntent.ACTION_RECOGNIZE_SPEECH) null
                else Instrumentation.ActivityResult(Activity.RESULT_OK, Intent().putStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS, arrayListOf(text)))
        }
        inst.addMonitor(voice)
        f()
        waitUntil("a voz do relógio") { voice.hits > 0 }
        inst.removeMonitor(voice)
    }

    @Test
    fun askSpeaking() {
        signIn()
        openApp()
        saying("O que tem hoje?") { tap("Perguntar") }
        find(By.textStartsWith("Você tem dentista"))
        shot("12-answer")
        if (ctx.packageManager.hasSystemFeature(PackageManager.FEATURE_AUDIO_OUTPUT)) find(By.desc("Ouvir"))
        // o que muda alguma coisa espera o Sim, com o código da mudança
        saying("Marca a tarefa da lâmpada") { tap("Outra pergunta") }
        find(By.textContains("Trocar a lâmpada"))
        find(By.desc("Sim"))
        shot("13-yes-or-no")
        assertEquals("[]", received())
        tap("Não")
        waitUntil("o Não") { ui.findObject(By.desc("Sim")) == null && ui.findObject(By.text("Pensando…")) == null }
        assertEquals("[]", received())
        saying("Marca a tarefa da lâmpada") { tap("Outra pergunta") }
        tap("Sim")
        waitUntil("o Sim") { "resolvia_concluir_tarefa" in received() }
        // dinheiro não aparece no pulso
        saying("Quanto eu gastei?") { tap("Outra pergunta") }
        find(By.textStartsWith("A resposta tem valores em dinheiro"))
        assertNull(ui.findObject(By.textContains("300")))
    }

    @Test
    fun askOffline() {
        signIn()
        openApp()
        find(By.desc("Perguntar"))
        control("take-down")
        saying("O que tem hoje?") { tap("Perguntar") }
        find(By.text("A resposta não chegou."))
        control("bring-up")
        tap("Tentar de novo")
        find(By.textStartsWith("Você tem dentista"))
    }

    @Test
    fun demo() {
        control("take-down")
        openApp()
        tap("Ver a demonstração")
        find(By.text("Demonstração"))
        shot("14-demo")
        tap("Lista de compras")
        tap("Banana")
        assertTrue(read("Banana") { contentDescription.endsWith("Comprado") })
        ui.pressBack()
        tap("Perguntar")
        tap(Demo.ASK_CREATE)
        tap("Sim")
        find(By.textStartsWith("Feito. A tarefa"))
        shot("15-demo-ask")
        ui.pressBack()
        tap("Hoje")
        find(By.text("Comprar pilhas"))
        scrollToTop()
        shot("16-demo-today")
        assertFalse(home.isLinked)
        assertTrue("nada da casa inventada fica guardado", home.store.screen(TODAY) == null && home.store.queue.length() == 0)
        control("bring-up")
    }

    @Test
    fun crownScrolls() {
        openApp()
        tap("Ver a demonstração")
        tap("Hoje")
        find(By.textStartsWith("Hoje, "))
        scrollToTop()
        val before = ui.findObject(By.textStartsWith("Hoje, ")).visibleBounds.top
        repeat(3) {
            val p = arrayOf(MotionEvent.PointerProperties().apply { id = 0 })
            val c = arrayOf(MotionEvent.PointerCoords().apply { setAxisValue(MotionEvent.AXIS_SCROLL, -1f) })
            val now = SystemClock.uptimeMillis()
            inst.uiAutomation.injectInputEvent(MotionEvent.obtain(now, now, MotionEvent.ACTION_SCROLL, 1, p, c, 0, 0, 1f, 1f, 0, 0, InputDevice.SOURCE_ROTARY_ENCODER, 0), true)
        }
        waitUntil("a tela rolou com a coroa") { ui.findObject(By.textStartsWith("Hoje, "))?.let { it.visibleBounds.top < before } ?: true }
        shot("17-crown")
    }

    @Test
    fun tapTargetsHave48() {
        signIn()
        openApp()
        val minimum = (47.5 * ctx.resources.displayMetrics.density).toInt()
        tap("Hoje")
        find(By.text("Dentista"))
        for (b in ui.findObjects(By.clickable(true).pkg(ctx.packageName))) if (b.visibleBounds.top > 0 && b.visibleBounds.bottom < ui.displayHeight) assertTrue(b.contentDescription, b.visibleBounds.height() >= minimum)
    }

    /** O que a versão de antes gravou no relógio de quem instalou continua valendo. */
    @Test
    fun storedKeysKeepTheirNames() {
        ctx.getSharedPreferences("relogio", Context.MODE_PRIVATE).edit().putString("endereco", SITE).putString("chave", "k").putString("nome", "Ana").putString("recado", "oi")
            .putString("fila", """[{"rota":"hoje","id":"c|1","feito":true,"dia":"2026-11-02"}]""").putString("tela-hoje", """{"titulo":"Hoje"}""").commit()
        val store = home.store
        assertEquals(listOf(SITE, "k", "Ana", "oi", 1, "Hoje"), listOf(store.address, store.key, store.name, store.message, store.queue.length(), store.screen(TODAY)?.optString("titulo")))
        store.clear()
        assertEquals("o ícone", "br.com.correria.relogio.Principal", ctx.packageManager.getLaunchIntentForPackage(ctx.packageName)?.component?.className)
    }

    @Test
    fun whatThePhoneLooksForIsHere() {
        val names = ctx.resources.getStringArray(R.array.android_wear_capabilities)
        assertEquals(listOf("correria_relogio"), names.toList())
        val request = Intent("com.google.android.gms.wearable.MESSAGE_RECEIVED", Uri.parse("wear://no/ligar")).setPackage(ctx.packageName)
        assertEquals(ComponentName(ctx, DoCelular::class.java).className, ctx.packageManager.queryIntentServices(request, 0).single().serviceInfo.name)
        assertEquals("só a primeira tela e o que o celular chama ficam abertos", listOf("DoCelular", "Principal"), ctx.packageManager.getPackageInfo(ctx.packageName, PackageManager.GET_ACTIVITIES or PackageManager.GET_SERVICES).let { p ->
            (p.activities.orEmpty().filter { it.exported }.map { it.name } + p.services.orEmpty().filter { it.exported }.map { it.name }).filter { it.startsWith("br.com.correria") }.map { it.substringAfterLast('.') }.sorted()
        })
    }

    private companion object {
        // a janela da permissão, no inglês do relógio do emulador
        val ALLOW: Pattern = Pattern.compile("(?i)allow")
        val DENY: Pattern = Pattern.compile("(?i)don.t allow")
    }
}
