package id.kongstudio.cafe.ui.theme.typography

import androidx.compose.runtime.Composable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight

/** True di dalam bingkai (rail, hero, kepala halaman): wadah bingkai yang menyediakannya, teks di dalamnya tidak perlu tahu. */
val LocalOnChrome = staticCompositionLocalOf { false }

/** Gaya ini dengan ketebalan minimal Medium bila berada di atas bingkai, supaya teks tetap mudah dibaca di atas warna bingkai merek. */
@Composable
fun TextStyle.onChromeWeight(): TextStyle {
    if (!LocalOnChrome.current) return this
    val weight = fontWeight ?: FontWeight.Normal
    return if (weight < FontWeight.Medium) copy(fontWeight = FontWeight.Medium) else this
}
