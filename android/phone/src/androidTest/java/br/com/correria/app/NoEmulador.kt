package br.com.correria.app

import android.app.NotificationManager
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.util.Base64
import android.webkit.CookieManager
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry
import androidx.test.runner.lifecycle.Stage
import androidx.test.uiautomator.By
import androidx.test.uiautomator.BySelector
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.UiObject2
import androidx.test.uiautomator.Until
import androidx.webkit.WebViewFeature
import org.json.JSONArray
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Rule
import org.junit.rules.TestName
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.CompletableFuture
import java.util.concurrent.TimeUnit

/** O aplicativo no emulador, com o site de verdade e a casa inventada do android/tests/house.mjs do outro lado (portas 8123 e 8124, por adb reverse). */
abstract class NoEmulador {
    protected val inst = InstrumentationRegistry.getInstrumentation()
    protected val ctx = inst.targetContext
    protected val ui: UiDevice = UiDevice.getInstance(inst)
    protected val guarda = Guarda(ctx)
    protected val nm: NotificationManager = ctx.getSystemService(NotificationManager::class.java)
    private val distribuidor = ComponentName(ctx, "org.unifiedpush.android.embedded_fcm_distributor.impl.UnifiedPushReceiver")
    protected var tela: Principal? = null

    /** O serviço de avisos do Google entra só no teste dele. */
    open val comGoogle = false

    @get:Rule
    val teste = TestName()

    @Before
    fun comecar() {
        ui.wakeUp()
        ui.executeShellCommand("wm dismiss-keyguard")
        guarda.limpar()
        nm.cancelAll()
        inst.runOnMainSync {
            CookieManager.getInstance().removeAllCookies(null)
            Envio.ligar(ctx)
        }
        ctx.packageManager.setComponentEnabledSetting(distribuidor, if (comGoogle) PackageManager.COMPONENT_ENABLED_STATE_DEFAULT else PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP)
        runCatching { controle("levantar") } // um teste que falhou no meio pode ter deixado o site fora do ar
        controle("tirar-sessoes")
        modo("site")
        controle("eventos")
        controle("entregues")
    }

    @After
    fun fechar() {
        tela?.let { t -> inst.runOnMainSync { t.finishAndRemoveTask() } }
        ui.pressHome()
    }

