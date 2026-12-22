package id.kongstudio.cafe.ui.component.iconbutton

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import id.kongstudio.cafe.ui.theme.AppTheme
import id.kongstudio.cafe.ui.component.appicon.AppIcon
import id.kongstudio.cafe.ui.theme.color.fillOf

/** Tombol satu ikon dengan target sentuh penuh, dengan [badge] (misalnya jumlah item) tampil pekat di sudut kanan atas bila diisi; [containerColor] mengisi tombol menjadi lingkaran. Dengan [label] tombol menjadi pil bergaris berisi ikon, label, dan [badge] di sebelahnya, supaya ikon yang berdiri di samping judul tidak melayang tanpa keterangan. */
@Composable
fun AppIconButton(
    icon: ImageVector,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    tint: Color = AppTheme.colors.content,
    badge: String? = null,
    containerColor: Color = Color.Transparent,
    badgeColor: Color = AppTheme.colors.primary,
    onBadgeColor: Color = AppTheme.colors.onPrimary,
    label: String? = null,
) {
    val spacing = AppTheme.spacing

    if (label != null) {
        Row(
            modifier = modifier
                .heightIn(min = spacing.touchTarget)
                .clip(AppTheme.shapes.pill)
                .background(AppTheme.colors.surface)
                .border(AppTheme.sizes.borderThin, AppTheme.colors.divider, AppTheme.shapes.pill)
                .clickable(role = Role.Button, onClickLabel = contentDescription, onClick = onClick)
                .padding(horizontal = spacing.md),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(spacing.sm),
        ) {
            AppIcon(icon = icon, tint = tint, size = AppTheme.sizes.icon)
            BasicText(text = label, style = AppTheme.typography.label.copy(color = AppTheme.colors.content))
            if (badge != null) {
                BasicText(
                    text = badge,
                    style = AppTheme.typography.label.copy(color = onBadgeColor),
                    modifier = Modifier
                        .clip(AppTheme.shapes.pill)
                        .fillOf(badgeColor, AppTheme.shapes.pill)
                        .padding(horizontal = spacing.sm),
                )
            }
        }
        return
    }

    Box(
        modifier = modifier
            .size(spacing.touchTarget)
            .fillOf(containerColor, AppTheme.shapes.pill)
            .clickable(role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        AppIcon(icon = icon, tint = tint, size = AppTheme.sizes.icon, contentDescription = contentDescription)
        if (badge != null) {
            BasicText(
                text = badge,
                style = AppTheme.typography.label.copy(color = onBadgeColor),
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .offset(x = spacing.xs, y = -spacing.xs)
                    .clip(AppTheme.shapes.pill)
                    .fillOf(badgeColor, AppTheme.shapes.pill)
                    .padding(horizontal = spacing.sm, vertical = spacing.xs),
            )
        }
    }
}
