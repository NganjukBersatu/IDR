"""Pembayaran gaji bersih dari akun kas: debit Hutang Gaji, kredit akun kas. Iuran BPJS dan PPh 21 disetor terpisah oleh owner."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.core.idempotency import remember, replay
from app.core.money import Money
from app.ledger.accounts import cash_accounts
from app.ledger.posting import PostingLine, PostingRequest, post, reverse
from app.payroll import runs

SOURCE_TYPE = "payroll_payment"
# Gaji satu penyusunan tidak dicicil sebanyak ini; batas menjaga daftar tetap tanpa halaman.
MAX_PAYMENTS = 200
LIST = text("SELECT id, run_id, cash_account_id, paid_on, amount, voided_at FROM payroll_payments WHERE business_id = :business AND run_id = :run ORDER BY paid_on, id LIMIT :limit")
ACTIVE_COUNT = text("SELECT count(*) FROM payroll_payments WHERE business_id = :business AND run_id = :run AND voided_at IS NULL")
ONE = text("SELECT id, run_id, cash_account_id, paid_on, amount, voided_at FROM payroll_payments WHERE business_id = :business AND run_id = :run AND id = :id")
INSERT = text(
    "INSERT INTO payroll_payments (business_id, run_id, cash_account_id, created_by_account_id, paid_on, amount) "
    "VALUES (:business, :run, :cash_account, :account, :paid_on, :amount) RETURNING id, run_id, cash_account_id, paid_on, amount, voided_at"
)
VOID = text(
    "UPDATE payroll_payments SET voided_at = now(), voided_by_account_id = :account WHERE business_id = :business AND id = :id AND voided_at IS NULL "
    "RETURNING id, run_id, cash_account_id, paid_on, amount, voided_at"
)
ADD_PAID = text("UPDATE payroll_runs SET paid_amount = paid_amount + :amount, version = version + 1, updated_at = now() WHERE business_id = :business AND id = :id")


class PaymentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cash_account_id: UUID
    paid_on: date
    amount: Money

    @field_validator("amount")
    @classmethod
    def _positive(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("amount")
        return value


class PaymentOut(BaseModel):
    id: str
    run_id: str
    cash_account_id: str
    paid_on: date
    amount: Money
    voided: bool


class PaymentList(BaseModel):
    payments: list[PaymentOut]


def _out(row: Row[tuple[object, ...]]) -> PaymentOut:
    return PaymentOut(id=str(row.id), run_id=str(row.run_id), cash_account_id=str(row.cash_account_id), paid_on=row.paid_on, amount=row.amount, voided=row.voided_at is not None)


def list_for(db: Session, actor: Actor, run_id: UUID) -> PaymentList:
    run = runs.get(db, actor, run_id)
    rows = db.execute(LIST, {"business": actor.business_id, "run": run.id, "limit": MAX_PAYMENTS}).all()
    return PaymentList(payments=[_out(row) for row in rows])


def create(db: Session, actor: Actor, run_id: UUID, body: PaymentCreate, key: str) -> PaymentOut:
    stored = replay(db, account_id=actor.account_id, key=key, scope=f"payroll_payments:create:{run_id}", payload=body, answer=PaymentOut)
    if stored is not None:
        return stored
    run = runs.lock(db, actor, run_id)
    if run.status != "approved":
        raise DomainError(messages.PAYROLL_RUN_NOT_APPROVED, CONFLICT, "PAYROLL_RUN_NOT_APPROVED")
    if body.amount > run.total_net - run.paid_amount:
        raise DomainError(messages.PAYROLL_PAYMENT_EXCEEDS_REMAINING, CONFLICT, "PAYMENT_EXCEEDS_REMAINING", "amount")
    if db.execute(ACTIVE_COUNT, {"business": actor.business_id, "run": run.id}).scalar_one() >= MAX_PAYMENTS:
        raise DomainError(messages.PAYROLL_PAYMENT_LIMIT_REACHED, CONFLICT, "PAYMENT_LIMIT_REACHED")
    if str(body.cash_account_id) not in {account_id for account_id, _ in cash_accounts(db)}:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "FUND_ACCOUNT_UNKNOWN", "cash_account_id")
    values = {"business": actor.business_id, "run": run.id, "cash_account": body.cash_account_id, "account": actor.account_id, "paid_on": body.paid_on, "amount": body.amount}
    row = db.execute(INSERT, values).first()
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    outlet_id = str(run.outlet_id)
    request = PostingRequest(
        source_type=SOURCE_TYPE,
        source_id=str(row.id),
        revision=1,
        entry_date=body.paid_on,
        lines=(
            PostingLine(debit=body.amount, system_key="salary_payable", outlet_id=outlet_id),
            PostingLine(credit=body.amount, account_id=str(body.cash_account_id), outlet_id=outlet_id),
        ),
        outlet_id=outlet_id,
        memo=f"Pembayaran gaji {run.period_start:%d-%m-%Y} s.d. {run.period_end:%d-%m-%Y}",
        created_by_account_id=actor.account_id,
    )
    post(db, request)
    db.execute(ADD_PAID, {"business": actor.business_id, "id": run.id, "amount": body.amount})
    result = _out(row)
    remember(db, key=key, result=result)
    db.commit()
    return result


def void(db: Session, actor: Actor, run_id: UUID, payment_id: UUID) -> PaymentOut:
    """Membatalkan pembayaran yang keliru; jurnalnya dibalik dan sisa gaji yang belum dibayar kembali bertambah."""
    run = runs.lock(db, actor, run_id)
    current = db.execute(ONE, {"business": actor.business_id, "run": run.id, "id": payment_id}).first()
    if current is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "PAYMENT_NOT_FOUND")
    if current.voided_at is not None:
        return _out(current)
    row = db.execute(VOID, {"business": actor.business_id, "id": payment_id, "account": actor.account_id}).first()
    assert row is not None  # baris sudah dikunci lewat penyusunannya dan belum dibatalkan
    reverse(db, source_type=SOURCE_TYPE, source_id=str(payment_id), account_id=actor.account_id)
    db.execute(ADD_PAID, {"business": actor.business_id, "id": run.id, "amount": -row.amount})
    db.commit()
    return _out(row)
