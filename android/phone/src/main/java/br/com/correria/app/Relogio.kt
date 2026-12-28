package br.com.correria.app

import android.content.Context
import com.google.android.gms.tasks.Task
import com.google.android.gms.tasks.Tasks
import com.google.android.gms.wearable.CapabilityClient
import com.google.android.gms.wearable.Wearable
import org.json.JSONObject
import java.util.concurrent.TimeUnit

/** O relógio da pessoa (apk/relogio), pela ligação que o Android já tem entre os dois. Vai o endereço do site e um código de uma vez só: a senha e a
 *  sessão não saem daqui. O Android só entrega a quem tem o mesmo nome e a mesma assinatura deste aplicativo. */
object Relogio {
    private const val TEM = "correria_relogio" // res/values/wear.xml, no do relógio
    const val LIGAR = "/ligar"
    const val NENHUM = "Nenhum relógio perto deste celular."
    const val SEM_APP = "O relógio não tem o CorrerIA. Instale, abra nele e tente de novo."
    const val NAO_CHEGOU = "O relógio não respondeu. Deixe-o perto do celular e tente de novo."

    /** "" quando o relógio recebeu; a frase quando não. Quem chama não é a tela. */
    fun ligar(ctx: Context, endereco: String, codigo: String): String {
        val com = runCatching { esperar(Wearable.getCapabilityClient(ctx).getCapability(TEM, CapabilityClient.FILTER_REACHABLE)).nodes }.getOrElse { registro("o celular não fala com relógios", it); return NENHUM }
        val no = com.firstOrNull { it.isNearby } ?: com.firstOrNull()
        if (no == null) return if (runCatching { esperar(Wearable.getNodeClient(ctx).connectedNodes) }.getOrNull().isNullOrEmpty()) NENHUM else SEM_APP
        val dados = JSONObject().put("site", endereco).put("codigo", codigo).toString().toByteArray()
        return runCatching { esperar(Wearable.getMessageClient(ctx).sendMessage(no.id, LIGAR, dados)) }.fold({ "" }, { registro("o recado não chegou ao relógio", it); NAO_CHEGOU })
    }

    private fun <T> esperar(t: Task<T>): T = Tasks.await(t, 15, TimeUnit.SECONDS)
}
