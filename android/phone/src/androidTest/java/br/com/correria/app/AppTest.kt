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
import androidx.test.uiautomator.UiObject2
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
import kotlin.math.abs

@RunWith(AndroidJUnit4::class)
class AppTest : PhoneTestBase() {
    @Test
    fun addressThenSite() {
        openApp()
        shot("1-address")
        typeAddress("http://casa.exemplo")
        find(By.text("O endereço precisa começar com https."))
        typeAddress("localhost:8124")
        find(By.textStartsWith("Neste endereço não está o site do CorrerIA."))
        typeAddress("localhost:1")
        find(By.textStartsWith("Não consegui abrir este endereço."))
        shot("2-wrong-address")
        typeAddress("localhost:8123")
        typePassword()
        shot("3-site")
        assertTrue(control("sessions"), control("sessions").contains("Aplicativo no Android"))
        // o Voltar volta dentro do site
        find(By.text("Abrir o CronologIA")).click() // um toque de verdade: sem ele, o WebView pula a volta
        waitForModule("CronologIA")
        ui.pressBack()
        waitForModule("CorrerIA")
        // um link de fora abre no navegador, e o aplicativo continua onde estava
        scrollTo("Um link de fora").click()
        waitUntil("o navegador") { ui.currentPackageName != ctx.packageName }
        shot("5-outside-link")
        waitForModule("CorrerIA")
        reopen()
        requireModernWebView()
        // o claro e o escuro seguem o do celular
        ui.executeShellCommand("cmd uimode night yes")
        waitForJs("matchMedia('(prefers-color-scheme: dark)').matches")
        shot("4-dark")
        ui.executeShellCommand("cmd uimode night no")
        waitForJs("!matchMedia('(prefers-color-scheme: dark)').matches")
        // a tela da conta, com os botões do aplicativo
        js("(location.href = '/correria/-/conta', true)")
        waitForJs("!!document.querySelector('#celular [data-app=endereco]')")
        shot("6-account")
        // o relógio: aqui não há nenhum, e a tela diz
        waitForJs("!!document.querySelector('#relogio [data-ligar]')")
        js("(document.querySelector('#relogio [data-ligar]').click(), true)")
        waitForJs("document.querySelector('#relogio .erro').textContent === '${WatchLink.NO_WATCH}'", 60_000)
        js("(document.querySelector('#celular [data-app=endereco]').click(), true)")
        find(By.desc("Cancelar")).click()
        waitForJs("location.pathname === '/correria/-/conta'")
    }

    @Test
    fun offlineSaysSoAndRetries() {
        signIn()
        control("take-down")
        js("(location.reload(), true)")
        find(By.text("Sem ligação com o site"))
        shot("7-offline")
        control("bring-up")
        find(By.desc("Tentar de novo")).click()
        waitForModule("CorrerIA")
        assertTrue("a tela de sem rede saiu", ui.wait(Until.gone(By.text("Sem ligação com o site")), 5000))
    }

