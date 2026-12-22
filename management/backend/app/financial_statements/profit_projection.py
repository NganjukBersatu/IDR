"""Proyeksi laba-rugi dan titik impas (8.10 butir 9), semuanya perkiraan dari rata-rata bulan penuh terakhir di buku besar.

Biaya dibagi menjadi variabel (HPP dan biaya transaksi, ikut naik turun bersama penjualan) dan tetap (gaji dan beban lain).
Titik impas = biaya tetap ÷ rasio margin kontribusi. Asumsi owner hanya mengubah hitungan tampilan, tidak mengubah data.
"""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import clock
from app.core.clock import today
from app.core.money import ZERO, Money, money

BASE_MONTHS = 3
MAX_MONTHS = 12
HUNDRED = Decimal(100)
OTHER_INCOME_KEYS = frozenset({"other_income"})
VARIABLE_EXPENSE_KEYS = frozenset({"transaction_fee_expense"})
PAYROLL_KEYS = frozenset({"salary_expense", "social_security_expense"})
OTHER_EXPENSE_KEYS = frozenset({"interest_expense", "asset_disposal_loss"})
BUSINESS = text("SELECT time_zone FROM businesses WHERE id = mgmt_business()")
FIRST_ENTRY = text("SELECT min(entry_date) FROM journal_entries WHERE business_id = mgmt_business()")
# Mutasi akun laba rugi per cabang selama jendela dasar; debit − kredit, jadi pendapatan bertanda negatif.
TOTALS = text(
    "SELECT l.outlet_id, a.kind, a.system_key, sum(l.debit - l.credit) AS amount FROM journal_lines l "
    "JOIN ledger_accounts a ON a.business_id = l.business_id AND a.id = l.account_id "
    "WHERE l.business_id = mgmt_business() AND a.kind IN ('income', 'cogs', 'expense') AND l.entry_date >= :start AND l.entry_date < :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR l.outlet_id = CAST(:outlet AS uuid)) GROUP BY l.outlet_id, a.kind, a.system_key"
)
# Penjualan per hari dalam seminggu (1 = Senin) selama jendela dasar.
WEEKDAYS = text(
    "SELECT CAST(extract(isodow FROM l.entry_date) AS integer) AS weekday, sum(l.credit - l.debit) AS sales FROM journal_lines l "
    "JOIN ledger_accounts a ON a.business_id = l.business_id AND a.id = l.account_id "
    "WHERE l.business_id = mgmt_business() AND a.kind = 'income' AND (a.system_key IS NULL OR a.system_key <> 'other_income') "
    "AND l.entry_date >= :start AND l.entry_date < :end AND (CAST(:outlet AS uuid) IS NULL OR l.outlet_id = CAST(:outlet AS uuid)) GROUP BY 1"
)


class Assumptions(BaseModel):
    sales_change_percent: Decimal = ZERO
    cost_of_sales_change_percent: Decimal = ZERO
    payroll_change_percent: Decimal = ZERO
    # Tambahan (atau pengurangan bila negatif) biaya tetap per bulan, misalnya kenaikan sewa.
    fixed_cost_change: Money = ZERO


class MonthFigures(BaseModel):
    sales: Money
    variable_costs: Money
    payroll: Money
    other_fixed_costs: Money
    # Pendapatan lain dikurangi beban lain (bunga, rugi pelepasan aset).
    other_net: Money
    net_profit: Money


class ProjectedMonth(MonthFigures):
    month: date
    loss: bool


class WeekdayFigures(BaseModel):
    weekday: int
    average_sales: Money
    # Margin kontribusi hari itu dikurangi biaya tetap harian.
    average_profit: Money
    loss: bool


class OutletFigures(BaseModel):
    outlet_id: str
    average_sales: Money
    average_net_profit: Money
    loss: bool


class ProfitProjection(BaseModel):
    on: date
    assumptions: Assumptions
    # Jendela dasar [base_start, base_end) dan jumlah bulannya; kosong bila belum ada bulan penuh.
    base_start: date | None
    base_end: date | None
    base_months: int
    days_needed: int
    base: MonthFigures | None
    months: list[ProjectedMonth]
    # Kosong bila margin kontribusi tidak positif (setiap penjualan menambah rugi).
    break_even_monthly_sales: Money | None
    break_even_daily_sales: Money | None
    weekdays: list[WeekdayFigures]
    outlets: list[OutletFigures]


