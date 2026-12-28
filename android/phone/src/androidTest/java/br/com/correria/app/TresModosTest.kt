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
class TresModosTest : NoEmulador() {
    @Test
    fun semOHomeAssistant() = tudo("site", "Ana", emptyList())

    @Test
    fun comABaseNoHomeAssistant() {
        tudo("ha", "Beto", listOf("device_tracker.celular_do_beto"))
        // quem diz onde cada um está é o Home Assistant: a localização daqui não aparece para ligar
        ctx.startActivity(Intent(ctx, Contar::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        acha(By.clazz("android.widget.Switch").desc("Bateria"))
        assertEquals(null, ui.findObject(By.clazz("android.widget.Switch").desc("Localização")))
    }

    @Test
    fun comOHomeAssistantSoParaOsAparelhos() = tudo("aparelhos", "Ana", emptyList())

    private fun tudo(modo: String, quem: String, deLa: List<String>) {
        soComWebViewNovo()
        modo(modo)
        entrar(quem)
        ligarAvisos()
        inst.runOnMainSync { for (i in listOf(Item.BATERIA, Item.DESPERTADOR)) Celular.ligar(ctx, i) }
        var d = JSONObject()
        ate("os apps verem a bateria", 60_000) {
            d = JSONObject(controle("celular"))
            d.getJSONObject("estados").has("battery_level")
        }
        // na pessoa, um aparelho só do site (o dos avisos e o dos sensores é o mesmo), ao lado do que o Home Assistant já tinha
        val dela = d.getJSONObject("pessoas").getJSONArray(quem).let { l -> List(l.length()) { l.getString(it) } }
        assertEquals("$dela", deLa, dela.filter { !it.startsWith("device_tracker.site_") })
        assertEquals("$dela", 1, dela.count { it.startsWith("device_tracker.site_") })

        // um app avisa pelo mesmo serviço de sempre, e a resposta volta a ele
        ui.pressHome()
        val acao = JSONObject().put("action", "FEITO").put("title", "Feito")
        avisar("ResolvIA", "Regar as plantas", JSONObject().put("tag", "t1").put("url", "/app/a1b2c3d4_resolvia/x").put("actions", JSONArray().put(acao)))
        ate("o aviso") { naTela()["t1"]?.notification?.extras?.getCharSequence(Notification.EXTRA_TEXT).toString() == "Regar as plantas" }
        naTela().getValue("t1").notification.actions[0].actionIntent.send()
        var veio = ""
        ate("a resposta chegar ao app") { controle("eventos").also { veio += it }.contains("\"FEITO\"") }

        ctx.startActivity(Intent(ctx, Compartilhar::class.java).setAction(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, "https://exemplo.com/receita").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        veio = ""
        ate("o link chegar ao CorrerIA") { controle("eventos").also { veio += it }.contains("mobile_app.share") }
        assertTrue(veio, veio.contains("https://exemplo.com/receita"))
    }
}
