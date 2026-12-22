package id.kongstudio.cafe.ui.theme.color

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import id.kongstudio.cafe.ui.theme.AppTheme

/** Isian berlatar [color]; isian warna utama selalu diberi garis primaryInk tipis, supaya batasnya tetap terlihat di atas permukaan walau warna utama merek terang. */
@Composable
fun Modifier.fillOf(color: Color, shape: Shape): Modifier {
    val colors = AppTheme.colors
    val filled = background(color, shape)
    return if (color == colors.primary) filled.border(AppTheme.sizes.borderThin, colors.primaryInk, shape) else filled
}
