package com.example.jobpulse

import android.app.Application
import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.example.jobpulse.data.*
import kotlinx.coroutines.*
import java.time.LocalDate

enum class Host(val title: String, val url: String) {
    Emulator("Emulator", "http://10.0.2.2:8000/"),
    Usb("USB phone", "http://127.0.0.1:8000/")
}

sealed interface Load<out T> {
    data object Waiting : Load<Nothing>
    data object Loading : Load<Nothing>
    data class Failed(val message: String) : Load<Nothing>
    data class Data<T>(val value: T) : Load<T>
}

/** One cancellable request per resource. Changing a filter removes the old result immediately. */
class Request<T> {
    var state by mutableStateOf<Load<T>>(Load.Waiting)
        private set
    val value: T? get() = (state as? Load.Data)?.value
    private var running: Job? = null

    fun clear() {
        running?.cancel()
        running = null
        state = Load.Waiting
    }

    fun fetch(scope: CoroutineScope, action: suspend () -> T) {
        clear()
        state = Load.Loading
        running = scope.launch {
            try {
                val result = action()
                ensureActive()
                state = Load.Data(result)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (e: Exception) {
                ensureActive()
                state = Load.Failed(apiError(e))
            }
        }
    }
}

val Market.key: String get() = "$segmentType/$segmentId"
val Market.isProvince: Boolean get() = segmentType == "province"
fun startBound(first: String, last: String, days: Int?): String? {
    if (days == null) return null
    val start = LocalDate.parse(last).minusDays(days.toLong() - 1)
    return maxOf(start, LocalDate.parse(first)).toString()
}

data class Catalog(
    val metadata: Metadata,
    val provinces: List<Market>,
    val occupations: List<Market>,
    val models: List<Model>
) {
    val markets = provinces + occupations
    fun label(id: String) = models.find { it.id == id }?.name ?: id
}

class PulseViewModel(app: Application) : AndroidViewModel(app) {
    private val prefs = app.getSharedPreferences("pulse", Context.MODE_PRIVATE)
    var host by mutableStateOf(Host.entries.find { it.name == prefs.getString("host", null) } ?: Host.Emulator)
        private set
    var saved by mutableStateOf(prefs.getStringSet("saved", emptySet()).orEmpty().toSet())
        private set
    var api by mutableStateOf(createApi(host.url))
        private set
    var health by mutableStateOf<Load<Status>>(Load.Waiting)
        private set
    var readiness by mutableStateOf<Load<Status>>(Load.Waiting)
        private set
    var catalog by mutableStateOf<Load<Catalog>>(Load.Waiting)
        private set
    val data get() = (catalog as? Load.Data)?.value
    val dashboard = Request<Dashboard>()
    val regions = Request<Rankings>()
    val sectors = Request<Rankings>()
    val trend = Request<Trend>()
    val salaryTables = listOf("provinces","occupations","education","experience").associateWith { Request<Salaries>() }
    val estimate = Request<Forecast>()
    val estimates = Request<Comparison>()
    val history = Request<History>()
    val score = Request<ModelScore>()
    val comparison = Request<ModelComparison>()
    var market by mutableStateOf<Market?>(null)
        private set
    var model by mutableStateOf<Model?>(null)
        private set
    var interval by mutableStateOf("monthly")
        private set
    var demandDays by mutableStateOf<Int?>(null)
        private set
    var historyDays by mutableStateOf<Int?>(30)
        private set
    var scoreScope by mutableStateOf("market")
        private set
    private var connect: Job? = null

    init { refresh() }

    fun bookmark(item: Market) {
        saved = if (item.key in saved) saved - item.key else saved + item.key
        prefs.edit().putStringSet("saved",saved).apply()
    }

    fun switchHost(new: Host) {
        host = new
        prefs.edit().putString("host",host.name).apply()
        refresh()
    }

