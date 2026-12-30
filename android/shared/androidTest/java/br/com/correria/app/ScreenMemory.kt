package br.com.correria.app

import android.app.Instrumentation
import android.os.Build

/**
 * O teste lê a tela de uma memória do Android. Num emulador lento, ela guarda o texto e o lugar de antes (a página que se redesenhou, a tela que voltou): o que
 * está à vista não aparece, e o toque cai no vizinho. Esquecida, a próxima leitura é a da tela de agora.
 */
fun forgetScreen(inst: Instrumentation) {
    val automation = inst.uiAutomation
    if (Build.VERSION.SDK_INT >= 34) automation.clearCache() else automation.serviceInfo = automation.serviceInfo // o de antes só a limpa por aqui
}
