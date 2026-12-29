package br.com.correria.relogio

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.ScrollView

/** Uma tela do relógio: deslizar para o lado volta. demo: a casa inventada. */
abstract class WatchActivity : Activity() {
    protected val demo by lazy { intent.getBooleanExtra(DEMO, false) }
    protected val ui by lazy { ViewKit(this) }
    protected val home by lazy { Home(this) }
    protected val source: Source by lazy { if (demo) Demo else home }
    protected lateinit var page: ScrollView
    private val changeListener: () -> Unit = { if (!isFinishing) onChanged() }

    /** O que está na tela agora. */
    protected abstract fun views(): List<View>

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        page = ui.page()
        setContentView(page)
    }

    override fun onStart() {
        super.onStart()
        Home.listeners += changeListener
        onChanged()
    }

    override fun onResume() {
        super.onResume()
        page.requestFocus()
    }

    override fun onStop() {
        Home.listeners -= changeListener
        super.onStop()
    }

    /** O que chegou, um toque ou a ligação mudou. Fora da primeira tela, sem a chave não há o que mostrar. */
    protected open fun onChanged() = if (demo || home.isLinked) render() else finish()

    protected fun render() = ui.fill(page, views())

    protected fun openScreen(target: Class<out WatchActivity>, route: String = "", demo: Boolean = this.demo) = startActivity(Intent(this, target).putExtra(DEMO, demo).putExtra(ROUTE, route))

    companion object {
        const val DEMO = "demo"
        const val ROUTE = "rota"
    }
}
