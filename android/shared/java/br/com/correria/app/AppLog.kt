package br.com.correria.app

import android.os.Handler
import android.os.Looper
import android.util.Log

val mainThread = Handler(Looper.getMainLooper())

/** O registro do Android diz só o que aconteceu: nunca o endereço do site, o cookie, uma posição, uma medida nem o texto de um aviso. */
fun logWarning(what: String, error: Throwable? = null) {
    Log.w("CorrerIA", if (error == null) what else "$what (${error.javaClass.simpleName})")
}
