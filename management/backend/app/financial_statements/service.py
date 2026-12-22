"""Laporan keuangan dari buku besar; tidak menyimpan apa pun, semuanya dibaca dari jurnal yang sudah dibukukan.

Arus kas memakai metode langsung: setiap jurnal yang menyentuh akun kas dipecah menurut akun lawannya, sehingga cicilan pinjaman
terbagi menjadi pokok (pendanaan) dan bunga (operasional), dan jurnal manual setoran modal masuk pendanaan.
"""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.money import ZERO, money
from app.financial_statements.other_expense_details import other_expense_details
from app.financial_statements.schemas import (
    AccountAmount,
    CashFlow,
    EquityChanges,
    EquityRow,
    ExpenseRow,
    FinancialPosition,
    FlowGroup,
    FlowRow,
    FlowSection,
    OperatingExpenses,
    ProfitAndLoss,
    Section,
)
from app.ledger import queries
from app.ledger.chart import CASH_KEYS
from app.ledger.queries import Balance

OTHER_INCOME_KEYS = frozenset({"other_income"})
OTHER_EXPENSE_KEYS = frozenset({"interest_expense", "asset_disposal_loss"})
UNBILLED_KEY = "goods_received_unbilled"
CREDIT_NORMAL_KINDS = frozenset({"liability", "equity", "income"})
PROFIT_KINDS = frozenset({"income", "cogs", "expense"})
HUNDRED = Decimal(100)
# Jurnal yang seluruhnya satu bagian, apa pun akun lawannya (misalnya laba atau rugi pelepasan aset tetap tetap investasi).
SOURCE_SECTIONS: dict[str, FlowSection] = {"fixed_asset": "investing", "opening_balance": "opening"}
INVESTING_KEYS = frozenset({"fixed_assets", "accumulated_depreciation", "asset_disposal_loss"})
FINANCING_KEYS = frozenset({"loans"})
SECTION_ORDER: tuple[FlowSection, ...] = ("opening", "operating", "investing", "financing")
CASH_ACCOUNTS = text("SELECT id FROM ledger_accounts WHERE business_id = mgmt_business() AND (system_key = ANY(:keys) OR origin_type = 'cash_account') ORDER BY id")
CASH_BEFORE = text(
    "SELECT coalesce(sum(debit - credit), 0) FROM journal_lines WHERE business_id = mgmt_business() AND account_id = ANY(CAST(:accounts AS uuid[])) "
    "AND entry_date < :day AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid))"
)
# Arus kas per jurnal per akun lawan: baris bukan kas di jurnal yang menyentuh kas, bertanda kredit − debit (positif = uang masuk).
# Jurnal bernomor pasangan hanya dibaca dari pasangan yang berisi kas, supaya pasangan non-kas (HPP/Persediaan) tidak terhitung;
# pemindahan antar-akun kas tidak punya baris lawan, dan jurnal yang dibalik di periode yang sama dikeluarkan bersama balikannya.
# Biaya mengikuti panjang periode, bukan seluruh riwayat buku besar: jurnal kas periode dipatok dulu (MATERIALIZED),
# lalu baris tiap jurnal dibaca sendiri lewat LATERAL dan status pasangan berisi kas dihitung dari baris jurnal itu juga.
FLOWS = text(
    "WITH touched AS MATERIALIZED (SELECT DISTINCT k.entry_id FROM journal_lines k WHERE k.business_id = mgmt_business() "
    "AND k.account_id = ANY(CAST(:accounts AS uuid[])) AND k.entry_date >= :start AND k.entry_date < :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR k.outlet_id = CAST(:outlet AS uuid))) "
    "SELECT e.source_type, c.account_id, a.code, a.name, a.kind, a.system_key, "
    "coalesce(sum(c.flow) FILTER (WHERE c.flow > 0), 0) AS inflow, coalesce(-sum(c.flow) FILTER (WHERE c.flow < 0), 0) AS outflow "
    "FROM touched t CROSS JOIN LATERAL (SELECT x.account_id, sum(x.credit - x.debit) AS flow "
    "FROM (SELECT l.account_id, l.outlet_id, l.pair_number, l.credit, l.debit, "
    "bool_or(l.account_id = ANY(CAST(:accounts AS uuid[]))) OVER (PARTITION BY l.pair_number) AS cash_pair "
    "FROM journal_lines l WHERE l.entry_id = t.entry_id AND l.business_id = mgmt_business()) x "
    "WHERE NOT (x.account_id = ANY(CAST(:accounts AS uuid[]))) AND (CAST(:outlet AS uuid) IS NULL OR x.outlet_id = CAST(:outlet AS uuid)) "
    "AND (x.pair_number IS NULL OR x.cash_pair) "
    "GROUP BY x.account_id) c "
    "JOIN journal_entries e ON e.business_id = mgmt_business() AND e.id = t.entry_id "
    "JOIN ledger_accounts a ON a.business_id = mgmt_business() AND a.id = c.account_id "
    "WHERE c.flow <> 0 "
    "AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = e.id AND r.entry_date >= :start AND r.entry_date < :end) "
    "AND NOT EXISTS (SELECT 1 FROM journal_entries o WHERE o.id = e.reverses_entry_id AND o.entry_date >= :start AND o.entry_date < :end) "
    "GROUP BY e.source_type, c.account_id, a.code, a.name, a.kind, a.system_key"
)


