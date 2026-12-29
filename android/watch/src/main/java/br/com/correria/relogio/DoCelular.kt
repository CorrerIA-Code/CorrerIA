package br.com.correria.relogio

import com.google.android.gms.wearable.MessageEvent
import com.google.android.gms.wearable.WearableListenerService

/** O celular da pessoa manda o endereço do site e um código de uma vez só. O Android só entrega o que vem do mesmo aplicativo, com a mesma assinatura. O nome
 *  da classe já está registrado no relógio: não muda. */
class DoCelular : WearableListenerService() {
    override fun onMessageReceived(m: MessageEvent) {
        if (m.path == LINK_PATH) Home(this).link(m.data)
    }

    companion object {
        const val LINK_PATH = "/ligar"
    }
}
