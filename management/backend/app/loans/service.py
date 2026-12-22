"""Pinjaman dan cicilannya: menerima pinjaman (debit kas, kredit Pinjaman), cicilan (debit Pinjaman untuk pokok dan Beban Bunga
untuk bunga, kredit kas). Salah catat dibatalkan lalu dicatat ulang; pinjaman yang sudah dicicil dibatalkan setelah cicilannya.
"""

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.core.idempotency import remember, replay
from app.core.money import ZERO
from app.core.paging import next_token, position_after
from app.core.versioning import etag
from app.ledger.accounts import cash_accounts
from app.ledger.posting import PostingLine, PostingRequest, post, reverse
from app.loans.schemas import LoanCreate, LoanOut, LoanPage, LoanPaymentCreate, LoanPaymentList, LoanPaymentOut

LOAN_SOURCE = "loan"
PAYMENT_SOURCE = "loan_payment"
LOAN_KEY = "loans"
INTEREST_KEY = "interest_expense"
# Cicilan satu pinjaman tidak akan sebanyak ini; batas menjaga daftar tetap tanpa halaman.
MAX_PAYMENTS = 400
OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = :business AND id = :outlet AND archived_at IS NULL")
LIST = text(
    "SELECT id, outlet_id, lender, principal, paid_principal, received_on, due_on, in_opening_balance, cash_account_id, description, voided_at, version "
    "FROM loans WHERE business_id = :business AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[]))) "
    "AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) "
    "AND (:include_voided OR voided_at IS NULL) "
    "AND (CAST(:after_on AS date) IS NULL OR (received_on, id) < (CAST(:after_on AS date), CAST(:after_id AS uuid))) "
    "ORDER BY received_on DESC, id DESC LIMIT :limit"
)
ONE = text(
    "SELECT id, outlet_id, lender, principal, paid_principal, received_on, due_on, in_opening_balance, cash_account_id, description, voided_at, version "
    "FROM loans WHERE business_id = :business AND id = :id AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[])))"
)
LOCK = text(
    "SELECT id, outlet_id, lender, principal, paid_principal, received_on, due_on, in_opening_balance, cash_account_id, description, voided_at, version "
    "FROM loans WHERE business_id = :business AND id = :id AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[]))) FOR UPDATE"
)
INSERT = text(
    "INSERT INTO loans (business_id, outlet_id, cash_account_id, created_by_account_id, received_on, due_on, principal, in_opening_balance, lender, description) "
    "VALUES (:business, :outlet, :cash, :account, :received_on, :due_on, :principal, :in_opening_balance, :lender, :description) "
    "RETURNING id, outlet_id, lender, principal, paid_principal, received_on, due_on, in_opening_balance, cash_account_id, description, voided_at, version"
)
VOID = text(
    "UPDATE loans SET voided_at = now(), voided_by_account_id = :account, version = version + 1, updated_at = now() WHERE business_id = :business AND id = :id "
    "RETURNING id, outlet_id, lender, principal, paid_principal, received_on, due_on, in_opening_balance, cash_account_id, description, voided_at, version"
)
ADD_PAID = text("UPDATE loans SET paid_principal = paid_principal + :principal, version = version + 1, updated_at = now() WHERE business_id = :business AND id = :id")
ACTIVE_PAYMENTS = text("SELECT count(*) FROM loan_payments WHERE business_id = :business AND loan_id = :loan AND voided_at IS NULL")
PAYMENTS = text("SELECT id, loan_id, cash_account_id, paid_on, principal, interest, voided_at FROM loan_payments WHERE business_id = :business AND loan_id = :loan ORDER BY paid_on, id LIMIT :limit")
PAYMENT = text("SELECT id, loan_id, cash_account_id, paid_on, principal, interest, voided_at FROM loan_payments WHERE business_id = :business AND loan_id = :loan AND id = :id")
INSERT_PAYMENT = text(
    "INSERT INTO loan_payments (business_id, loan_id, cash_account_id, created_by_account_id, paid_on, principal, interest) "
    "VALUES (:business, :loan, :cash, :account, :paid_on, :principal, :interest) RETURNING id, loan_id, cash_account_id, paid_on, principal, interest, voided_at"
)
VOID_PAYMENT = text(
    "UPDATE loan_payments SET voided_at = now(), voided_by_account_id = :account WHERE business_id = :business AND id = :id AND voided_at IS NULL "
    "RETURNING id, loan_id, cash_account_id, paid_on, principal, interest, voided_at"
)