    @Test
    fun notices() {
        requireModernWebView()
        signIn()
        enableNotices()
        shot("8-notices-on")
        js("(location.href = '/correria', true)")
        waitForModule("CorrerIA")
        ui.pressHome()
        val actions = JSONArray().put(JSONObject().put("action", "TOMEI").put("title", "Tomei")).put(JSONObject().put("action", "ADIAR").put("title", "Adiar").put("authenticationRequired", true))
        val data = JSONObject().put("tag", "r1").put("url", "/app/a1b2c3d4_cronologia/evento/1").put("sticky", "true").put("importance", "high").put("actions", actions)
        sendNotice("CronologIA · Remédio", "de antes", data)
        sendNotice("CronologIA · Remédio", "Vitamina às 08:00", data)
        waitUntil("o aviso") { shownNotices()["r1"]?.notification?.extras?.getCharSequence(Notification.EXTRA_TEXT).toString() == "Vitamina às 08:00" }
        val n = shownNotices().getValue("r1").notification
        assertEquals(1, shownNotices().size)
        assertEquals("CronologIA · Remédio", n.extras.getCharSequence(Notification.EXTRA_TITLE).toString())
        assertEquals("importantes", n.channelId)
        assertTrue(n.flags and Notification.FLAG_ONGOING_EVENT != 0)
        assertEquals(listOf("Tomei" to false, "Adiar" to true), n.actions.map { it.title.toString() to it.isAuthenticationRequired })
        ui.openNotification()
        find(By.text("Vitamina às 08:00"))
        shot("9-notice")
        noticeButton("Vitamina às 08:00", "Tomei").click()
        var received = ""
        waitUntil("a resposta do botão") { control("events").also { received += it }.contains("TOMEI") }
        assertTrue(received, received.contains("\"tag\":\"r1\""))
        waitUntil("o aviso tocado sai") { shownNotices().isEmpty() }

        // o toque abre o lugar na janela que já está aberta
        sendNotice("CronologIA · Remédio", "Vitamina às 08:00", data)
        waitUntil("o aviso de novo") { shownNotices().isNotEmpty() }
        ui.openNotification()
        find(By.text("Vitamina às 08:00")).click()
        waitForModule("CronologIA")
        assertEquals("\"/correria/cronologia/evento/1\"", js("location.pathname"))
        waitUntil("o aviso aberto sai") { shownNotices().isEmpty() }

        // sem som, tirar, e a resposta que não chega
        sendNotice("GerencIA", "sem som", JSONObject().put("tag", "g1").put("silent", "true"))
        waitUntil("o aviso sem som") { shownNotices()["g1"]?.notification?.channelId == "quietos" }
        sendNotice("", "clear_notification", JSONObject().put("tag", "g1"))
        waitUntil("o aviso tirado") { shownNotices().isEmpty() }
        sendNotice("CronologIA · Remédio", "Vitamina às 08:00", data)
        waitUntil("o aviso para responder") { shownNotices().isNotEmpty() }
        control("take-down")
        shownNotices().getValue("r1").notification.actions[0].actionIntent.send()
        waitUntil("a resposta não foi") { shownNotices()["r1"]?.notification?.extras?.getCharSequence(Notification.EXTRA_TITLE).toString() == "A resposta não foi" }
        assertEquals("Sem ligação com o site. Vitamina às 08:00", shownNotices().getValue("r1").notification.extras.getCharSequence(Notification.EXTRA_TEXT).toString())
        control("bring-up")

        // desligar
        js("(location.href = '/correria/-/conta', true)")
        waitForJs("location.pathname === '/correria/-/conta' && !!document.querySelector('#receber')")
        js("(document.querySelector('#receber').click(), true)")
        waitForJs("document.querySelector('#receber').getAttribute('aria-checked') === 'false'")
        waitUntil("o registro sair") { !store.noticesEnabled && store.registration.isEmpty() }
        assertEquals("{\"phones\":0}", control("notify", JSONObject().put("message", "x")))
    }

    /** O botão de um aviso na cortina. O Android só abre sozinho o primeiro da lista, que pode ser um dele: o nosso abre na seta que está na altura do texto. */
    private fun noticeButton(text: String, button: String): UiObject2 {
        ui.wait(Until.findObject(By.text(button)), 2_000)?.let { return it }
        val y = find(By.text(text)).visibleBounds.centerY()
        ui.findObjects(By.res("android:id/expand_button")).minByOrNull { abs(it.visibleBounds.centerY() - y) }?.click()
        return find(By.text(button))
    }

