package id.kongstudio.cafe.ui.component.usercard

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import coil3.compose.AsyncImage
import id.kongstudio.cafe.ui.theme.AppTheme
import id.kongstudio.cafe.ui.theme.icon.AppIcons
import id.kongstudio.cafe.ui.component.appicon.AppIcon
import id.kongstudio.cafe.ui.theme.typography.LocalOnChrome

/** Kepala identitas pengguna di puncak dashboard: strip warna bingkai toko yang sudut kanan bawahnya melengkung lebar, sama dengan kepala menu samping web; teks di atasnya gelap dan tebal. */
@Composable
fun UserCard(
    name: String,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
    photoUrl: String? = null,
    tag: String? = null,
    contentPadding: PaddingValues = PaddingValues(AppTheme.spacing.lg),
) {
    val colors = AppTheme.colors
    val spacing = AppTheme.spacing

    Row(
        modifier = modifier
            .fillMaxWidth()
            .clip(AppTheme.shapes.headerStrip)
            .background(colors.chrome)
            .padding(contentPadding),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(spacing.md),
    ) {
        Box(
            modifier = Modifier
                .size(AppTheme.sizes.avatarLarge)
                .clip(AppTheme.shapes.pill)
                .background(colors.onChromeSubtle),
            contentAlignment = Alignment.Center,
        ) {
            if (photoUrl != null) {
                AsyncImage(
                    model = photoUrl,
                    contentDescription = null,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.matchParentSize(),
                )
            } else {
                AppIcon(icon = AppIcons.UserCircle, tint = colors.onChrome, size = AppTheme.sizes.iconXLarge)
            }
        }
        // Teks di atas bingkai minimal Medium lewat LocalOnChrome, sama dengan wadah bingkai lain.
        CompositionLocalProvider(LocalOnChrome provides true) { Column(modifier = Modifier.weight(1f)) {
            BasicText(
                text = name,
                style = AppTheme.typography.title.copy(color = colors.onChrome),
            )
            if (subtitle != null) {
                BasicText(
                    text = subtitle,
                    style = AppTheme.typography.body.copy(color = colors.onChrome, fontWeight = FontWeight.SemiBold),
                )
            }
            if (tag != null) {
                BasicText(
                    text = tag,
                    style = AppTheme.typography.label.copy(color = colors.onChrome),
                    modifier = Modifier
                        .padding(top = spacing.sm)
                        .clip(AppTheme.shapes.pill)
                        .background(colors.onChromeSubtle)
                        .padding(horizontal = spacing.md, vertical = spacing.xs),
                )
            }
        } }
    }
}
