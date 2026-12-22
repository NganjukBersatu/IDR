package id.kongstudio.cafe.ui.component.badge

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.vector.ImageVector
import id.kongstudio.cafe.ui.component.appicon.AppIcon
import id.kongstudio.cafe.ui.theme.AppTheme
import id.kongstudio.cafe.ui.theme.color.fillOf

/** Success dan Info memakai warna status tetap (hijau, biru), bukan warna merek, supaya selesai, berjalan, dan belum dibayar tetap mudah dibedakan di palet merek apa pun. */
enum class BadgeTone { Positive, Warning, Danger, Neutral, Accent, Strong, Success, Info }

// Warna status penuh, tidak dicampur ink merek seperti AppColors.success, supaya hijau dan biru tetap terlihat di palet merek apa pun.
private val SuccessGreen = Color(0xFF15803D)
private val InfoBlue = Color(0xFF1D4ED8)
private const val StatusTintAlpha = 0.16f
private const val StatusTextMix = 0.85f

/** Lencana keadaan; [icon] opsional supaya keadaan tidak dibedakan oleh warna saja. */
@Composable
fun StatusBadge(
    text: String,
    tone: BadgeTone,
    modifier: Modifier = Modifier,
    icon: ImageVector? = null,
) {
    val colors = AppTheme.colors
    val (container, content) = when (tone) {
        BadgeTone.Positive -> colors.selected to colors.primaryInk
        BadgeTone.Warning -> colors.warningContainer to colors.warning
        BadgeTone.Danger -> colors.dangerContainer to colors.onDangerContainer
        BadgeTone.Neutral -> colors.divider to colors.contentMuted
        BadgeTone.Accent -> colors.accentSurface to colors.content
        // warna teks pekat, untuk penanda yang harus berbeda jelas dari Positive dan Accent tanpa keluar dari palet.
        BadgeTone.Strong -> colors.primary to colors.onPrimary
        BadgeTone.Success -> SuccessGreen.copy(alpha = StatusTintAlpha) to lerp(colors.content, SuccessGreen, StatusTextMix)
        BadgeTone.Info -> InfoBlue.copy(alpha = StatusTintAlpha) to lerp(colors.content, InfoBlue, StatusTextMix)
    }

    Row(
        modifier = modifier
            .clip(AppTheme.shapes.pill)
            .fillOf(container, AppTheme.shapes.pill)
            .padding(horizontal = AppTheme.spacing.sm, vertical = AppTheme.spacing.xs),
        horizontalArrangement = Arrangement.spacedBy(AppTheme.spacing.xs),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) AppIcon(icon = icon, tint = content, size = AppTheme.sizes.iconSmall)
        BasicText(text = text, style = AppTheme.typography.caption.copy(color = content, fontWeight = FontWeight.SemiBold))
    }
}
