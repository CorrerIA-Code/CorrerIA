package br.com.correria.app

import android.app.Application
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

class Aplicativo : Application() {
    override fun onCreate() {
        super.onCreate()
        Avisos.canais(this)
        Envio.ligar(this)
        Touches.resume(this)
    }
}

/** O que fala com o site e lê arquivos, fora da tela. */
val rede: ExecutorService = Executors.newCachedThreadPool()

/** Os envios do que o celular conta: um de cada vez. */
val fila: ExecutorService = Executors.newSingleThreadExecutor()
