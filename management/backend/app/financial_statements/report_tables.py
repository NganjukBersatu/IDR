"""Bentuk tabel unduhan tiap laporan keuangan; penulisan berkasnya ada di app.core.workbook."""

from app.core.money import ZERO
from app.core.workbook import Line, Table, on_day, period
from app.financial_statements.cash_projection import CashProjection
from app.financial_statements.category_profit import CategoryProfit, CategorySales
from app.financial_statements.obligations import Obligations
from app.financial_statements.profit_projection import ProfitProjection
from app.financial_statements.schemas import CashFlow, EquityChanges, FinancialPosition, OperatingExpenses, ProfitAndLoss, Section

AMOUNT = "Jumlah"
ITEM = "Keterangan"
CODE = "Kode"
ACCOUNT = "Akun"
TOTAL = "Total"
FLOW_SECTIONS = {"operating": "Kegiatan usaha", "investing": "Pembelian dan penjualan aset", "financing": "Modal dan pinjaman", "opening": "Saldo awal"}


def _section(heading: str, part: Section, total_label: str) -> list[Line]:
    lines = [Line((heading,), bold=True)]
    lines.extend(Line((row.name, row.amount), indent=1) for row in part.rows)
    lines.append(Line((total_label, part.total), bold=True))
    return lines


def cash_flow(report: CashFlow) -> Table:
    lines = [Line(("Kas awal", None, None, report.opening_cash), bold=True)]
    for group in report.groups:
        lines.append(Line((FLOW_SECTIONS[group.section],), bold=True))
        lines.extend(Line((row.name, row.inflow, row.outflow, row.net), indent=1) for row in group.rows)
        lines.append(Line((f"{TOTAL} {FLOW_SECTIONS[group.section].lower()}", None, None, group.net), bold=True))
    lines.append(Line(("Perubahan kas", None, None, report.net_change), bold=True))
    lines.append(Line(("Kas akhir", None, None, report.closing_cash), bold=True))
    return Table("Arus Kas", "Laporan Arus Kas", period(report.start, report.end), (ITEM, "Masuk", "Keluar", "Bersih"), lines, (44, 20, 20, 20), frozenset({2, 3, 4}))


def financial_position(report: FinancialPosition) -> Table:
    lines = _section("Aset", report.assets, "Total aset")
    lines.extend(_section("Kewajiban", report.liabilities, "Total kewajiban"))
    lines.append(Line(("Modal",), bold=True))
    lines.extend(Line((row.name, row.amount), indent=1) for row in report.equity.rows)
    lines.append(Line(("Laba yang belum dibagi", report.accumulated_profit), indent=1))
    lines.append(Line(("Total modal", report.total_equity), bold=True))
    lines.append(Line(("Total kewajiban dan modal", report.total_liabilities_and_equity), bold=True))
    return Table("Neraca", "Neraca (Laporan Posisi Keuangan)", on_day(report.on), (ITEM, AMOUNT), lines, (44, 22), frozenset({2}))


def equity_changes(report: EquityChanges) -> Table:
    lines = [Line((row.name, row.opening, row.change, row.closing)) for row in report.rows]
    lines.append(Line(("Laba yang belum dibagi", report.profit_opening, report.net_profit, report.profit_closing)))
    lines.append(Line((TOTAL, report.total_opening, report.total_change, report.total_closing), bold=True))
    return Table("Perubahan Modal", "Laporan Perubahan Modal", period(report.start, report.end), (ACCOUNT, "Saldo awal", "Perubahan", "Saldo akhir"), lines, (40, 20, 20, 20), frozenset({2, 3, 4}))


def operating_expenses(report: OperatingExpenses) -> Table:
    lines = [Line((row.code, row.name, row.amount, row.previous_amount, row.share_percent, row.sales_percent)) for row in report.rows]
    lines.append(Line((TOTAL, None, report.total, report.previous_total, None, report.sales_percent), bold=True))
    header = (CODE, ACCOUNT, AMOUNT, "Periode sebelumnya", "Persen dari total beban", "Persen dari penjualan")
    return Table("Beban Operasional", "Laporan Beban Operasional", period(report.start, report.end), header, lines, (10, 40, 20, 20, 24, 24), frozenset({3, 4}))


def category_profit(report: CategoryProfit) -> Table:
    lines = [Line((row.name or "Tanpa kategori", row.qty, row.sales, row.cost, row.gross_profit, row.margin_percent, row.share_percent)) for row in report.rows]
    lines.append(Line((TOTAL, sum(row.qty for row in report.rows), report.total_sales, report.total_cost, report.total_sales - report.total_cost, report.ratios.gross_margin_percent, None), bold=True))
    header = ("Kategori", "Terjual", "Penjualan", "Harga pokok", "Laba kotor", "Margin (persen)", "Porsi penjualan (persen)")
    return Table("Laba per Kategori", "Laporan Laba per Kategori Menu", period(report.start, report.end), header, lines, (36, 12, 20, 20, 20, 18, 24), frozenset({3, 4, 5}))


