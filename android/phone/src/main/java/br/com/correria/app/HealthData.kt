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
object HealthData {
    private const val PREFIX = "android.permission.health"
    val READ_PERMISSIONS = listOf("$PREFIX.READ_WEIGHT", "$PREFIX.READ_BLOOD_PRESSURE", "$PREFIX.READ_BODY_TEMPERATURE")

    /** Com o aplicativo fechado, o Android pede uma permissão a mais; num celular que não a conhece, as medidas vão quando o aplicativo abre. */
    const val BACKGROUND_PERMISSION = "$PREFIX.READ_HEALTH_DATA_IN_BACKGROUND"

    fun read(ctx: Context): JSONObject {
        val d = JSONObject()
        val hc = ctx.getSystemService(HealthConnectManager::class.java) ?: return d
        latest(hc, WeightRecord::class.java)?.let { d.put("peso", measurement(it.weight.inGrams / 1000, it.time)) }
        latest(hc, BloodPressureRecord::class.java)?.let { d.put("pressao", measurement(it.systolic.inMillimetersOfMercury, it.time).put("w", it.diastolic.inMillimetersOfMercury)) }
        latest(hc, BodyTemperatureRecord::class.java)?.let { d.put("temperatura", measurement(it.temperature.inCelsius, it.time)) }
        return d
    }

    private fun measurement(v: Double, time: Instant) = JSONObject().put("v", v).put("em", time.toEpochMilli())

    private fun <T : InstantRecord> latest(hc: HealthConnectManager, type: Class<T>): T? {
        val result = CompletableFuture<T?>()
        val now = Instant.now()
        val range = TimeInstantRangeFilter.Builder().setStartTime(now.minus(Duration.ofDays(29))).setEndTime(now).build()
        val request = ReadRecordsRequestUsingFilters.Builder(type).setTimeRangeFilter(range).setAscending(false).setPageSize(1).build()
        return try {
            hc.readRecords(request, { it.run() }, object : OutcomeReceiver<ReadRecordsResponse<T>, HealthConnectException> {
                override fun onResult(r: ReadRecordsResponse<T>) {
                    result.complete(r.records.firstOrNull())
                }

                override fun onError(e: HealthConnectException) {
                    result.complete(null) // sem a permissão desta medida, ou com o aplicativo fechado sem a outra
                }
            })
            result.get(10, TimeUnit.SECONDS)
        } catch (e: Exception) {
            logWarning("saúde: não deu para ler", e)
            null
        }
    }
}
