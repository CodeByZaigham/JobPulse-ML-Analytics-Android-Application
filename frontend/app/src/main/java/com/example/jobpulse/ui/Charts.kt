package com.example.jobpulse.ui

import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.*
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.*
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.*
import com.example.jobpulse.*
import kotlin.math.*

data class Sample(val date: String, val end: String, val primary: Double, val second: Double? = null)

@Composable
private fun Legend(color: Color, title: String, value: String) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(7.dp)) {
        Box(Modifier.size(9.dp).background(color,CircleShape))
        Note(title)
        Text(value, fontWeight = bold,fontSize = 15.sp)
    }
}

@Composable
fun Series(points: List<Sample>, first: String, other: String? = null) {
    if (points.isEmpty()) return Note("No observations for this period.")
    var current by remember(points) { mutableIntStateOf(points.lastIndex) }
    val selected = points[current.coerceIn(points.indices)]
    val a = C.primary
    val b = C.secondary
    val line = C.outlineVariant
    val bg = C.surface
    val maxY = remember(points) { points.maxOf { max(it.primary,it.second ?: it.primary) } }
    val cap = maxY.coerceAtLeast(1.0)
    val reveal = remember(points) { Animatable(0f) }
    LaunchedEffect(reveal) { reveal.animateTo(1f,tween(650)) }
    val date = if (selected.date == selected.end) selected.date.date()
        else "${selected.date.date("MMM d")} – ${selected.end.date()}"
    Row(verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f),verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Note(date)
            Legend(a,first,selected.primary.num())
            selected.second?.let { Legend(b,other.orEmpty(),it.num(2)) }
        }
        IconButton(onClick = { current-- },enabled = current > 0) { Icon(Icons.Rounded.ChevronLeft,"Previous observation") }
        IconButton(onClick = { current++ },enabled = current < points.lastIndex) { Icon(Icons.Rounded.ChevronRight,"Next observation") }
    }
    Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
        Note("Peak  ${maxY.num(2).trimEnd('0').trimEnd('.')}")
        fun seek(x: Float,width: Int) {
            current = ((x / width.coerceAtLeast(1)).coerceIn(0f,1f) * points.lastIndex).roundToInt()
        }
        Canvas(Modifier.fillMaxWidth().height(162.dp).padding(vertical = 7.dp,horizontal = 4.dp)
            .semantics { contentDescription = "Chart. Use previous and next to read every observation." }
            .pointerInput(points) { detectTapGestures { seek(it.x,size.width) } }
            .pointerInput(points) { detectHorizontalDragGestures { change,_ ->
                change.consume()
                seek(change.position.x,size.width)
            } }) {
            val h = size.height
            val w = size.width
            fun x(i: Int) = if (points.size == 1) w/2 else i.toFloat()/points.lastIndex*w
            fun y(d: Double) = h - (d/cap).toFloat()*h
            for (j in 0..3) {
                val pos = h*j/3
                drawLine(line,Offset(0f,pos),Offset(w,pos),1.dp.toPx(),
                    pathEffect = if (j == 3) null else PathEffect.dashPathEffect(floatArrayOf(8f,9f)))
            }
            fun plot(color: Color, fill: Boolean, get: (Sample) -> Double) {
                val path = Path().apply {
                    points.forEachIndexed { i,p ->
                        if (i == 0) moveTo(x(i),y(get(p))) else lineTo(x(i),y(get(p)))
                    }
                }
                if (fill) {
                    val area = Path().apply {
                        addPath(path)
                        lineTo(x(points.lastIndex),h)
                        lineTo(x(0),h)
                        close()
                    }
                    drawPath(area, Brush.verticalGradient(listOf(color.copy(.23f),color.copy(.005f))))
                }
                drawPath(path,color,style = Stroke(width = if (points.size>140) 1.5.dp.toPx() else 2.5.dp.toPx(),
                    cap = StrokeCap.Round, join = StrokeJoin.Round))
                val pos = Offset(x(current),y(get(selected)))
                drawCircle(color.copy(.19f),9.dp.toPx(),pos)
                drawCircle(bg,6.dp.toPx(),pos)
                drawCircle(color,4.dp.toPx(),pos)
            }
            clipRect(-12.dp.toPx(),-12.dp.toPx(),w*reveal.value+12.dp.toPx(),h+12.dp.toPx()) {
                drawLine(line,Offset(x(current),0f),Offset(x(current),h),1.4.dp.toPx())
                plot(a,true) { it.primary }
                if (other != null && points.all { it.second != null }) plot(b,false) { requireNotNull(it.second) }
            }
        }
        Row(Modifier.fillMaxWidth(),horizontalArrangement = Arrangement.SpaceBetween) {
            Note(points.first().date.date("MMM d, yy"))
            if (points.size > 1) Note(points.last().end.date("MMM d, yy"))
        }
    }
}

@Composable
fun DemandCard(vm: PulseViewModel, compact: Boolean = false, open: () -> Unit = {}) {
    Panel {
        Title("Hiring demand",if (compact) "Explore" else null,open)
        val market = vm.market
        if (compact && market != null) Text("${market.name} · ${vm.interval.replaceFirstChar { it.uppercase() }}",fontWeight = semibold)
        if (!compact) {
            val intervals = listOf("daily","weekly","monthly")
            Choices(listOf("Daily","Weekly","Monthly"),intervals.indexOf(vm.interval)) {
                vm.loadTrend(intervals[it])
            }
            val days = listOf(30,90,365,null)
            Choices(listOf("30 days","90 days","1 year","All"),days.indexOf(vm.demandDays)) {
                vm.loadTrend(days = days[it])
            }
        }
        var metric by rememberSaveable { mutableIntStateOf(0) }
        Choices(listOf("Vacancies","Postings"),metric) { metric = it }
        ResultView(vm.trend,vm) { trend ->
            val samples = remember(trend,metric) {
                trend.points.map { Sample(it.startDate,it.endDate,(if (metric == 0) it.vacancies else it.postings).toDouble()) }
            }
            Series(samples,if (metric == 0) "Vacancies" else "Postings")
            if (!compact && trend.points.isNotEmpty()) {
                HorizontalDivider(color = C.outlineVariant)
                Note("Period totals · ${trend.startDate.date()} – ${trend.endDate.date()}")
                StatPair("Vacancies" to trend.points.sumOf { it.vacancies }.num(),
                    "Postings" to trend.points.sumOf { it.postings }.num())
                Note("Each point covers one interval. The first and last intervals can be shorter.")
            }
        }
    }
}

@Composable
fun HistoryCard(vm: PulseViewModel) {
    Panel {
        Title("Forecast vs. actual")
        Note("Historical daily vacancies · ${vm.market?.name.orEmpty()} · ${vm.model?.name.orEmpty()}")
        val days = listOf(7,30,90,null)
        Choices(listOf("7 days","30 days","90 days","All"),days.indexOf(vm.historyDays)) {
            vm.loadHistory(days[it])
        }
        ResultView(vm.history,vm) { response ->
            val samples = remember(response) {
                response.points.map { Sample(it.forecastDate,it.forecastDate,it.actualVacancies.toDouble(),it.predictedVacancies) }
            }
            Series(samples,"Actual","Forecast")
        }
    }
}
