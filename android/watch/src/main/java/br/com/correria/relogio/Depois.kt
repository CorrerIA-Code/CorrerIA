package br.com.correria.relogio

import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context

/** Manda os toques que ficaram esperando, quando a rede volta. */
class Depois : JobService() {
    override fun onStartJob(p: JobParameters): Boolean {
        val casa = Casa(this)
        Casa.rede.execute {
            val falta = casa.tentar { casa.mandar() }.isNotEmpty() && casa.guarda.fila.length() > 0
            Casa.mudou()
            jobFinished(p, falta)
        }
        return true
    }

    override fun onStopJob(p: JobParameters) = true

    companion object {
        private const val FILA = 1

        fun agendar(ctx: Context) {
            val js = ctx.getSystemService(JobScheduler::class.java)
            if (js.getPendingJob(FILA) == null) js.schedule(JobInfo.Builder(FILA, ComponentName(ctx, Depois::class.java)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).build())
        }
    }
}
