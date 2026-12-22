"""Data Ringkasan Usaha dari buku besar: hasil, kas, biaya, harta, dan kewajiban; angka penjualan rinci tetap milik web admin POS."""

from datetime import date, datetime, timedelta
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import clock
from app.core.clock import today
from app.core.money import ZERO, Money, money
from app.financial_statements import service
from app.financial_statements.schemas import ProfitAndLoss
from app.ledger import queries

MONTHS = 6
TOP_COSTS = 5
TOP_SLICES = 5
# Pos yang berarti uang atau barang hilang tanpa menghasilkan penjualan.
LEAK_KEYS = frozenset({"inventory_loss_expense", "cash_difference", "asset_disposal_loss"})
# Perkiraan akhir bulan memakai rata-rata harian jendela ini, mengikuti proyeksi kas.
SAMPLE_DAYS = 28
SYNCED = text(
    "SELECT max(s.last_success_at) FROM pos_sync_states s JOIN store_links l ON l.id = s.store_link_id WHERE l.business_id = mgmt_business() AND l.unlinked_at IS NULL AND s.stream = 'history'"
)
# Pendapatan bertanda positif, HPP, dan beban per hari, hanya hari yang punya catatan.
DAILY = text(
    "SELECT l.entry_date AS day, coalesce(sum(l.credit - l.debit) FILTER (WHERE a.kind = 'income'), 0) AS revenue, "
    "coalesce(sum(l.debit - l.credit) FILTER (WHERE a.kind = 'cogs'), 0) AS cost_of_sales, "
    "coalesce(sum(l.debit - l.credit) FILTER (WHERE a.kind = 'expense'), 0) AS expenses FROM journal_lines l "
    "JOIN ledger_accounts a ON a.business_id = l.business_id AND a.id = l.account_id "
    "WHERE l.business_id = mgmt_business() AND a.kind IN ('income', 'cogs', 'expense') AND l.entry_date >= :start AND l.entry_date <= :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR l.outlet_id = CAST(:outlet AS uuid)) GROUP BY l.entry_date"
)
BUSINESS = text("SELECT time_zone FROM businesses WHERE id = mgmt_business()")


class MonthFigures(BaseModel):
    month: date
    revenue: Money
    cost_of_sales: Money
    operating_expenses: Money
    other_expenses: Money
    net_profit: Money


class DayFigures(BaseModel):
    day: date
    gross_profit: Money
    net_profit: Money


class CostChange(BaseModel):
    name: str
    last_month: Money
    this_month: Money


class Holding(BaseModel):
    # Kosong berarti gabungan sisa yang tidak ditampilkan satu per satu.
    name: str | None
    amount: Money


class FixedAssets(BaseModel):
    cost: Money
    # Jumlah penyusutan sejak awal, ditulis positif.
    depreciated: Money
    book_value: Money
    depreciation_this_month: Money


class MonthEnd(BaseModel):
    gross_profit: Money
    expenses: Money
    net_profit: Money


class CashMonth(BaseModel):
    month: date
    # Uang yang masuk ke dan keluar dari kas dan rekening, di luar saldo awal.
    inflow: Money
    outflow: Money


class Dashboard(BaseModel):
    # Waktu data toko terakhir masuk, kosong bila belum pernah disinkronkan.
    synced_at: datetime | None
    months: list[MonthFigures]
    cash_months: list[CashMonth]
    last_month_to_date: MonthFigures
    statement: ProfitAndLoss
    leaks: list[CostChange]
    fixed_assets: FixedAssets
    # Kosong bila belum ada catatan sebelum hari ini untuk dijadikan dasar.
    month_end: MonthEnd | None
    days: list[DayFigures]
    costs: list[CostChange]
    composition: list[Holding]
    cash_accounts: list[Holding]
    assets: list[Holding]
    total_assets: Money
    liabilities: list[Holding]
    total_liabilities: Money


def _month(start: date, statement: ProfitAndLoss) -> MonthFigures:
    return MonthFigures(
        month=start,
        revenue=statement.revenue.total,
        cost_of_sales=statement.cost_of_sales.total,
        operating_expenses=statement.operating_expenses.total,
        other_expenses=statement.other_expenses.total,
        net_profit=statement.net_profit,
    )


def _fixed_assets(by_key: dict[str, queries.Balance]) -> FixedAssets:
    def closing(key: str) -> Decimal:
        return by_key[key].closing if key in by_key else ZERO

    cost = closing("fixed_assets")
    depreciated = -closing("accumulated_depreciation")
    expense = by_key.get("depreciation_expense")
    return FixedAssets(cost=cost, depreciated=depreciated, book_value=cost - depreciated, depreciation_this_month=expense.debit - expense.credit if expense else ZERO)


