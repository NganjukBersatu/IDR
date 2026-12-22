package id.kongstudio.cafe.ui.component.emptystate

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import id.kongstudio.cafe.ui.component.apptext.AppText
import id.kongstudio.cafe.ui.component.apptext.TextRole
import id.kongstudio.cafe.ui.component.emptyillustration.EmptyArt
import id.kongstudio.cafe.ui.component.emptyillustration.EmptyIllustration
import id.kongstudio.cafe.ui.theme.AppTheme

/** Lebar baris bacaan keadaan kosong, supaya kalimatnya tidak membentang selebar layar tablet. */
private val TextMaxWidth = 480.dp

/** Keadaan kosong utama satu halaman sebagai satu blok di tengah: gambar topiknya, judul yang menyebut apa yang kosong, kalimat langkah berikutnya, dan satu [action] bila ada jalan keluarnya. */
@Composable
fun EmptyState(
    art: EmptyArt,
    title: String,
    text: String,
    modifier: Modifier = Modifier,
    action: (@Composable () -> Unit)? = null,
) {
    val spacing = AppTheme.spacing
    Column(
        modifier = modifier.widthIn(max = TextMaxWidth).padding(vertical = spacing.xl),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(spacing.sm),
    ) {
        EmptyIllustration(art, modifier = Modifier.padding(bottom = spacing.sm))
        AppText(text = title, role = TextRole.Subtitle, textAlign = TextAlign.Center)
        AppText(text = text, role = TextRole.Body, color = AppTheme.colors.contentMuted, textAlign = TextAlign.Center)
        action?.let { Column(modifier = Modifier.padding(top = spacing.sm)) { it() } }
    }
}
