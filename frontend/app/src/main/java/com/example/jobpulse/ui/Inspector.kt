package com.example.jobpulse.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.ChevronRight
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.ContentCopy
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.example.jobpulse.Load
import com.example.jobpulse.PulseViewModel
import com.example.jobpulse.data.apiError
import com.example.jobpulse.startBound
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

private val inspectorJson = Json { prettyPrint = true }
private class Probe(val path: String, val execute: suspend () -> String)
private class Payload(val json: String) {
    val lines = json.lines()
}

// Use the same typed calls and snapshot checks as the rest of the application.
private inline fun <reified T : Any> get(path: String, crossinline call: suspend () -> T) =
    Probe(path) { inspectorJson.encodeToString(call()) }

private fun probes(vm: PulseViewModel): List<Pair<String, Probe?>> {
    val api = vm.api
    val meta = vm.data?.metadata
    val market = vm.market
    val model = vm.model?.id
    val interval = vm.interval
    val kind = market?.segmentType
    val id = market?.segmentId
    val selection = "segment_type=$kind&segment_id=$id"
    val demandStart = meta?.let { startBound(it.dataFrom, it.dataThrough, vm.demandDays) }
    val historyStart = meta?.let { startBound(it.testFrom, it.testThrough, vm.historyDays) }
    val scoreKind = kind.takeUnless { vm.scoreScope == "all" }
    val scoreId = id.takeIf { vm.scoreScope == "market" }
    fun parameter(key: String, value: String?) = value?.let { "&$key=$it" }.orEmpty()

    return listOf(
        "Server health" to get("/health") { api.health() },
        "Data readiness" to get("/ready") { api.ready() },
        "Dataset metadata" to get("/api/v1/metadata") { api.metadata() },
        "Provinces & territories" to get("/api/v1/provinces") { api.provinces() },
        "Occupation groups" to get("/api/v1/occupations") { api.occupations() },
        "Dashboard totals" to get("/api/v1/dashboard") { api.dashboard() },
        "Top provinces" to get("/api/v1/dashboard/top-provinces?limit=13") { api.topProvinces(13) },
        "Top occupations" to get("/api/v1/dashboard/top-occupations?limit=13") { api.topOccupations(13) },
        "Market demand" to if (kind != null && id != null && meta != null) {
            get("/api/v1/demand/$kind/$id?interval=$interval" +
                parameter("start_date", demandStart) + "&end_date=${meta.dataThrough}") {
                api.demand(kind, id, interval, demandStart, meta.dataThrough)
            }
        } else null,
        "Provincial salaries" to get("/api/v1/salaries/provinces") { api.salaries("provinces") },
        "Compare forecasts" to if (kind != null && id != null) {
            get("/api/v1/forecasts/compare?$selection") { api.compareForecasts(kind, id) }
        } else null,
        "Forecast history" to if (kind != null && id != null && model != null && meta != null) {
            get("/api/v1/forecasts/history?$selection&model=$model" +
                parameter("start_date", historyStart) + "&end_date=${meta.testThrough}") {
                api.history(kind, id, model, historyStart, meta.testThrough)
            }
        } else null,
        "Next-day forecast" to if (kind != null && id != null && model != null) {
            get("/api/v1/forecasts/$kind/$id?model=$model") { api.forecast(kind, id, model) }
        } else null,
        "Model catalog" to get("/api/v1/models") { api.models() },
        "Model metrics" to if (model != null && (market != null || vm.scoreScope == "all")) {
            get("/api/v1/models/metrics?model=$model" +
                parameter("segment_type", scoreKind) + parameter("segment_id", scoreId)) {
                api.metrics(model, scoreKind, scoreId)
            }
        } else null,
        "Compare models" to get("/api/v1/models/comparison") { api.compareModels() }
    )
}

