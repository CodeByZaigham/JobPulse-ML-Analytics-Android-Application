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

@Composable
fun PortalPage(vm: PulseViewModel, catalog: Catalog, go: (Page) -> Unit) {
    Heading("Job portal","Explore hiring markets by region or occupation. This dataset has no individual listings.")
    var search by rememberSaveable { mutableStateOf("") }
    var group by rememberSaveable { mutableIntStateOf(0) }
    var sort by rememberSaveable { mutableIntStateOf(0) }
    SearchBox(search) { search = it }
    Choices(listOf("All","Provinces","Occupations","Saved"),group) { group = it }
    val rankings = (vm.regions.value?.items.orEmpty() + vm.sectors.value?.items.orEmpty()).associateBy { it.market.key }
    val filtered = catalog.markets.filter {
        it.matches(search) && when (group) {
            1 -> it.isProvince
            2 -> !it.isProvince
            3 -> it.key in vm.saved
            else -> true
        }
    }
    val visible = when (sort) {
        0 -> filtered.sortedBy { it.name.folded() }
        else -> filtered.sortedByDescending { rankings[it.key]?.vacancies }
    }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text("${visible.size} markets",Modifier.weight(1f),fontWeight = bold)
        TextButton(onClick = { sort = 1-sort }) {
            Icon(Icons.Rounded.Sort,null,Modifier.size(18.dp))
            Spacer(Modifier.width(5.dp))
            Text(if (sort == 0) "Name A–Z" else "Most vacancies")
        }
    }
    if (visible.isEmpty()) Panel {
        Title(if (group == 3 && search.isBlank()) "No saved markets" else "No matching markets")
        Note("Bookmark a market to find it here, or try another filter.")
        TextButton({ group = 0; search = "" }) { Text("Show all markets") }
    }
    if (vm.regions.state is Load.Failed || vm.sectors.state is Load.Failed ||
        listOf("provinces","occupations").any { vm.salaryTables[it]?.state is Load.Failed })
        Problem("Some market totals or salaries are unavailable.", vm::refresh)
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        val columns = if (maxWidth >= 680.dp) 2 else 1
        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            visible.chunked(columns).forEach { line ->
                Row(Modifier.fillMaxWidth(),horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    line.forEach { item ->
                        key(item.key) {
                            Box(Modifier.weight(1f)) { MarketCard(vm,item,rankings[item.key],go) }
                        }
                    }
                    if (line.size < columns) Spacer(Modifier.weight(1f))
                }
            }
        }
    }
}

@Composable
private fun MarketCard(vm: PulseViewModel, item: Market, ranking: Ranking?, go: (Page) -> Unit) {
    val saved = item.key in vm.saved
    val table = vm.salaryTables.getValue(if (item.isProvince) "provinces" else "occupations")
    val pay = table.value?.items?.find { it.segmentId == item.segmentId }
    Panel {
        Row(verticalAlignment = Alignment.CenterVertically,horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            if (item.isProvince) Glyph(Icons.Rounded.Place) else Glyph(Icons.Rounded.Work,C.secondary)
            Column(Modifier.weight(1f)) {
                Label(item.code())
                Text(item.name,fontWeight = bold,fontSize = 17.sp,lineHeight = 21.sp)
            }
            IconButton({ vm.bookmark(item) }) {
                Icon(if (saved) Icons.Rounded.Bookmark else Icons.Rounded.BookmarkBorder,
                    if (saved) "Remove ${item.name} from saved" else "Save ${item.name}",
                    tint = if (saved) C.primary else C.onSurfaceVariant)
            }
        }
        StatPair("Vacancies" to (ranking?.vacancies?.num() ?: "—"),
            "Median pay · CAD" to (pay?.median?.cash() ?: "—"))
        if (ranking != null) Note("${ranking.postings.num()} postings · full dataset")
        Row(Modifier.fillMaxWidth(),horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedButton({ vm.pickMarket(item); go(Page.Explore) },Modifier.weight(1f),
                contentPadding = PaddingValues(8.dp)) { Text("Explore") }
            Button({ vm.pickMarket(item); go(Page.Forecast) },Modifier.weight(1f),
                contentPadding = PaddingValues(8.dp)) { Text("Forecast") }
        }
    }
}