def cash_account_ids(db: Session) -> list[str]:
    """Semua akun kas dan bank, termasuk yang sudah diarsipkan, supaya saldo lamanya tetap terhitung."""
    return [str(row.id) for row in db.execute(CASH_ACCOUNTS, {"keys": list(CASH_KEYS)})]


def _signed(balance: Balance, amount: Decimal) -> Decimal:
    return -amount if balance.kind in CREDIT_NORMAL_KINDS else amount


def _section(balances: list[Balance], amount_of: dict[str, Decimal]) -> Section:
    rows = [AccountAmount(account_id=balance.account_id, code=balance.code, name=balance.name, amount=amount_of[balance.account_id]) for balance in balances if amount_of[balance.account_id] != ZERO]
    return Section(rows=rows, total=sum((row.amount for row in rows), ZERO))


def profit_and_loss(db: Session, *, start: date, end: date, outlet_id: str | None) -> ProfitAndLoss:
    balances = [balance for balance in queries.balances(db, start=start, end=end, outlet_id=outlet_id) if balance.kind in PROFIT_KINDS]
    amount_of = {balance.account_id: _signed(balance, balance.debit - balance.credit) for balance in balances}

    def pick(kind: str, keys: frozenset[str], inside: bool) -> Section:
        chosen = [balance for balance in balances if balance.kind == kind and ((balance.system_key in keys) == inside)]
        return _section(chosen, amount_of)

    revenue = pick("income", OTHER_INCOME_KEYS, False)
    cost_of_sales = pick("cogs", frozenset(), False)
    operating_expenses = pick("expense", OTHER_EXPENSE_KEYS, False)
    other_income = pick("income", OTHER_INCOME_KEYS, True)
    other_expenses = pick("expense", OTHER_EXPENSE_KEYS, True)
    gross_profit = revenue.total - cost_of_sales.total
    operating_profit = gross_profit - operating_expenses.total
    return ProfitAndLoss(
        start=start,
        end=end,
        revenue=revenue,
        cost_of_sales=cost_of_sales,
        gross_profit=gross_profit,
        operating_expenses=operating_expenses,
        operating_profit=operating_profit,
        other_income=other_income,
        other_expenses=other_expenses,
        net_profit=operating_profit + other_income.total - other_expenses.total,
    )


def financial_position(db: Session, *, on: date, outlet_id: str | None) -> FinancialPosition:
    day_after = on + timedelta(days=1)
    balances = queries.balances(db, start=day_after, end=day_after, outlet_id=outlet_id)
    amount_of = {balance.account_id: _signed(balance, balance.opening) for balance in balances}

    def of_kind(kind: str) -> Section:
        return _section([balance for balance in balances if balance.kind == kind], amount_of)

    assets = of_kind("asset")
    liabilities = of_kind("liability")
    equity = of_kind("equity")
    # Laba kumulatif = kebalikan saldo debit seluruh akun laba rugi.
    accumulated_profit = -sum((balance.opening for balance in balances if balance.kind in PROFIT_KINDS), ZERO)
    total = liabilities.total + equity.total + accumulated_profit
    unbilled = sum((amount_of[balance.account_id] for balance in balances if balance.system_key == UNBILLED_KEY), ZERO)
    return FinancialPosition(
        on=on,
        assets=assets,
        liabilities=liabilities,
        equity=equity,
        accumulated_profit=accumulated_profit,
        total_equity=equity.total + accumulated_profit,
        total_liabilities_and_equity=total,
        goods_received_unbilled=unbilled,
        balanced=assets.total == total,
    )


