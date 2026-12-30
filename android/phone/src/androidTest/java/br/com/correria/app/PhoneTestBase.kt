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
abstract class PhoneTestBase {
    protected val inst = InstrumentationRegistry.getInstrumentation()
    protected val ctx = inst.targetContext
    protected val ui: UiDevice = UiDevice.getInstance(inst)
    protected val store = Store(ctx)
    protected val nm: NotificationManager = ctx.getSystemService(NotificationManager::class.java)
    private val distributor = ComponentName(ctx, "org.unifiedpush.android.embedded_fcm_distributor.impl.UnifiedPushReceiver")
    protected var activity: MainActivity? = null

    /** O serviço de avisos do Google entra só no teste dele. */
    open val withGoogle = false

    @get:Rule
    val testName = TestName()

    @Before
    fun setUp() {
        ui.wakeUp()
        ui.executeShellCommand("wm dismiss-keyguard")
        store.clear()
        nm.cancelAll()
        inst.runOnMainSync {
            CookieManager.getInstance().removeAllCookies(null)
            Envio.schedule(ctx)
        }
        ctx.packageManager.setComponentEnabledSetting(distributor, if (withGoogle) PackageManager.COMPONENT_ENABLED_STATE_DEFAULT else PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP)
        runCatching { control("bring-up") } // um teste que falhou no meio pode ter deixado o site fora do ar
        control("clear-sessions")
        setMode("site")
        control("events")
        control("delivered")
    }

    @After
    fun tearDown() {
        activity?.let { t -> inst.runOnMainSync { t.finishAndRemoveTask() } }
        ui.pressHome()
    }

