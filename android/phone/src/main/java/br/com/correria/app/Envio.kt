package br.com.correria.app

import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context

/** Manda ao site o que mudou: na hora, e de 15 em 15 minutos. Sem rede, o Android espera ela voltar. O trabalho agendado guarda o nome da classe: não muda. */
class Envio : JobService() {
    override fun onStartJob(p: JobParameters): Boolean {
        sendExecutor.execute {
            val ok = DeviceData.send(this)
            jobFinished(p, !ok && p.jobId == NOW)
        }
        return true
    }

    override fun onStopJob(p: JobParameters) = true

    companion object {
        private const val PERIODIC = 1
        private const val NOW = 2

        private fun job(ctx: Context, id: Int) = JobInfo.Builder(id, ComponentName(ctx, Envio::class.java)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)

        /** O envio de sempre só existe com alguma coisa ligada. */
        fun schedule(ctx: Context) {
            val js = ctx.getSystemService(JobScheduler::class.java)
            if (Store(ctx).reported.isEmpty()) return js.cancel(PERIODIC)
            if (js.getPendingJob(PERIODIC) == null) js.schedule(job(ctx, PERIODIC).setPeriodic(15 * 60_000L).setPersisted(true).build())
        }

        fun sendNow(ctx: Context) {
            schedule(ctx)
            val js = ctx.getSystemService(JobScheduler::class.java)
            if (js.schedule(job(ctx, NOW).setExpedited(true).build()) != JobScheduler.RESULT_SUCCESS) js.schedule(job(ctx, NOW).build())
        }
    }
}
