package id.kongstudio.cafe.feature.cashier

import id.kongstudio.cafe.core.format.formatRupiah
import id.kongstudio.cafe.feature.printer.EscPos
import id.kongstudio.cafe.feature.printer.PaperSize
import id.kongstudio.cafe.feature.printer.PrintOutcome
import id.kongstudio.cafe.feature.printer.PrinterSlot
import id.kongstudio.cafe.feature.printer.ThermalPrinters
import id.kongstudio.cafe.feature.sessions.MethodTotal
import id.kongstudio.cafe.feature.sessions.SessionItem
import id.kongstudio.cafe.feature.sessions.SoldItem
import id.kongstudio.cafe.feature.stationboard.isoToEpoch
import id.kongstudio.cafe.resources.Res
import id.kongstudio.cafe.resources.print_report_more
import id.kongstudio.cafe.resources.print_report_sold
import id.kongstudio.cafe.resources.print_report_title
import id.kongstudio.cafe.resources.session_actual_cash
import id.kongstudio.cafe.resources.session_canceled
import id.kongstudio.cafe.resources.session_cash_revenue
import id.kongstudio.cafe.resources.session_code
import id.kongstudio.cafe.resources.session_difference
import id.kongstudio.cafe.resources.session_ended
import id.kongstudio.cafe.resources.session_expected_cash
import id.kongstudio.cafe.resources.session_noncash_revenue
import id.kongstudio.cafe.resources.session_opening_cash
import id.kongstudio.cafe.resources.session_spent
import id.kongstudio.cafe.resources.session_started
import id.kongstudio.cafe.resources.session_total_revenue
import id.kongstudio.cafe.resources.session_transactions
import org.jetbrains.compose.resources.getString

/** Isi satu laporan sesi: angka sesi, pendapatan per metode bayar, dan menu yang terjual bila [showSold] menyala. */
internal class SessionReport(val session: SessionItem, val methods: List<MethodTotal>, val sold: List<SoldItem>, val soldOmitted: Int = 0, val showSold: Boolean = true)

/** Kepala satu lembar laporan: nama toko dan judul lembar, lalu garis. */
private suspend fun sheetHeader(doc: EscPos, layout: PaperLayout, shop: ShopInfo, title: String) {
    if (shop.name.isNotBlank()) {
        doc.printMode(ModeBold)
        layout.center(doc, shop.name.trim())
        doc.printMode(ModeNormal)
    }
    doc.printMode(ModeBold)
    layout.center(doc, title)
    doc.printMode(ModeNormal)
    doc.line(layout.rule)
}

/** Laporan sesi untuk printer struk, dengan tata letak kertas yang sama seperti struk pelanggan; menu terjual dicetak sebagai lembar kedua supaya bisa disobek terpisah. */
internal suspend fun sessionReportBytes(shop: ShopInfo, report: SessionReport, paper: PaperSize, hasCutter: Boolean): ByteArray {
    val layout = PaperLayout(paper)
    val doc = EscPos(paper.columns)
    val session = report.session

    sheetHeader(doc, layout, shop, getString(Res.string.print_report_title))

    suspend fun row(labelRes: org.jetbrains.compose.resources.StringResource, value: String) =
        layout.left(doc, layout.columns(getString(labelRes), value))

    session.code?.let { row(Res.string.session_code, it) }
    row(Res.string.session_started, receiptDateTime(isoToEpoch(session.startedAt) ?: 0L))
    session.endedAt?.let { row(Res.string.session_ended, receiptDateTime(isoToEpoch(it) ?: 0L)) }
    doc.line(layout.rule)

    row(Res.string.session_opening_cash, formatRupiah(session.openingCash))
    row(Res.string.session_transactions, session.transactions.toString())
    row(Res.string.session_canceled, session.canceled.toString())
    doc.printMode(ModeBold)
    row(Res.string.session_total_revenue, formatRupiah(session.revenue))
    doc.printMode(ModeNormal)
    row(Res.string.session_cash_revenue, formatRupiah(session.cashRevenue))
    row(Res.string.session_noncash_revenue, formatRupiah(session.nonCashRevenue))
    report.methods.forEach { layout.left(doc, layout.columns("  ${it.label}", formatRupiah(it.amount))) }
    row(Res.string.session_spent, formatRupiah(session.spent))
    row(Res.string.session_expected_cash, formatRupiah(session.expectedCash))
    session.actualCash?.let { row(Res.string.session_actual_cash, formatRupiah(it)) }
    session.difference?.let { row(Res.string.session_difference, formatRupiah(it)) }
    doc.line(layout.rule)
    val reportSheet = finishPaper(doc, layout, hasCutter)
    if (!report.showSold) return reportSheet

    val sold = EscPos(paper.columns)
    sheetHeader(sold, layout, shop, getString(Res.string.print_report_sold))
    session.code?.let { layout.left(sold, layout.columns(getString(Res.string.session_code), it)) }
    sold.line(layout.rule)
    report.sold.forEach { item ->
        layout.left(sold, layout.columns("${item.quantity}x ${item.name}", formatRupiah(item.subtotal)))
    }
    if (report.soldOmitted > 0) layout.left(sold, getString(Res.string.print_report_more, report.soldOmitted))
    sold.line()
    return reportSheet + finishPaper(sold, layout, hasCutter, tearLine = false)
}

/** Mencetak laporan sesi ke printer struk; hasilnya Ok bila kertas keluar, selain itu alasan gagalnya. */
internal suspend fun sendSessionReport(printers: ThermalPrinters, shop: ShopInfo, report: SessionReport, hasCutter: Boolean): PrintOutcome {
    val printer = printers.paired.value[PrinterSlot.Receipt] ?: return PrintOutcome.NotPaired
    return printers.print(PrinterSlot.Receipt, sessionReportBytes(shop, report, printer.paper, hasCutter))
}
