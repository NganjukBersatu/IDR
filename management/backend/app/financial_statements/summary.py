"""Ringkasan Usaha: angka utama untuk owner dari buku besar, dihitung saat dibaca tanpa isian tambahan.

Perkiraan balik modal = investasi yang belum kembali (investasi dikurangi arus kas operasi sejak awal buku) dibagi rata-rata arus kas
operasi bulanan dari paling banyak 3 bulan penuh terakhir; bila belum ada bulan penuh atau rata-ratanya tidak positif, nilainya kosong.
"""

from datetime import date, timedelta

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import clock
from app.core.clock import today
from app.core.money import ZERO, Money, money
from app.financial_statements import service
from app.ledger import queries

AVERAGE_MONTHS = 3
CAPITAL_KEYS = frozenset({"owner_capital"})
LOAN_KEYS = frozenset({"loans"})
CAPEX_KEYS = frozenset({"fixed_assets"})
TAX_KEYS = frozenset({"tax_payable"})
UNBILLED_KEYS = frozenset({"goods_received_unbilled"})
PRE_OPERATING_KINDS = frozenset({"cogs", "expense"})
BUSINESS = text("SELECT time_zone, books_start_on FROM businesses WHERE id = mgmt_business()")
FIRST_ENTRY = text("SELECT min(entry_date) FROM journal_entries WHERE business_id = mgmt_business()")


class BusinessSummary(BaseModel):
    on: date
    # Modal disetor dan pinjaman yang masih berjalan.
    paid_in_capital: Money
    loans: Money
    total_investment: Money
    # Harga perolehan aset tetap yang masih tercatat.
    capital_expenditure: Money
    # Beban yang dicatat sebelum hari pertama data kasir; nol bila usaha tidak memakai kasir.
    pre_operating_costs: Money
    # Saldo semua akun kas dan bank.
    cash: Money
    net_profit_this_month: Money
    # Jumlah bulan penuh yang dipakai untuk rata-rata (0 sampai 3).
    average_months: int
    average_operating_cash_flow: Money | None
    unrecovered_investment: Money
    # Perkiraan bulan sampai investasi kembali; kosong bila belum bisa dihitung.
    payback_months: Money | None
    # Pajak penjualan yang sudah dipungut tetapi belum disetor.
    tax_reserve: Money
    # Barang yang sudah diterima tetapi tagihannya belum dicatat.
    goods_received_unbilled: Money


def _operating(db: Session, *, start: date, end: date, outlet_id: str | None) -> Money:
    flow = service.cash_flow(db, start=start, end=end, outlet_id=outlet_id)
    return sum((group.net for group in flow.groups if group.section == "operating"), ZERO)


def _first_full_month(first_day: date) -> date:
    month = clock.month_start(first_day)
    return month if month == first_day else clock.add_months(month, 1)


def business_summary(db: Session, *, outlet_id: str | None) -> BusinessSummary:
    business = db.execute(BUSINESS).one()
    on = today(business.time_zone)
    tomorrow = on + timedelta(days=1)
    balances = queries.balances(db, start=tomorrow, end=tomorrow, outlet_id=outlet_id)
    cash_ids = set(service.cash_account_ids(db))

    def credit_balance(keys: frozenset[str]) -> Money:
        return -sum((balance.opening for balance in balances if balance.system_key in keys), ZERO)

    capital = credit_balance(CAPITAL_KEYS)
    loans = credit_balance(LOAN_KEYS)
    investment = capital + loans
    pre_operating = ZERO
    if business.books_start_on is not None:
        before = queries.balances(db, start=business.books_start_on, end=business.books_start_on, outlet_id=outlet_id)
        pre_operating = sum((balance.opening for balance in before if balance.kind in PRE_OPERATING_KINDS), ZERO)
    first_entry: date | None = db.execute(FIRST_ENTRY).scalar()
    this_month = clock.month_start(on)
    average: Money | None = None
    months = 0
    unrecovered = investment
    if first_entry is not None:
        # shortcut: arus kas operasi sejak awal buku dibaca dari jurnal setiap kali; ganti ringkasan bulanan bila pembacaan mendekati 300 ms.
        unrecovered = investment - _operating(db, start=first_entry, end=tomorrow, outlet_id=outlet_id)
        average_start = max(clock.add_months(this_month, -AVERAGE_MONTHS), _first_full_month(first_entry))
        months = max(clock.months_between(average_start, this_month), 0)
        if months > 0:
            average = money(_operating(db, start=average_start, end=this_month, outlet_id=outlet_id) / months)
    payback = money(max(unrecovered, ZERO) / average) if average is not None and average > ZERO else None
    return BusinessSummary(
        on=on,
        paid_in_capital=capital,
        loans=loans,
        total_investment=investment,
        capital_expenditure=-credit_balance(CAPEX_KEYS),
        pre_operating_costs=pre_operating,
        cash=sum((balance.opening for balance in balances if balance.account_id in cash_ids), ZERO),
        net_profit_this_month=service.profit_and_loss(db, start=this_month, end=tomorrow, outlet_id=outlet_id).net_profit,
        average_months=months,
        average_operating_cash_flow=average,
        unrecovered_investment=max(unrecovered, ZERO),
        payback_months=payback,
        tax_reserve=credit_balance(TAX_KEYS),
        goods_received_unbilled=credit_balance(UNBILLED_KEYS),
    )
