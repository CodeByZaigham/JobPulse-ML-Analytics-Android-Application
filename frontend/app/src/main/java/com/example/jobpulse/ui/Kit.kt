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
