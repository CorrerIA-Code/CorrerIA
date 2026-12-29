package br.com.correria.app

import android.content.Context
import com.google.android.gms.tasks.Task
import com.google.android.gms.tasks.Tasks
import com.google.android.gms.wearable.CapabilityClient
import com.google.android.gms.wearable.Wearable
import org.json.JSONObject
import java.util.concurrent.TimeUnit

/** O relógio da pessoa (android/watch), pela ligação que o Android já tem entre os dois. Vai o endereço do site e um código de uma vez só: a senha e a
 *  sessão não saem daqui. O Android só entrega a quem tem o mesmo nome e a mesma assinatura deste aplicativo. */
object WatchLink {
    private const val CAPABILITY = "correria_relogio" // res/values/wear.xml, no do relógio
    const val LINK_PATH = "/ligar"
    const val NO_WATCH = "Nenhum relógio perto deste celular."
    const val NO_APP = "O relógio não tem o CorrerIA. Instale, abra nele e tente de novo."
    const val NOT_DELIVERED = "O relógio não respondeu. Deixe-o perto do celular e tente de novo."

    /** "" quando o relógio recebeu; a frase quando não. Quem chama não é a tela. */
    fun link(ctx: Context, address: String, code: String): String {
        val nodes = runCatching { await(Wearable.getCapabilityClient(ctx).getCapability(CAPABILITY, CapabilityClient.FILTER_REACHABLE)).nodes }.getOrElse { logWarning("o celular não fala com relógios", it); return NO_WATCH }
        val node = nodes.firstOrNull { it.isNearby } ?: nodes.firstOrNull()
        if (node == null) return if (runCatching { await(Wearable.getNodeClient(ctx).connectedNodes) }.getOrNull().isNullOrEmpty()) NO_WATCH else NO_APP
        val data = JSONObject().put("site", address).put("codigo", code).toString().toByteArray()
        return runCatching { await(Wearable.getMessageClient(ctx).sendMessage(node.id, LINK_PATH, data)) }.fold({ "" }, { logWarning("o recado não chegou ao relógio", it); NOT_DELIVERED })
    }

    private fun <T> await(t: Task<T>): T = Tasks.await(t, 15, TimeUnit.SECONDS)
}
