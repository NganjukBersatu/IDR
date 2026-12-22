"""Proyeksi kas per minggu (8.10 butir 8): kas sekarang + perkiraan arus kas harian dari kasir − kewajiban yang sudah diketahui.

Perkiraan harian = rata-rata selisih kas dari jurnal harian kasir dan penerimaan lain selama 28 hari penuh terakhir; belanja harian
yang dibayar dari laci sudah ikut di dalamnya. Kewajiban bertanggal (tagihan, gaji yang disetujui, pinjaman yang jatuh tempo) masuk
minggu jatuh temponya, yang sudah lewat masuk minggu pertama. Kewajiban tanpa tanggal (tagihan tanpa jatuh tempo, pajak belum
disetor, pinjaman tanpa jatuh tempo) tidak ditebak tanggalnya dan ditampilkan terpisah.
"""

from datetime import date, timedelta
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.clock import today
from app.core.money import ZERO, Money, money
from app.financial_statements import service

SAMPLE_DAYS = 28
# Riwayat minimal supaya rata-rata harian tidak didominasi beberapa hari pertama.
MIN_HISTORY_DAYS = 14
MAX_WEEKS = 26
ESTIMATE_SOURCES = ["pos_daily", "other_receipt"]
BUSINESS = text("SELECT time_zone FROM businesses WHERE id = mgmt_business()")
FIRST_SALE_DAY = text("SELECT min(entry_date) FROM journal_entries WHERE business_id = mgmt_business() AND source_type = 'pos_daily'")
SAMPLE = text(
    "SELECT coalesce(sum(l.debit - l.credit), 0) FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id "
    "WHERE l.business_id = mgmt_business() AND l.account_id = ANY(CAST(:accounts AS uuid[])) AND l.entry_date >= :start AND l.entry_date < :end "
    "AND e.source_type = ANY(CAST(:sources AS text[])) AND (CAST(:outlet AS uuid) IS NULL OR l.outlet_id = CAST(:outlet AS uuid))"
)
# shortcut: tagihan dan gaji terbuka dicari dengan memindai dokumen yang belum lunas; tambahkan kolom status lunas berindeks bila daftar mendekati 300 ms.
OBLIGATIONS = text(
    "SELECT 'payable' AS kind, b.due_date AS due_on, b.amount - paid.total AS amount FROM payables b "
    "CROSS JOIN LATERAL (SELECT coalesce(sum(p.amount), 0) AS total FROM payable_payments p WHERE p.business_id = b.business_id AND p.payable_id = b.id "
    "AND p.voided_at IS NULL) paid WHERE b.business_id = mgmt_business() AND b.voided_at IS NULL AND paid.total < b.amount "
    "AND (CAST(:outlet AS uuid) IS NULL OR b.outlet_id = CAST(:outlet AS uuid)) "
    "UNION ALL SELECT 'payroll', r.period_end, r.total_net - r.paid_amount FROM payroll_runs r WHERE r.business_id = mgmt_business() "
    "AND r.status = 'approved' AND r.paid_amount < r.total_net AND (CAST(:outlet AS uuid) IS NULL OR r.outlet_id = CAST(:outlet AS uuid)) "
    "UNION ALL SELECT 'loan', n.due_on, n.principal - n.paid_principal FROM loans n WHERE n.business_id = mgmt_business() AND n.voided_at IS NULL "
    "AND n.paid_principal < n.principal AND (CAST(:outlet AS uuid) IS NULL OR n.outlet_id = CAST(:outlet AS uuid))"
)
TAX_UNPAID = text(
    "SELECT coalesce(sum(l.credit - l.debit), 0) FROM journal_lines l JOIN ledger_accounts a ON a.id = l.account_id "
    "WHERE l.business_id = mgmt_business() AND a.business_id = mgmt_business() AND a.system_key = 'tax_payable' AND l.entry_date < :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR l.outlet_id = CAST(:outlet AS uuid))"
)


class ProjectionWeek(BaseModel):
    start: date
    end: date
    opening_cash: Money
    estimated_net_inflow: Money
    known_obligations: Money
    closing_cash: Money


class UndatedObligations(BaseModel):
    payables: Money
    loans: Money
    sales_tax: Money
    total: Money


class CashProjection(BaseModel):
    on: date
    cash: Money
    # Kosong bila riwayat kasir belum cukup; days_needed menyebut berapa hari lagi.
    daily_estimate: Money | None
    days_needed: int
    weeks: list[ProjectionWeek]
    undated_obligations: UndatedObligations
    # Minggu pertama yang saldo akhirnya diperkirakan negatif, dan kekurangannya.
    first_shortfall_week: date | None
    first_shortfall_amount: Money | None


def _daily_estimate(db: Session, *, on: date, accounts: list[str], outlet_id: str | None) -> tuple[Decimal | None, int]:
    first_sale: date | None = db.execute(FIRST_SALE_DAY).scalar()
    history = 0 if first_sale is None else (on - first_sale).days
    if history < MIN_HISTORY_DAYS:
        return None, MIN_HISTORY_DAYS - history
    days = min(history, SAMPLE_DAYS)
    values = {"accounts": accounts, "start": on - timedelta(days=days), "end": on, "sources": ESTIMATE_SOURCES, "outlet": outlet_id}
    return money(db.execute(SAMPLE, values).scalar_one() / days), 0


def cash_projection(db: Session, *, weeks: int, outlet_id: str | None) -> CashProjection:
    on = today(db.execute(BUSINESS).scalar_one())
    tomorrow = on + timedelta(days=1)
    accounts = service.cash_account_ids(db)
    cash = db.execute(service.CASH_BEFORE, {"accounts": accounts, "day": tomorrow, "outlet": outlet_id}).scalar_one()
    daily, days_needed = _daily_estimate(db, on=on, accounts=accounts, outlet_id=outlet_id)
    horizon = min(max(weeks, 1), MAX_WEEKS)
    dated = [ZERO] * horizon
    undated = {"payable": ZERO, "loan": ZERO}
    for row in db.execute(OBLIGATIONS, {"outlet": outlet_id}):
        if row.due_on is None:
            undated[row.kind] += row.amount
            continue
        week = max((row.due_on - on).days, 0) // 7
        if week < horizon:
            dated[week] += row.amount
    tax = db.execute(TAX_UNPAID, {"end": tomorrow, "outlet": outlet_id}).scalar_one()
    projected: list[ProjectionWeek] = []
    opening = cash
    shortfall_week: date | None = None
    shortfall_amount: Decimal | None = None
    for index in range(horizon):
        start = on + timedelta(days=7 * index)
        inflow = ZERO if daily is None else daily * 7
        closing = opening + inflow - dated[index]
        projected.append(ProjectionWeek(start=start, end=start + timedelta(days=7), opening_cash=opening, estimated_net_inflow=inflow, known_obligations=dated[index], closing_cash=closing))
        if closing < ZERO and shortfall_week is None:
            shortfall_week = start
            shortfall_amount = -closing
        opening = closing
    undated_total = undated["payable"] + undated["loan"] + tax
    return CashProjection(
        on=on,
        cash=cash,
        daily_estimate=daily,
        days_needed=days_needed,
        weeks=projected,
        undated_obligations=UndatedObligations(payables=undated["payable"], loans=undated["loan"], sales_tax=tax, total=undated_total),
        first_shortfall_week=shortfall_week,
        first_shortfall_amount=shortfall_amount,
    )
