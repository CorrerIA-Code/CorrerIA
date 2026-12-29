package br.com.correria.app

import android.Manifest
import android.app.AlarmManager
import android.app.Notification
import android.content.ContentValues
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.health.connect.HealthConnectException
import android.health.connect.HealthConnectManager
import android.health.connect.InsertRecordsResponse
import android.health.connect.datatypes.BloodPressureRecord
import android.health.connect.datatypes.BodyTemperatureMeasurementLocation
import android.health.connect.datatypes.BodyTemperatureRecord
import android.health.connect.datatypes.Metadata
import android.health.connect.datatypes.WeightRecord
import android.health.connect.datatypes.units.Mass
import android.health.connect.datatypes.units.Pressure
import android.health.connect.datatypes.units.Temperature
import android.os.Build
import android.os.OutcomeReceiver
import android.provider.MediaStore
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Until
import java.time.LocalTime
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.time.Instant
import java.util.concurrent.CompletableFuture
import java.util.concurrent.TimeUnit

@RunWith(AndroidJUnit4::class)
class AplicativoTest : NoEmulador() {
    @Test
    fun oEnderecoEoSite() {
        abrir()
        foto("1-endereco")
        escreverEndereco("http://casa.exemplo")
        acha(By.text("O endereço precisa começar com https."))
        escreverEndereco("localhost:8124")
        acha(By.textStartsWith("Neste endereço não está o site do CorrerIA."))
        escreverEndereco("localhost:1")
        acha(By.textStartsWith("Não consegui abrir este endereço."))
        foto("2-endereco-errado")
        escreverEndereco("localhost:8123")
        senha()
        foto("3-site")
        assertTrue(controle("sessoes"), controle("sessoes").contains("Aplicativo no Android"))
        // o Voltar volta dentro do site
        acha(By.text("Abrir o CronologIA")).click() // um toque de verdade: sem ele, o WebView pula a volta
        ateApp("CronologIA")
        ui.pressBack()
        ateApp("CorrerIA")
        // um link de fora abre no navegador, e o aplicativo continua onde estava
        rolarAte("Um link de fora").click()
        ate("o navegador") { ui.currentPackageName != ctx.packageName }
        foto("5-link-de-fora")
        ateApp("CorrerIA")
        abrirDeNovo()
        soComWebViewNovo()
        // o claro e o escuro seguem o do celular
        ui.executeShellCommand("cmd uimode night yes")
        ateJs("matchMedia('(prefers-color-scheme: dark)').matches")
        foto("4-escuro")
        ui.executeShellCommand("cmd uimode night no")
        ateJs("!matchMedia('(prefers-color-scheme: dark)').matches")
        // a tela da conta, com os botões do aplicativo
        js("(location.href = '/correria/-/conta', true)")
        ateJs("!!document.querySelector('#celular [data-app=endereco]')")
        foto("6-conta")
        // o relógio: aqui não há nenhum, e a tela diz
        ateJs("!!document.querySelector('#relogio [data-ligar]')")
        js("(document.querySelector('#relogio [data-ligar]').click(), true)")
        ateJs("document.querySelector('#relogio .erro').textContent === '${Relogio.NENHUM}'", 60_000)
        js("(document.querySelector('#celular [data-app=endereco]').click(), true)")
        acha(By.desc("Cancelar")).click()
        ateJs("location.pathname === '/correria/-/conta'")
    }

    @Test
    fun semRedeDizETentaDeNovo() {
        entrar()
        controle("derrubar")
        js("(location.reload(), true)")
        acha(By.text("Sem ligação com o site"))
        foto("7-sem-rede")
        controle("levantar")
        acha(By.desc("Tentar de novo")).click()
        ateApp("CorrerIA")
        assertTrue("a tela de sem rede saiu", ui.wait(Until.gone(By.text("Sem ligação com o site")), 5000))
    }

