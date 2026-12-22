package id.kongstudio.cafe.ui.component.titlemark

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import id.kongstudio.cafe.ui.theme.AppTheme

private val MarkWidth = 48.dp
private val MarkHeight = 6.dp

/** Garis pendek berwarna tanda di bawah judul halaman, satu-satunya aksen judul; sama dengan garis judul web dan PWA. */
@Composable
fun TitleMark(modifier: Modifier = Modifier) {
    Box(
        modifier = modifier
            .size(width = MarkWidth, height = MarkHeight)
            .clip(AppTheme.shapes.pill)
            .background(AppTheme.colors.mark),
    )
}
