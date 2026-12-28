package br.com.correria.relogio

import android.app.Activity
import android.app.Instrumentation
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.SystemClock
import android.speech.RecognizerIntent
import android.view.InputDevice
import android.view.MotionEvent
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RelogioTest : NoRelogio() {
    @Test
    fun oCelularLigaORelogio() {
        abrir()
        acha(By.textStartsWith("No aplicativo do celular"))
        foto("1-ligar")
        recado(codigo())
        acha(By.desc("Lista de compras"))
        foto("2-comeco")
        assertEquals("Ana", casa.guarda.nome)
        assertTrue(casa.guarda.chave.matches(Regex("[\\w-]{43}")))
        // outro código, com o relógio já ligado: a chave de antes sai do site
        val antes = casa.guarda.chave
        recado(codigo())
        assertTrue(casa.ligado && casa.guarda.chave != antes)
        assertEquals("a de antes não abre mais nada", 401, runCatching { Site(SITE, antes).pedir(HOJE) }.exceptionOrNull().let { (it as Recusa).status })
        // o código usado e o que não existe: a frase, e a ligação de antes continua
        val chave = casa.guarda.chave
        recado("codigo-que-nao-existe")
        assertEquals(chave, casa.guarda.chave)
        assertTrue(casa.guarda.recado.isNotEmpty())
    }

    @Test
    fun oQueNaoEDoSiteNaoLiga() {
        abrir()
        for (site in listOf("http://casa.exemplo", "javascript:alert(1)", "", "https://ana:1234@casa.exemplo")) recado("x", site)
        casa.ligar("não é json".toByteArray())
        assertFalse(casa.ligado)
        recado("codigo-que-nao-existe")
        assertFalse(casa.ligado)
        acha(By.text(casa.guarda.recado))
        foto("3-codigo-errado")
    }

    @Test
    fun oDiaComOFeitoEODesfazer() {
        entrar()
        abrir()
        toca("Hoje")
        acha(By.text("Hoje, segunda 02/11"))
        acha(By.text("Dentista"))
        foto("4-hoje")
        toca("Colírio")
        ate("o Feito no app") { "[\"cronologia_marcar_feito\",{\"id\":\"m2\"}]" in feitos() }
        assertTrue(le("Colírio") { contentDescription.endsWith("Feito") })
        acha(By.text("Desfazer"))
        foto("5-feito")
        toca("Colírio")
        ate("o Desfazer no app") { "\"feito\":false" in feitos() }
        assertFalse(le("Colírio") { contentDescription.endsWith("Feito") })
        // a tarefa também, e ela continua na tela depois de atualizar
        toca("Trocar a lâmpada")
        ate("a tarefa no app") { "resolvia_concluir_tarefa" in feitos() }
        toca("Atualizar")
        assertTrue(le("Trocar a lâmpada") { contentDescription.endsWith("Feito") })
        // o compromisso só se vê
        val antes = feitos()
        assertFalse(le("Dentista") { isClickable })
        toca("Dentista")
        Thread.sleep(1000)
        assertEquals(antes, feitos())
        assertNull("nada de dinheiro", ui.findObject(By.textContains("R$")))
    }

    @Test
    fun aListaDeCompras() {
        entrar()
        abrir()
        toca("Lista de compras")
        toca("2 × Arroz 5 kg")
        ate("o comprado no app") { "economia_comprei" in feitos() }
        assertTrue(le("2 × Arroz") { contentDescription.endsWith("Comprado") })
        foto("6-compras")
        toca("2 × Arroz 5 kg")
        ate("o desfazer no app") { "desfazer" in feitos() }
        assertFalse(le("2 × Arroz") { contentDescription.endsWith("Comprado") })
    }

    @Test
    fun comABaseNoHomeAssistant() {
        modo("ha")
        entrar("Beto")
        abrir()
        toca("Hoje")
        acha(By.text("Futebol"))
        foto("7-com-o-home-assistant")
        noAlto()
        assertFalse("o que é da Ana não aparece", "Dentista" in casa.guarda.tela(HOJE).toString())
        toca("Remédio do Beto")
        ate("o Feito no app") { "\"m4\"" in feitos() }
        // com a base no site e o Home Assistant só para os aparelhos
        modo("aparelhos")
        entrar("Ana")
        assertTrue("Dentista" in Site(casa.guarda.endereco, casa.guarda.chave).pedir(HOJE).toString())
    }

    @Test
    fun umAppQueNaoRespondeuEDitoPeloNome() {
        entrar()
        controle("recusa", JSONObject().put("app", "resolvia"), 8126)
        abrir()
        toca("Hoje")
        acha(By.text("Dentista"))
        noAlto()
        acha(By.textContains("não respondeu"))
        foto("8-sem-um-app")
        // o app recusa o toque: a frase, e o item volta a como estava
        controle("recusa", JSONObject().put("app", "marcar"), 8126)
        toca("Colírio")
        acha(By.textStartsWith("Diga quem fez"))
        assertEquals(0, casa.guarda.fila.length())
        assertFalse(le("Colírio") { contentDescription.contains("Feito") })
    }

    @Test
    fun semRedeOUltimoQueChegouEOFeitoEspera() {
        entrar()
        abrir()
        toca("Hoje")
        acha(By.text("Dentista"))
        controle("derrubar")
        toca("Atualizar")
        noAlto()
        acha(By.textStartsWith("Sem rede. A lista é das"))
        foto("9-sem-rede")
        toca("Colírio")
        acha(By.text("Vai quando a rede voltar"))
        foto("10-espera")
        assertEquals("[]", feitos())
        controle("levantar")
        ui.executeShellCommand("cmd jobscheduler run -f ${ctx.packageName} 1") // o Android chama sozinho quando a rede volta; aqui ela nunca caiu
        ate("o Feito que esperou", 40_000) { feitos() == "[[\"cronologia_marcar_feito\",{\"id\":\"m2\"}]]" }
        ate("a fila vazia") { casa.guarda.fila.length() == 0 }
        assertTrue(le("Colírio") { contentDescription.endsWith("Feito") })
    }

    @Test
    fun quemSaiuDoSiteSaiDoRelogio() {
        entrar()
        abrir()
        toca("Hoje")
        acha(By.text("Dentista"))
        controle("tirar-sessoes")
        toca("Atualizar")
        acha(By.textStartsWith("Este relógio saiu da casa"))
        foto("11-saiu")
        assertFalse(casa.ligado)
        assertNull("nada da pessoa fica no relógio", casa.guarda.tela(HOJE))
    }

    /** A voz do relógio é do Google: aqui o teste responde no lugar dela. */
    private fun dizendo(texto: String, f: () -> Unit) {
        val voz = object : Instrumentation.ActivityMonitor() {
            override fun onStartActivity(i: Intent) = if (i.action != RecognizerIntent.ACTION_RECOGNIZE_SPEECH) null
                else Instrumentation.ActivityResult(Activity.RESULT_OK, Intent().putStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS, arrayListOf(texto)))
        }
        inst.addMonitor(voz)
        f()
        ate("a voz do relógio") { voz.hits > 0 }
        inst.removeMonitor(voz)
    }

    @Test
    fun perguntarFalando() {
        entrar()
        abrir()
        dizendo("O que tem hoje?") { toca("Perguntar") }
        acha(By.textStartsWith("Você tem dentista"))
        foto("12-resposta")
        if (ctx.packageManager.hasSystemFeature(PackageManager.FEATURE_AUDIO_OUTPUT)) acha(By.desc("Ouvir"))
        // o que muda alguma coisa espera o Sim, com o código da mudança
        dizendo("Marca a tarefa da lâmpada") { toca("Outra pergunta") }
        acha(By.textContains("Trocar a lâmpada"))
        acha(By.desc("Sim"))
        foto("13-sim-ou-nao")
        assertEquals("[]", feitos())
        toca("Não")
        ate("o Não") { ui.findObject(By.desc("Sim")) == null && ui.findObject(By.text("Pensando…")) == null }
        assertEquals("[]", feitos())
        dizendo("Marca a tarefa da lâmpada") { toca("Outra pergunta") }
        toca("Sim")
        ate("o Sim") { "resolvia_concluir_tarefa" in feitos() }
        // dinheiro não aparece no pulso
        dizendo("Quanto eu gastei?") { toca("Outra pergunta") }
        acha(By.textStartsWith("A resposta tem valores em dinheiro"))
        assertNull(ui.findObject(By.textContains("300")))
    }

    @Test
    fun aPerguntaSemRede() {
        entrar()
        abrir()
        acha(By.desc("Perguntar"))
        controle("derrubar")
        dizendo("O que tem hoje?") { toca("Perguntar") }
        acha(By.text("A resposta não chegou."))
        controle("levantar")
        toca("Tentar de novo")
        acha(By.textStartsWith("Você tem dentista"))
    }

    @Test
    fun aDemonstracao() {
        controle("derrubar")
        abrir()
        toca("Ver a demonstração")
        acha(By.text("Demonstração"))
        foto("14-demonstracao")
        toca("Lista de compras")
        toca("Banana")
        assertTrue(le("Banana") { contentDescription.endsWith("Comprado") })
        ui.pressBack()
        toca("Perguntar")
        toca(Demonstracao.CRIAR)
        toca("Sim")
        acha(By.textStartsWith("Feito. A tarefa"))
        foto("15-demonstracao-perguntar")
        ui.pressBack()
        toca("Hoje")
        acha(By.text("Comprar pilhas"))
        noAlto()
        foto("16-demonstracao-hoje")
        assertFalse(casa.ligado)
        assertTrue("nada da casa inventada fica guardado", casa.guarda.tela(HOJE) == null && casa.guarda.fila.length() == 0)
        controle("levantar")
    }

    @Test
    fun aCoroaRola() {
        abrir()
        toca("Ver a demonstração")
        toca("Hoje")
        acha(By.textStartsWith("Hoje, "))
        noAlto()
        val antes = ui.findObject(By.textStartsWith("Hoje, ")).visibleBounds.top
        repeat(3) {
            val p = arrayOf(MotionEvent.PointerProperties().apply { id = 0 })
            val c = arrayOf(MotionEvent.PointerCoords().apply { setAxisValue(MotionEvent.AXIS_SCROLL, -1f) })
            val agora = SystemClock.uptimeMillis()
            inst.uiAutomation.injectInputEvent(MotionEvent.obtain(agora, agora, MotionEvent.ACTION_SCROLL, 1, p, c, 0, 0, 1f, 1f, 0, 0, InputDevice.SOURCE_ROTARY_ENCODER, 0), true)
        }
        ate("a tela rolou com a coroa") { ui.findObject(By.textStartsWith("Hoje, "))?.let { it.visibleBounds.top < antes } ?: true }
        foto("17-coroa")
    }

    @Test
    fun oToqueTem48() {
        entrar()
        abrir()
        val minimo = (47.5 * ctx.resources.displayMetrics.density).toInt()
        toca("Hoje")
        acha(By.text("Dentista"))
        for (b in ui.findObjects(By.clickable(true).pkg(ctx.packageName))) if (b.visibleBounds.top > 0 && b.visibleBounds.bottom < ui.displayHeight) assertTrue(b.contentDescription, b.visibleBounds.height() >= minimo)
    }

    @Test
    fun oQueOCelularProcuraEstaAqui() {
        val nomes = ctx.resources.getStringArray(R.array.android_wear_capabilities)
        assertEquals(listOf("correria_relogio"), nomes.toList())
        val pedido = Intent("com.google.android.gms.wearable.MESSAGE_RECEIVED", Uri.parse("wear://no/ligar")).setPackage(ctx.packageName)
        assertEquals(ComponentName(ctx, DoCelular::class.java).className, ctx.packageManager.queryIntentServices(pedido, 0).single().serviceInfo.name)
        assertEquals("só a primeira tela e o que o celular chama ficam abertos", listOf("DoCelular", "Principal"), ctx.packageManager.getPackageInfo(ctx.packageName, PackageManager.GET_ACTIVITIES or PackageManager.GET_SERVICES).let { p ->
            (p.activities.orEmpty().filter { it.exported }.map { it.name } + p.services.orEmpty().filter { it.exported }.map { it.name }).filter { it.startsWith("br.com.correria") }.map { it.substringAfterLast('.') }.sorted()
        })
    }
}