    @Test
    fun osAvisos() {
        soComWebViewNovo()
        entrar()
        ligarAvisos()
        foto("8-avisos-ligados")
        js("(location.href = '/correria', true)")
        ateApp("CorrerIA")
        ui.pressHome()
        val acoes = JSONArray().put(JSONObject().put("action", "TOMEI").put("title", "Tomei")).put(JSONObject().put("action", "ADIAR").put("title", "Adiar").put("authenticationRequired", true))
        val dados = JSONObject().put("tag", "r1").put("url", "/app/a1b2c3d4_cronologia/evento/1").put("sticky", "true").put("importance", "high").put("actions", acoes)
        avisar("CronologIA · Remédio", "de antes", dados)
        avisar("CronologIA · Remédio", "Vitamina às 08:00", dados)
        ate("o aviso") { naTela()["r1"]?.notification?.extras?.getCharSequence(Notification.EXTRA_TEXT).toString() == "Vitamina às 08:00" }
        val n = naTela().getValue("r1").notification
        assertEquals(1, naTela().size)
        assertEquals("CronologIA · Remédio", n.extras.getCharSequence(Notification.EXTRA_TITLE).toString())
        assertEquals("importantes", n.channelId)
        assertTrue(n.flags and Notification.FLAG_ONGOING_EVENT != 0)
        assertEquals(listOf("Tomei" to false, "Adiar" to true), n.actions.map { it.title.toString() to it.isAuthenticationRequired })
        ui.openNotification()
        acha(By.text("Vitamina às 08:00"))
        foto("9-aviso")
        ui.findObject(By.text("Tomei")) ?: ui.findObject(By.text("Vitamina às 08:00")).parent.swipe(androidx.test.uiautomator.Direction.DOWN, .5f)
        acha(By.text("Tomei")).click()
        var veio = ""
        ate("a resposta do botão") { controle("eventos").also { veio += it }.contains("TOMEI") }
        assertTrue(veio, veio.contains("\"tag\":\"r1\""))
        ate("o aviso tocado sai") { naTela().isEmpty() }

        // o toque abre o lugar na janela que já está aberta
        avisar("CronologIA · Remédio", "Vitamina às 08:00", dados)
        ate("o aviso de novo") { naTela().isNotEmpty() }
        ui.openNotification()
        acha(By.text("Vitamina às 08:00")).click()
        ateApp("CronologIA")
        assertEquals("\"/correria/cronologia/evento/1\"", js("location.pathname"))
        ate("o aviso aberto sai") { naTela().isEmpty() }

        // sem som, tirar, e a resposta que não chega
        avisar("GerencIA", "sem som", JSONObject().put("tag", "g1").put("silent", "true"))
        ate("o aviso sem som") { naTela()["g1"]?.notification?.channelId == "quietos" }
        avisar("", "clear_notification", JSONObject().put("tag", "g1"))
        ate("o aviso tirado") { naTela().isEmpty() }
        avisar("CronologIA · Remédio", "Vitamina às 08:00", dados)
        ate("o aviso para responder") { naTela().isNotEmpty() }
        controle("derrubar")
        naTela().getValue("r1").notification.actions[0].actionIntent.send()
        ate("a resposta não foi") { naTela()["r1"]?.notification?.extras?.getCharSequence(Notification.EXTRA_TITLE).toString() == "A resposta não foi" }
        assertEquals("Sem ligação com o site. Vitamina às 08:00", naTela().getValue("r1").notification.extras.getCharSequence(Notification.EXTRA_TEXT).toString())
        controle("levantar")

        // desligar
        js("(location.href = '/correria/-/conta', true)")
        ateJs("location.pathname === '/correria/-/conta' && !!document.querySelector('#receber')")
        js("(document.querySelector('#receber').click(), true)")
        ateJs("document.querySelector('#receber').getAttribute('aria-checked') === 'false'")
        ate("o registro sair") { !guarda.avisos && guarda.registro.isEmpty() }
        assertEquals("{\"aparelhos\":0}", controle("avisar", JSONObject().put("message", "x")))
    }

