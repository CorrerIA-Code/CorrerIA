package br.com.correria.app

import android.app.Instrumentation
import android.view.View
import android.view.inspector.WindowInspector
import com.google.android.apps.common.testing.accessibility.framework.AccessibilityCheckResult.AccessibilityCheckResultType
import com.google.android.apps.common.testing.accessibility.framework.AccessibilityViewCheckResult
import com.google.android.apps.common.testing.accessibility.framework.integrations.espresso.AccessibilityValidator
import java.util.Locale

/**
 * A conferência de acessibilidade do Google (a do Espresso e do Scanner de acessibilidade) nas telas do próprio aplicativo: o que se toca sem nome, com
 * menos de 48 dp ou com o toque de outro por cima, a letra com pouco contraste. O site dentro do aplicativo é conferido no navegador (screen_reader.py).
 */
object AccessibilityCheck {
    /** O que está errado em cada janela à vista do aplicativo, uma linha por defeito. */
    fun problems(inst: Instrumentation): List<String> {
        var found = emptyList<String>()
        inst.runOnMainSync {
            val validator = AccessibilityValidator().setThrowExceptionFor(null).setCaptureScreenshots(false)
            found = WindowInspector.getGlobalWindowViews().filter { it.isShown }.flatMap { validator.checkAndReturnResults(it) }
                .filter { it.type == AccessibilityCheckResultType.ERROR && isOurs(inst, it.view) }.map(::describe).distinct()
        }
        return found
    }

    /** As peças que o WebView do aparelho põe na tela cheia vêm do programa dele, e não do aplicativo. */
    private fun isOurs(inst: Instrumentation, view: View?): Boolean {
        val loader = view?.javaClass?.classLoader ?: return true
        return loader === View::class.java.classLoader || loader === inst.targetContext.classLoader || loader === inst.context.classLoader
    }

    private fun describe(r: AccessibilityViewCheckResult): String {
        val name = r.view?.let { it.contentDescription ?: (it as? android.widget.TextView)?.text }.toString()
        return "${r.accessibilityHierarchyCheck.simpleName}: ${r.view?.javaClass?.simpleName} «$name»: ${r.getMessage(Locale.ENGLISH)}"
    }
}
