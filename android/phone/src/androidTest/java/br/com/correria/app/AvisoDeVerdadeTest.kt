package br.com.correria.app

import android.app.Notification
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.json.JSONObject
import org.junit.Test
import org.junit.runner.RunWith

/** O aviso inteiro pelo serviço do Google: o site manda, o Google entrega ao emulador, e ele aparece. Precisa da internet e dos serviços do Google. */
@RunWith(AndroidJUnit4::class)
class AvisoDeVerdadeTest : NoEmulador() {
    override val comGoogle = true

    @Test
    fun peloGoogle() {
        entrar()
        js("(location.href = '/correria/-/conta', true)")
        ateJs("location.pathname === '/correria/-/conta' && !!document.querySelector('#receber')")
        js("(document.querySelector('#receber').click(), true)")
        ate("a permissão") { guarda.registro.isNotEmpty() || permitir() }
        ateJs("document.querySelector('#receber').getAttribute('aria-checked') === 'true'", 45_000)
        ate("o lugar de entrega do Google", 60_000) { guarda.entrega.startsWith("https://fcm.googleapis.com/") }
        ui.pressHome()
        controle("avisar", JSONObject().put("title", "ResolvIA · Lembrete").put("message", "Regar as plantas").put("data", JSONObject().put("tag", "g1").put("priority", "high")))
        ate("o aviso pelo Google", 60_000) { naTela()["g1"]?.notification?.extras?.getCharSequence(Notification.EXTRA_TEXT).toString() == "Regar as plantas" }
        foto("14-aviso-pelo-google")
    }
}
