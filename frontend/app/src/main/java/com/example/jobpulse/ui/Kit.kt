package com.example.jobpulse.ui

import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.*
import androidx.compose.ui.draw.*
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.*
import com.example.jobpulse.*
import com.example.jobpulse.data.Market
import com.example.jobpulse.data.Model
import java.text.NumberFormat
import java.text.Normalizer
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

val Ink = Color(0xFF131D38)
val Lime = Color(0xFFCAFA92)
val C @Composable get() = MaterialTheme.colorScheme
val bold = FontWeight.Bold
val semibold = FontWeight.SemiBold
val Round = RoundedCornerShape(24.dp)
val Pill = RoundedCornerShape(50)

@Composable
fun PulseTheme(content: @Composable () -> Unit) {
    val colors = if (isSystemInDarkTheme()) darkColorScheme(
        primary = Color(0xFFB8ADFF), onPrimary = Ink, secondary = Color(0xFF6BDEC7),
        background = Color(0xFF0E1424), onBackground = Color(0xFFF1F2FE),
        surface = Color(0xFF1A2236), onSurface = Color(0xFFF1F2FE),
        surfaceVariant = Color(0xFF252F46), onSurfaceVariant = Color(0xFFB3BFD4),
        outlineVariant = Color(0xFF333E55), primaryContainer = Color(0xFF363263)
    ) else lightColorScheme(
        primary = Color(0xFF5A48CB), onPrimary = Color.White, secondary = Color(0xFF007A69),
        background = Color(0xFFF4F6FA), onBackground = Ink,
        surface = Color.White, onSurface = Ink, surfaceVariant = Color(0xFFF0F2F8),
        onSurfaceVariant = Color(0xFF58657E), outlineVariant = Color(0xFFE2E6EF),
        primaryContainer = Color(0xFFECE8FF)
    )
    MaterialTheme(colorScheme = colors, content = content)
}

fun Number.num(digits: Int = 0): String = NumberFormat.getNumberInstance(Locale.CANADA).apply {
    maximumFractionDigits = digits
    minimumFractionDigits = digits
}.format(this)
fun Double.cash() = "$" + num()
fun String.date(pattern: String = "MMM d, yyyy") = runCatching {
    LocalDate.parse(this).format(DateTimeFormatter.ofPattern(pattern, Locale.CANADA))
}.getOrDefault(this)
fun String.folded() = Normalizer.normalize(this, Normalizer.Form.NFD)
    .replace(Regex("\\p{M}+"), "").lowercase(Locale.ROOT)
fun Market.matches(text: String): Boolean = name.folded().contains(text.trim().folded()) ||
    segmentId.contains(text.trim(), ignoreCase = true)
fun Market.code() = if (isProvince) segmentId else if (segmentId == "unclassified") "—" else "NOC $segmentId"
fun Market.kindLabel() = if (isProvince) "Province or territory" else "Occupation group"

@Composable
fun Note(text: String, color: Color = C.onSurfaceVariant) {
    Text(text, fontSize = 13.sp, lineHeight = 19.sp, color = color)
}

@Composable
fun Label(text: String, color: Color = C.onSurfaceVariant) {
    Text(text.uppercase(Locale.CANADA), fontWeight = bold, letterSpacing = 1.35.sp,
        fontSize = 11.sp, lineHeight = 16.sp, color = color)
}

@Composable
fun Heading(text: String, subtitle: String? = null) {
    Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
        Text(text, fontSize = 29.sp, lineHeight = 34.sp, letterSpacing = (-1).sp, fontWeight = bold)
        subtitle?.let { Note(it) }
    }
}

@Composable
fun Title(text: String, link: String? = null, onLink: () -> Unit = {}) {
    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
        Text(text, Modifier.weight(1f), fontSize = 19.sp, lineHeight = 24.sp,
            letterSpacing = (-0.55).sp, fontWeight = bold)
        if (link != null) TextButton(onClick = onLink, contentPadding = PaddingValues(4.dp)) {
            Text(link, fontWeight = semibold)
            Icon(Icons.Rounded.NorthEast, null, Modifier.padding(start = 4.dp).size(15.dp))
        }
    }
}

@Composable
fun Panel(modifier: Modifier = Modifier, body: @Composable ColumnScope.() -> Unit) {
    Surface(modifier.fillMaxWidth(), shape = Round, color = C.surface, border = BorderStroke(1.dp,C.outlineVariant)) {
        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(14.dp), content = body)
    }
}

@Composable
fun PairLayout(left: @Composable () -> Unit, right: @Composable () -> Unit) {
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        if (maxWidth >= 680.dp) Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            Box(Modifier.weight(1f)) { left() }
            Box(Modifier.weight(1f)) { right() }
        } else Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
            left()
            right()
        }
    }
}

@Composable
fun Glyph(icon: ImageVector, tint: Color = C.primary) {
    Box(Modifier.size(40.dp).background(tint.copy(.11f),RoundedCornerShape(13.dp)),contentAlignment = Alignment.Center) {
        Icon(icon,null,Modifier.size(21.dp),tint = tint)
    }
}

@Composable
fun Stat(label: String, value: String, modifier: Modifier = Modifier) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Note(label)
        Text(value, fontSize = 19.sp, lineHeight = 24.sp, letterSpacing = (-.55).sp, fontWeight = bold)
    }
}

@Composable
fun StatPair(first: Pair<String,String>, second: Pair<String,String>) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Stat(first.first,first.second,Modifier.weight(1f))
        Stat(second.first,second.second,Modifier.weight(1f))
    }
}