def _reach(actor: Actor) -> list[str]:
    return sorted(actor.outlet_ids)


def _out(row: Row[tuple[object, ...]]) -> LoanOut:
    return LoanOut(
        id=str(row.id),
        outlet_id=str(row.outlet_id),
        lender=row.lender,
        principal=row.principal,
        paid_principal=row.paid_principal,
        remaining=row.principal - row.paid_principal,
        received_on=row.received_on,
        due_on=row.due_on,
        in_opening_balance=row.in_opening_balance,
        cash_account_id=None if row.cash_account_id is None else str(row.cash_account_id),
        description=row.description,
        voided=row.voided_at is not None,
        etag=etag(row.version),
    )


def _payment_out(row: Row[tuple[object, ...]]) -> LoanPaymentOut:
    return LoanPaymentOut(
        id=str(row.id),
        loan_id=str(row.loan_id),
        cash_account_id=str(row.cash_account_id),
        paid_on=row.paid_on,
        principal=row.principal,
        interest=row.interest,
        voided=row.voided_at is not None,
    )


def _check_cash(db: Session, cash_account_id: UUID) -> None:
    if str(cash_account_id) not in {account_id for account_id, _ in cash_accounts(db)}:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "FUND_ACCOUNT_UNKNOWN", "cash_account_id")


def list_page(db: Session, actor: Actor, *, outlet_id: UUID | None, include_voided: bool, size: int, page_token: str | None) -> LoanPage:
    scope = f"loans:{actor.business_id}:{outlet_id or ''}:{include_voided}:{','.join(_reach(actor))}"
    after = position_after(page_token, scope)
    if after is not None and len(after) != 2:
        raise DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")
    values = {
        "business": actor.business_id,
        "reach": _reach(actor),
        "outlet": outlet_id,
        "include_voided": include_voided,
        "after_on": None if after is None else date.fromisoformat(after[0]),
        "after_id": None if after is None else after[1],
        "limit": size + 1,
    }
    rows = db.execute(LIST, values).all()
    shown = rows[:size]
    token = next_token(scope, [shown[-1].received_on.isoformat(), str(shown[-1].id)]) if len(rows) > size else ""
    return LoanPage(loans=[_out(row) for row in shown], next_page_token=token)


