package id.kongstudio.cafe.feature.mysession

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import id.kongstudio.cafe.core.format.formatRupiah
import id.kongstudio.cafe.feature.sessions.SoldItem
import id.kongstudio.cafe.resources.Res
import id.kongstudio.cafe.resources.session_report_failed
import id.kongstudio.cafe.resources.session_report_print
import id.kongstudio.cafe.resources.session_report_printed
import id.kongstudio.cafe.resources.session_sold_empty
import id.kongstudio.cafe.resources.session_sold_failed
import id.kongstudio.cafe.resources.session_sold_loading
import id.kongstudio.cafe.resources.session_sold_more
import id.kongstudio.cafe.resources.session_sold_row
import id.kongstudio.cafe.resources.session_sold_title
import id.kongstudio.cafe.ui.component.apptext.AppText
import id.kongstudio.cafe.ui.component.apptext.TextRole
import id.kongstudio.cafe.ui.component.inlinemessage.InlineMessage
import id.kongstudio.cafe.ui.component.listrow.ListRow
import id.kongstudio.cafe.ui.component.secondarybutton.SecondaryButton
import id.kongstudio.cafe.ui.component.sectiontitle.SectionTitle
import id.kongstudio.cafe.ui.theme.AppTheme
import org.jetbrains.compose.resources.stringResource

internal sealed interface SoldState {
    data object Loading : SoldState

    class Ready(val items: List<SoldItem>, val total: Int) : SoldState

    data object Failed : SoldState
}

internal enum class ReportPrint { Idle, Printing, Done, Failed }

/** Menu terjual satu sesi (terbanyak dulu) dan tombol cetak laporan lengkap; yang tampil di layar hanya halaman pertama. */
@Composable
internal fun SoldItemsSection(
    sold: SoldState,
    reportPrint: ReportPrint,
    onPrint: (() -> Unit)?,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier, verticalArrangement = Arrangement.spacedBy(AppTheme.spacing.sm)) {
        SectionTitle(text = stringResource(Res.string.session_sold_title))
        when (sold) {
            SoldState.Loading -> AppText(text = stringResource(Res.string.session_sold_loading), role = TextRole.Body)
            SoldState.Failed -> InlineMessage(text = stringResource(Res.string.session_sold_failed))
            is SoldState.Ready -> {
                if (sold.items.isEmpty()) {
                    AppText(text = stringResource(Res.string.session_sold_empty), role = TextRole.Body)
                }
                sold.items.forEach { item ->
                    ListRow(
                        title = stringResource(Res.string.session_sold_row, item.quantity, item.name),
                        detail = formatRupiah(item.subtotal),
                    )
                }
                if (sold.total > sold.items.size) {
                    AppText(text = stringResource(Res.string.session_sold_more, sold.total - sold.items.size), role = TextRole.Label)
                }
            }
        }
        when (reportPrint) {
            ReportPrint.Failed -> InlineMessage(text = stringResource(Res.string.session_report_failed))
            ReportPrint.Done -> AppText(text = stringResource(Res.string.session_report_printed), role = TextRole.Label)
            else -> Unit
        }
        if (onPrint != null) {
            SecondaryButton(
                text = stringResource(Res.string.session_report_print),
                onClick = onPrint,
                loading = reportPrint == ReportPrint.Printing,
            )
        }
    }
}