def _month_end(db: Session, on: date, current: ProfitAndLoss, outlet_id: str | None) -> MonthEnd | None:
    """Yang sudah terjadi bulan ini ditambah rata-rata harian terakhir untuk sisa harinya."""
    recent = db.execute(DAILY, {"start": on - timedelta(days=SAMPLE_DAYS), "end": on - timedelta(days=1), "outlet": outlet_id}).all()
    if not recent:
        return None
    remaining = (clock.add_months(clock.month_start(on), 1) - on).days - 1
    daily_gross = sum((row.revenue - row.cost_of_sales for row in recent), ZERO) / SAMPLE_DAYS
    daily_expenses = sum((row.expenses for row in recent), ZERO) / SAMPLE_DAYS
    gross = money(current.gross_profit + daily_gross * remaining)
    expenses = money(current.gross_profit - current.net_profit + daily_expenses * remaining)
    return MonthEnd(gross_profit=gross, expenses=expenses, net_profit=gross - expenses)


def dashboard(db: Session, *, outlet_id: str | None) -> Dashboard:
    on = today(db.execute(BUSINESS).scalar_one())
    this_month = clock.month_start(on)
    cash_ids = set(service.cash_account_ids(db))
    months: list[MonthFigures] = []
    cash_months: list[CashMonth] = []
    costs: dict[str, list[Decimal]] = {}
    # shortcut: satu baca saldo per bulan; ganti satu query berkelompok bila pembacaan mendekati 300 ms.
    for offset in range(MONTHS - 1, -1, -1):
        start = clock.add_months(this_month, -offset)
        end = on + timedelta(days=1) if offset == 0 else clock.add_months(start, 1)
        months.append(_month(start, service.profit_and_loss(db, start=start, end=end, outlet_id=outlet_id)))
        flows = [row for group in service.cash_flow(db, start=start, end=end, outlet_id=outlet_id).groups if group.section != "opening" for row in group.rows]
        cash_months.append(CashMonth(month=start, inflow=sum((row.inflow for row in flows), ZERO), outflow=sum((row.outflow for row in flows), ZERO)))
    # Pembanding yang adil untuk bulan berjalan: bulan lalu sampai tanggal yang sama.
    last_start = clock.add_months(this_month, -1)
    last_end = min(last_start + (on - this_month) + timedelta(days=1), this_month)
    before = service.profit_and_loss(db, start=last_start, end=last_end, outlet_id=outlet_id)
    current = service.profit_and_loss(db, start=this_month, end=on + timedelta(days=1), outlet_id=outlet_id)
    for position_of, statement in enumerate((before, current)):
        for section in (statement.cost_of_sales, statement.operating_expenses, statement.other_expenses):
            for row in section.rows:
                costs.setdefault(row.name, [ZERO, ZERO])[position_of] += row.amount
    recorded = {row.day: (row.revenue - row.cost_of_sales, row.expenses) for row in db.execute(DAILY, {"start": this_month, "end": on, "outlet": outlet_id})}
    days: list[DayFigures] = []
    for index in range((on - this_month).days + 1):
        day = this_month + timedelta(days=index)
        gross, expenses = recorded.get(day, (ZERO, ZERO))
        days.append(DayFigures(day=day, gross_profit=gross, net_profit=gross - expenses))
    tomorrow = on + timedelta(days=1)
    balances = queries.balances(db, start=this_month, end=tomorrow, outlet_id=outlet_id)
    accounts = [balance for balance in balances if balance.account_id in cash_ids]
    by_key = {balance.system_key: balance for balance in balances if balance.system_key}
    leaks: dict[str, list[Decimal]] = {}
    for column, found in enumerate((queries.balances(db, start=last_start, end=last_end, outlet_id=outlet_id), balances)):
        for balance in found:
            if balance.system_key in LEAK_KEYS:
                leaks.setdefault(balance.name, [ZERO, ZERO])[column] += balance.debit - balance.credit
    ranked = sorted((item for item in costs.items() if any(item[1])), key=lambda item: max(item[1]), reverse=True)[:TOP_COSTS]
    spending = sorted(((name, current) for name, (_, current) in costs.items() if current > ZERO), key=lambda item: item[1], reverse=True)
    composition = [Holding(name=name, amount=amount) for name, amount in spending[:TOP_SLICES]]
    if len(spending) > TOP_SLICES:
        composition.append(Holding(name=None, amount=sum((amount for _, amount in spending[TOP_SLICES:]), ZERO)))
    position = service.financial_position(db, on=on, outlet_id=outlet_id)
    return Dashboard(
        synced_at=db.execute(SYNCED).scalar_one(),
        months=months,
        cash_months=cash_months,
        last_month_to_date=_month(last_start, before),
        days=days,
        statement=current,
        leaks=[CostChange(name=name, last_month=last, this_month=now) for name, (last, now) in leaks.items() if last or now],
        fixed_assets=_fixed_assets(by_key),
        month_end=_month_end(db, on, current, outlet_id),
        costs=[CostChange(name=name, last_month=last, this_month=current) for name, (last, current) in ranked],
        composition=composition,
        cash_accounts=[Holding(name=balance.name, amount=balance.closing) for balance in accounts if balance.closing != ZERO],
        assets=[Holding(name=row.name, amount=row.amount) for row in position.assets.rows if row.amount != ZERO],
        total_assets=position.assets.total,
        liabilities=[Holding(name=row.name, amount=row.amount) for row in position.liabilities.rows if row.amount != ZERO],
        total_liabilities=position.liabilities.total,
    )
