package br.com.correria.app

import android.app.Notification
import android.content.Intent
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** O caminho inteiro nos três jeitos do site: entrar, um app avisar o celular, a resposta do botão, o que o celular conta e o Compartilhar. Quem confere é um
 *  app de mentira ligado na ponte, que é por onde os 8 apps falam com a casa. */
@RunWith(AndroidJUnit4::class)
class ThreeModesTest : PhoneTestBase() {
    @Test
    fun withoutHomeAssistant() = wholePath("site", "Ana", emptyList())

    @Test
    fun baseInHomeAssistant() {
        wholePath("ha", "Beto", listOf("device_tracker.celular_do_beto"))
        // quem diz onde cada um está é o Home Assistant: a localização daqui não aparece para ligar
        ctx.startActivity(Intent(ctx, DeviceDataActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        find(By.clazz("android.widget.Switch").desc("Bateria"))
        assertEquals(null, ui.findObject(By.clazz("android.widget.Switch").desc("Localização")))
    }

    @Test
    fun homeAssistantOnlyForDevices() = wholePath("devices", "Ana", emptyList())

    private fun wholePath(mode: String, who: String, fromHomeAssistant: List<String>) {
        requireModernWebView()
        setMode(mode)
        signIn(who)
        enableNotices()
        inst.runOnMainSync { for (i in listOf(Item.BATTERY, Item.ALARM)) DeviceData.enable(ctx, i) }
        var d = JSONObject()
        waitUntil("os apps verem a bateria", 60_000) {
            d = JSONObject(control("phone"))
            d.getJSONObject("states").has("battery_level")
        }
        // na pessoa, um aparelho só do site (o dos avisos e o dos sensores é o mesmo), ao lado do que o Home Assistant já tinha
        val trackers = d.getJSONObject("people").getJSONArray(who).let { l -> List(l.length()) { l.getString(it) } }
        assertEquals("$trackers", fromHomeAssistant, trackers.filter { !it.startsWith("device_tracker.site_") })
        assertEquals("$trackers", 1, trackers.count { it.startsWith("device_tracker.site_") })

        // um app avisa pelo mesmo serviço de sempre, e a resposta volta a ele
        ui.pressHome()
        val action = JSONObject().put("action", "FEITO").put("title", "Feito")
        sendNotice("ResolvIA", "Regar as plantas", JSONObject().put("tag", "t1").put("url", "/app/a1b2c3d4_resolvia/x").put("actions", JSONArray().put(action)))
        waitUntil("o aviso") { shownNotices()["t1"]?.notification?.extras?.getCharSequence(Notification.EXTRA_TEXT).toString() == "Regar as plantas" }
        shownNotices().getValue("t1").notification.actions[0].actionIntent.send()
        var received = ""
        waitUntil("a resposta chegar ao app") { control("events").also { received += it }.contains("\"FEITO\"") }

        ctx.startActivity(Intent(ctx, ShareActivity::class.java).setAction(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, "https://exemplo.com/receita").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        received = ""
        waitUntil("o link chegar ao CorrerIA") { control("events").also { received += it }.contains("mobile_app.share") }
        assertTrue(received, received.contains("https://exemplo.com/receita"))
    }
}