    @Test
    fun oQueOsAppsUsamDesteCelular() {
        soComWebViewNovo()
        entrar()
        val aqui = ctx.packageName
        for (p in listOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.ACCESS_BACKGROUND_LOCATION)) inst.uiAutomation.grantRuntimePermission(aqui, p)
        ui.executeShellCommand("cmd notification allow_listener $aqui/$aqui.Bancos")
        ui.executeShellCommand("appops set $aqui GET_USAGE_STATS allow")
        despertador(3)
        val saude = Build.VERSION.SDK_INT >= 34
        if (saude) medidas()
        // um lugar inventado, que muda, no lugar do GPS
        for (c in listOf("appops set com.android.shell android:mock_location allow", "cmd location providers add-test-provider fused", "cmd location providers set-test-provider-enabled fused true")) ui.executeShellCommand(c)
        abrirDeNovo()
        js("(location.href = '/correria/-/conta', true)")
        ateJs("!!document.querySelector('#celular [data-app=escolher]')")
        assertEquals("nada vai sem a pessoa ligar", "{}", JSONObject(controle("celular")).getJSONObject("estados").toString())
        js("(document.querySelector('#celular [data-app=escolher]').click(), true)")
        acha(By.text("O que os módulos usam"))
        foto("10-o-que-usam")
        for (i in Item.entries) {
            val chave = By.clazz("android.widget.Switch").desc(i.nome)
            repeat(6) { if (ui.findObject(chave) == null) ui.swipe(ui.displayWidth / 2, ui.displayHeight * 3 / 4, ui.displayWidth / 2, ui.displayHeight / 3, 20) }
            assertFalse("${i.nome} nasce desligado", acha(chave).isChecked)
            acha(chave).click()
            if (i == Item.SAUDE && !saude) acha(By.text("Precisa do Android 14 ou mais novo.")) else ate("ligar ${i.nome}") { i in Celular.ligados(ctx) }
        }
        repeat(4) { if (ui.findObject(By.desc("Escolher os bancos")) == null) ui.swipe(ui.displayWidth / 2, ui.displayHeight / 2, ui.displayWidth / 2, ui.displayHeight * 2 / 3, 20) }
        foto("11-ligado")
        acha(By.desc("Escolher os bancos")).click()
        acha(By.text("Os bancos"))
        ate("a lista de aplicativos") { ui.findObjects(By.clazz("android.widget.Button")).size > 2 }
        foto("12-bancos")
        ui.pressBack()
        acha(By.text("O que os módulos usam"))
        guarda.bancos = setOf("com.android.shell") // o aviso do teste vem de lá
        ui.executeShellCommand("cmd notification post -t Compra_aprovada banco1 Compra_de_R$25,00_na_Padaria_Exemplo")
        ui.executeShellCommand("cmd notification post -t Outro_app outro1 nada")
        ui.pressHome()

        var d = JSONObject()
        fun estado(fim: String) = d.optJSONObject("estados")?.optJSONObject(fim)?.optString("estado").orEmpty()
        val quer = listOf("battery_level", "battery_state", "next_alarm", "last_notification", "last_used_app") + if (saude) listOf("weight", "systolic_blood_pressure", "body_temperature") else emptyList()
        fun falta() = quer.filter { estado(it) in listOf("", "unknown", "unavailable") } + if (d.optJSONArray("posicoes")?.length() == 0) listOf("a posição") else emptyList()
        val fim = System.currentTimeMillis() + 90_000
        var passo = 100
        do {
            ui.executeShellCommand("cmd location providers set-test-provider-location fused --location 10.5,20.${passo++} --accuracy 12")
            Thread.sleep(1000)
            d = JSONObject(controle("celular"))
        } while (falta().isNotEmpty() && System.currentTimeMillis() < fim)
        assertEquals("o que o celular não contou", emptyList<String>(), falta())
        assertEquals(estado("battery_level"), estado("battery_level").toInt().toString())
        assertTrue(estado("next_alarm"), Instant.parse(estado("next_alarm")).toEpochMilli() > System.currentTimeMillis())
        assertEquals("com.android.shell", d.getJSONObject("estados").getJSONObject("last_notification").getString("package"))
        if (saude) assertEquals(listOf("70.5", "120", "80", "37.2"), listOf("weight", "systolic_blood_pressure", "diastolic_blood_pressure", "body_temperature").map(::estado))
        val p = d.getJSONArray("posicoes").getJSONObject(0)
        assertTrue(p.toString(), p.getDouble("lat") == 10.5 && p.getString("login").isNotEmpty() && p.getLong("em") > 0)

        ui.executeShellCommand("cmd location providers remove-test-provider fused")

        // mudou o despertador, o site fica sabendo na hora
        val antes = estado("next_alarm")
        despertador(1)
        ate("o despertador novo", 60_000) {
            d = JSONObject(controle("celular"))
            estado("next_alarm") != antes
        }
        assertTrue(estado("next_alarm"), Instant.parse(estado("next_alarm")) < Instant.parse(antes))

        // desligou, some
        inst.runOnMainSync { for (i in Item.entries) Celular.desligar(ctx, i) }
        ate("sumir do site", 60_000) { JSONObject(controle("celular")).getJSONObject("estados").length() == 0 }
        assertTrue(controle("celular").contains("esquecer"))

