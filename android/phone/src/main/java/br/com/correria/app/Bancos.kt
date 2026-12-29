package br.com.correria.app

import android.app.Notification
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification

/** Lê o aviso dos bancos que a pessoa marcou, e de mais nenhum aplicativo. O texto só vai para o site dela. A permissão guarda o nome da classe: não muda. */
class Bancos : NotificationListenerService() {
    /** O que chegou com o aplicativo parado e continua na tela. */
    override fun onListenerConnected() {
        val since = Store(this).lastPurchase
        runCatching { activeNotifications }.getOrNull().orEmpty().filter { it.postTime > since }.sortedBy { it.postTime }.forEach(::onNotificationPosted)
    }

    override fun onNotificationPosted(n: StatusBarNotification) {
        val store = Store(this)
        if (Item.PURCHASES.id !in store.reported || n.packageName !in store.banks) return
        val notification = n.notification
        if (n.isOngoing || notification.flags and Notification.FLAG_GROUP_SUMMARY != 0) return
        val title = notification.extras.getCharSequence(Notification.EXTRA_TITLE)?.toString().orEmpty()
        val text = listOf(Notification.EXTRA_BIG_TEXT, Notification.EXTRA_TEXT).map { notification.extras.getCharSequence(it)?.toString().orEmpty() }.maxBy { it.length }
        val current = "${n.key}\n$title\n$text".hashCode()
        if ((title.isEmpty() && text.isEmpty()) || current == last) return // o banco refez o mesmo aviso
        last = current
        DeviceData.addPurchase(this, n.packageName, title, text, n.postTime)
    }

    private companion object {
        var last = 0
    }
}
