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
