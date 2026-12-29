package br.com.correria.relogio

import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context

/** Manda os toques que ficaram esperando, quando a rede volta. O trabalho agendado guarda o nome da classe: não muda. */
class Depois : JobService() {
    override fun onStartJob(p: JobParameters): Boolean {
        val home = Home(this)
        Home.siteExecutor.execute {
            val isPending = home.attempt { home.sendTaps() }.isNotEmpty() && home.store.queue.length() > 0
            Home.notifyChange()
            jobFinished(p, isPending)
        }
        return true
    }

    override fun onStopJob(p: JobParameters) = true

    companion object {
        private const val JOB = 1

        fun schedule(ctx: Context) {
            val js = ctx.getSystemService(JobScheduler::class.java)
            if (js.getPendingJob(JOB) == null) js.schedule(JobInfo.Builder(JOB, ComponentName(ctx, Depois::class.java)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).build())
        }
    }
}
