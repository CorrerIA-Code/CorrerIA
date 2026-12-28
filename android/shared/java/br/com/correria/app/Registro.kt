package br.com.correria.app

import android.os.Handler
import android.os.Looper
import android.util.Log

val naTela = Handler(Looper.getMainLooper())

/** O registro do Android diz só o que aconteceu: nunca o endereço do site, o cookie, uma posição, uma medida nem o texto de um aviso. */
fun registro(oQue: String, erro: Throwable? = null) {
    Log.w("CorrerIA", if (erro == null) oQue else "$oQue (${erro.javaClass.simpleName})")
}
