package com.example.jobpulse

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.animation.*
import androidx.compose.animation.core.tween
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.*
import androidx.compose.ui.*
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.*
import com.example.jobpulse.ui.*

class MainActivity : ComponentActivity() {
    private val vm by viewModels<PulseViewModel>()
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent { PulseTheme { JobPulse(vm) } }
    }
}

enum class Page(val title: String,val icon: ImageVector) {
    Home("Home",Icons.Rounded.Dashboard),
    Explore("Explore",Icons.Rounded.Insights),
    Forecast("Forecast",Icons.Rounded.AutoGraph),
    Portal("Portal",Icons.Rounded.Work),
    System("API",Icons.Rounded.Dns)
}

@Composable
private fun Brand() {
    Row(verticalAlignment = Alignment.CenterVertically,horizontalArrangement = Arrangement.spacedBy(9.dp)) {
        Canvas(Modifier.size(36.dp).background(Ink,RoundedCornerShape(12.dp)).padding(6.dp)) {
            val coords = listOf(0f to .55f,.21f to .55f,.36f to .13f,.58f to .86f,.75f to .37f,.85f to .55f,1f to .55f)
            coords.zipWithNext().forEach { (a,b) ->
                drawLine(Lime, Offset(size.width*a.first,size.height*a.second),
                    Offset(size.width*b.first,size.height*b.second),2.25.dp.toPx(),StrokeCap.Round)
            }
        }
        Text("JobPulse",fontSize = 22.sp,letterSpacing = (-.85).sp,fontWeight = bold)
    }
}

@Composable
private fun Navigation(item: Page, current: Page, click: () -> Unit, modifier: Modifier) {
    val active = current == item
    val tint by animateColorAsState(if (active) C.primary else C.onSurfaceVariant,label = "nav")
    Column(modifier.clip(RoundedCornerShape(18.dp)).semantics { selected = active }
        .clickable(role = Role.Tab,onClick = click).padding(vertical = 6.dp),
        horizontalAlignment = Alignment.CenterHorizontally,verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Box(Modifier.clip(Pill).background(if (active) C.primaryContainer else Color.Transparent)
            .padding(horizontal = 15.dp,vertical = 5.dp)) {
            Icon(item.icon,null,Modifier.size(22.dp),tint = tint)
        }
        Text(item.title,fontSize = 11.sp,lineHeight = 14.sp,fontWeight = if (active) bold else semibold,color = tint)
    }
}

@Composable
private fun JobPulse(vm: PulseViewModel) {
    var history by rememberSaveable { mutableStateOf(Page.Home.name) }
    val page = Page.valueOf(history.substringAfterLast('/'))
    fun go(next: Page) {
        if (next == Page.Home) history = Page.Home.name
        else if (page != next) history = history.split('/').filter { it != next.name && it != Page.System.name }
            .plus(next.name).joinToString("/")
    }
    fun back() { history = history.substringBeforeLast('/',Page.Home.name) }
    BackHandler(page != Page.Home) { back() }
    val tabs = Page.entries.filter { it != Page.System }
    val holder = rememberSaveableStateHolder()
    Surface(Modifier.fillMaxSize(),color = C.background, contentColor = C.onBackground) {
        BoxWithConstraints(Modifier.windowInsetsPadding(WindowInsets.safeDrawing)) {
            val wide = maxWidth >= 700.dp
            Row(Modifier.fillMaxSize()) {
                if (wide) Column(Modifier.width(92.dp).fillMaxHeight().background(C.surface)
                    .verticalScroll(rememberScrollState()).padding(top = 12.dp),verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Page.entries.forEach { item -> Navigation(item,page,{ go(item) }, Modifier.fillMaxWidth()) }
                }
                Column(Modifier.weight(1f).fillMaxHeight(), horizontalAlignment = Alignment.CenterHorizontally) {
                    Row(Modifier.widthIn(max = 1120.dp).fillMaxWidth().padding(horizontal = 18.dp,vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        if (page == Page.System) IconButton(onClick = ::back) {
                            Icon(Icons.Rounded.ArrowBack,"Back")
                        } else Brand()
                        Spacer(Modifier.weight(1f))
                        val connection = when (vm.catalog) {
                            is Load.Data -> "Ready" to C.secondary
                            is Load.Failed -> "Issue" to C.error
                            else -> "Syncing" to C.primary
                        }
                        Row(Modifier.clip(Pill).background(connection.second.copy(.09f)).clickable { go(Page.System) }
                            .padding(horizontal = 12.dp,vertical = 9.dp),verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            Box(Modifier.size(7.dp).background(connection.second,CircleShape))
                            Text(connection.first, fontSize = 12.sp,lineHeight = 16.sp,color = connection.second,fontWeight = bold)
                        }
                        IconButton(onClick = vm::refresh, enabled = vm.catalog != Load.Loading) {
                            Icon(Icons.Rounded.Refresh,"Refresh from FastAPI")
                        }
                        if (!wide && page != Page.System) IconButton(onClick = { go(Page.System) },modifier = Modifier.width(36.dp)) {
                            Icon(Icons.Rounded.Tune,"API settings and inspector")
                        }
                    }
                    AnimatedContent(page,Modifier.weight(1f).widthIn(max = 1120.dp).fillMaxWidth(),
                        transitionSpec = {
                            (fadeIn(tween(220)) + slideInVertically(tween(260)) { it / 26 })
                                .togetherWith(fadeOut(tween(110)))
                        }, label = "page") { target ->
                        holder.SaveableStateProvider(target.name) {
                            val catalog = vm.catalog
                            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())
                                .padding(horizontal = if (wide) 26.dp else 18.dp).padding(top = 6.dp,bottom = 26.dp),
                                verticalArrangement = Arrangement.spacedBy(16.dp)) {
                                if (target == Page.System) SystemPage(vm)
                                else when (catalog) {
                                    is Load.Data -> when (target) {
                                        Page.Home -> DashboardPage(vm,catalog.value,::go)
                                        Page.Explore -> ExplorePage(vm,catalog.value,::go)
                                        Page.Forecast -> ForecastPage(vm,catalog.value)
                                        Page.Portal -> PortalPage(vm,catalog.value,::go)
                                        Page.System -> Unit
                                    }
                                    is Load.Failed -> {
                                        Alpine("JobPulse","Offline","Job market insights","Connect to FastAPI to load the dataset.",true)
                                        Panel {
                                            Title("Data unavailable")
                                            Problem(catalog.message,vm::refresh)
                                            TextButton({ go(Page.System) }) { Text("Connection settings") }
                                        }
                                    }
                                    else -> {
                                        Alpine("JobPulse","Canada","Job market insights","Connecting to the local server…")
                                        LinearProgressIndicator(Modifier.fillMaxWidth())
                                        Note("Checking the server and available data")
                                    }
                                }
                            }
                        }
                    }
                    if (!wide) Surface(color = C.surface, shadowElevation = 6.dp,
                        shape = RoundedCornerShape(topStart = 22.dp,topEnd = 22.dp)) {
                        Row(Modifier.fillMaxWidth().padding(horizontal = 4.dp,vertical = 5.dp)) {
                            tabs.forEach { item -> Navigation(item,page,{ go(item) },Modifier.weight(1f)) }
                        }
                    }
                }
            }
        }
    }
}
