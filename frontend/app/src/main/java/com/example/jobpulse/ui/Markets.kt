package com.example.jobpulse.ui

import androidx.compose.animation.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.*
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.*
import com.example.jobpulse.*
import com.example.jobpulse.data.*

@Composable
fun DashboardPage(vm: PulseViewModel, catalog: Catalog, go: (Page) -> Unit) {
    val meta = catalog.metadata
    Heading("Market overview",meta.source + "  ·  " + meta.dataThrough.date())
    PairLayout({
        Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
            ResultView(vm.dashboard,vm) { total ->
                Alpine("Canada  /  Vacancies", total.vacancies.num(),
                    "${total.postings.num()} job postings",
                    "${total.dataFrom.date()}  –  ${total.dataThrough.date()}")
                Panel {
                    StatPair("Days covered" to total.days.num(), "Occupation groups" to total.occupationCount.num())
                    HorizontalDivider(color = C.outlineVariant)
                    StatPair("Provinces & territories" to total.provinceCount.num(),"Source records" to total.rawRows.num())
                }
            }
            Row(Modifier.fillMaxWidth().clip(Round).background(C.primaryContainer)
                .clickable { go(Page.Forecast) }.padding(16.dp),verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Glyph(Icons.Rounded.AutoGraph)
                Column(Modifier.weight(1f)) {
                    Text("View forecast",fontWeight = bold)
                    Note(meta.forecastDate.date())
                }
                Icon(Icons.Rounded.ArrowForward,null,tint = C.primary)
            }
        }
    }, { DemandCard(vm,true) { go(Page.Explore) } })
    Panel {
        Title("Top markets","All markets") { go(Page.Portal) }
        var selection by rememberSaveable { mutableIntStateOf(0) }
        Choices(listOf("Provinces","Occupations"),selection) { selection = it }
        val request = if (selection == 0) vm.regions else vm.sectors
        ResultView(request,vm) { ranked ->
            Note("Total vacancies · ${ranked.dataFrom.date("MMM yyyy")} – ${ranked.dataThrough.date("MMM yyyy")}")
            val peak = ranked.items.maxOfOrNull { it.vacancies }?.coerceAtLeast(1) ?: 1
            if (ranked.items.isEmpty()) Note("No rankings available.")
            ranked.items.take(5).forEachIndexed { index, row ->
                key(row.market.key) {
                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp)).clickable {
                        vm.pickMarket(row.market)
                        go(Page.Explore)
                    }.padding(vertical = 5.dp),verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        RowValue("${index+1}   ${row.market.name}",row.vacancies.num())
                        Meter(row.vacancies.toFloat()/peak,if (selection == 0) C.primary else C.secondary)
                    }
                }
            }
            if (selection == 0) vm.dashboard.value?.let { Note("Excludes ${it.postingsWithoutProvince.num()} postings without a province.") }
        }
    }
    Note("One posting can advertise several vacancies. Both rankings describe the same job market.")
}