    fun refresh() {
        connect?.cancel()
        listOf(dashboard, regions, sectors, trend, estimate, estimates, history, score, comparison)
            .forEach { it.clear() }
        salaryTables.values.forEach { it.clear() }
        val previous = market?.key
        val selected = model?.id
        market = null
        model = null
        val client = createApi(host.url)
        api = client
        health = Load.Loading
        readiness = Load.Waiting
        catalog = Load.Loading
        connect = viewModelScope.launch {
            try {
                val server = client.health()
                ensureActive()
                check(server.status == "ok")
                health = Load.Data(server)
                readiness = Load.Loading
                val ready = client.ready()
                ensureActive()
                check(ready.status == "ready")
                readiness = Load.Data(ready)
                val meta = client.metadata()
                // Validate dates before passing them to range pickers and chart labels.
                listOf(meta.dataFrom,meta.dataThrough,meta.forecastDate,meta.trainingThrough,
                    meta.testFrom,meta.testThrough).forEach { LocalDate.parse(it) }
                val directory = coroutineScope {
                    val provinces = async { client.provinces() }
                    val occupations = async { client.occupations() }
                    val models = async { client.models() }
                    Catalog(meta, provinces.await(), occupations.await(), models.await())
                }
                ensureActive()
                catalog = Load.Data(directory)
                model = directory.models.find { it.id == selected }
                    ?: directory.models.find { it.id == meta.defaultModel }
                    ?: directory.models.firstOrNull()
                market = directory.markets.find { it.key == previous }
                    ?: directory.provinces.find { it.segmentId == "ON" }
                    ?: directory.markets.firstOrNull()
                dashboard.fetch(viewModelScope) { client.dashboard() }
                regions.fetch(viewModelScope) { client.topProvinces() }
                sectors.fetch(viewModelScope) { client.topOccupations() }
                comparison.fetch(viewModelScope) { client.compareModels() }
                salaryTables.forEach { (key, request) ->
                    request.fetch(viewModelScope) { client.salaries(key) }
                }
                loadMarket()
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (e: Exception) {
                ensureActive()
                val error = Load.Failed(apiError(e))
                if (health == Load.Loading) health = error
                if (readiness == Load.Loading) readiness = error
                catalog = error
            }
        }
    }

    fun pickMarket(item: Market) {
        if (market == item) return
        market = item
        loadMarket()
    }

    fun pickModel(item: Model) {
        if (model == item) return
        model = item
        loadModel()
    }

    private fun loadMarket() {
        val chosen = market ?: return
        loadTrend()
        estimates.fetch(viewModelScope) { api.compareForecasts(chosen.segmentType, chosen.segmentId) }
        loadModel()
    }

    private fun loadModel() {
        val chosen = market ?: return
        val id = model?.id ?: return
        estimate.fetch(viewModelScope) { api.forecast(chosen.segmentType, chosen.segmentId, id) }
        loadHistory()
        loadScore()
    }

    fun loadTrend(group: String = interval, days: Int? = demandDays) {
        val chosen = market ?: return
        val meta = data?.metadata ?: return
        interval = group
        demandDays = days
        trend.fetch(viewModelScope) {
            api.demand(chosen.segmentType,chosen.segmentId,group,
                startBound(meta.dataFrom,meta.dataThrough,days), meta.dataThrough)
        }
    }

    fun loadHistory(days: Int? = historyDays) {
        val chosen = market ?: return
        val id = model?.id ?: return
        val meta = data?.metadata ?: return
        historyDays = days
        history.fetch(viewModelScope) {
            api.history(chosen.segmentType,chosen.segmentId,id,
                startBound(meta.testFrom,meta.testThrough,days),meta.testThrough)
        }
    }

    fun loadScore(scope: String = scoreScope) {
        val chosen = market ?: return
        val id = model?.id ?: return
        scoreScope = scope
        score.fetch(viewModelScope) {
            api.metrics(id, chosen.segmentType.takeUnless { scope == "all" },
                chosen.segmentId.takeIf { scope == "market" })
        }
    }
}