def obligations(report: Obligations) -> Table:
    lines = [Line(("Utang ke pemasok",), bold=True)]
    lines.extend(Line((row.name or "Tanpa pemasok", row.remaining, row.overdue, row.nearest_due), indent=1) for row in report.suppliers)
    lines.append(Line(("Pinjaman",), bold=True))
    lines.extend(Line((row.lender, row.remaining, row.remaining if row.overdue else None, row.due_on), indent=1) for row in report.loans)
    lines.append(Line(("Kewajiban lain",), bold=True))
    lines.extend(Line((row.name, row.amount), indent=1) for row in report.liabilities)
    lines.append(Line(("Total utang", report.total_debt, report.total_overdue), bold=True))
    lines.append(Line(("Piutang",), bold=True))
    lines.extend(Line((row.name, row.amount), indent=1) for row in report.receivables)
    lines.append(Line(("Total piutang", report.total_receivable), bold=True))
    return Table("Utang dan Piutang", "Daftar Utang dan Piutang", on_day(report.on), (ITEM, "Sisa", "Lewat jatuh tempo", "Jatuh tempo"), lines, (40, 20, 20, 16), frozenset({2, 3}))


def cash_projection(report: CashProjection) -> Table:
    lines = [Line((week.start, week.end, week.opening_cash, week.estimated_net_inflow, week.known_obligations, week.closing_cash)) for week in report.weeks]
    undated = report.undated_obligations
    lines.append(Line(("Kewajiban tanpa tanggal jatuh tempo",), bold=True))
    lines.append(Line(("Utang ke pemasok", None, None, None, undated.payables), indent=1))
    lines.append(Line(("Pinjaman", None, None, None, undated.loans), indent=1))
    lines.append(Line(("Pajak penjualan", None, None, None, undated.sales_tax), indent=1))
    lines.append(Line((TOTAL, None, None, None, undated.total), bold=True))
    header = ("Minggu mulai", "Sampai", "Kas awal", "Perkiraan kas masuk bersih", "Kewajiban jatuh tempo", "Kas akhir")
    return Table("Proyeksi Kas", "Proyeksi Kas", on_day(report.on), header, lines, (36, 14, 20, 26, 24, 20), frozenset({3, 4, 5, 6}))


def profit_projection(report: ProfitProjection) -> Table:
    lines = [Line((row.month, row.sales, row.variable_costs, row.payroll, row.other_fixed_costs, row.other_net, row.net_profit)) for row in report.months]
    if report.break_even_monthly_sales is not None:
        lines.append(Line(("Penjualan titik impas per bulan", report.break_even_monthly_sales), bold=True))
    header = ("Bulan", "Penjualan", "Biaya variabel", "Gaji", "Biaya tetap lain", "Pendapatan dan beban lain", "Laba bersih")
    return Table("Proyeksi Laba", "Proyeksi Laba", on_day(report.on), header, lines, (32, 20, 20, 20, 20, 26, 20), frozenset({2, 3, 4, 5, 6, 7}))


def _filled_section(heading: str, part: Section, total_label: str | None) -> list[Line]:
    """Bagian Laba Rugi hanya ditulis bila berisi; pendapatan dan beban lain-lain tidak punya baris total."""
    if not part.rows:
        return []
    lines = [Line((heading,), bold=True)]
    lines.extend(Line((row.name, row.amount), indent=1) for row in part.rows)
    if total_label is not None:
        lines.append(Line((total_label, part.total), bold=True))
    return lines


def profit_and_loss(report: ProfitAndLoss) -> Table:
    lines = _filled_section("Pendapatan", report.revenue, "Total pendapatan")
    lines.extend(_filled_section("Harga pokok penjualan", report.cost_of_sales, "Total harga pokok penjualan"))
    lines.append(Line(("Laba kotor", report.gross_profit), bold=True))
    lines.extend(_filled_section("Beban operasional", report.operating_expenses, "Total beban operasional"))
    lines.append(Line(("Laba operasional", report.operating_profit), bold=True))
    lines.extend(_filled_section("Pendapatan lain-lain", report.other_income, None))
    lines.extend(_filled_section("Beban lain-lain", report.other_expenses, None))
    lines.append(Line(("Laba bersih", report.net_profit), bold=True))
    return Table("Laba Rugi", "Laporan Laba Rugi", period(report.start, report.end), (ITEM, AMOUNT), lines, (44, 22), frozenset({2}))


def category_sales(report: CategorySales) -> Table:
    """Satu baris per tanggal per kategori, supaya bisa disaring dan dijumlah ulang."""
    lines = [Line((row.day, row.name or "Tanpa kategori", row.qty, row.sales)) for row in report.rows]
    lines.append(Line((TOTAL, None, sum(row.qty for row in report.rows), sum((row.sales for row in report.rows), ZERO)), bold=True))
    return Table(
        "Penjualan per Kategori",
        "Laporan Penjualan per Kategori per Tanggal",
        period(report.start, report.end),
        ("Tanggal", "Kategori", "Terjual", "Penjualan"),
        lines,
        (14, 36, 12, 20),
        frozenset({4}),
    )
