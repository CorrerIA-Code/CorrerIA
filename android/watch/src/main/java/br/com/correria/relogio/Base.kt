package br.com.correria.relogio

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.ScrollView

/** Uma tela do relógio: deslizar para o lado volta. demo: a casa inventada. */
abstract class Base : Activity() {
    protected val demo by lazy { intent.getBooleanExtra(DEMO, false) }
    protected val v by lazy { Visual(this) }
    protected val casa by lazy { Casa(this) }
    protected val fonte: Fonte by lazy { if (demo) Demonstracao else casa }
    protected lateinit var pagina: ScrollView
    private val mudou: () -> Unit = { if (!isFinishing) aoMudar() }

    /** O que está na tela agora. */
    protected abstract fun filhos(): List<View>

    override fun onCreate(estado: Bundle?) {
        super.onCreate(estado)
        pagina = v.pagina()
        setContentView(pagina)
    }

    override fun onStart() {
        super.onStart()
        Casa.ouvintes += mudou
        aoMudar()
    }

    override fun onResume() {
        super.onResume()
        pagina.requestFocus()
    }

    override fun onStop() {
        Casa.ouvintes -= mudou
        super.onStop()
    }

    /** O que chegou, um toque ou a ligação mudou. Fora da primeira tela, sem a chave não há o que mostrar. */
    protected open fun aoMudar() = if (demo || casa.ligado) desenhar() else finish()

    protected fun desenhar() = v.encher(pagina, filhos())

    protected fun abrir(qual: Class<out Base>, rota: String = "", demo: Boolean = this.demo) = startActivity(Intent(this, qual).putExtra(DEMO, demo).putExtra(ROTA, rota))

    companion object {
        const val DEMO = "demo"
        const val ROTA = "rota"
    }
}