def get(db: Session, actor: Actor, loan_id: UUID) -> LoanOut:
    row = db.execute(ONE, {"business": actor.business_id, "id": loan_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "LOAN_NOT_FOUND")
    return _out(row)


def _lock(db: Session, actor: Actor, loan_id: UUID) -> Row[tuple[object, ...]]:
    row = db.execute(LOCK, {"business": actor.business_id, "id": loan_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "LOAN_NOT_FOUND")
    return row


def create(db: Session, actor: Actor, body: LoanCreate, key: str) -> LoanOut:
    stored = replay(db, account_id=actor.account_id, key=key, scope="loans:create", payload=body, answer=LoanOut)
    if stored is not None:
        return stored
    outlet = str(body.outlet_id)
    if not actor.reaches_outlet(outlet) or db.execute(OUTLET_EXISTS, {"business": actor.business_id, "outlet": outlet}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "outlet_id")
    if body.cash_account_id is not None:
        _check_cash(db, body.cash_account_id)
    values = {
        "business": actor.business_id,
        "outlet": outlet,
        "cash": body.cash_account_id,
        "account": actor.account_id,
        "received_on": body.received_on,
        "due_on": body.due_on,
        "principal": body.principal,
        "in_opening_balance": body.cash_account_id is None,
        "lender": body.lender,
        "description": body.description,
    }
    if body.replaces_id is not None:
        _cancel(db, actor, body.replaces_id)
    row = db.execute(INSERT, values).first()
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    if body.cash_account_id is not None:
        lines = (
            PostingLine(debit=body.principal, account_id=str(body.cash_account_id), outlet_id=outlet),
            PostingLine(credit=body.principal, system_key=LOAN_KEY, outlet_id=outlet),
        )
        memo = f"Pinjaman dari {body.lender}"
        request = PostingRequest(LOAN_SOURCE, str(row.id), 1, body.received_on, lines, outlet, memo, actor.account_id)
        post(db, request)
    result = _out(row)
    remember(db, key=key, result=result)
    db.commit()
    return result


def _cancel(db: Session, actor: Actor, loan_id: UUID) -> LoanOut:
    current = _lock(db, actor, loan_id)
    if current.voided_at is not None:
        return _out(current)
    if db.execute(ACTIVE_PAYMENTS, {"business": actor.business_id, "loan": current.id}).scalar_one() > 0:
        raise DomainError(messages.LOAN_HAS_PAYMENTS, CONFLICT, "LOAN_HAS_PAYMENTS")
    row = db.execute(VOID, {"business": actor.business_id, "id": current.id, "account": actor.account_id}).first()
    assert row is not None  # baris sudah dikunci dan belum dibatalkan
    reverse(db, source_type=LOAN_SOURCE, source_id=str(current.id), account_id=actor.account_id)
    return _out(row)


def void(db: Session, actor: Actor, loan_id: UUID) -> LoanOut:
    result = _cancel(db, actor, loan_id)
    db.commit()
    return result


def payments(db: Session, actor: Actor, loan_id: UUID) -> LoanPaymentList:
    loan = get(db, actor, loan_id)
    rows = db.execute(PAYMENTS, {"business": actor.business_id, "loan": loan.id, "limit": MAX_PAYMENTS}).all()
    return LoanPaymentList(payments=[_payment_out(row) for row in rows])


def pay(db: Session, actor: Actor, loan_id: UUID, body: LoanPaymentCreate, key: str) -> LoanPaymentOut:
    stored = replay(db, account_id=actor.account_id, key=key, scope=f"loan_payments:create:{loan_id}", payload=body, answer=LoanPaymentOut)
    if stored is not None:
        return stored
    loan = _lock(db, actor, loan_id)
    if loan.voided_at is not None:
        raise DomainError(messages.LOAN_VOIDED, CONFLICT, "LOAN_VOIDED")
    if body.principal > loan.principal - loan.paid_principal:
        raise DomainError(messages.LOAN_PAYMENT_EXCEEDS_REMAINING, CONFLICT, "PAYMENT_EXCEEDS_REMAINING", "principal")
    if db.execute(ACTIVE_PAYMENTS, {"business": actor.business_id, "loan": loan.id}).scalar_one() >= MAX_PAYMENTS:
        raise DomainError(messages.LOAN_PAYMENT_LIMIT_REACHED, CONFLICT, "PAYMENT_LIMIT_REACHED")
    _check_cash(db, body.cash_account_id)
    values = {
        "business": actor.business_id,
        "loan": loan.id,
        "cash": body.cash_account_id,
        "account": actor.account_id,
        "paid_on": body.paid_on,
        "principal": body.principal,
        "interest": body.interest,
    }
    row = db.execute(INSERT_PAYMENT, values).first()
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    outlet = str(loan.outlet_id)
    debits = [PostingLine(debit=amount, system_key=system_key, outlet_id=outlet) for system_key, amount in ((LOAN_KEY, body.principal), (INTEREST_KEY, body.interest)) if amount > ZERO]
    lines = (*debits, PostingLine(credit=body.principal + body.interest, account_id=str(body.cash_account_id), outlet_id=outlet))
    post(db, PostingRequest(PAYMENT_SOURCE, str(row.id), 1, body.paid_on, lines, outlet, f"Cicilan pinjaman {loan.lender}", actor.account_id))
    if body.principal > ZERO:
        db.execute(ADD_PAID, {"business": actor.business_id, "id": loan.id, "principal": body.principal})
    result = _payment_out(row)
    remember(db, key=key, result=result)
    db.commit()
    return result


def void_payment(db: Session, actor: Actor, loan_id: UUID, payment_id: UUID) -> LoanPaymentOut:
    loan = _lock(db, actor, loan_id)
    current = db.execute(PAYMENT, {"business": actor.business_id, "loan": loan.id, "id": payment_id}).first()
    if current is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "PAYMENT_NOT_FOUND")
    if current.voided_at is not None:
        return _payment_out(current)
    row = db.execute(VOID_PAYMENT, {"business": actor.business_id, "id": payment_id, "account": actor.account_id}).first()
    assert row is not None  # baris sudah dikunci lewat pinjamannya dan belum dibatalkan
    reverse(db, source_type=PAYMENT_SOURCE, source_id=str(payment_id), account_id=actor.account_id)
    principal: Decimal = row.principal
    if principal > ZERO:
        db.execute(ADD_PAID, {"business": actor.business_id, "id": loan.id, "principal": -principal})
    db.commit()
    return _payment_out(row)
