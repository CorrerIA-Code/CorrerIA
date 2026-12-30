package br.com.correria.relogio

import android.content.Intent
import android.graphics.Point
import android.view.ViewGroup
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry
import androidx.test.runner.lifecycle.Stage
import androidx.test.uiautomator.By
import androidx.test.uiautomator.BySelector
import androidx.test.uiautomator.StaleObjectException
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.UiObject2
import androidx.test.uiautomator.Until
import br.com.correria.app.AccessibilityCheck
import br.com.correria.app.forgetScreen
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Rule
import org.junit.rules.TestName
import java.net.HttpURLConnection
import java.net.URL

/** O aplicativo do relógio no emulador, contra o site de verdade (house.mjs, 8123 e 8124) e o CorrerIA de verdade (correria.py, 8126), por adb reverse. */
abstract class WatchTestBase {
    protected val inst = InstrumentationRegistry.getInstrumentation()
    protected val ctx = inst.targetContext
    protected val ui: UiDevice = UiDevice.getInstance(inst)
    protected val home = Home(ctx)
    private val opened = mutableListOf<WatchActivity>()

    @get:Rule
    val testName = TestName()

    @Before
    fun setUp() {
        ui.wakeUp()
        ui.executeShellCommand("wm dismiss-keyguard")
        home.store.clear()
        runCatching { control("bring-up") } // um teste que falhou no meio pode ter deixado o site fora do ar
        control("clear-sessions")
        control("restart", port = 8126)
        setMode("site")
    }

    @After
    fun tearDown() {
        inst.runOnMainSync { opened.forEach { it.finish() } }
        ui.pressHome()
    }