    @Test
    fun deviceDataTheModulesUse() {
        requireModernWebView()
        signIn()
        val packageName = ctx.packageName
        for (p in listOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.ACCESS_BACKGROUND_LOCATION)) inst.uiAutomation.grantRuntimePermission(packageName, p)
        ui.executeShellCommand("cmd notification allow_listener $packageName/$packageName.Bancos")
        ui.executeShellCommand("appops set $packageName GET_USAGE_STATS allow")
        setAlarm(3)
        val hasHealth = Build.VERSION.SDK_INT >= 34
        if (hasHealth) grantHealthAndWrite()
        // um lugar inventado, que muda, no lugar do GPS
        for (c in listOf("appops set com.android.shell android:mock_location allow", "cmd location providers add-test-provider fused", "cmd location providers set-test-provider-enabled fused true")) ui.executeShellCommand(c)
        reopen()
        js("(location.href = '/correria/-/conta', true)")
        waitForJs("!!document.querySelector('#celular [data-app=escolher]')")
        assertEquals("nada vai sem a pessoa ligar", "{}", JSONObject(control("phone")).getJSONObject("states").toString())
        js("(document.querySelector('#celular [data-app=escolher]').click(), true)")
        find(By.text("O que os módulos usam"))
        shot("10-what-modules-use")
        for (i in Item.entries) {
            val toggle = By.clazz("android.widget.Switch").desc(i.label)
            repeat(6) { if (ui.findObject(toggle) == null) ui.swipe(ui.displayWidth / 2, ui.displayHeight * 3 / 4, ui.displayWidth / 2, ui.displayHeight / 3, 20) }
            assertFalse("${i.label} nasce desligado", find(toggle).isChecked)
            find(toggle).click()
            if (i == Item.HEALTH && !hasHealth) find(By.text("Precisa do Android 14 ou mais novo.")) else waitUntil("ligar ${i.label}") { i in DeviceData.enabled(ctx) }
        }
        repeat(4) { if (ui.findObject(By.desc("Escolher os bancos")) == null) ui.swipe(ui.displayWidth / 2, ui.displayHeight / 2, ui.displayWidth / 2, ui.displayHeight * 2 / 3, 20) }
        shot("11-enabled")
        find(By.desc("Escolher os bancos")).click()
        find(By.text("Os bancos"))
        waitUntil("a lista de aplicativos") { ui.findObjects(By.clazz("android.widget.Button")).size > 2 }
        shot("12-banks")
        ui.pressBack()
        find(By.text("O que os módulos usam"))
        store.banks = setOf("com.android.shell") // o aviso do teste vem de lá
        ui.executeShellCommand("cmd notification post -t Compra_aprovada banco1 Compra_de_R$25,00_na_Padaria_Exemplo")
        ui.executeShellCommand("cmd notification post -t Outro_app outro1 nada")
        ui.pressHome()

        var d = JSONObject()
        fun state(suffix: String) = d.optJSONObject("states")?.optJSONObject(suffix)?.optString("state").orEmpty()
        val expected = listOf("battery_level", "battery_state", "next_alarm", "last_notification", "last_used_app") + if (hasHealth) listOf("weight", "systolic_blood_pressure", "body_temperature") else emptyList()
        fun missing() = expected.filter { state(it) in listOf("", "unknown", "unavailable") } + if (d.optJSONArray("locations")?.length() == 0) listOf("a posição") else emptyList()
        val deadline = System.currentTimeMillis() + 90_000
        var step = 100
        do {
            ui.executeShellCommand("cmd location providers set-test-provider-location fused --location 10.5,20.${step++} --accuracy 12")
            Thread.sleep(1000)
            d = JSONObject(control("phone"))
        } while (missing().isNotEmpty() && System.currentTimeMillis() < deadline)
        assertEquals("o que o celular não contou", emptyList<String>(), missing())
        assertEquals(state("battery_level"), state("battery_level").toInt().toString())
        assertTrue(state("next_alarm"), Instant.parse(state("next_alarm")).toEpochMilli() > System.currentTimeMillis())
        assertEquals("com.android.shell", d.getJSONObject("states").getJSONObject("last_notification").getString("package"))
        if (hasHealth) assertEquals(listOf("70.5", "120", "80", "37.2"), listOf("weight", "systolic_blood_pressure", "diastolic_blood_pressure", "body_temperature").map(::state))
        val p = d.getJSONArray("locations").getJSONObject(0)
        assertTrue(p.toString(), p.getDouble("lat") == 10.5 && p.getString("login").isNotEmpty() && p.getLong("em") > 0)

        ui.executeShellCommand("cmd location providers remove-test-provider fused")

        // mudou o despertador, o site fica sabendo na hora
        val before = state("next_alarm")
        setAlarm(1)
        waitUntil("o despertador novo", 60_000) {
            d = JSONObject(control("phone"))
            state("next_alarm") != before
        }
        assertTrue(state("next_alarm"), Instant.parse(state("next_alarm")) < Instant.parse(before))

        // desligou, some
        inst.runOnMainSync { for (i in Item.entries) DeviceData.disable(ctx, i) }
        waitUntil("sumir do site", 60_000) { JSONObject(control("phone")).getJSONObject("states").length() == 0 }
        assertTrue(control("phone").contains("forget"))