def equity_changes(db: Session, *, start: date, end: date, outlet_id: str | None) -> EquityChanges:
    """Perubahan Modal: saldo awal, perubahan, dan saldo akhir tiap akun ekuitas, ditambah laba yang belum ditutup."""
    balances = queries.balances(db, start=start, end=end, outlet_id=outlet_id)
    rows = [
        EquityRow(account_id=balance.account_id, code=balance.code, name=balance.name, opening=-balance.opening, change=balance.credit - balance.debit, closing=-balance.closing)
        for balance in balances
        if balance.kind == "equity" and (balance.opening != ZERO or balance.debit != ZERO or balance.credit != ZERO)
    ]
    profit = [balance for balance in balances if balance.kind in PROFIT_KINDS]
    profit_opening = -sum((balance.opening for balance in profit), ZERO)
    net_profit = sum((balance.credit - balance.debit for balance in profit), ZERO)
    total_opening = sum((row.opening for row in rows), ZERO) + profit_opening
    total_change = sum((row.change for row in rows), ZERO) + net_profit
    return EquityChanges(
        start=start,
        end=end,
        rows=rows,
        profit_opening=profit_opening,
        net_profit=net_profit,
        profit_closing=profit_opening + net_profit,
        total_opening=total_opening,
        total_change=total_change,
        total_closing=total_opening + total_change,
    )


def _percent(part: Decimal, whole: Decimal) -> Decimal | None:
    return None if whole == ZERO else money(part * HUNDRED / whole)


def operating_expenses(db: Session, *, start: date, end: date, outlet_id: str | None) -> OperatingExpenses:
    """Beban operasional per akun (tanpa bunga dan rugi pelepasan aset) dibanding periode sebelumnya yang sama panjang."""
    previous_start = start - (end - start)
    current = queries.balances(db, start=start, end=end, outlet_id=outlet_id)
    previous = {balance.account_id: balance.debit - balance.credit for balance in queries.balances(db, start=previous_start, end=start, outlet_id=outlet_id)}
    sales = sum((balance.credit - balance.debit for balance in current if balance.kind == "income" and balance.system_key not in OTHER_INCOME_KEYS), ZERO)
    expenses = [balance for balance in current if balance.kind == "expense" and balance.system_key not in OTHER_EXPENSE_KEYS]
    total = sum((balance.debit - balance.credit for balance in expenses), ZERO)
    rows = [
        ExpenseRow(
            account_id=balance.account_id,
            code=balance.code,
            name=balance.name,
            amount=balance.debit - balance.credit,
            previous_amount=previous.get(balance.account_id, ZERO),
            share_percent=_percent(balance.debit - balance.credit, total),
            sales_percent=_percent(balance.debit - balance.credit, sales),
        )
        for balance in expenses
        if balance.debit != balance.credit or previous.get(balance.account_id, ZERO) != ZERO
    ]
    rows.sort(key=lambda row: (-row.amount, row.code))
    return OperatingExpenses(
        start=start,
        end=end,
        previous_start=previous_start,
        rows=rows,
        total=total,
        previous_total=sum((row.previous_amount for row in rows), ZERO),
        sales=sales,
        sales_percent=_percent(total, sales),
        other_details=other_expense_details(db, start=start, end=end, outlet_id=outlet_id),
    )


def _flow_section(source_type: str, kind: str, system_key: str | None) -> FlowSection:
    if source_type in SOURCE_SECTIONS:
        return SOURCE_SECTIONS[source_type]
    if system_key in INVESTING_KEYS:
        return "investing"
    if kind == "equity" or system_key in FINANCING_KEYS:
        return "financing"
    return "operating"


def cash_flow(db: Session, *, start: date, end: date, outlet_id: str | None) -> CashFlow:
    accounts = cash_account_ids(db)
    opening = db.execute(CASH_BEFORE, {"accounts": accounts, "day": start, "outlet": outlet_id}).scalar_one()
    closing = db.execute(CASH_BEFORE, {"accounts": accounts, "day": end, "outlet": outlet_id}).scalar_one()
    totals: dict[tuple[FlowSection, str], FlowRow] = {}
    for row in db.execute(FLOWS, {"accounts": accounts, "start": start, "end": end, "outlet": outlet_id}):
        key = (_flow_section(row.source_type, row.kind, row.system_key), str(row.account_id))
        found = totals.get(key)
        inflow = row.inflow + (ZERO if found is None else found.inflow)
        outflow = row.outflow + (ZERO if found is None else found.outflow)
        totals[key] = FlowRow(account_id=key[1], code=row.code, name=row.name, inflow=inflow, outflow=outflow, net=inflow - outflow)
    groups: list[FlowGroup] = []
    for section in SECTION_ORDER:
        rows = sorted((row for (row_section, _), row in totals.items() if row_section == section), key=lambda row: (row.code, row.account_id))
        if rows:
            groups.append(FlowGroup(section=section, rows=rows, net=sum((row.net for row in rows), ZERO)))
    return CashFlow(start=start, end=end, opening_cash=opening, groups=groups, net_change=closing - opening, closing_cash=closing)