    /** Os avisos, a voz e o que a página pede precisam do WebView de 2022 em diante. O do emulador do Android 12 é de antes e não se atualiza, como faz o de um celular. */
    protected fun soComWebViewNovo() = assumeTrue("o WebView deste emulador é antigo", WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER) && WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT))

    /** Volta ao aplicativo, como quem toca no ícone. */
    protected fun abrirDeNovo() = ate("o aplicativo na frente", 40_000) {
        if (ui.currentPackageName != ctx.packageName) ui.executeShellCommand("am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n ${ctx.packageName}/${Principal::class.java.name}")
        Thread.sleep(1000) // o que ainda ia abrir por cima já abriu
        ui.currentPackageName == ctx.packageName
    }

    /** O arquivo baixado abre no aplicativo dele: espera aparecer e volta. */
    protected fun voltarDoArquivo() {
        val fim = System.currentTimeMillis() + 10_000
        while (ui.currentPackageName == ctx.packageName && System.currentTimeMillis() < fim) Thread.sleep(200)
        abrirDeNovo()
    }

    /** A tela inicial do emulador trava às vezes, e o recado do Android cobre o aplicativo. */
    private fun tirarRecado() = ui.findObject(By.res("android:id/aerr_wait"))?.click()

    protected fun abrir(): Principal = (inst.startActivitySync(Intent(ctx, Principal::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) as Principal).also { tela = it }

    protected fun ate(oQue: String, ms: Long = 20_000, f: () -> Boolean) {
        val fim = System.currentTimeMillis() + ms
        while (!f()) {
            tirarRecado()
            if (System.currentTimeMillis() > fim) {
                foto("falhou-${teste.methodName}")
                throw AssertionError("não aconteceu: $oQue")
            }
            Thread.sleep(150)
        }
    }

    protected fun acha(s: BySelector, ms: Long = 15_000): UiObject2 = ui.wait(Until.findObject(s), 3000) ?: tirarRecado().let { ui.wait(Until.findObject(s), ms) } ?: run {
        foto("falhou-${teste.methodName}")
        throw AssertionError("não está na tela: $s")
    }

    protected fun rolarAte(texto: String): UiObject2 {
        repeat(5) { if (ui.findObject(By.text(texto)) == null) ui.swipe(ui.displayWidth / 2, ui.displayHeight * 3 / 4, ui.displayWidth / 2, ui.displayHeight / 3, 20) }
        return acha(By.text(texto))
    }

    protected fun foto(nome: String) {
        ui.waitForIdle(1000)
        ui.executeShellCommand("screencap -p /sdcard/Pictures/correria-$nome.png")
        if (!nome.startsWith("falhou")) assertAccessible(nome)
    }

    /** Em cada tela fotografada, a conferência de acessibilidade do Google não acha erro. */
    private fun assertAccessible(screen: String) = assertEquals(screen, "", AccessibilityCheck.problems(inst).joinToString("\n"))

    /** O que a página do site responde. */
    protected fun js(codigo: String): String {
        val f = CompletableFuture<String>()
        inst.runOnMainSync {
            // o Android refaz a tela quando as cores do sistema mudam: a que vale é a que está à frente
            if (tela?.isDestroyed != false) ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED).filterIsInstance<Principal>().firstOrNull()?.let { tela = it }
            tela?.web?.evaluateJavascript("(() => { try { return ($codigo); } catch (e) { return 'erro ' + e; } })()") { f.complete(it) } ?: f.complete("")
        }
        return f.get(15, TimeUnit.SECONDS)
    }

    protected fun ateJs(codigo: String, ms: Long = 20_000) = ate(codigo, ms) { js(codigo) == "true" }

    protected fun controle(rota: String, d: JSONObject? = null): String {
        val l = URL("http://localhost:8124/$rota").openConnection() as HttpURLConnection
        l.requestMethod = "POST"
        l.doOutput = true
        l.outputStream.use { it.write((d ?: JSONObject()).toString().toByteArray()) }
        return l.inputStream.use { it.readBytes().decodeToString() }
    }

    protected fun escreverEndereco(t: String) {
        acha(By.clazz("android.widget.EditText")).text = t
        acha(By.desc("Entrar")).click()
    }

    /** Quem responde aos apps: "site" (sem o Home Assistant), "ha" (a base é ele) ou "aparelhos" (a base é o site, e ele só com os aparelhos). */
    protected fun modo(qual: String) = controle("modo", JSONObject().put("qual", qual))

    /** Escreve o endereço, entra e espera o CorrerIA aparecer. */
    protected fun entrar(nome: String = "Ana") {
        abrir()
        escreverEndereco("localhost:8123")
        senha(nome)
    }

    protected fun senha(nome: String = "Ana") {
        ateJs("location.pathname.endsWith('/entrar') && !!document.querySelector('#senha')")
        js("(document.querySelector('#nome').value = '$nome', document.querySelector('#senha').value = 'uma frase da casa', document.querySelector('button[type=submit]').click(), true)")
        ateApp("CorrerIA")
    }

    protected fun ateApp(nome: String) = ateJs("document.querySelector('iframe') && document.querySelector('iframe').contentDocument.querySelector('h1').textContent === '$nome'")

    protected fun entregar(qual: String, com: Intent.() -> Unit) = ctx.sendBroadcast(Intent("org.unifiedpush.android.connector.$qual").setPackage(ctx.packageName).putExtra("token", guarda.registro).apply(com))

    /** Os avisos ligados com o serviço de mentira: o lugar de entrega é o do house.mjs. */
    protected fun ligarAvisos() {
        js("(location.href = '/correria/-/conta', true)")
        ateJs("location.pathname === '/correria/-/conta' && !!document.querySelector('#receber')")
        js("(document.querySelector('#receber').click(), true)")
        ate("o pedido de avisos") { guarda.registro.isNotEmpty() || permitir() }
        ate("o registro") { guarda.registro.isNotEmpty() }
        entregar("NEW_ENDPOINT") { putExtra("endpoint", "http://127.0.0.1:8124/entrega") }
        ateJs("document.querySelector('#receber').getAttribute('aria-checked') === 'true'")
    }

    protected fun pode(vararg permissoes: String) = permissoes.forEach { inst.uiAutomation.grantRuntimePermission(ctx.packageName, it) }

    /** O que o app da página escreveu em #veio. */
    protected fun ateDizer(t: String, ms: Long = 20_000) = ateJs("document.querySelector('iframe').contentDocument.querySelector('#veio').textContent.includes('$t')", ms)

    /** A janela de permissão do Android, se estiver aberta. */
    protected fun permitir(): Boolean {
        ui.findObject(By.res("com.android.permissioncontroller:id/permission_allow_button"))?.click()
        return false
    }

    /** O app manda um aviso ao site, e o que o site cifrou para este celular chega como o Google entregaria. */
    protected fun avisar(titulo: String, texto: String, dados: JSONObject = JSONObject()) {
        controle("avisar", JSONObject().put("title", titulo).put("message", texto).put("data", dados))
        val l = JSONArray(controle("entregues"))
        for (n in 0 until l.length()) entregar("MESSAGE") { putExtra("bytesMessage", Base64.decode(l.getString(n), Base64.DEFAULT)) }
    }

    protected fun naTela() = nm.activeNotifications.filter { it.tag != null }.associateBy { it.tag }
}