        // a sessão acabou sem a pessoa sair: um aviso só, que leva à entrada
        inst.runOnMainSync { DeviceData.enable(ctx, Item.BATTERY) }
        waitUntil("contar de novo", 60_000) { control("phone").contains("battery_level") }
        inst.uiAutomation.grantRuntimePermission(packageName, if (Build.VERSION.SDK_INT >= 33) Manifest.permission.POST_NOTIFICATIONS else Manifest.permission.CAMERA)
        control("clear-sessions")
        inst.runOnMainSync { Envio.sendNow(ctx) }
        waitUntil("Entre de novo", 60_000) { shownNotices()["entrar"] != null }
    }

    /** Um despertador para daqui a tantas horas, e espera o Android guardar. */
    private fun setAlarm(hours: Long) {
        val am = ctx.getSystemService(AlarmManager::class.java)
        val before = am.nextAlarmClock?.triggerTime
        val time = LocalTime.now().plusHours(hours)
        ui.executeShellCommand("am start -a android.intent.action.SET_ALARM --ei android.intent.extra.alarm.HOUR ${time.hour} --ei android.intent.extra.alarm.MINUTES ${time.minute} --ez android.intent.extra.alarm.SKIP_UI true")
        waitUntil("o despertador", 40_000) { am.nextAlarmClock?.triggerTime.let { it != null && it != before } }
    }

    /** As medidas inventadas, no Conexão Saúde. */
    private fun grantHealthAndWrite() {
        for (p in listOf("WEIGHT", "BLOOD_PRESSURE", "BODY_TEMPERATURE")) for (v in listOf("READ", "WRITE")) inst.uiAutomation.grantRuntimePermission(ctx.packageName, "android.permission.health.${v}_$p")
        runCatching { inst.uiAutomation.grantRuntimePermission(ctx.packageName, HealthData.BACKGROUND_PERMISSION) }
        waitUntil("escrever as medidas", 60_000) { writeMeasurements().isEmpty() } // a permissão de agora demora a valer no Conexão Saúde
    }

    private fun writeMeasurements(): String {
        val hc = ctx.getSystemService(HealthConnectManager::class.java)
        val now = Instant.now().minusSeconds(60)
        val metadata = Metadata.Builder().build()
        val result = CompletableFuture<String>()
        hc.insertRecords(
            listOf(
                WeightRecord.Builder(metadata, now.minusSeconds(3600), Mass.fromGrams(71000.0)).build(), WeightRecord.Builder(metadata, now, Mass.fromGrams(70500.0)).build(),
                BloodPressureRecord.Builder(metadata, now, BloodPressureRecord.BloodPressureMeasurementLocation.BLOOD_PRESSURE_MEASUREMENT_LOCATION_LEFT_UPPER_ARM, Pressure.fromMillimetersOfMercury(120.0), Pressure.fromMillimetersOfMercury(80.0), BloodPressureRecord.BodyPosition.BODY_POSITION_SITTING_DOWN).build(),
                BodyTemperatureRecord.Builder(metadata, now, BodyTemperatureMeasurementLocation.MEASUREMENT_LOCATION_ARMPIT, Temperature.fromCelsius(37.2)).build(),
            ),
            { it.run() },
            object : OutcomeReceiver<InsertRecordsResponse, HealthConnectException> {
                override fun onResult(r: InsertRecordsResponse) {
                    result.complete("")
                }

                override fun onError(e: HealthConnectException) {
                    result.complete(e.toString())
                }
            },
        )
        return result.get(20, TimeUnit.SECONDS)
    }

    @Test
    fun share() {
        requireModernWebView()
        signIn()
        ui.pressHome()
        ui.executeShellCommand("am start -a android.intent.action.SEND -t text/plain --es android.intent.extra.TEXT https://exemplo.com/receita -n ${ctx.packageName}/${ctx.packageName}.Compartilhar")
        var received = ""
        waitUntil("o link no site") { control("events").also { received += it }.contains("mobile_app.share") }
        assertTrue(received, received.contains("\"url\":\"https://exemplo.com/receita\""))
        waitForJs("location.pathname === '/correria/celular' && document.readyState === 'complete'") // sem os avisos, a tela que pergunta onde guardar

        // uma foto vai para a Conversa
        val values = ContentValues().apply {
            put(MediaStore.Images.Media.DISPLAY_NAME, "nota-de-teste.jpg")
            put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg")
        }
        val photo = ctx.contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values)!!
        ctx.contentResolver.openOutputStream(photo)!!.use { Bitmap.createBitmap(40, 40, Bitmap.Config.ARGB_8888).apply { eraseColor(Color.RED) }.compress(Bitmap.CompressFormat.JPEG, 90, it) }
        ctx.startActivity(Intent(ctx, ShareActivity::class.java).setAction(Intent.ACTION_SEND).setType("image/jpeg").putExtra(Intent.EXTRA_STREAM, photo).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_GRANT_READ_URI_PERMISSION))
        waitForJs("document.querySelector('iframe').contentDocument.querySelector('#output').textContent.startsWith('nota-de-teste.jpg image/jpeg')", 30_000)
        ctx.contentResolver.delete(photo, null, null)
    }

    private fun downloads(): List<String> = ctx.contentResolver.query(MediaStore.Downloads.EXTERNAL_CONTENT_URI, arrayOf(MediaStore.Downloads.DISPLAY_NAME, MediaStore.Downloads.SIZE), null, null, null)!!.use { c -> generateSequence { if (c.moveToNext()) "${c.getString(0)} ${c.getLong(1)}" else null }.toList() }

    @Test
    fun downloadsChoosingAndVoice() {
        requireModernWebView()
        signIn()
        ctx.contentResolver.delete(MediaStore.Downloads.EXTERNAL_CONTENT_URI, null, null)
        val app = "document.querySelector('iframe').contentDocument"
        scrollTo("Baixar PDF").click() // o link dentro do quadro do app
        waitUntil("o PDF do quadro") { downloads().any { it.startsWith("relatorio-do-quadro.pdf ") && !it.endsWith(" 0") } }
        returnFromFile()
        // o link que os apps põem na página de cima, com o nome que o servidor diz
        js("(() => { const a = document.createElement('a'); a.href = $app.querySelector('#pdf').href + '?named=1'; a.download = 'outro.pdf'; a.target = '_blank'; document.body.append(a); a.dispatchEvent(new MouseEvent('click')); a.remove(); return true; })()")
        waitUntil("o PDF da página de cima") { downloads().any { it.startsWith("contas de março.pdf ") } }
        returnFromFile()
        // o arquivo montado na página, com o link fora dela
        js("(() => { const a = document.querySelector('iframe').contentDocument.createElement('a'); a.href = URL.createObjectURL(new Blob(['print(1)'], { type: 'text/x-python' })); a.download = 'coding_helper.py'; a.click(); return true; })()")
        waitUntil("o arquivo da página") { downloads().any { it.startsWith("coding_helper.py") && it.endsWith(" 8") } }
        returnFromFile()
        assertEquals("cada um baixa uma vez só: ${downloads()}", 3, downloads().size)

        // escolher um arquivo abre a escolha do Android, e desistir não trava o campo
        repeat(2) {
            find(By.text("Uma foto")).click()
            waitUntil("a escolha do Android") {
                // a permissão da câmera vem antes, e um toque enquanto ela ainda abre não vale
                val allowButton = ui.findObject(By.res("com.android.permissioncontroller:id/permission_allow_foreground_only_button"))?.also { b -> runCatching { b.click() } }
                allowButton == null && ui.currentPackageName != ctx.packageName && ui.currentPackageName?.contains("permission") != true
            }
            shot("13-choose")
            ui.pressBack()
            waitUntil("voltar ao aplicativo") { ui.currentPackageName == ctx.packageName }
        }

        // a voz: só os três, no quadro de cada app também, e nunca numa página de fora
        assertEquals("\"calar,falando,falar\"", js("Object.keys(document.querySelector('iframe').contentWindow.CorreriaApp).sort().join()"))
        js("(addEventListener('message', (e) => e.data && e.data.fromHere && (window.fromHere = e.data.fromHere.join())), $app.defaultView.addEventListener('message', (e) => e.data && e.data.fromHere && (window.fromHere = e.data.fromHere.join())), $app.querySelector('#outside-frame').src += '?2', true)")
        waitForJs("window.fromHere === 'undefined,undefined'")
        val voice = "document.querySelector('iframe').contentWindow.CorreriaApp"
        assertEquals("true", js("($voice.falar('Oi, Ana. Hoje tem consulta às dez.'), $voice.falando())"))
        assertEquals("false", js("($voice.calar(), $voice.falando())"))
        js("($voice.falar('Oi.'), true)")
        waitForJs("!$voice.falando()", 40_000)
    }
}
