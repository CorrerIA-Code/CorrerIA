package br.com.correria.relogio

import android.os.Bundle
import android.view.View

/** Antes de ligar, como ligar; depois, o que dá para fazer. Com a casa inventada, é a mesma tela por cima. */
class MainActivity : WatchActivity() {
    private var rendered: Any? = null

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        if (demo && saved == null) Demo.reset()
    }

    override fun onStart() {
        super.onStart()
        // o que se vê sem rede é o que chegou por último: a primeira tela já busca
        val stale = System.currentTimeMillis() - 60_000
        if (!demo && home.isLinked) for (route in listOf(TODAY, SHOPPING)) if ((source.screen(route)?.receivedAt ?: 0) < stale) source.refresh(route) { Home.notifyChange() }
    }

    /** As listas que chegam não mudam nada aqui: só desenha de novo o que mudou. */
    override fun onChanged() {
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
}
