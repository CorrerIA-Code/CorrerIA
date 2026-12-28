package br.com.correria.app

import android.app.Notification
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification

/** Lê o aviso dos bancos que a pessoa marcou, e de mais nenhum aplicativo. O texto só vai para o site dela. */
class Bancos : NotificationListenerService() {
    /** O que chegou com o aplicativo parado e continua na tela. */
    override fun onListenerConnected() {
        val desde = Guarda(this).ultimaCompra
        runCatching { activeNotifications }.getOrNull().orEmpty().filter { it.postTime > desde }.sortedBy { it.postTime }.forEach(::onNotificationPosted)
    }

    override fun onNotificationPosted(n: StatusBarNotification) {
        val g = Guarda(this)
        if (Item.COMPRAS.id !in g.conta || n.packageName !in g.bancos) return
        val a = n.notification
        if (n.isOngoing || a.flags and Notification.FLAG_GROUP_SUMMARY != 0) return
        val titulo = a.extras.getCharSequence(Notification.EXTRA_TITLE)?.toString().orEmpty()
        val texto = listOf(Notification.EXTRA_BIG_TEXT, Notification.EXTRA_TEXT).map { a.extras.getCharSequence(it)?.toString().orEmpty() }.maxBy { it.length }
        val este = "${n.key}\n$titulo\n$texto".hashCode()
        if ((titulo.isEmpty() && texto.isEmpty()) || este == ultimo) return // o banco refez o mesmo aviso
        ultimo = este
        Celular.compra(this, n.packageName, titulo, texto, n.postTime)
    }

    private companion object {
        var ultimo = 0
    }
}