    protected fun openApp() {
        opened += inst.startActivitySync(Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)) as WatchActivity
        var checks = 0
        waitUntil("o aplicativo na frente", 40_000) {
            // o relógio que acabou de ligar volta sozinho ao mostrador, por cima do aplicativo
            if (++checks % 20 == 0) ui.executeShellCommand("am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n ${ctx.packageName}/br.com.correria.relogio.Principal")
            ui.currentPackageName == ctx.packageName
        }
    }

    protected fun waitUntil(what: String, ms: Long = 20_000, condition: () -> Boolean) {
        val deadline = System.currentTimeMillis() + ms
        var tries = 0
        while (!condition()) {
            if (++tries % 7 == 0) forgetScreen(inst)
            ui.findObject(By.res("android:id/aerr_wait"))?.click() // o relógio do emulador trava às vezes, e o recado dele cobre o aplicativo
            if (System.currentTimeMillis() > deadline) {
                shot("failed-${testName.methodName}")
                throw AssertionError("não aconteceu: $what")
            }
            Thread.sleep(150)
        }
    }

    /** Quanto a tela da frente já rolou. */
    private fun scrolled(): Int {
        var y = 0
        inst.runOnMainSync { ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED).firstOrNull()?.let { y = it.findViewById<ViewGroup>(android.R.id.content).getChildAt(0).scrollY } }
        return y
    }

    /** Rola um pouco com o dedo, que para antes de soltar: solto no embalo, a lista passaria do que se procura. false quando chegou ao fim. */
    private fun scroll(down: Boolean): Boolean {
        val before = scrolled()
        val (x, y, h) = Triple(ui.displayWidth / 2, ui.displayHeight / 2, ui.displayHeight / 5)
        val end = Point(x, if (down) y - h else y + h)
        ui.swipe(arrayOf(Point(x, if (down) y + h else y - h), end, end), 30)
        ui.waitForIdle(500)
        return scrolled() != before
    }

    private fun scrollToEnd(down: Boolean, s: BySelector? = null): UiObject2? {
        var stalls = 0 // uma vez só pode ser engano do emulador
        repeat(30) {
            stalls = if (scroll(down)) 0 else stalls + 1
            s?.let { ui.findObject(it) }?.let { return it }
            if (stalls == 3) return null
        }
        return null
    }

    /** No Android 11, a janela de uma tela que voltou às vezes não entrega nada para ler («null root node», no registro), com tudo à vista. Uma janela nova entrega. */
    private fun rebuildUnreadable() {
        if (ui.findObject(By.pkg(ctx.packageName)) != null) return
        inst.runOnMainSync { ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED).filterIsInstance<WatchActivity>().firstOrNull()?.recreate() }
        ui.waitForIdle(1000)
    }

    /** Espera aparecer; o que está fora da tela é procurado para baixo e depois até o começo. */
    protected fun find(s: BySelector, ms: Long = 15_000): UiObject2 {
        forgetScreen(inst)
        ui.wait(Until.findObject(s), 2500)?.let { return it }
        rebuildUnreadable()
        val deadline = System.currentTimeMillis() + ms
        while (true) {
            forgetScreen(inst)
            (scrollToEnd(true, s) ?: scrollToEnd(false, s))?.let { return it }
            if (System.currentTimeMillis() > deadline) {
                shot("failed-${testName.methodName}")
                throw AssertionError("não está na tela: $s")
            }
        }
    }

    protected fun scrollToTop() {
        scrollToEnd(false)
    }

    /** O que chega do site redesenha a tela, e o que se achou nela deixa de valer: acha de novo. */
    protected fun <T> read(text: String, f: UiObject2.() -> T): T {
        repeat(5) {
            try {
                return find(By.descStartsWith(text)).f()
            } catch (_: StaleObjectException) {
                Thread.sleep(200)
            }
        }
        return find(By.descStartsWith(text)).f()
    }

    protected fun tap(text: String) = read(text) { visibleBounds }.let { ui.click(it.centerX(), it.centerY()) }

    protected fun shot(name: String) {
        ui.waitForIdle(1000)
        ui.executeShellCommand("screencap -p /sdcard/Pictures/watch-$name.png")
        if (!name.startsWith("failed")) assertAccessible(name)
    }

    /** Em cada tela fotografada, a conferência de acessibilidade do Google não acha erro. */
    private fun assertAccessible(screen: String) = assertEquals(screen, "", AccessibilityCheck.problems(inst).joinToString("\n"))

    protected fun control(route: String, d: JSONObject = JSONObject(), port: Int = 8124) = JSONObject(http("http://localhost:$port/$route", d).second)

    protected fun setMode(which: String) = control("mode", JSONObject().put("which", which))

    /** O que os apps da casa receberam, como [[ferramenta, argumentos]]. */
    protected fun received() = control("received", port = 8126).getJSONArray("received").toString()

    /** (o cookie ou "", o corpo). */
    protected fun http(url: String, d: JSONObject, cookie: String = ""): Pair<String, String> {
        val connection = URL(url).openConnection() as HttpURLConnection
        connection.requestMethod = "POST"
        connection.doOutput = true
        connection.setRequestProperty("Content-Type", "application/json")
        if (cookie.isNotEmpty()) connection.setRequestProperty("Cookie", cookie)
        connection.outputStream.use { it.write(d.toString().toByteArray()) }
        return connection.getHeaderField("Set-Cookie").orEmpty().substringBefore(";") to connection.inputStream.use { it.readBytes().decodeToString() }
    }

    /** O que o celular da pessoa faz: com a sessão dela, pede o código ao site. */
    protected fun linkCode(name: String = "Ana"): String {
        val (cookie, _) = http("$SITE/correria/-/api/entrar", JSONObject().put("nome", name).put("senha", "uma frase da casa"))
        return JSONObject(http("$SITE/correria/-/api/conta/relogio", JSONObject(), cookie).second).getString("codigo")
    }

    /** O recado que a Data Layer entrega ao DoCelular; entre um celular e um relógio de verdade, é o WatchLink.kt do outro aplicativo que manda. */
    protected fun deliver(code: String, site: String = SITE) = home.link(JSONObject().put("site", site).put("codigo", code).toString().toByteArray())

    protected fun signIn(name: String = "Ana") {
        deliver(linkCode(name))
        check(home.isLinked) { "o relógio não ligou: ${home.store.message}" }
    }

    protected companion object {
        const val SITE = "http://localhost:8123"
    }
}
