package br.com.correria.app

import android.content.Intent
import android.nfc.NdefMessage
import android.nfc.NdefRecord
import android.nfc.NfcAdapter
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith

/** A etiqueta de encostar no emulador, que não tem NFC: o intent é o que o Android manda quando uma é encostada. */
@RunWith(AndroidJUnit4::class)
class TagTouchTest : NoEmulador() {
    private val dose = "etiqueta-de-teste-000a"
    private val room = "etiqueta-de-teste-000b"

    private fun intent(code: String, type: String = TagCode.MIME) = Intent(NfcAdapter.ACTION_NDEF_DISCOVERED).setType(type).setPackage(ctx.packageName).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        .putExtra(NfcAdapter.EXTRA_NDEF_MESSAGES, arrayOf(NdefMessage(NdefRecord.createMime(type, code.toByteArray()))))

    private fun touch(code: String) = ctx.startActivity(intent(code))

    /** Os toques que chegaram aos apps, desde a última pergunta. */
    private fun arrived() = JSONArray(controle("toques")).let { l -> (0 until l.length()).map { l.getJSONObject(it) } }

    private fun waitArrived(what: String, count: Int): List<JSONObject> {
        val all = mutableListOf<JSONObject>()
        ate(what, 30_000) {
            all += arrived()
            all.size >= count
        }
        return all
    }

    private fun house() {
        controle(
            "etiquetas",
            JSONObject().put("cronologia", JSONObject().put(dose, JSONObject().put("titulo", "💊 Vitamina").put("frase", "Tomado: a dose das 08:00.")))
                .put("inventario", JSONObject().put(room, JSONObject().put("lugar", "/app/correria_inventario/comodo/sala"))),
        )
        arrived()
        entrar()
    }

    @Test
    fun soUmaEtiquetaNossaAbreOAplicativo() {
        assertNotNull(ctx.packageManager.resolveActivity(intent(dose), 0))
        for (type in listOf("text/plain", "application/vnd.outro")) assertNull(type, ctx.packageManager.resolveActivity(intent(dose, type), 0))
        assertEquals(dose, TagTouch.codeOf(intent(dose)))
        for (code in listOf("", "curto", "$dose-comprida")) assertNull(code, TagTouch.codeOf(intent(code)))
        assertNull("outro aplicativo sem a etiqueta", TagTouch.codeOf(Intent(NfcAdapter.ACTION_NDEF_DISCOVERED)))
        assertNull(TagTouch.codeOf(intent(dose).setAction(Intent.ACTION_VIEW)))
    }

    @Test
    fun semOSiteLevaAoEndereco() {
        touch(dose)
        acha(By.text("Endereço do site"))
        assertTrue(guarda.touches.isEmpty())
        js("true") // acha a tela que o toque abriu, para o fim do teste fechar
    }

    @Test
    fun oToqueVaiEmNomeDeQuemEntrou() {
        house()
        ui.pressHome()
        touch(dose)
        val t = waitArrived("o toque", 1).single()
        assertEquals(listOf("cronologia", dose, "Ana"), listOf(t.getString("app"), t.getString("codigo"), t.getString("quem")))
        assertTrue(t.getLong("idade_ms") < 10_000)
        ate("a fila vazia") { guarda.touches.isEmpty() }
    }

    @Test
    fun aDeUmLugarAbreOLugar() {
        house()
        ui.pressHome()
        touch(room)
        ate("o aplicativo na frente") { ui.currentPackageName == ctx.packageName }
        ateApp("InventarIA")
        ateJs("location.pathname === '/correria/inventario/comodo/sala'")
        foto("16-lugar-da-etiqueta")
    }

    @Test
    fun semInternetEsperaEVaiUmaVezSo() {
        house()
        ui.pressHome()
        controle("derrubar")
        touch(dose)
        ate("o toque guardado") { guarda.touches.isNotEmpty() }
        Thread.sleep(3_000)
        controle("levantar")
        assertTrue("sem o site, nada chegou", arrived().isEmpty())
        ate("o envio", 60_000) {
            ui.executeShellCommand("cmd jobscheduler run -f ${ctx.packageName} 3")
            Thread.sleep(1_000)
            guarda.touches.isEmpty()
        }
        val t = waitArrived("o toque que esperou", 1).single()
        assertTrue("a hora é a do toque", t.getLong("idade_ms") >= 3_000)
        Thread.sleep(2_000)
        assertTrue("uma vez só", arrived().isEmpty())
    }

    @Test
    fun oLerAgoraDizQueNaoTemNfc() {
        soComWebViewNovo()
        assumeTrue("este emulador tem NFC", NfcAdapter.getDefaultAdapter(ctx) == null)
        entrar()
        js("(window.CorreriaNfc.read({ known: [] }).then((r) => (window.tag = r.estado)), true)")
        ateJs("window.tag === 'sem-nfc'")
        js("(window.CorreriaNfc.cancel().then(() => (window.tag = 'parou')), true)")
        ateJs("window.tag === 'parou'")
    }
}