        // a sessão acabou sem a pessoa sair: um aviso só, que leva à entrada
        inst.runOnMainSync { Celular.ligar(ctx, Item.BATERIA) }
        ate("contar de novo", 60_000) { controle("celular").contains("battery_level") }
        inst.uiAutomation.grantRuntimePermission(aqui, if (Build.VERSION.SDK_INT >= 33) Manifest.permission.POST_NOTIFICATIONS else Manifest.permission.CAMERA)
        controle("tirar-sessoes")
        inst.runOnMainSync { Envio.agora(ctx) }
        ate("Entre de novo", 60_000) { naTela()["entrar"] != null }
    }

    /** Um despertador para daqui a tantas horas, e espera o Android guardar. */
    private fun despertador(horas: Long) {
        val am = ctx.getSystemService(AlarmManager::class.java)
        val antes = am.nextAlarmClock?.triggerTime
        val q = LocalTime.now().plusHours(horas)
        ui.executeShellCommand("am start -a android.intent.action.SET_ALARM --ei android.intent.extra.alarm.HOUR ${q.hour} --ei android.intent.extra.alarm.MINUTES ${q.minute} --ez android.intent.extra.alarm.SKIP_UI true")
        ate("o despertador", 40_000) { am.nextAlarmClock?.triggerTime.let { it != null && it != antes } }
    }

    /** As medidas inventadas, no Conexão Saúde. */
    private fun medidas() {
        for (p in listOf("WEIGHT", "BLOOD_PRESSURE", "BODY_TEMPERATURE")) for (v in listOf("READ", "WRITE")) inst.uiAutomation.grantRuntimePermission(ctx.packageName, "android.permission.health.${v}_$p")
        runCatching { inst.uiAutomation.grantRuntimePermission(ctx.packageName, Saude.FECHADO) }
        ate("escrever as medidas", 60_000) { escreverMedidas().isEmpty() } // a permissão de agora demora a valer no Conexão Saúde
    }

    private fun escreverMedidas(): String {
        val hc = ctx.getSystemService(HealthConnectManager::class.java)
        val agora = Instant.now().minusSeconds(60)
        val dado = Metadata.Builder().build()
        val fim = CompletableFuture<String>()
        hc.insertRecords(
            listOf(
                WeightRecord.Builder(dado, agora.minusSeconds(3600), Mass.fromGrams(71000.0)).build(), WeightRecord.Builder(dado, agora, Mass.fromGrams(70500.0)).build(),
                BloodPressureRecord.Builder(dado, agora, BloodPressureRecord.BloodPressureMeasurementLocation.BLOOD_PRESSURE_MEASUREMENT_LOCATION_LEFT_UPPER_ARM, Pressure.fromMillimetersOfMercury(120.0), Pressure.fromMillimetersOfMercury(80.0), BloodPressureRecord.BodyPosition.BODY_POSITION_SITTING_DOWN).build(),
                BodyTemperatureRecord.Builder(dado, agora, BodyTemperatureMeasurementLocation.MEASUREMENT_LOCATION_ARMPIT, Temperature.fromCelsius(37.2)).build(),
            ),
            { it.run() },
            object : OutcomeReceiver<InsertRecordsResponse, HealthConnectException> {
                override fun onResult(r: InsertRecordsResponse) {
                    fim.complete("")
                }

                override fun onError(e: HealthConnectException) {
                    fim.complete(e.toString())
                }
            },
        )
        return fim.get(20, TimeUnit.SECONDS)
    }

    @Test
    fun oCompartilhar() {
        soComWebViewNovo()
        entrar()
        ui.pressHome()
        ui.executeShellCommand("am start -a android.intent.action.SEND -t text/plain --es android.intent.extra.TEXT https://exemplo.com/receita -n ${ctx.packageName}/${ctx.packageName}.Compartilhar")
        var veio = ""
        ate("o link no site") { controle("eventos").also { veio += it }.contains("mobile_app.share") }
        assertTrue(veio, veio.contains("\"url\":\"https://exemplo.com/receita\""))
        ateJs("location.pathname === '/correria/celular'") // sem os avisos, a tela que pergunta onde guardar

        // uma foto vai para a Conversa
        val v = ContentValues().apply {
            put(MediaStore.Images.Media.DISPLAY_NAME, "nota-de-teste.jpg")
            put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg")
        }
        val foto = ctx.contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v)!!
        ctx.contentResolver.openOutputStream(foto)!!.use { Bitmap.createBitmap(40, 40, Bitmap.Config.ARGB_8888).apply { eraseColor(Color.RED) }.compress(Bitmap.CompressFormat.JPEG, 90, it) }
        ctx.startActivity(Intent(ctx, Compartilhar::class.java).setAction(Intent.ACTION_SEND).setType("image/jpeg").putExtra(Intent.EXTRA_STREAM, foto).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_GRANT_READ_URI_PERMISSION))
        ateJs("document.querySelector('iframe').contentDocument.querySelector('#veio').textContent.startsWith('nota-de-teste.jpg image/jpeg')", 30_000)
        ctx.contentResolver.delete(foto, null, null)
    }

    private fun baixados(): List<String> = ctx.contentResolver.query(MediaStore.Downloads.EXTERNAL_CONTENT_URI, arrayOf(MediaStore.Downloads.DISPLAY_NAME, MediaStore.Downloads.SIZE), null, null, null)!!.use { c -> generateSequence { if (c.moveToNext()) "${c.getString(0)} ${c.getLong(1)}" else null }.toList() }

    @Test
    fun baixarEscolherEaVoz() {
        soComWebViewNovo()
        entrar()
        ctx.contentResolver.delete(MediaStore.Downloads.EXTERNAL_CONTENT_URI, null, null)
        val app = "document.querySelector('iframe').contentDocument"
        rolarAte("Baixar PDF").click() // o link dentro do quadro do app
        ate("o PDF do quadro") { baixados().any { it.startsWith("relatorio-do-quadro.pdf ") && !it.endsWith(" 0") } }
        voltarDoArquivo()
        // o link que os apps põem na página de cima, com o nome que o servidor diz
        js("(() => { const a = document.createElement('a'); a.href = $app.querySelector('#pdf').href + '?dito=1'; a.download = 'outro.pdf'; a.target = '_blank'; document.body.append(a); a.dispatchEvent(new MouseEvent('click')); a.remove(); return true; })()")
        ate("o PDF da página de cima") { baixados().any { it.startsWith("contas de março.pdf ") } }
        voltarDoArquivo()
        // o arquivo montado na página, com o link fora dela
        js("(() => { const a = document.querySelector('iframe').contentDocument.createElement('a'); a.href = URL.createObjectURL(new Blob(['print(1)'], { type: 'text/x-python' })); a.download = 'ajudante.py'; a.click(); return true; })()")
        ate("o arquivo da página") { baixados().any { it.startsWith("ajudante.py") && it.endsWith(" 8") } }
        voltarDoArquivo()
        assertEquals("cada um baixa uma vez só: ${baixados()}", 3, baixados().size)

        // escolher um arquivo abre a escolha do Android, e desistir não trava o campo
        repeat(2) {
            acha(By.text("Uma foto")).click()
            ate("a escolha do Android") {
                // a permissão da câmera vem antes, e um toque enquanto ela ainda abre não vale
                val permitir = ui.findObject(By.res("com.android.permissioncontroller:id/permission_allow_foreground_only_button"))?.also { b -> runCatching { b.click() } }
                permitir == null && ui.currentPackageName != ctx.packageName && ui.currentPackageName?.contains("permission") != true
            }
            foto("13-escolher")
            ui.pressBack()
            ate("voltar ao aplicativo") { ui.currentPackageName == ctx.packageName }
        }

        // a voz: só os três, no quadro de cada app também, e nunca numa página de fora
        assertEquals("\"calar,falando,falar\"", js("Object.keys(document.querySelector('iframe').contentWindow.CorreriaApp).sort().join()"))
        js("(addEventListener('message', (e) => e.data && e.data.daqui && (window.daqui = e.data.daqui.join())), $app.defaultView.addEventListener('message', (e) => e.data && e.data.daqui && (window.daqui = e.data.daqui.join())), $app.querySelector('#de-fora').src += '?2', true)")
        ateJs("window.daqui === 'undefined,undefined'")
        val voz = "document.querySelector('iframe').contentWindow.CorreriaApp"
        assertEquals("true", js("($voz.falar('Oi, Ana. Hoje tem consulta às dez.'), $voz.falando())"))
        assertEquals("false", js("($voz.calar(), $voz.falando())"))
        js("($voz.falar('Oi.'), true)")
        ateJs("!$voz.falando()", 40_000)
    }
}
