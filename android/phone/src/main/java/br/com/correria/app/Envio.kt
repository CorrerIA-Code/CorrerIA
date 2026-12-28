package br.com.correria.app

import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context

/** Manda ao site o que mudou: na hora, e de 15 em 15 minutos. Sem rede, o Android espera ela voltar. */
class Envio : JobService() {
    override fun onStartJob(p: JobParameters): Boolean {
        fila.execute {
            val deu = Celular.mandar(this)
            jobFinished(p, !deu && p.jobId == AGORA)
        }
        return true
    }

    override fun onStopJob(p: JobParameters) = true

    companion object {
        private const val SEMPRE = 1
        private const val AGORA = 2

        private fun trabalho(ctx: Context, qual: Int) = JobInfo.Builder(qual, ComponentName(ctx, Envio::class.java)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)

        /** O envio de sempre só existe com alguma coisa ligada. */
        fun ligar(ctx: Context) {
            val js = ctx.getSystemService(JobScheduler::class.java)
            if (Guarda(ctx).conta.isEmpty()) return js.cancel(SEMPRE)
            if (js.getPendingJob(SEMPRE) == null) js.schedule(trabalho(ctx, SEMPRE).setPeriodic(15 * 60_000L).setPersisted(true).build())
        }

        fun agora(ctx: Context) {
            ligar(ctx)
            val js = ctx.getSystemService(JobScheduler::class.java)
            if (js.schedule(trabalho(ctx, AGORA).setExpedited(true).build()) != JobScheduler.RESULT_SUCCESS) js.schedule(trabalho(ctx, AGORA).build())
        }
    }
}