def _figures(rows: list[tuple[str, str | None, Decimal]], months: int, assumptions: Assumptions) -> MonthFigures:
    sales = variable = payroll = other_fixed = other_net = ZERO
    for kind, system_key, amount in rows:
        if kind == "income" and system_key in OTHER_INCOME_KEYS:
            other_net -= amount
        elif kind == "income":
            sales -= amount
        elif kind == "cogs" or system_key in VARIABLE_EXPENSE_KEYS:
            variable += amount
        elif system_key in PAYROLL_KEYS:
            payroll += amount
        elif system_key in OTHER_EXPENSE_KEYS:
            other_net -= amount
        else:
            other_fixed += amount
    sales = money(sales / months * (1 + assumptions.sales_change_percent / HUNDRED))
    # Biaya variabel ikut perubahan penjualan dan perubahan harga bahan.
    variable = money(variable / months * (1 + assumptions.sales_change_percent / HUNDRED) * (1 + assumptions.cost_of_sales_change_percent / HUNDRED))
    payroll = money(payroll / months * (1 + assumptions.payroll_change_percent / HUNDRED))
    other_fixed = money(other_fixed / months) + assumptions.fixed_cost_change
    other_net = money(other_net / months)
    return MonthFigures(
        sales=sales,
        variable_costs=variable,
        payroll=payroll,
        other_fixed_costs=other_fixed,
        other_net=other_net,
        net_profit=sales - variable - payroll - other_fixed + other_net,
    )


def _first_full_month(first_day: date) -> date:
    month = clock.month_start(first_day)
    return month if month == first_day else clock.add_months(month, 1)


def profit_projection(db: Session, *, months: int, outlet_id: str | None, assumptions: Assumptions) -> ProfitProjection:
    on = today(db.execute(BUSINESS).scalar_one())
    this_month = clock.month_start(on)
    first_entry: date | None = db.execute(FIRST_ENTRY).scalar()
    first_full = this_month if first_entry is None else _first_full_month(first_entry)
    base_start = max(clock.add_months(this_month, -BASE_MONTHS), first_full)
    base_months = max(clock.months_between(base_start, this_month), 0)
    empty = ProfitProjection(
        on=on,
        assumptions=assumptions,
        base_start=None,
        base_end=None,
        base_months=0,
        days_needed=0,
        base=None,
        months=[],
        break_even_monthly_sales=None,
        break_even_daily_sales=None,
        weekdays=[],
        outlets=[],
    )
    if base_months == 0:
        # Bulan penuh pertama selesai pada awal bulan sesudahnya.
        return empty.model_copy(update={"days_needed": (clock.add_months(first_full, 1) - on).days})
    window = {"start": base_start, "end": this_month, "outlet": outlet_id}
    by_outlet: dict[str, list[tuple[str, str | None, Decimal]]] = defaultdict(list)
    combined: list[tuple[str, str | None, Decimal]] = []
    for row in db.execute(TOTALS, window):
        entry = (row.kind, row.system_key, row.amount)
        combined.append(entry)
        if row.outlet_id is not None:
            by_outlet[str(row.outlet_id)].append(entry)
    base = _figures(combined, base_months, assumptions)
    # shortcut: setiap bulan ke depan memakai rata-rata yang sama tanpa pola musiman; tambah faktor musiman setelah ada riwayat 12 bulan.
    projected = [ProjectedMonth(month=clock.add_months(this_month, index), loss=base.net_profit < ZERO, **base.model_dump()) for index in range(min(max(months, 1), MAX_MONTHS))]
    fixed = base.payroll + base.other_fixed_costs - base.other_net
    margin_ratio = None if base.sales <= ZERO else (base.sales - base.variable_costs) / base.sales
    days_per_month = Decimal((this_month - base_start).days) / base_months
    break_even = None if margin_ratio is None or margin_ratio <= 0 else money(fixed / margin_ratio)
    weekday_counts: dict[int, int] = defaultdict(int)
    day = base_start
    while day < this_month:
        weekday_counts[day.isoweekday()] += 1
        day += timedelta(days=1)
    daily_fixed = fixed / days_per_month
    weekdays: list[WeekdayFigures] = []
    for row in sorted(db.execute(WEEKDAYS, window), key=lambda row: row.weekday):
        average_sales = money(row.sales / weekday_counts[row.weekday] * (1 + assumptions.sales_change_percent / HUNDRED))
        profit = money(average_sales * (margin_ratio or ZERO) - daily_fixed)
        weekdays.append(WeekdayFigures(weekday=row.weekday, average_sales=average_sales, average_profit=profit, loss=profit < ZERO))
    outlets: list[OutletFigures] = []
    if outlet_id is None and len(by_outlet) > 1:
        for outlet, rows in sorted(by_outlet.items()):
            figures = _figures(rows, base_months, assumptions)
            outlets.append(OutletFigures(outlet_id=outlet, average_sales=figures.sales, average_net_profit=figures.net_profit, loss=figures.net_profit < ZERO))
    return ProfitProjection(
        on=on,
        assumptions=assumptions,
        base_start=base_start,
        base_end=this_month,
        base_months=base_months,
        days_needed=0,
        base=base,
        months=projected,
        break_even_monthly_sales=break_even,
        break_even_daily_sales=None if break_even is None else money(break_even / days_per_month),
        weekdays=weekdays,
        outlets=outlets,
    )
