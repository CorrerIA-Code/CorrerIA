package br.com.correria.app

import android.view.View
import android.view.ViewGroup
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.TextView

/** Uma tela que se desenha de novo a cada toque: o leitor de tela (o TalkBack) continua onde estava, em vez de voltar ao começo. */
object ScreenReader {
    /** Desenha (draw) e devolve o foco do leitor ao que tem o mesmo nome ou, se o nome mudou («Colírio, Feito»), ao que ficou no mesmo lugar. */
    fun keepPlace(root: View, draw: () -> Unit) {
        val before = readable(root)
        val at = before.indexOfFirst { it.isAccessibilityFocused }
        val name = before.getOrNull(at)?.let(::nameOf)
        draw()
        if (at < 0) return
        root.post {
            val now = readable(root)
            val target = now.firstOrNull { nameOf(it) == name } ?: now.getOrNull(at)
            target?.performAccessibilityAction(AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS, null)
        }
    }

    /** O que o leitor lê, na ordem: o que se toca, o que ele lê de uma vez e os textos. */
    private fun readable(v: View): List<View> = when {
        v.visibility != View.VISIBLE -> emptyList()
        v.isClickable || v.isScreenReaderFocusable || v is TextView -> listOf(v)
        v is ViewGroup -> (0 until v.childCount).flatMap { readable(v.getChildAt(it)) }
        else -> emptyList()
    }

    private fun nameOf(v: View) = (v.contentDescription ?: (v as? TextView)?.text).toString()
}
