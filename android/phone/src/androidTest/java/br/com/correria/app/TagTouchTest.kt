package br.com.correria.app

import android.content.ComponentName
import android.content.Intent
import android.nfc.NdefMessage
import android.nfc.NdefRecord
import android.nfc.NfcAdapter
import android.util.Log
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith

/** A etiqueta de encostar no emulador, que não tem NFC: o intent é o que o Android manda quando uma é encostada. */
@RunWith(AndroidJUnit4::class)
class TagTouchTest : PhoneTestBase() {
    private val dose = "etiqueta-de-teste-000a"
    private val room = "etiqueta-de-teste-000b"

    private fun intent(code: String, type: String = TagCode.MIME) = Intent(NfcAdapter.ACTION_NDEF_DISCOVERED).setType(type).setPackage(ctx.packageName).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        .putExtra(NfcAdapter.EXTRA_NDEF_MESSAGES, arrayOf(NdefMessage(NdefRecord.createMime(type, code.toByteArray()))))

    private fun touch(code: String) = ctx.startActivity(intent(code))

    /** Os toques que chegaram aos apps, desde a última pergunta. */
    private fun arrived() = JSONArray(control("touches")).let { l -> (0 until l.length()).map { l.getJSONObject(it) } }

    private fun waitArrived(what: String, count: Int): List<JSONObject> {
        val all = mutableListOf<JSONObject>()
        waitUntil(what, 30_000) {
            all += arrived()
            all.size >= count
        }
        return all
    }

    private fun house() {
        control(
            "tags",
            JSONObject().put("cronologia", JSONObject().put(dose, JSONObject().put("titulo", "💊 Vitamina").put("frase", "Tomado: a dose das 08:00.")))
                .put("inventario", JSONObject().put(room, JSONObject().put("lugar", "/app/correria_inventario/comodo/sala"))),
        )
        arrived()
        signIn()
    }

    @Test
    fun onlyOurTagOpensTheApp() {
        assertNotNull(ctx.packageManager.resolveActivity(intent(dose), 0))
        for (type in listOf("text/plain", "application/vnd.outro")) assertNull(type, ctx.packageManager.resolveActivity(intent(dose, type), 0))
        assertEquals(dose, TagTouch.codeOf(intent(dose)))
        for (code in listOf("", "curto", "$dose-comprida")) assertNull(code, TagTouch.codeOf(intent(code)))
        assertNull("outro aplicativo sem a etiqueta", TagTouch.codeOf(Intent(NfcAdapter.ACTION_NDEF_DISCOVERED)))
        assertNull(TagTouch.codeOf(intent(dose).setAction(Intent.ACTION_VIEW)))
    }

    /** No Android 17, a etiqueta só chega a quem pede esta permissão; nos de antes, quem entrega também precisa ter. */
    @Test
    fun onlyTheNfcOfAndroidDelivers() {
        val permission = "android.permission.DISPATCH_NFC_MESSAGE"
        assertEquals(permission, ctx.packageManager.getActivityInfo(ComponentName(ctx, TagTouch::class.java), 0).permission)
        val nfc = ui.executeShellCommand("pm list packages nfc").lines().map { it.removePrefix("package:").trim() }.filter { it in listOf("com.android.nfc", "com.google.android.nfc") }
        for (name in nfc) assertTrue("$name entrega a etiqueta", "$permission: granted=true" in ui.executeShellCommand("dumpsys package $name"))
        Log.w("CorrerIA-test", "quem entrega a etiqueta neste Android: $nfc")
        // outro aplicativo não se passa por uma etiqueta
        ui.pressHome()
        ui.executeShellCommand("am start -W -a ${NfcAdapter.ACTION_NDEF_DISCOVERED} -t ${TagCode.MIME} -n ${ctx.packageName}/${ctx.packageName}.TagTouch")
        Thread.sleep(2_000)
        assertFalse("outro aplicativo abriu a etiqueta", ui.currentPackageName == ctx.packageName)
    }

    @Test
    fun withoutSiteAsksForTheAddress() {
        touch(dose)
        find(By.text("Endereço do site"))
        assertTrue(store.touches.isEmpty())
        js("true") // acha a tela que o toque abriu, para o fim do teste fechar
    }

    @Test
    fun touchGoesInTheNameOfWhoSignedIn() {
        house()
        ui.pressHome()
        touch(dose)
        val t = waitArrived("o toque", 1).single()
        assertEquals(listOf("cronologia", dose, "Ana"), listOf(t.getString("app"), t.getString("codigo"), t.getString("who")))
        assertTrue(t.getLong("idade_ms") < 10_000)
        waitUntil("a fila vazia") { store.touches.isEmpty() }
    }

    @Test
    fun placeTagOpensThePlace() {
        house()
        ui.pressHome()
        touch(room)
        waitUntil("o aplicativo na frente") { ui.currentPackageName == ctx.packageName }
        waitForModule("InventarIA")
        waitForJs("location.pathname === '/correria/inventaria/comodo/sala'")
        shot("16-tag-place")
    }

    @Test
    fun offlineTouchWaitsAndGoesOnce() {
        house()
        ui.pressHome()
        control("take-down")
        touch(dose)
        waitUntil("o toque guardado") { store.touches.isNotEmpty() }
        Thread.sleep(3_000)
        control("bring-up")
        assertTrue("sem o site, nada chegou", arrived().isEmpty())
        waitUntil("o envio", 60_000) {
            ui.executeShellCommand("cmd jobscheduler run -f ${ctx.packageName} 3")
            Thread.sleep(1_000)
            store.touches.isEmpty()
        }
        val t = waitArrived("o toque que esperou", 1).single()
        assertTrue("a hora é a do toque", t.getLong("idade_ms") >= 3_000)
        Thread.sleep(2_000)
        assertTrue("uma vez só", arrived().isEmpty())
    }

    @Test
    fun readNowSaysThereIsNoNfc() {
        requireModernWebView()
        assumeTrue("este emulador tem NFC", NfcAdapter.getDefaultAdapter(ctx) == null)
        signIn()
        js("(window.CorreriaNfc.read({ known: [] }).then((r) => (window.tag = r.estado)), true)")
        waitForJs("window.tag === 'sem-nfc'")
        js("(window.CorreriaNfc.cancel().then(() => (window.tag = 'parou')), true)")
        waitForJs("window.tag === 'parou'")
    }
}