@Composable
fun Inspector(vm: PulseViewModel) {
    val ready = vm.data != null
    val routes = remember(vm.api, vm.data, vm.market, vm.model, vm.interval,
        vm.demandDays, vm.historyDays, vm.scoreScope) { probes(vm) }
    // A different host, snapshot or selection dismisses the dialog and cancels its call.
    var active by remember(routes) { mutableStateOf<Pair<String, Probe>?>(null) }
    val colors = MaterialTheme.colorScheme
    val type = MaterialTheme.typography

    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("API inspector", style = type.titleLarge, fontWeight = FontWeight.Bold, color = colors.onSurface)
        Text(
            if (ready) "Tap a request to inspect its JSON using your current filters."
            else "Health checks are available. Reconnect to load the data requests.",
            style = type.bodySmall, color = colors.onSurfaceVariant
        )
        Surface(shape = RoundedCornerShape(22.dp), color = colors.surface) {
            Column {
                routes.forEachIndexed { index, (title, route) ->
                    val enabled = route != null && (ready || index < 2)
                    if (index > 0) HorizontalDivider(
                        Modifier.padding(horizontal = 16.dp), color = colors.outlineVariant.copy(alpha = .5f)
                    )
                    Row(
                        Modifier.fillMaxWidth().clickable(enabled = enabled, role = Role.Button) {
                            if (route != null) active = title to route
                        }.heightIn(min = 54.dp).padding(horizontal = 16.dp, vertical = 10.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        val accent = if (enabled) colors.secondary else colors.onSurfaceVariant.copy(alpha = .55f)
                        Text("GET", color = accent, style = type.labelSmall, fontWeight = FontWeight.Bold,
                            modifier = Modifier.background(accent.copy(alpha = .10f), RoundedCornerShape(7.dp))
                                .padding(horizontal = 8.dp, vertical = 4.dp))
                        Text(title, Modifier.weight(1f), style = type.bodyMedium,
                            color = if (enabled) colors.onSurface else colors.onSurfaceVariant.copy(alpha = .65f))
                        Icon(Icons.Rounded.ChevronRight, null, Modifier.size(18.dp),
                            tint = colors.onSurfaceVariant.copy(alpha = if (enabled) .85f else .35f))
                    }
                }
            }
        }
    }
    active?.let { (title, route) -> ProbeDialog(title, route) { active = null } }
}

@Composable
private fun ProbeDialog(title: String, route: Probe, dismiss: () -> Unit) {
    var attempt by remember(route) { mutableIntStateOf(0) }
    var copied by remember(route) { mutableStateOf(false) }
    val result by produceState<Load<Payload>>(Load.Loading, route, attempt) {
        value = Load.Loading
        value = try {
            withContext(Dispatchers.Default) { Load.Data(Payload(route.execute())) }
        } catch (error: Exception) {
            Load.Failed(apiError(error)) // apiError rethrows cancellation.
        }
    }
    val clipboard = LocalClipboardManager.current
    val colors = MaterialTheme.colorScheme
    val type = MaterialTheme.typography
    Dialog(onDismissRequest = dismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(
            modifier = Modifier.padding(16.dp).widthIn(max = 640.dp).fillMaxWidth().fillMaxHeight(.86f),
            shape = RoundedCornerShape(22.dp), color = colors.surface
        ) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(title, Modifier.weight(1f), style = type.titleMedium, fontWeight = FontWeight.Bold)
                    IconButton(onClick = dismiss) { Icon(Icons.Rounded.Close, "Close inspector") }
                }
                val current = result
                LazyColumn(
                    Modifier.fillMaxWidth().weight(1f)
                        .background(colors.primary.copy(alpha = .055f), RoundedCornerShape(14.dp)),
                    contentPadding = PaddingValues(12.dp)
                ) {
                    item {
                        Text("GET ${route.path}", style = type.bodySmall, fontFamily = FontFamily.Monospace,
                            color = colors.primary)
                        HorizontalDivider(Modifier.padding(vertical = 12.dp), color = colors.outlineVariant)
                    }
                    when (current) {
                        Load.Waiting, Load.Loading -> item {
                            LinearProgressIndicator(Modifier.fillMaxWidth())
                        }
                        is Load.Failed -> item {
                            Text(current.message, style = type.bodyMedium, color = colors.onSurfaceVariant)
                        }
                        is Load.Data -> items(current.value.lines) { line ->
                            Text(line, color = colors.onSurface, fontFamily = FontFamily.Monospace,
                                fontSize = 12.sp, lineHeight = 17.sp)
                        }
                    }
                }
                when (current) {
                    is Load.Data -> FilledTonalButton(onClick = {
                        clipboard.setText(AnnotatedString(current.value.json))
                        copied = true
                    }, modifier = Modifier.align(Alignment.End)) {
                        Icon(Icons.Rounded.ContentCopy, null, Modifier.size(17.dp))
                        Spacer(Modifier.width(8.dp))
                        Text(if (copied) "Copied" else "Copy JSON")
                    }
                    is Load.Failed -> Button(onClick = { attempt++ }, modifier = Modifier.align(Alignment.End)) {
                        Text("Try again")
                    }
                    else -> Unit
                }
            }
        }
    }
}
