package br.com.correria.app

import android.app.Notification
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.json.JSONObject
import org.junit.Test
import org.junit.runner.RunWith

/** O aviso inteiro pelo serviço do Google: o site manda, o Google entrega ao emulador, e ele aparece. Precisa da internet e dos serviços do Google. */
@RunWith(AndroidJUnit4::class)
class GoogleNoticeTest : PhoneTestBase() {
    override val withGoogle = true

    @Test
    fun throughGoogle() {
        signIn()
        js("(location.href = '/correria/-/conta', true)")
        waitForJs("location.pathname === '/correria/-/conta' && !!document.querySelector('#receber')")
        js("(document.querySelector('#receber').click(), true)")
        waitUntil("a permissão") { store.registration.isNotEmpty() || tapAllow() }
        waitForJs("document.querySelector('#receber').getAttribute('aria-checked') === 'true'", 45_000)
        waitUntil("o lugar de entrega do Google", 60_000) { store.endpoint.startsWith("https://fcm.googleapis.com/") }
        ui.pressHome()
        control("notify", JSONObject().put("title", "ResolvIA · Lembrete").put("message", "Regar as plantas").put("data", JSONObject().put("tag", "g1").put("priority", "high")))
        waitUntil("o aviso pelo Google", 60_000) { shownNotices()["g1"]?.notification?.extras?.getCharSequence(Notification.EXTRA_TEXT).toString() == "Regar as plantas" }
        shot("14-google-notice")
    }
}
