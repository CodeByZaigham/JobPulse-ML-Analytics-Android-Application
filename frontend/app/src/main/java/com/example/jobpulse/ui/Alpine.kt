package com.example.jobpulse.ui

import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.*
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.*
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.*
import androidx.compose.ui.unit.*
import kotlin.math.*
import kotlin.random.Random

/** A small, original, layered landscape. Its sun or moon moves on entry. */
@Composable
fun Alpine(title: String, number: String, detail: String, footer: String, night: Boolean = false) {
    var started by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { started = true }
    val rise by animateFloatAsState(if (started) 1f else 0f,tween(1100),label = "sky")
    Box(Modifier.fillMaxWidth().clip(Round).background(Ink)) {
        Canvas(Modifier.matchParentSize()) {
            val unit = min(size.width / 360f, size.height / 208f)
            val sky = if (night) listOf(Color(0xFF0A1633),Color(0xFF34469C),Color(0xFF39BDB1))
                else listOf(Color(0xFF45398C),Color(0xFFA17BCA),Color(0xFFFFAA89))
            drawRect(Brush.verticalGradient(sky,endY = size.height*.72f))
            withTransform({
                translate(size.width - 360f*unit, size.height - 208f*unit)
                scale(unit,unit,Offset.Zero)
            }) {
                fun shape(color: Color, vararg points: Int) {
                    val path = Path()
                    path.moveTo(points[0].toFloat(),points[1].toFloat())
                    for (i in 2 until points.size step 2) path.lineTo(points[i].toFloat(),points[i+1].toFloat())
                    path.close()
                    drawPath(path,color)
                }
                val rand = Random(9)
                val orb = Offset(289f,55f + 30f*(1f-rise))
                val light = if (night) Color(0xFFB1FFF1) else Color(0xFFFFE29B)
                if (night) repeat(58) {
                    drawCircle(Color.White.copy(.65f),.4f+rand.nextFloat()*.8f,
                        Offset(140f+rand.nextFloat()*220f, rand.nextFloat()*96f))
                }
                drawCircle(light.copy(.08f),60f,orb)
                drawCircle(light.copy(.14f),42f,orb)
                drawCircle(light,26f,orb)
                if (night) drawCircle(Color(0xFF283A7B),22f,orb + Offset(-9f,-8f))
                else {
                    drawRoundRect(Color.White.copy(.3f), Offset(301f,63f), Size(58f,2f),CornerRadius(2f))
                    drawRoundRect(Color.White.copy(.24f), Offset(242f,69f), Size(53f,2f),CornerRadius(2f))
                }
                val far = if (night) Color(0xFF415EB4) else Color(0xFFAB78B5)
                shape(far, 80,162, 196,84, 216,94, 263,70, 303,101, 334,76, 360,90, 360,169)
                val peak = if (night) Color(0xFF304A96) else Color(0xFF6656A5)
                shape(peak, 110,143, 180,106, 196,111, 233,65, 256,98, 266,92, 294,125, 326,99, 360,120, 360,161, 110,161)
                shape(Color(0xFF423F86), 233,65, 221,118, 185,133, 197,108)
                val snow = if (night) Color(0xFF91D3E5) else Color(0xFFFFD7CF)
                shape(snow, 207,96, 233,65, 253,94, 239,83, 238,91, 229,81, 224,94, 221,88)
                shape(Color(0xFF33366E), 228,143, 269,118, 283,119, 322,78, 333,95, 343,90, 360,101, 360,157)
                shape(Color(0xFF655CAB), 322,78, 313,116, 290,130, 271,132)
                shape(snow, 301,101, 322,78, 334,96, 324,90, 320,100, 318,91, 313,99, 311,96)
                val water = if (night) Color(0xFF4DDCCC) else Color(0xFFF9AE9B)
                drawRect(Brush.verticalGradient(listOf(water,Color(0xFF5957A6)),144f,208f),
                    Offset(0f,144f),Size(360f,64f))
                repeat(38) {
                    val x = rand.nextInt(180,360).toFloat()
                    val y = rand.nextInt(146,207).toFloat()
                    drawLine(light.copy(.37f),Offset(x,y),Offset(x+rand.nextInt(4,32),y),rand.nextFloat()+.3f)
                }
                fun tree(x: Float,y: Float,h: Float,col: Color) {
                    drawLine(col,Offset(x,y),Offset(x,y-h),h*.048f)
                    repeat(5) { j ->
                        val w = h * (.076f + j*.026f)
                        val top = y-h + h*.136f*j
                        val p = Path().apply {
                            moveTo(x,top)
                            lineTo(x-w,top+h*.34f)
                            lineTo(x,top+h*.30f)
                            lineTo(x+w,top+h*.34f)
                            close()
                        }
                        drawPath(p,col)
                    }
                }
                val mid = Color(0xFF242B56)
                shape(mid, 100,157, 146,121, 196,127, 226,139, 265,150, 205,155)
                for (x in 180..256 step 3) tree(x.toFloat(),124f+(x-180)*.33f,rand.nextInt(6,22).toFloat(),mid)
                val near = Color(0xFF151D3B)
                shape(near, 360,118, 360,208, 197,208, 220,197, 271,184, 259,181, 296,171, 315,149)
                for (x in 303..360 step 4) tree(x.toFloat(),167f-(x-303)*.35f,rand.nextInt(10,42).toFloat(),near)
                drawRect(Color(0xFF543653),Offset(279f,163f),Size(22f,12f))
                shape(Color(0xFF101833),274,164,284,152,298,152,306,164)
                drawRect(light,Offset(282f,167f),Size(5f,5f))
                drawRect(light,Offset(293f,167f),Size(4f,4f))
                tree(330f,197f,91f,Ink)
                tree(356f,207f,121f,Color(0xFF0C152F))
                tree(312f,201f,48f,Ink)
                tree(187f,209f,66f,Ink)
            }
            drawRect(Brush.horizontalGradient(0f to Ink, .33f to Ink.copy(.95f),
                .63f to Ink.copy(.58f), .85f to Ink.copy(.05f)))
            drawRect(Brush.verticalGradient(0.48f to Color.Transparent,1f to Ink.copy(.78f)))
        }
        Column(Modifier.padding(21.dp).fillMaxWidth(),verticalArrangement = Arrangement.spacedBy(5.dp)) {
            Label(title,Lime)
            BoxWithConstraints(Modifier.fillMaxWidth()) {
                val size = min(43f, maxWidth.value / max(7f,number.length*.68f))
                Text(number,color = Color.White, fontWeight = bold, fontSize = size.sp,
                    lineHeight = (size+4).sp,letterSpacing = (-1.5).sp)
            }
            Text(detail, Modifier.fillMaxWidth(.76f), color = Color.White,fontSize = 15.sp,
                lineHeight = 20.sp,fontWeight = semibold)
            Spacer(Modifier.height(30.dp))
            Note(footer, Color(0xFFE5E7FA))
        }
    }
}
