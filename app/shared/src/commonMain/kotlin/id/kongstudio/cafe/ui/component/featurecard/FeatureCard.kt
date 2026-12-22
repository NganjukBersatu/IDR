package id.kongstudio.cafe.ui.component.featurecard

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import id.kongstudio.cafe.ui.component.apptext.AppText
import id.kongstudio.cafe.ui.component.apptext.TextRole
import id.kongstudio.cafe.ui.component.iconbadge.IconBadge
import id.kongstudio.cafe.ui.component.iconbadge.IconBadgeTone
import id.kongstudio.cafe.ui.theme.AppTheme

/** Kartu lebih pendek dari sekian kali tinggi badge memakai susunan berdampingan. */
private const val CompactHeightFactor = 2.2f

/** Kartu satu fitur di permukaan netral: kotak ikon kecil berwarna utama dan judul; seluruh kartu dapat disentuh. */
@Composable
fun FeatureCard(
    title: String,
    icon: ImageVector,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = AppTheme.colors
    val spacing = AppTheme.spacing

    BoxWithConstraints(
        modifier = modifier
            .fillMaxSize()
            .clip(AppTheme.shapes.card)
            .background(colors.surface)
            .border(AppTheme.sizes.borderThin, colors.divider, AppTheme.shapes.card)
            .clickable(role = Role.Button, onClick = onClick),
    ) {
        // Kartu pendek: badge dan judul berdampingan karena susunan atas-bawah tidak muat.
        val compact = maxHeight < AppTheme.sizes.control * CompactHeightFactor + spacing.md * 2

        if (compact) {
            Row(
                modifier = Modifier.fillMaxSize().padding(horizontal = spacing.md),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(spacing.sm),
            ) {
                IconBadge(icon, tone = IconBadgeTone.Accent)
                AppText(text = title, role = TextRole.Subtitle, color = colors.content)
            }
        } else {
            Column(
                modifier = Modifier.fillMaxSize().padding(spacing.md),
                verticalArrangement = Arrangement.SpaceBetween,
            ) {
                IconBadge(icon, tone = IconBadgeTone.Accent)
                AppText(text = title, role = TextRole.Subtitle, color = colors.content)
            }
        }
    }
}
