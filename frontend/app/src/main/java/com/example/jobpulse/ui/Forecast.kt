package com.example.jobpulse.ui

import androidx.compose.animation.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.*
import androidx.compose.ui.unit.*
import com.example.jobpulse.*
import com.example.jobpulse.data.*

@Composable
fun ForecastPage(vm: PulseViewModel, catalog: Catalog) {
    val meta = catalog.metadata
    Heading("Forecasts","One day ahead · trained through ${meta.trainingThrough.date()}")
    if (vm.market == null || vm.model == null) return Note("A market and a model are required to display forecasts.")
    PairLayout({ MarketPicker(vm) }, { ModelPicker(vm) })
    PairLayout({
        Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
            ResultView(vm.estimate,vm) { f ->
                Alpine("Estimated vacancies", f.predictedVacancies.num(2), f.market.name,
                    "${f.forecastDate.date()}  ·  ${catalog.label(f.model)}",true)
                Panel {
                    RowValue("Actual vacancies",f.actualVacancies?.num() ?: "Not observed")
                    Note("This estimate follows the last observed day, ${f.dataThrough.date()}. It is a saved forecast for this export.")
                }
            }
        }
    }, { HistoryCard(vm) })
    PairLayout({ EstimateComparison(vm,catalog) }, { Scores(vm) })
    Panel {
        Title("All markets · model scores")
        ResultView(vm.comparison,vm) { comparison ->
            Note("Full test period · ${comparison.testFrom.date()} – ${comparison.testThrough.date()}")
            Note("Each row compares all markets over the same dates, independent of the chart period.")
            if (comparison.metrics.isEmpty()) Note("No published scores.")
            comparison.metrics.forEach { metric ->
                HorizontalDivider(color = C.outlineVariant)
                var expanded by remember(metric) { mutableStateOf(false) }
                Column(Modifier.fillMaxWidth().clickable { expanded = !expanded }.padding(vertical = 4.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(catalog.label(metric.model),Modifier.weight(1f),fontWeight = bold)
                        Icon(if (expanded) Icons.Rounded.ExpandLess else Icons.Rounded.ExpandMore,"Show or hide metrics")
                    }
                    Note("MAE  ${metric.mae.num(2)}    ·    RMSE  ${metric.rmse.num(2)}")
                    AnimatedVisibility(expanded) {
                        Column(verticalArrangement = Arrangement.spacedBy(9.dp)) {
                            MoreScores(metric)
                            catalog.models.find { it.id == metric.model }?.let { model ->
                                TextButton({ vm.pickModel(model) },enabled = model != vm.model) {
                                    Text(if (model == vm.model) "Selected model" else "Use this model")
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun EstimateComparison(vm: PulseViewModel,catalog: Catalog) {
    Panel {
        Title("Compare predictions")
        ResultView(vm.estimates,vm) { result ->
            Note("${result.market.name} · ${result.forecastDate.date()} · vacancies")
            val peak = result.estimates.maxOfOrNull { it.predictedVacancies }?.coerceAtLeast(1.0) ?: 1.0
            if (result.estimates.isEmpty()) Note("No predictions to compare.")
            result.estimates.forEach { item ->
                val model = catalog.models.find { it.id == item.model }
                val active = item.model == vm.model?.id
                Column(Modifier.fillMaxWidth().clickable(enabled = model != null) {
                    model?.let(vm::pickModel)
                }.padding(vertical = 5.dp),verticalArrangement = Arrangement.spacedBy(7.dp)) {
                    RowValue(catalog.label(item.model),item.predictedVacancies.num(2),
                        if (active) C.primary else C.onSurface)
                    Meter((item.predictedVacancies / peak).toFloat(),if (active) C.primary else C.secondary)
                    if (active) Label("Selected",C.primary)
                }
            }
            Note("Choose any row to update the forecast and history.")
        }
    }
}

@Composable
private fun Scores(vm: PulseViewModel) {
    Panel {
        Title("Prediction errors")
        Note(vm.model?.name.orEmpty())
        val keys = listOf("market","type","all")
        Choices(listOf("Market","Group","All"),keys.indexOf(vm.scoreScope)) { vm.loadScore(keys[it]) }
        ResultView(vm.score,vm) { report ->
            val group = when {
                report.segmentId != null -> vm.market?.name.orEmpty()
                report.segmentType == "province" -> "All provinces and territories"
                report.segmentType == "occupation" -> "All occupation groups"
                else -> "All markets"
            }
            Note("$group · ${report.testFrom.date()} – ${report.testThrough.date()}")
            val score = report.metrics
            StatPair("MAE" to score.mae.num(2),"RMSE" to score.rmse.num(2))
            MoreScores(score)
            HorizontalDivider(color = C.outlineVariant)
            Note("MAE is the average miss in vacancies. RMSE puts more weight on large misses. Lower values are better for both.")
            Note("Bias is prediction minus actual. WAPE measures total absolute error relative to observed demand. R² can be negative and is not a classification accuracy.")
        }
    }
}

@Composable
private fun MoreScores(metric: Metrics) {
    RowValue("Forecasts evaluated",metric.n.num())
    RowValue("WAPE",metric.wapePct?.let { "${it.num(2)}%" } ?: "Unavailable")
    RowValue("R²",metric.r2?.num(4) ?: "Unavailable")
    RowValue("Bias",metric.bias.num(2))
}
