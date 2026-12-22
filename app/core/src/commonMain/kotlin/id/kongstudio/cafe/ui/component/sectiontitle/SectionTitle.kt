package id.kongstudio.cafe.ui.component.sectiontitle

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import id.kongstudio.cafe.ui.theme.AppTheme

private val MarkHeight = 16.dp
private val MarkWidth = 6.dp

/** Judul bagian halaman di atas sekelompok isi, dengan batang warna tanda di depannya seperti judul kartu web. */
@Composable
fun SectionTitle(
    text: String,
    modifier: Modifier = Modifier,
    padded: Boolean = true,
) {
    Row(
        modifier = if (padded) {
            modifier.padding(top = AppTheme.spacing.xl, bottom = AppTheme.spacing.sm)
        } else {
            modifier
        },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(AppTheme.spacing.sm),
    ) {
        Box(
            modifier = Modifier
                .size(width = MarkWidth, height = MarkHeight)
                .clip(AppTheme.shapes.pill)
                .background(AppTheme.colors.mark),
        )
        BasicText(text = text, style = AppTheme.typography.label.copy(color = AppTheme.colors.content))
    }
}
