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
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Rule
import org.junit.rules.TestName
import java.net.HttpURLConnection
import java.net.URL

/** O aplicativo do relógio no emulador, contra o site de verdade (house.mjs, 8123 e 8124) e o CorrerIA de verdade (correria.py, 8126), por adb reverse. */
abstract class NoRelogio {
    protected val inst = InstrumentationRegistry.getInstrumentation()
    protected val ctx = inst.targetContext
    protected val ui: UiDevice = UiDevice.getInstance(inst)
    protected val casa = Casa(ctx)
    private val abertas = mutableListOf<Base>()

    @get:Rule
    val teste = TestName()

    @Before
    fun comecar() {
        ui.wakeUp()
        ui.executeShellCommand("wm dismiss-keyguard")
        casa.guarda.limpar()
        runCatching { controle("levantar") } // um teste que falhou no meio pode ter deixado o site fora do ar
        controle("tirar-sessoes")
        controle("recomecar", porta = 8126)
        modo("site")
    }

    @After
    fun fechar() {
        inst.runOnMainSync { abertas.forEach { it.finish() } }
        ui.pressHome()
    }

    protected fun abrir() {
        abertas += inst.startActivitySync(Intent(ctx, Principal::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)) as Base
        ate("o aplicativo na frente") { ui.currentPackageName == ctx.packageName }
    }

    protected fun ate(oQue: String, ms: Long = 20_000, f: () -> Boolean) {
        val fim = System.currentTimeMillis() + ms
        while (!f()) {
            ui.findObject(By.res("android:id/aerr_wait"))?.click() // o relógio do emulador trava às vezes, e o recado dele cobre o aplicativo
            if (System.currentTimeMillis() > fim) {
                foto("falhou-${teste.methodName}")
                throw AssertionError("não aconteceu: $oQue")
            }
            Thread.sleep(150)
        }
    }

    /** Quanto a tela da frente já rolou. */
    private fun rolado(): Int {
        var y = 0
        inst.runOnMainSync { ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED).firstOrNull()?.let { y = it.findViewById<ViewGroup>(android.R.id.content).getChildAt(0).scrollY } }
        return y
    }

    /** Rola um pouco com o dedo, que para antes de soltar: solto no embalo, a lista passaria do que se procura. false quando chegou ao fim. */
    private fun rola(baixo: Boolean): Boolean {
        val antes = rolado()
        val (x, y, h) = Triple(ui.displayWidth / 2, ui.displayHeight / 2, ui.displayHeight / 5)
        val fim = Point(x, if (baixo) y - h else y + h)
        ui.swipe(arrayOf(Point(x, if (baixo) y + h else y - h), fim, fim), 30)
        ui.waitForIdle(500)
        return rolado() != antes
    }

    private fun ateOFim(baixo: Boolean, s: BySelector? = null): UiObject2? {
        var paradas = 0 // uma vez só pode ser engano do emulador
        repeat(30) {
            paradas = if (rola(baixo)) 0 else paradas + 1
            s?.let { ui.findObject(it) }?.let { return it }
            if (paradas == 3) return null
        }
        return null
    }

    /** Espera aparecer; o que está fora da tela é procurado para baixo e depois até o começo. */
    protected fun acha(s: BySelector, ms: Long = 15_000): UiObject2 {
        ui.wait(Until.findObject(s), 2500)?.let { return it }
        val fim = System.currentTimeMillis() + ms
        while (true) {
            (ateOFim(true, s) ?: ateOFim(false, s))?.let { return it }
            if (System.currentTimeMillis() > fim) {
                foto("falhou-${teste.methodName}")
                throw AssertionError("não está na tela: $s")
            }
        }
    }

    protected fun noAlto() {
        ateOFim(false)
    }

    /** O que chega do site redesenha a tela, e o que se achou nela deixa de valer: acha de novo. */
    protected fun <T> le(texto: String, f: UiObject2.() -> T): T {
        repeat(5) {
            try {
                return acha(By.descStartsWith(texto)).f()
            } catch (_: StaleObjectException) {
                Thread.sleep(200)
            }
        }
        return acha(By.descStartsWith(texto)).f()
    }

    protected fun toca(texto: String) = le(texto) { visibleBounds }.let { ui.click(it.centerX(), it.centerY()) }

    protected fun foto(nome: String) {
        ui.waitForIdle(1000)
        ui.executeShellCommand("screencap -p /sdcard/Pictures/relogio-$nome.png")
        if (!nome.startsWith("falhou")) assertAccessible(nome)
    }

    /** Em cada tela fotografada, a conferência de acessibilidade do Google não acha erro. */
    private fun assertAccessible(screen: String) = assertEquals(screen, "", AccessibilityCheck.problems(inst).joinToString("\n"))

    protected fun controle(rota: String, d: JSONObject = JSONObject(), porta: Int = 8124) = JSONObject(http("http://localhost:$porta/$rota", d).second)

    protected fun modo(qual: String) = controle("modo", JSONObject().put("qual", qual))

    /** O que os apps da casa receberam, como [[ferramenta, argumentos]]. */
    protected fun feitos() = controle("feitos", porta = 8126).getJSONArray("feitos").toString()

    /** (o cookie ou "", o corpo). */
    protected fun http(url: String, d: JSONObject, cookie: String = ""): Pair<String, String> {
        val l = URL(url).openConnection() as HttpURLConnection
        l.requestMethod = "POST"
        l.doOutput = true
        l.setRequestProperty("Content-Type", "application/json")
        if (cookie.isNotEmpty()) l.setRequestProperty("Cookie", cookie)
        l.outputStream.use { it.write(d.toString().toByteArray()) }
        return l.getHeaderField("Set-Cookie").orEmpty().substringBefore(";") to l.inputStream.use { it.readBytes().decodeToString() }
    }

    /** O que o celular da pessoa faz: com a sessão dela, pede o código ao site. */
    protected fun codigo(nome: String = "Ana"): String {
        val (cookie, _) = http("$SITE/correria/-/api/entrar", JSONObject().put("nome", nome).put("senha", "uma frase da casa"))
        return JSONObject(http("$SITE/correria/-/api/conta/relogio", JSONObject(), cookie).second).getString("codigo")
    }

    /** O recado que a Data Layer entrega ao DoCelular; entre um celular e um relógio de verdade, é o Relogio.kt do outro aplicativo que manda. */
    protected fun recado(codigo: String, site: String = SITE) = casa.ligar(JSONObject().put("site", site).put("codigo", codigo).toString().toByteArray())

    protected fun entrar(nome: String = "Ana") {
        recado(codigo(nome))
        check(casa.ligado) { "o relógio não ligou: ${casa.guarda.recado}" }
    }

    protected companion object {
        const val SITE = "http://localhost:8123"
    }
}
