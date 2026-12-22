"""Pajak penjualan (8.9): setoran ke daerah sebagai dokumen sumber (debit Hutang Pajak Penjualan, kredit kas), dan rekap per masa pajak.

Rekap dibaca dari buku besar: penjualan dan pajak yang dipungut dari jurnal harian kasir, setoran dari dokumen setoran per masa
pajaknya (bukan tanggal setornya). Tarif tidak disimpan di sini; sumbernya setelan pajak di kasir.
"""

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.core import clock, messages
from app.core.access.actor import Actor
from app.core.clock import today
from app.core.errors import BAD_REQUEST, NOT_FOUND, DomainError
from app.core.idempotency import remember, replay
from app.core.money import ZERO, money
from app.core.paging import next_token, position_after
from app.ledger.accounts import cash_accounts, system
from app.ledger.posting import PostingLine, PostingRequest, post, reverse
from app.sales_tax.schemas import PaymentCreate, PaymentOut, PaymentPage, TaxPeriod, TaxYear

SOURCE_TYPE = "tax_payment"
TAX_KEY = "tax_payable"
SALES_KEY = "sales_revenue"
SERVICE_KEY = "service_revenue"
HUNDRED = Decimal(100)
TIME_ZONE = text("SELECT time_zone FROM businesses WHERE id = mgmt_business()")
OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = mgmt_business() AND id = :outlet AND archived_at IS NULL")
LIST = text(
    "SELECT id, outlet_id, cash_account_id, paid_on, tax_period, amount, reference, voided_at FROM tax_payments WHERE business_id = mgmt_business() "
    "AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[]))) AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) "
    "AND (CAST(:after_on AS date) IS NULL OR (paid_on, id) < (CAST(:after_on AS date), CAST(:after_id AS uuid))) ORDER BY paid_on DESC, id DESC LIMIT :limit"
)
ROW = (
    "SELECT id, outlet_id, cash_account_id, paid_on, tax_period, amount, reference, voided_at FROM tax_payments WHERE business_id = mgmt_business() AND id = :id "
    "AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[])))"
)
GET = text(ROW)
LOCK = text(ROW + " FOR UPDATE")
INSERT = text(
    "INSERT INTO tax_payments (business_id, outlet_id, cash_account_id, created_by_account_id, paid_on, tax_period, amount, reference) "
    "VALUES (mgmt_business(), :outlet, :cash, :account, :paid_on, :tax_period, :amount, :reference) "
    "RETURNING id, outlet_id, cash_account_id, paid_on, tax_period, amount, reference, voided_at"
)
VOID = text(
    "UPDATE tax_payments SET voided_at = now(), voided_by_account_id = :account WHERE business_id = mgmt_business() AND id = :id "
    "RETURNING id, outlet_id, cash_account_id, paid_on, tax_period, amount, reference, voided_at"
)
# Mutasi per bulan untuk penjualan, biaya layanan, dan pajak yang dipungut; setoran dikeluarkan karena dihitung per masa pajaknya.
MONTHLY = text(
    "SELECT CAST(date_trunc('month', l.entry_date) AS date) AS period, l.account_id, sum(l.credit - l.debit) AS amount "
    "FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id "
    "WHERE l.business_id = mgmt_business() AND l.account_id = ANY(CAST(:accounts AS uuid[])) AND l.entry_date >= :start AND l.entry_date < :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR l.outlet_id = CAST(:outlet AS uuid)) AND e.source_type <> :payment_source "
    "GROUP BY 1, 2"
)
PAID = text(
    "SELECT tax_period, sum(amount) AS amount FROM tax_payments WHERE business_id = mgmt_business() AND voided_at IS NULL "
    "AND tax_period >= :start AND tax_period < :end AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) GROUP BY tax_period"
)
TAX_BALANCE = text(
    "SELECT coalesce(sum(credit - debit), 0) FROM journal_lines WHERE business_id = mgmt_business() AND account_id = :account "
    "AND entry_date < :end AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid))"
)


def _reach(actor: Actor) -> list[str]:
    return sorted(actor.outlet_ids)


def _out(row: Row[tuple[object, ...]]) -> PaymentOut:
    return PaymentOut(
        id=str(row.id),
        outlet_id=str(row.outlet_id),
        cash_account_id=str(row.cash_account_id),
        paid_on=row.paid_on,
        tax_period=row.tax_period,
        amount=row.amount,
        reference=row.reference,
        voided=row.voided_at is not None,
    )


def list_page(db: Session, actor: Actor, *, outlet_id: UUID | None, size: int, page_token: str | None) -> PaymentPage:
    scope = f"tax_payments:{actor.business_id}:{outlet_id or ''}:{','.join(_reach(actor))}"
    after = position_after(page_token, scope)
    if after is not None and len(after) != 2:
        raise DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")
    values = {
        "reach": _reach(actor),
        "outlet": outlet_id,
        "after_on": None if after is None else date.fromisoformat(after[0]),
        "after_id": None if after is None else after[1],
        "limit": size + 1,
    }
    rows = db.execute(LIST, values).all()
    shown = rows[:size]
    token = next_token(scope, [shown[-1].paid_on.isoformat(), str(shown[-1].id)]) if len(rows) > size else ""
    return PaymentPage(payments=[_out(row) for row in shown], next_page_token=token)


