package id.kongstudio.cafe.ui.component.brandlogo

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.Dp
import id.kongstudio.cafe.resources.Res
import id.kongstudio.cafe.resources.brand_logo
import id.kongstudio.cafe.resources.brand_logo_dark
import id.kongstudio.cafe.ui.theme.AppTheme
import org.jetbrains.compose.resources.painterResource

/** Ubin logo paling lebar terhadap tingginya, supaya logo lebar tetap terbaca tanpa mendesak judul di sebelahnya. */
private const val MaxTileAspect = 1.4f

/** Logo merek di atas ubin warna latar setinggi [size], supaya logo transparan milik klien mana pun tetap terbaca di atas warna utama; ubin melebar mengikuti logo lebar, logo tegak tetap di ubin persegi, dan gambarnya tidak dipotong. */
@Composable
fun BrandLogo(painter: Painter, description: String?, size: Dp, modifier: Modifier = Modifier) {
    val inset = AppTheme.spacing.xs
    val logo = painter.intrinsicSize
    val aspect = if (logo == Size.Unspecified || logo.height <= 0f) 1f else logo.width / logo.height
    val width = ((size - inset * 2) * aspect + inset * 2).coerceIn(size, size * MaxTileAspect)
    Box(
        modifier = modifier
            .height(size)
            .width(width)
            .clip(AppTheme.shapes.field)
            .background(AppTheme.colors.background)
            .padding(inset),
        contentAlignment = Alignment.Center,
    ) {
        Image(
            painter = painter,
            contentDescription = description,
            contentScale = ContentScale.Fit,
            modifier = Modifier.fillMaxSize(),
        )
    }
}

/** Logo bawaan sesuai mode yang tampil: versi untuk latar gelap di palet gelap, versi biasa di mode terang. */
@Composable
fun brandLogoPainter(): Painter = painterResource(if (AppTheme.darkModeShown) Res.drawable.brand_logo_dark else Res.drawable.brand_logo)
