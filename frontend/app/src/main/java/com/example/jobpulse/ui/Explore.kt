package com.example.jobpulse.ui

import androidx.compose.animation.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.*
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.unit.*
import com.example.jobpulse.*
import com.example.jobpulse.data.*

@Composable
fun ExplorePage(vm: PulseViewModel, catalog: Catalog, go: (Page) -> Unit) {
    Heading("Explore the data","Exploratory analysis · ${catalog.metadata.source}")
    var tab by remember { mutableIntStateOf(0) }
    Choices(listOf("Demand","Salaries","Dataset"),tab) { tab = it }
    Crossfade(tab,label = "analysis") { target ->
        Column(Modifier.fillMaxWidth(),verticalArrangement = Arrangement.spacedBy(16.dp)) {
            when (target) {
                0 -> {
                    MarketPicker(vm)
                    PairLayout({ DemandCard(vm) }, {
                        Panel {
                            Title("Market profile")
                            val item = vm.market
                            if (item != null) {
                                Text(item.name,fontWeight = bold,color = C.primary)
                                Note("Full dataset · ${catalog.metadata.dataFrom.date()} – ${catalog.metadata.dataThrough.date()}")
                                ResultView(if (item.isProvince) vm.regions else vm.sectors,vm) { ranks ->
                                    val row = ranks.items.find { it.market.key == item.key }
                                    if (row == null) Note("No ranking available.")
                                    else StatPair("Postings" to row.postings.num(),"Vacancies" to row.vacancies.num())
                                }
                                HorizontalDivider(color = C.outlineVariant)
                                ResultView(vm.salaryTables.getValue(if (item.isProvince) "provinces" else "occupations"),vm) { table ->
                                    val salary = table.items.find { it.segmentId == item.segmentId }
                                    if (salary == null) Note("No salary summary for this market.")
                                    else {
                                        RowValue("Median annual pay",salary.median.cash())
                                        Note("CAD · ${salary.postingsWithSalary.num()} postings with known pay")
                                    }
                                }
                                Button({ go(Page.Forecast) },Modifier.fillMaxWidth()) {
                                    Text("See forecast")
                                    Icon(Icons.Rounded.NorthEast,null,Modifier.padding(start = 8.dp).size(17.dp))
                                }
                            } else Note("No market selected.")
                        }
                    })
                }
                1 -> SalaryExplorer(vm)
                else -> {
                    ResultView(vm.dashboard,vm) { total ->
                        Panel {
                            Title("Dataset coverage")
                            Note("${total.dataFrom.date()} – ${total.dataThrough.date()}")
                            RowValue("Source rows",total.rawRows.num())
                            RowValue("Retained postings",total.postings.num())
                            RowValue("Advertised vacancies",total.vacancies.num())
                            RowValue("Days covered",total.days.num())
                            RowValue("Provinces and territories",total.provinceCount.num())
                            RowValue("Occupation groups",total.occupationCount.num())
                            RowValue("Postings missing a province",total.postingsWithoutProvince.num())
                        }
                        Panel {
                            Title("Reading the numbers")
                            Note("A posting is a job advertisement. Vacancies count the openings it advertises.")
                            Note("The region breakdown excludes missing provinces. The occupation breakdown includes unclassified postings. Adding the two would count openings twice.")
                            Note("The date range comes from the export. JobPulse does not receive real-time listings.")
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun SalaryExplorer(vm: PulseViewModel) {
    var index by remember { mutableIntStateOf(0) }
    val names = listOf("provinces","occupations","education","experience")
    Choices(listOf("Province","Occupation","Education","Experience"),index) { index = it }
    ResultView(vm.salaryTables.getValue(names[index]),vm) { table ->
        Panel {
            Title("Annual pay")
            Note("${table.currency} · full-time equivalent · ${table.dataFrom.date("MMM yyyy")} – ${table.dataThrough.date("MMM yyyy")}")
            Note("The bar shows the middle half of salaries. The dot marks the median. Only groups with at least ten known salaries are reported.")
            val max = table.items.maxOfOrNull { it.p75 }?.coerceAtLeast(1.0) ?: 1.0
            if (table.items.isEmpty()) Note("No salaries reported.")
            table.items.forEach { item ->
                HorizontalDivider(color = C.outlineVariant)
                Column(verticalArrangement = Arrangement.spacedBy(7.dp)) {
                    Text(item.name,fontWeight = semibold,lineHeight = 20.sp)
                    RowValue("${item.postingsWithSalary.num()} postings",item.median.cash(),C.primary)
                    val tint = C.primary
                    val bg = C.outlineVariant
                    Canvas(Modifier.fillMaxWidth().height(20.dp).padding(horizontal = 6.dp)) {
                        fun x(v: Double) = Offset(size.width * (v/max).toFloat(),size.height/2)
                        drawLine(bg,x(0.0),x(max),3.dp.toPx(),StrokeCap.Round)
                        drawLine(tint.copy(.48f),x(item.p25),x(item.p75),8.dp.toPx(),StrokeCap.Round)
                        drawCircle(tint,6.dp.toPx(),x(item.median))
                    }
                    Note("P25  ${item.p25.cash()}     ·     P75  ${item.p75.cash()}")
                }
            }
        }
    }
}
