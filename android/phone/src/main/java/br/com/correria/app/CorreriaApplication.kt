package br.com.correria.app

import android.app.Application
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

class CorreriaApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        Notices.createChannels(this)
        Envio.schedule(this)
        Touches.resume(this)
    }
}

/** O que fala com o site e lê arquivos, fora da tela. */
val ioExecutor: ExecutorService = Executors.newCachedThreadPool()

/** Os envios do que o celular conta: um de cada vez. */
val sendExecutor: ExecutorService = Executors.newSingleThreadExecutor()
