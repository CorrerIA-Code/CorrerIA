package br.com.correria.relogio

import android.os.Bundle
import android.view.View

/** Antes de ligar, como ligar; depois, o que dá para fazer. Com a casa inventada, é a mesma tela por cima. */
class Principal : Base() {
    private var desenhado: Any? = null

    override fun onCreate(estado: Bundle?) {
        super.onCreate(estado)
        if (demo && estado == null) Demonstracao.recomecar()
    }

    override fun onStart() {
        super.onStart()
        // o que se vê sem rede é o que chegou por último: a primeira tela já busca
        val antes = System.currentTimeMillis() - 60_000
        if (!demo && casa.ligado) for (r in listOf(HOJE, COMPRAS)) if ((fonte.tela(r)?.chegou ?: 0) < antes) fonte.atualizar(r) { Casa.mudou() }
    }

    /** As listas que chegam não mudam nada aqui: só desenha de novo o que mudou. */
    override fun aoMudar() {
        val agora = listOf(casa.ligado, casa.guarda.recado, Casa.ligando, fonte.ia)
        if (agora != desenhado) desenhar()
        desenhado = agora
    }

    override fun filhos(): List<View> = if (demo || casa.ligado) menu() else ligar()

    private fun menu() = listOfNotNull(
        v.hora(),
        v.texto("Demonstração", 14f, R.color.marca, 600).takeIf { demo },
        v.botao("Hoje", R.drawable.ic_dia) { abrir(Lista::class.java, HOJE) },
        v.botao("Lista de compras", R.drawable.ic_compras) { abrir(Lista::class.java, COMPRAS) },
        v.botao("Perguntar", R.drawable.ic_falar) { abrir(Perguntar::class.java) }.takeIf { fonte.ia },
    )

    private fun ligar(): List<View> {
        val recado = casa.guarda.recado
        return listOfNotNull(
            v.marca(),
            v.titulo("CorrerIA"),
            if (Casa.ligando) v.texto("Ligando…") else v.texto(recado, c = R.color.perigo).takeIf { recado.isNotEmpty() },
            v.texto("No aplicativo do celular, abra A sua conta e toque em Ligar o relógio."),
            v.botao("Ver a demonstração", R.drawable.ic_ver) { abrir(Principal::class.java, demo = true) },
        )
    }
}
