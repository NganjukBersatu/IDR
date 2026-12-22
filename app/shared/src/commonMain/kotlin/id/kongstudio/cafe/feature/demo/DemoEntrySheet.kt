package id.kongstudio.cafe.feature.demo

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.viewmodel.compose.viewModel
import id.kongstudio.cafe.core.failure.AppFailure
import id.kongstudio.cafe.core.failure.failureText
import id.kongstudio.cafe.resources.Res
import id.kongstudio.cafe.resources.demo_entry_description
import id.kongstudio.cafe.resources.demo_entry_employee
import id.kongstudio.cafe.resources.demo_entry_employee_hint
import id.kongstudio.cafe.resources.demo_entry_operational
import id.kongstudio.cafe.resources.demo_entry_operational_hint
import id.kongstudio.cafe.resources.demo_entry_preparing
import id.kongstudio.cafe.resources.demo_entry_preparing_failed
import id.kongstudio.cafe.resources.demo_entry_retry
import id.kongstudio.cafe.resources.demo_entry_title
import id.kongstudio.cafe.ui.component.apptext.AppText
import id.kongstudio.cafe.ui.component.apptext.TextRole
import id.kongstudio.cafe.ui.component.bottomsheet.AppBottomSheet
import id.kongstudio.cafe.ui.component.button.PrimaryButton
import id.kongstudio.cafe.ui.component.inlinemessage.InlineMessage
import id.kongstudio.cafe.ui.component.secondarybutton.SecondaryButton
import id.kongstudio.cafe.ui.theme.AppTheme
import id.kongstudio.cafe.ui.theme.icon.AppIcons
import org.jetbrains.compose.resources.stringResource

/**
 * Lembar "Coba mode demo" di layar masuk: menyalakan demo bila perlu, menunggu sampai siap, lalu memasukkan perangkat ini sebagai
 * perangkat operasional atau karyawan demo; [onOperational] dan [onEmployee] mengembalikan galat bila gagal.
 */
@Composable
internal fun DemoEntrySheet(
    repository: DemoEntryRepository,
    onOperational: suspend () -> AppFailure?,
    onEmployee: suspend () -> AppFailure?,
    onDismiss: () -> Unit,
) {
    val viewModel = viewModel { DemoEntryViewModel(repository) }
    val state by viewModel.state.collectAsState()
    val spacing = AppTheme.spacing
    val colors = AppTheme.colors
    LaunchedEffect(Unit) { viewModel.prepare() }

    AppBottomSheet(title = stringResource(Res.string.demo_entry_title), onDismiss = onDismiss) {
        AppText(text = stringResource(Res.string.demo_entry_description), role = TextRole.Body, color = colors.contentMuted)
        Spacer(Modifier.height(spacing.lg))

        val failure = state.failure
        when {
            state.preparingFailed || (failure != null && !state.ready) -> {
                InlineMessage(text = failure?.let { failureText(it) } ?: stringResource(Res.string.demo_entry_preparing_failed))
                Spacer(Modifier.height(spacing.md))
                SecondaryButton(text = stringResource(Res.string.demo_entry_retry), onClick = viewModel::prepare)
            }
            !state.ready -> {
                // Persen dikirim lengkap dengan tandanya, karena teks Compose Multiplatform tidak mengubah "%%" menjadi "%".
                AppText(text = stringResource(Res.string.demo_entry_preparing, "${state.percent}%"), role = TextRole.Label, color = colors.content)
            }
            else -> {
                PrimaryButton(
                    text = stringResource(Res.string.demo_entry_operational),
                    icon = AppIcons.Cart,
                    onClick = { viewModel.enter(onOperational) },
                    enabled = !state.entering,
                    loading = state.entering,
                )
                Spacer(Modifier.height(spacing.xs))
                AppText(text = stringResource(Res.string.demo_entry_operational_hint), role = TextRole.Caption, color = colors.contentMuted)
                Spacer(Modifier.height(spacing.lg))
                SecondaryButton(
                    text = stringResource(Res.string.demo_entry_employee),
                    onClick = { viewModel.enter(onEmployee) },
                    enabled = !state.entering,
                )
                Spacer(Modifier.height(spacing.xs))
                AppText(text = stringResource(Res.string.demo_entry_employee_hint), role = TextRole.Caption, color = colors.contentMuted)
                failure?.let {
                    Spacer(Modifier.height(spacing.md))
                    InlineMessage(text = failureText(it))
                }
            }
        }
    }
}
