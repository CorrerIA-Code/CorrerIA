package br.com.correria.app

import android.content.Context
import android.health.connect.HealthConnectException
import android.health.connect.HealthConnectManager
import android.health.connect.ReadRecordsRequestUsingFilters
import android.health.connect.ReadRecordsResponse
import android.health.connect.TimeInstantRangeFilter
import android.health.connect.datatypes.BloodPressureRecord
import android.health.connect.datatypes.BodyTemperatureRecord
import android.health.connect.datatypes.InstantRecord
import android.health.connect.datatypes.WeightRecord
import android.os.OutcomeReceiver
import androidx.annotation.RequiresApi
import org.json.JSONObject
import java.time.Duration
import java.time.Instant
import java.util.concurrent.CompletableFuture
import java.util.concurrent.TimeUnit

/** A última de cada medida que está no Conexão Saúde do Android (a balança, o relógio ou a pessoa põem lá). Direto pelo sistema: do Android 14 em diante. */
@RequiresApi(34)
object Saude {
    private const val DE = "android.permission.health"
    val MEDIDAS = listOf("$DE.READ_WEIGHT", "$DE.READ_BLOOD_PRESSURE", "$DE.READ_BODY_TEMPERATURE")

    /** Com o aplicativo fechado, o Android pede uma permissão a mais; num celular que não a conhece, as medidas vão quando o aplicativo abre. */
    const val FECHADO = "$DE.READ_HEALTH_DATA_IN_BACKGROUND"

    fun ler(ctx: Context): JSONObject {
        val d = JSONObject()
        val hc = ctx.getSystemService(HealthConnectManager::class.java) ?: return d
        ultima(hc, WeightRecord::class.java)?.let { d.put("peso", medida(it.weight.inGrams / 1000, it.time)) }
        ultima(hc, BloodPressureRecord::class.java)?.let { d.put("pressao", medida(it.systolic.inMillimetersOfMercury, it.time).put("w", it.diastolic.inMillimetersOfMercury)) }
        ultima(hc, BodyTemperatureRecord::class.java)?.let { d.put("temperatura", medida(it.temperature.inCelsius, it.time)) }
        return d
    }

    private fun medida(v: Double, quando: Instant) = JSONObject().put("v", v).put("em", quando.toEpochMilli())

    private fun <T : InstantRecord> ultima(hc: HealthConnectManager, tipo: Class<T>): T? {
        val veio = CompletableFuture<T?>()
        val agora = Instant.now()
        val quando = TimeInstantRangeFilter.Builder().setStartTime(agora.minus(Duration.ofDays(29))).setEndTime(agora).build()
        val pedido = ReadRecordsRequestUsingFilters.Builder(tipo).setTimeRangeFilter(quando).setAscending(false).setPageSize(1).build()
        return try {
            hc.readRecords(pedido, { it.run() }, object : OutcomeReceiver<ReadRecordsResponse<T>, HealthConnectException> {
                override fun onResult(r: ReadRecordsResponse<T>) {
                    veio.complete(r.records.firstOrNull())
                }

                override fun onError(e: HealthConnectException) {
                    veio.complete(null) // sem a permissão desta medida, ou com o aplicativo fechado sem a outra
                }
            })
            veio.get(10, TimeUnit.SECONDS)
        } catch (e: Exception) {
            registro("saúde: não deu para ler", e)
            null
        }
    }
}
