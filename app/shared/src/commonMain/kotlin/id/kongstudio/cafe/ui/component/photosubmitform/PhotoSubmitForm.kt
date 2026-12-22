package id.kongstudio.cafe.ui.component.photosubmitform

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import id.kongstudio.cafe.resources.Res
import id.kongstudio.cafe.resources.media_photo_required
import id.kongstudio.cafe.ui.component.button.PrimaryButton
import id.kongstudio.cafe.ui.component.inlinemessage.InlineMessage
import id.kongstudio.cafe.ui.component.photofield.PhotoField
import id.kongstudio.cafe.ui.component.photopicker.PickedPhoto
import id.kongstudio.cafe.ui.theme.AppTheme
import org.jetbrains.compose.resources.stringResource

/** Formulir pengiriman berfoto yang seragam: tombol hanya nonaktif saat mengirim, dan mengirim tanpa foto wajib atau saat [canSubmit] salah menampilkan pesan apa yang kurang ([invalidMessage]); bila [photoRequired] false [onSubmit] bisa menerima null, dan [allowGallery] false memaksa foto dari kamera. */
@Composable
fun PhotoSubmitForm(
    submitLabel: String,
    onSubmit: (photo: ByteArray?) -> Unit,
    modifier: Modifier = Modifier,
    submitting: Boolean = false,
    canSubmit: Boolean = true,
    photoRequired: Boolean = true,
    allowGallery: Boolean = true,
    error: String? = null,
    invalidMessage: String? = null,
    fields: @Composable ColumnScope.() -> Unit = {},
) {
    var photo by remember { mutableStateOf<PickedPhoto?>(null) }
    var attempted by remember { mutableStateOf(false) }
    val photoMissing = photoRequired && photo == null

    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(AppTheme.spacing.md),
    ) {
        fields()
        PhotoField(photo = photo, onPicked = { photo = it }, enabled = !submitting, allowGallery = allowGallery)
        error?.let { InlineMessage(text = it) }
        if (attempted && !canSubmit && invalidMessage != null) {
            InlineMessage(text = invalidMessage)
        } else if (attempted && photoMissing) {
            InlineMessage(text = stringResource(Res.string.media_photo_required))
        }
        PrimaryButton(
            text = submitLabel,
            onClick = { if (canSubmit && !photoMissing) onSubmit(photo?.bytes) else attempted = true },
            enabled = !submitting,
            loading = submitting,
        )
    }
}