def create(db: Session, actor: Actor, body: PaymentCreate, key: str) -> PaymentOut:
    stored = replay(db, account_id=actor.account_id, key=key, scope="tax_payments:create", payload=body, answer=PaymentOut)
    if stored is not None:
        return stored
    outlet = str(body.outlet_id)
    if not actor.reaches_outlet(outlet) or db.execute(OUTLET_EXISTS, {"outlet": outlet}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "outlet_id")
    if str(body.cash_account_id) not in {account_id for account_id, _ in cash_accounts(db)}:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "FUND_ACCOUNT_UNKNOWN", "cash_account_id")
    tax_period = clock.month_start(body.tax_period)
    if tax_period > clock.month_start(today(db.execute(TIME_ZONE).scalar_one())):
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "tax_period")
    values = {
        "outlet": outlet,
        "cash": body.cash_account_id,
        "account": actor.account_id,
        "paid_on": body.paid_on,
        "tax_period": tax_period,
        "amount": body.amount,
        "reference": body.reference,
    }
    row = db.execute(INSERT, values).one()
    lines = (
        PostingLine(debit=body.amount, system_key=TAX_KEY, outlet_id=outlet),
        PostingLine(credit=body.amount, account_id=str(body.cash_account_id), outlet_id=outlet),
    )
    memo = f"Setoran pajak penjualan masa {tax_period:%m/%Y}"
    post(db, PostingRequest(SOURCE_TYPE, str(row.id), 1, body.paid_on, lines, outlet, memo, actor.account_id))
    result = _out(row)
    remember(db, key=key, result=result)
    db.commit()
    return result


def get(db: Session, actor: Actor, payment_id: UUID) -> PaymentOut:
    row = db.execute(GET, {"id": payment_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "TAX_PAYMENT_NOT_FOUND")
    return _out(row)


def void(db: Session, actor: Actor, payment_id: UUID) -> PaymentOut:
    current = db.execute(LOCK, {"id": payment_id, "reach": _reach(actor)}).first()
    if current is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "TAX_PAYMENT_NOT_FOUND")
    if current.voided_at is not None:
        return _out(current)
    row = db.execute(VOID, {"id": current.id, "account": actor.account_id}).one()
    reverse(db, source_type=SOURCE_TYPE, source_id=str(row.id), account_id=actor.account_id)
    db.commit()
    return _out(row)


def _projection(collected: Decimal, period: date, on: date) -> Decimal:
    """Perkiraan pajak sampai akhir masa dari rata-rata harian sampai hari ini."""
    days_in_month = monthrange(period.year, period.month)[1]
    return money(collected / on.day * days_in_month)


def tax_year(db: Session, *, year: int, outlet_id: str | None) -> TaxYear:
    on = today(db.execute(TIME_ZONE).scalar_one())
    start = date(year, 1, 1)
    end = date(year + 1, 1, 1)
    accounts = system(db, {TAX_KEY, SALES_KEY, SERVICE_KEY})
    key_of = {account_id: key for key, account_id in accounts.items()}
    amounts: dict[tuple[date, str], Decimal] = {}
    for row in db.execute(MONTHLY, {"accounts": list(accounts.values()), "start": start, "end": end, "outlet": outlet_id, "payment_source": SOURCE_TYPE}):
        amounts[(row.period, key_of[str(row.account_id)])] = row.amount
    paid = {row.tax_period: row.amount for row in db.execute(PAID, {"start": start, "end": end, "outlet": outlet_id})}
    this_month = clock.month_start(on)
    periods: list[TaxPeriod] = []
    for month in range(1, 13):
        period = date(year, month, 1)
        if period > this_month:
            break
        sales = amounts.get((period, SALES_KEY), ZERO)
        collected = amounts.get((period, TAX_KEY), ZERO)
        tax_paid = paid.get(period, ZERO)
        in_progress = period == this_month
        periods.append(
            TaxPeriod(
                tax_period=period,
                sales=sales,
                service_charges=amounts.get((period, SERVICE_KEY), ZERO),
                tax_collected=collected,
                effective_percent=None if sales == ZERO else money(collected * HUNDRED / sales),
                tax_paid=tax_paid,
                tax_unpaid=collected - tax_paid,
                in_progress=in_progress,
                projected_tax=_projection(collected, period, on) if in_progress else None,
            )
        )
    unpaid = db.execute(TAX_BALANCE, {"account": accounts[TAX_KEY], "end": on + timedelta(days=1), "outlet": outlet_id}).scalar_one()
    return TaxYear(year=year, periods=periods, unpaid_balance=unpaid)
