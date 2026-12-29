package br.com.correria.relogio

import android.view.HapticFeedbackConstants
import android.view.View
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** O dia da pessoa ou a lista de compras. O toque marca, e no que está feito volta atrás. */
class ChecklistActivity : WatchActivity() {
    private val route by lazy { intent.getStringExtra(ROUTE) ?: TODAY }
    private var isLoading = false
    private var error = ""
    private var message = ""

    override fun onStart() {
        super.onStart()
        load()
    }

    override fun onStop() {
        message = ""
        super.onStop()
    }

    private fun load() {
        isLoading = true
        source.refresh(route) {
            isLoading = false
            error = it
            Home.notifyChange()
        }
        render()
    }

    override fun onChanged() {
        val newMessage = if (demo) "" else home.store.message
        if (newMessage.isNotEmpty() && home.isLinked) {
            message = newMessage
            home.store.message = ""
            page.post { page.smoothScrollTo(0, 0) } // a frase fica no alto
        }
        super.onChanged()
    }

    override fun views(): List<View> {
        val screen = source.screen(route)
        val isOffline = error == Home.OFFLINE
        val list = mutableListOf<View>(ui.clock(), ui.title(screen?.title ?: if (route == TODAY) "Hoje" else "Lista de compras"))
        val notice = when {
            message.isNotEmpty() -> message
            error.isEmpty() -> ""
            !isOffline -> error
            screen == null -> "Sem rede. Deixe o relógio perto do celular ou ligue o Wi-Fi dele."
            else -> "Sem rede. A lista é ${timeLabel(screen.receivedAt)}."
        }
        if (notice.isNotEmpty()) list += ui.text(notice, colorId = R.color.danger)
        if (screen == null && isLoading) list += ui.text("Carregando…")
        screen?.notices?.forEach { list += ui.text(it, colorId = R.color.danger) }
        if (!screen?.emptyText.isNullOrEmpty()) list += ui.text(screen.emptyText)
        for (group in screen?.groups.orEmpty()) {
            list += ui.groupTitle(group.title)
            for (item in group.items) list += ui.row(item, if (route == TODAY) "Feito" else "Comprado") { tap(item) }
        }
        if (!demo && !isLoading) list += ui.button(if (error.isEmpty()) "Atualizar" else "Tentar de novo", R.drawable.ic_retry) { load() }
        return list
    }

    private fun tap(item: Item) {
        message = ""
        page.performHapticFeedback(HapticFeedbackConstants.CONFIRM)
        source.tap(route, item.id, !item.isDone)
    }

    companion object {
        /** De quando é o que está na tela: «das 14:05», ou com o dia quando não é de hoje. */
        fun timeLabel(ms: Long, today: LocalDate = LocalDate.now(), zone: ZoneId = ZoneId.systemDefault()): String {
            val time = Instant.ofEpochMilli(ms).atZone(zone)
            return time.format(DateTimeFormatter.ofPattern(if (time.toLocalDate() == today) "'das' HH:mm" else "'de' dd/MM 'às' HH:mm"))
        }
    }
}