@Composable
fun Choices(items: List<String>, selected: Int, onPick: (Int) -> Unit) {
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(C.surfaceVariant)
        .horizontalScroll(rememberScrollState()).padding(4.dp), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        items.forEachIndexed { i,label ->
            val active = i == selected
            val bg by androidx.compose.animation.animateColorAsState(if (active) C.surface else Color.Transparent,label = "filter")
            Text(label, Modifier.clip(RoundedCornerShape(13.dp)).background(bg)
                .clickable { onPick(i) }.padding(horizontal = 15.dp, vertical = 11.dp),
                fontWeight = if (active) bold else FontWeight.Medium, fontSize = 14.sp,
                lineHeight = 18.sp, color = if (active) C.primary else C.onSurfaceVariant)
        }
    }
}

@Composable
fun RowValue(label: String, value: String, accent: Color = C.onSurface) {
    Row(Modifier.fillMaxWidth(),verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(14.dp)) {
        Text(label,Modifier.weight(1f),fontSize = 14.sp,lineHeight = 19.sp,color = C.onSurfaceVariant)
        Text(value, fontSize = 15.sp, fontWeight = semibold, color = accent)
    }
}

@Composable
fun Meter(fraction: Float, tint: Color = C.primary) {
    var entered by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { entered = true }
    val width by animateFloatAsState(if (entered) fraction.coerceIn(0f,1f) else 0f, tween(650),label = "bar")
    Box(Modifier.fillMaxWidth().height(7.dp).clip(Pill).background(C.surfaceVariant)) {
        Box(Modifier.fillMaxHeight().fillMaxWidth(width).clip(Pill).background(tint))
    }
}

@Composable
fun Problem(message: String, retry: () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Note(message, C.error)
        OutlinedButton(onClick = retry) { Text("Refresh data") }
    }
}

@Composable
fun <T> ResultView(request: Request<T>, vm: PulseViewModel, show: @Composable (T) -> Unit) {
    when (val state = request.state) {
        is Load.Data -> show(state.value)
        is Load.Failed -> Problem(state.message,vm::refresh)
        Load.Loading -> LinearProgressIndicator(Modifier.fillMaxWidth())
        Load.Waiting -> Note("No data available for this selection.")
    }
}

@Composable
fun SearchBox(value: String, onChange: (String) -> Unit) {
    OutlinedTextField(value, onChange, Modifier.fillMaxWidth(), singleLine = true,
        placeholder = { Text("Search markets or codes",fontSize = 14.sp) },
        leadingIcon = { Icon(Icons.Rounded.Search,null) },
        trailingIcon = {
            if (value.isNotEmpty()) IconButton({ onChange("") }) { Icon(Icons.Rounded.Close,"Clear search") }
        }, shape = RoundedCornerShape(18.dp),
        colors = OutlinedTextFieldDefaults.colors(unfocusedContainerColor = C.surface,
            focusedContainerColor = C.surface,unfocusedBorderColor = C.outlineVariant))
}

@Composable
fun SelectField(label: String, selected: String, icon: ImageVector, onClick: () -> Unit) {
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(C.surface)
        .border(1.dp,C.outlineVariant,RoundedCornerShape(18.dp)).clickable(onClick = onClick)
        .padding(13.dp), horizontalArrangement = Arrangement.spacedBy(12.dp),verticalAlignment = Alignment.CenterVertically) {
        Glyph(icon)
        Column(Modifier.weight(1f)) {
            Note(label)
            Text(selected,fontWeight = semibold,lineHeight = 21.sp)
        }
        Icon(Icons.Rounded.ExpandMore,null)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MarketPicker(vm: PulseViewModel) {
    val item = vm.market ?: return Note("No markets available.")
    var open by remember { mutableStateOf(false) }
    SelectField(item.kindLabel(),item.name,if (item.isProvince) Icons.Rounded.Place else Icons.Rounded.Work) { open = true }
    if (open) ModalBottomSheet(onDismissRequest = { open = false },containerColor = C.background) {
        var filter by remember { mutableStateOf("") }
        Column(Modifier.padding(horizontal = 20.dp).fillMaxHeight(.8f),verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Title("Choose a market")
            SearchBox(filter) { filter = it }
            Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
                val entries = vm.data?.markets.orEmpty().filter { it.matches(filter) }
                if (entries.isEmpty()) Note("No matching markets.")
                entries.forEach { m ->
                    Row(Modifier.fillMaxWidth().clickable { vm.pickMarket(m); open = false }.padding(vertical = 14.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Text(m.name,Modifier.weight(1f),fontWeight = semibold)
                        Note(m.code(),C.primary)
                        if (m == item) Icon(Icons.Rounded.Check,"Selected",tint = C.primary)
                    }
                    HorizontalDivider(color = C.outlineVariant)
                }
            }
        }
    }
}

@Composable
fun ModelPicker(vm: PulseViewModel) {
    val selected = vm.model ?: return Note("No forecasting models available.")
    var open by remember { mutableStateOf(false) }
    SelectField("Forecast model", selected.name, Icons.Rounded.AutoGraph) { open = true }
    if (open) AlertDialog(onDismissRequest = { open = false },title = { Text("Forecast model") },
        confirmButton = { TextButton({ open = false }) { Text("Close") } },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                vm.data?.models.orEmpty().forEach { model: Model ->
                    Row(Modifier.fillMaxWidth().clickable { vm.pickModel(model); open = false }.padding(vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Text(model.name,Modifier.weight(1f))
                        if (model == selected) Icon(Icons.Rounded.Check,"Selected",tint = C.primary)
                    }
                }
            }
        })
}
