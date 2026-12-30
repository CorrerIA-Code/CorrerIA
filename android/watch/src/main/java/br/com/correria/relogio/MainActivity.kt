package br.com.correria.relogio

import android.os.Bundle
import android.view.View
import br.com.correria.app.HomeNetwork

/** Antes de ligar, como ligar; depois, o que dá para fazer. Com a casa inventada, é a mesma tela por cima. */
class MainActivity : WatchActivity() {
    private var rendered: Any? = null
    private var isAsking = false // a janela da permissão está aberta
    private var hasAsked = false // uma vez por abertura: quem disse não duas vezes não vê mais a janela

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        if (demo && saved == null) Demo.reset()
    }

    override fun onStart() {
        super.onStart()
        if (!demo && home.isLinked && !hasAsked && !HomeNetwork.isOpen(this)) Home.siteExecutor.execute { if (HomeNetwork.isBlocked(this, home.store.address)) runOnUiThread(::askHomeNetwork) }
        // o que se vê sem rede é o que chegou por último: a primeira tela já busca
        refreshSince(System.currentTimeMillis() - 60_000)
    }

    private fun refreshSince(stale: Long) {
        if (!demo && home.isLinked) for (route in listOf(TODAY, SHOPPING)) if ((source.screen(route)?.receivedAt ?: 0) < stale) source.refresh(route) { Home.notifyChange() }
    }

    /** O site está na rede da casa: do Android 17 em diante, a pessoa permite antes. */
    private fun askHomeNetwork() {
        if (isAsking || isDestroyed) return
        isAsking = true
        hasAsked = true
        requestPermissions(arrayOf(HomeNetwork.PERMISSION), HOME_NETWORK_REQUEST)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<String>, results: IntArray) {
        isAsking = false
        home.resumeLink()
        if (HomeNetwork.isOpen(this)) refreshSince(System.currentTimeMillis())
    }

    /** As listas que chegam não mudam nada aqui: só desenha de novo o que mudou. */
    override fun onChanged() {
        if (!demo && Home.waitingLink != null) askHomeNetwork()
        val state = listOf(home.isLinked, home.store.message, Home.isLinking, source.hasAi)
        if (state != rendered) render()
        rendered = state
    }

    override fun views(): List<View> = if (demo || home.isLinked) menuViews() else linkViews()

    private fun menuViews() = listOfNotNull(
        ui.clock(),
        ui.text("Demonstração", 14f, R.color.brand, 600).takeIf { demo },
        ui.button("Hoje", R.drawable.ic_day) { openScreen(ChecklistActivity::class.java, TODAY) },
        ui.button("Lista de compras", R.drawable.ic_shopping) { openScreen(ChecklistActivity::class.java, SHOPPING) },
        ui.button("Perguntar", R.drawable.ic_mic) { openScreen(AskActivity::class.java) }.takeIf { source.hasAi },
    )

    private fun linkViews(): List<View> {
        val message = home.store.message
        return listOfNotNull(
            ui.logo(),
            ui.title("CorrerIA"),
            if (Home.isLinking) ui.text("Ligando…") else ui.text(message, colorId = R.color.danger).takeIf { message.isNotEmpty() },
            ui.text("No aplicativo do celular, abra A sua conta e toque em Ligar o relógio."),
            ui.button("Ver a demonstração", R.drawable.ic_view) { openScreen(MainActivity::class.java, demo = true) },
        )
    }

    private companion object {
        const val HOME_NETWORK_REQUEST = 1
    }
}