    /** Os avisos, a voz e o que a página pede precisam do WebView de 2022 em diante. O do emulador do Android 12 é de antes e não se atualiza, como faz o de um celular. */
    protected fun requireModernWebView() = assumeTrue("o WebView deste emulador é antigo", WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER) && WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT))

    /** Volta ao aplicativo, como quem toca no ícone. */
    protected fun reopen() = waitUntil("o aplicativo na frente", 40_000) {
        if (ui.currentPackageName != ctx.packageName) ui.executeShellCommand("am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n ${ctx.packageName}/.Principal")
        Thread.sleep(1000) // o que ainda ia abrir por cima já abriu
        ui.currentPackageName == ctx.packageName
    }

    /** O arquivo baixado abre no aplicativo dele: espera aparecer e volta. */
    protected fun returnFromFile() {
        val deadline = System.currentTimeMillis() + 10_000
        while (ui.currentPackageName == ctx.packageName && System.currentTimeMillis() < deadline) Thread.sleep(200)
        reopen()
    }

    /** A tela inicial do emulador trava às vezes, e o recado do Android cobre o aplicativo. */
    private fun dismissSystemDialog() = ui.findObject(By.res("android:id/aerr_wait"))?.click()

    protected fun openApp(): MainActivity = (inst.startActivitySync(Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) as MainActivity).also { activity = it }

    protected fun waitUntil(what: String, ms: Long = 20_000, condition: () -> Boolean) {
        val deadline = System.currentTimeMillis() + ms
        var tries = 0
        while (!condition()) {
            if (++tries % 7 == 0) forgetScreen(inst)
            dismissSystemDialog()
            if (System.currentTimeMillis() > deadline) {
                shot("failed-${testName.methodName}")
                throw AssertionError("não aconteceu: $what")
            }
            Thread.sleep(150)
        }
    }

    /** A frase de quando o site não abre: o aplicativo espera até 10 s para ligar e 20 s pela resposta (o Site.kt). */
    protected fun findCannotOpen() = find(By.textStartsWith("Não consegui abrir este endereço."), 35_000)

    protected fun find(s: BySelector, ms: Long = 18_000): UiObject2 {
        val deadline = System.currentTimeMillis() + ms
        do {
            forgetScreen(inst)
            ui.wait(Until.findObject(s), 2_000)?.let { return it }
            dismissSystemDialog()
        } while (System.currentTimeMillis() < deadline)
        shot("failed-${testName.methodName}")
        throw AssertionError("não está na tela: $s")
    }

    protected fun scrollTo(text: String): UiObject2 {
        repeat(5) { if (ui.findObject(By.text(text)) == null) ui.swipe(ui.displayWidth / 2, ui.displayHeight * 3 / 4, ui.displayWidth / 2, ui.displayHeight / 3, 20) }
        return find(By.text(text))
    }

    protected fun shot(name: String) {
        ui.waitForIdle(1000)
        ui.executeShellCommand("screencap -p /sdcard/Pictures/correria-$name.png")
        if (!name.startsWith("failed")) assertAccessible(name)
    }

    /** Em cada tela fotografada, a conferência de acessibilidade do Google não acha erro. */
    private fun assertAccessible(screen: String) = assertEquals(screen, "", AccessibilityCheck.problems(inst).joinToString("\n"))

    /** O que a página do site responde. */
    protected fun js(code: String): String {
        val result = CompletableFuture<String>()
        inst.runOnMainSync {
            // o Android refaz a tela quando as cores do sistema mudam: a que vale é a que está à frente
            if (activity?.isDestroyed != false) ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED).filterIsInstance<MainActivity>().firstOrNull()?.let { activity = it }
            activity?.web?.evaluateJavascript("(() => { try { return ($code); } catch (e) { return 'erro ' + e; } })()") { result.complete(it) } ?: result.complete("")
        }
        return result.get(15, TimeUnit.SECONDS)
    }

    protected fun waitForJs(code: String, ms: Long = 20_000) = waitUntil(code, ms) { js(code) == "true" }

    protected fun control(route: String, d: JSONObject? = null): String {
        val connection = URL("http://localhost:8124/$route").openConnection() as HttpURLConnection
        connection.requestMethod = "POST"
        connection.doOutput = true
        connection.outputStream.use { it.write((d ?: JSONObject()).toString().toByteArray()) }
        return connection.inputStream.use { it.readBytes().decodeToString() }
    }

    protected fun typeAddress(t: String) {
        find(By.clazz("android.widget.EditText")).text = t
        find(By.desc("Entrar")).click()
    }

    /** Quem responde aos apps: "site" (sem o Home Assistant), "ha" (a base é ele) ou "devices" (a base é o site, e ele só com os aparelhos). */
    protected fun setMode(which: String) = control("mode", JSONObject().put("which", which))

    /** Escreve o endereço, entra e espera o CorrerIA aparecer. */
    protected fun signIn(name: String = "Ana") {
        openApp()
        typeAddress("localhost:8123")
        typePassword(name)
    }

    protected fun typePassword(name: String = "Ana") {
        waitForJs("location.pathname.endsWith('/entrar') && !!document.querySelector('#senha')")
        js("(document.querySelector('#nome').value = '$name', document.querySelector('#senha').value = 'uma frase da casa', document.querySelector('button[type=submit]').click(), true)")
        waitForModule("CorrerIA")
    }

    protected fun waitForModule(name: String) = waitForJs("document.querySelector('iframe') && document.querySelector('iframe').contentDocument.querySelector('h1').textContent === '$name'")

    protected fun deliver(event: String, extras: Intent.() -> Unit) = ctx.sendBroadcast(Intent("org.unifiedpush.android.connector.$event").setPackage(ctx.packageName).putExtra("token", store.registration).apply(extras))

    /** Os avisos ligados com o serviço de mentira: o lugar de entrega é o do house.mjs. */
    protected fun enableNotices() {
        js("(location.href = '/correria/-/conta', true)")
        waitForJs("location.pathname === '/correria/-/conta' && !!document.querySelector('#receber')")
        js("(document.querySelector('#receber').click(), true)")
        waitUntil("o pedido de avisos") { store.registration.isNotEmpty() || tapAllow() }
        waitUntil("o registro") { store.registration.isNotEmpty() }
        deliver("NEW_ENDPOINT") { putExtra("endpoint", "http://127.0.0.1:8124/push") }
        waitForJs("document.querySelector('#receber').getAttribute('aria-checked') === 'true'")
    }

    protected fun grant(vararg permissions: String) = permissions.forEach { inst.uiAutomation.grantRuntimePermission(ctx.packageName, it) }

    /** O que o app da página escreveu em #output. */
    protected fun waitForOutput(t: String, ms: Long = 20_000) = waitForJs("document.querySelector('iframe').contentDocument.querySelector('#output').textContent.includes('$t')", ms)

    /** Toca e espera a resposta da página. Voltando de outro aplicativo, um emulador lento perde o toque: toca de novo. */
    protected fun tapFor(text: String, output: String) {
        repeat(2) {
            find(By.text(text)).click()
            try {
                return waitForOutput(output, 7_000)
            } catch (_: AssertionError) {
            }
        }
        find(By.text(text)).click()
        waitForOutput(output)
    }

    /** A janela de permissão do Android, se estiver aberta. */
    protected fun tapAllow(): Boolean {
        ui.findObject(By.res("com.android.permissioncontroller:id/permission_allow_button"))?.click()
        return false
    }

    /** O app manda um aviso ao site, e o que o site cifrou para este celular chega como o Google entregaria. */
    protected fun sendNotice(title: String, text: String, data: JSONObject = JSONObject()) {
        control("notify", JSONObject().put("title", title).put("message", text).put("data", data))
        val delivered = JSONArray(control("delivered"))
        for (n in 0 until delivered.length()) deliver("MESSAGE") { putExtra("bytesMessage", Base64.decode(delivered.getString(n), Base64.DEFAULT)) }
    }

    protected fun shownNotices() = nm.activeNotifications.filter { it.tag != null }.associateBy { it.tag }
}
