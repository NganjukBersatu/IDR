package id.kongstudio.cafe.feature.cashiersetting

import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import id.kongstudio.cafe.feature.tabletsettings.DeviceSwitch
import id.kongstudio.cafe.resources.Res
import id.kongstudio.cafe.resources.cashier_setting_cart_caption
import id.kongstudio.cafe.resources.cashier_setting_cart_title
import id.kongstudio.cafe.resources.cashier_setting_report_caption
import id.kongstudio.cafe.resources.cashier_setting_report_title
import id.kongstudio.cafe.resources.cashier_setting_sold_caption
import id.kongstudio.cafe.resources.cashier_setting_sold_title
import id.kongstudio.cafe.ui.component.iconbadge.IconBadge
import id.kongstudio.cafe.ui.component.listcard.ListCard
import id.kongstudio.cafe.ui.component.listrow.ListRow
import id.kongstudio.cafe.ui.component.pageframe.PageFrame
import id.kongstudio.cafe.ui.component.pagetitle.PageTitle
import id.kongstudio.cafe.ui.component.toggleswitch.ToggleSwitch
import id.kongstudio.cafe.ui.theme.icon.AppIcons
import kotlinx.coroutines.launch
import org.jetbrains.compose.resources.stringResource

/** Pilihan kasir di tablet ini: panel Pesanan terbuka otomatis, tombol cetak laporan sesi, dan menu terjual di laporan. */
@Composable
internal fun CashierSettingScreen(title: String, cartAutoOpen: DeviceSwitch, sessionReport: DeviceSwitch, reportSold: DeviceSwitch, modifier: Modifier = Modifier) {
    val scope = rememberCoroutineScope()
    val cartOn by cartAutoOpen.enabled.collectAsState()
    val reportOn by sessionReport.enabled.collectAsState()
    val soldOn by reportSold.enabled.collectAsState()

    PageFrame(modifier = modifier) {
        item { PageTitle(title = title) }
        item {
            ListCard {
                ListRow(
                    title = stringResource(Res.string.cashier_setting_cart_title),
                    caption = stringResource(Res.string.cashier_setting_cart_caption),
                    leading = { IconBadge(AppIcons.Cart) },
                    trailing = {
                        ToggleSwitch(
                            label = "",
                            accessibleName = stringResource(Res.string.cashier_setting_cart_title),
                            checked = cartOn,
                            onCheckedChange = { scope.launch { cartAutoOpen.set(it) } },
                        )
                    },
                )
                ListRow(
                    title = stringResource(Res.string.cashier_setting_report_title),
                    caption = stringResource(Res.string.cashier_setting_report_caption),
                    leading = { IconBadge(AppIcons.Printer) },
                    trailing = {
                        ToggleSwitch(
                            label = "",
                            accessibleName = stringResource(Res.string.cashier_setting_report_title),
                            checked = reportOn,
                            onCheckedChange = { scope.launch { sessionReport.set(it) } },
                        )
                    },
                )
                ListRow(
                    title = stringResource(Res.string.cashier_setting_sold_title),
                    caption = stringResource(Res.string.cashier_setting_sold_caption),
                    leading = { IconBadge(AppIcons.Printer) },
                    trailing = {
                        ToggleSwitch(
                            label = "",
                            accessibleName = stringResource(Res.string.cashier_setting_sold_title),
                            checked = soldOn,
                            onCheckedChange = { scope.launch { reportSold.set(it) } },
                        )
                    },
                )
            }
        }
    }
}
