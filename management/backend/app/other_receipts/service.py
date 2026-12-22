"""Penerimaan lain: satu formulir singkat, satu jurnal (debit akun kas, kredit akun pendapatan); salah catat dibatalkan lalu dicatat ulang."""

from datetime import date
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, NOT_FOUND, DomainError
from app.core.idempotency import remember, replay
from app.core.paging import next_token, position_after
from app.core.text_policy import folded
from app.ledger.accounts import cash_accounts
from app.ledger.posting import PostingLine, PostingRequest, post, reverse
from app.other_receipts.schemas import AccountChoice, FormChoices, ReceiptCreate, ReceiptOut, ReceiptPage, Suggestion

SOURCE_TYPE = "other_receipt"
# Pendapatan penjualan dan service berasal dari kasir lewat posting harian, jadi tidak ditawarkan di sini.
POS_INCOME_KEYS = ["sales_revenue", "service_revenue"]
OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = :business AND id = :outlet AND archived_at IS NULL")
INCOME_ACCOUNTS = text(
    "SELECT id, name FROM ledger_accounts WHERE business_id = :business AND kind = 'income' AND archived_at IS NULL "
    "AND (system_key IS NULL OR system_key <> ALL(CAST(:pos_keys AS text[]))) ORDER BY code, id LIMIT 200"
)
LIST = text(
    "SELECT id, outlet_id, cash_account_id, income_account_id, received_on, amount, description, voided_at FROM other_receipts "
    "WHERE business_id = :business AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[]))) "
    "AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) AND (:include_voided OR voided_at IS NULL) "
    "AND (CAST(:after_on AS date) IS NULL OR (received_on, id) < (CAST(:after_on AS date), CAST(:after_id AS uuid))) "
    "ORDER BY received_on DESC, id DESC LIMIT :limit"
)
ROW = (
    "SELECT id, outlet_id, cash_account_id, income_account_id, received_on, amount, description, voided_at FROM other_receipts "
    "WHERE business_id = :business AND id = :id AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[])))"
)
GET = text(ROW)
LOCK = text(ROW + " FOR UPDATE")
SUGGEST = text(
    "SELECT r.income_account_id FROM other_receipts r JOIN ledger_accounts a ON a.business_id = r.business_id AND a.id = r.income_account_id "
    "WHERE r.business_id = :business AND r.description_folded = :folded AND r.voided_at IS NULL AND a.archived_at IS NULL "
    "ORDER BY r.received_on DESC, r.id DESC LIMIT 1"
)
INSERT = text(
    "INSERT INTO other_receipts (business_id, outlet_id, cash_account_id, income_account_id, created_by_account_id, received_on, amount, description, description_folded) "
    "VALUES (:business, :outlet, :cash, :income, :account, :received_on, :amount, :description, :folded) "
    "RETURNING id, outlet_id, cash_account_id, income_account_id, received_on, amount, description, voided_at"
)
VOID = text(
    "UPDATE other_receipts SET voided_at = now(), voided_by_account_id = :account WHERE business_id = :business AND id = :id "
    "RETURNING id, outlet_id, cash_account_id, income_account_id, received_on, amount, description, voided_at"
)


def _reach(actor: Actor) -> list[str]:
    return sorted(actor.outlet_ids)


def _out(row: Row[tuple[object, ...]]) -> ReceiptOut:
    return ReceiptOut(
        id=str(row.id),
        outlet_id=str(row.outlet_id),
        cash_account_id=str(row.cash_account_id),
        income_account_id=str(row.income_account_id),
        received_on=row.received_on,
        amount=row.amount,
        description=row.description,
        voided=row.voided_at is not None,
    )


def _income_accounts(db: Session, actor: Actor) -> list[AccountChoice]:
    rows = db.execute(INCOME_ACCOUNTS, {"business": actor.business_id, "pos_keys": POS_INCOME_KEYS}).all()
    return [AccountChoice(id=str(row.id), name=row.name) for row in rows]


def choices(db: Session, actor: Actor) -> FormChoices:
    cash = [AccountChoice(id=account_id, name=name) for account_id, name in cash_accounts(db)]
    return FormChoices(cash_accounts=cash, income_accounts=_income_accounts(db, actor))


def suggestion(db: Session, actor: Actor, description: str) -> Suggestion:
    found = db.execute(SUGGEST, {"business": actor.business_id, "folded": folded(description)}).scalar()
    return Suggestion(income_account_id=None if found is None else str(found))


def list_page(db: Session, actor: Actor, *, outlet_id: UUID | None, include_voided: bool, size: int, page_token: str | None) -> ReceiptPage:
    scope = f"other_receipts:{actor.business_id}:{outlet_id or ''}:{include_voided}:{','.join(_reach(actor))}"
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
    return ReceiptPage(receipts=[_out(row) for row in shown], next_page_token=token)


def create(db: Session, actor: Actor, body: ReceiptCreate, key: str) -> ReceiptOut:
    stored = replay(db, account_id=actor.account_id, key=key, scope="other_receipts:create", payload=body, answer=ReceiptOut)
    if stored is not None:
        return stored
    outlet = str(body.outlet_id)
    if not actor.reaches_outlet(outlet) or db.execute(OUTLET_EXISTS, {"business": actor.business_id, "outlet": outlet}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "outlet_id")
    if str(body.cash_account_id) not in {account_id for account_id, _ in cash_accounts(db)}:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "FUND_ACCOUNT_UNKNOWN", "cash_account_id")
    if str(body.income_account_id) not in {choice.id for choice in _income_accounts(db, actor)}:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "INCOME_ACCOUNT_UNKNOWN", "income_account_id")
    values = {
        "business": actor.business_id,
        "outlet": outlet,
        "cash": body.cash_account_id,
        "income": body.income_account_id,
        "account": actor.account_id,
        "received_on": body.received_on,
        "amount": body.amount,
        "description": body.description,
        "folded": folded(body.description),
    }
    if body.replaces_id is not None:
        _cancel(db, actor, body.replaces_id)
    row = db.execute(INSERT, values).first()
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    request = PostingRequest(
        source_type=SOURCE_TYPE,
        source_id=str(row.id),
        revision=1,
        entry_date=body.received_on,
        lines=(
            PostingLine(debit=body.amount, account_id=str(body.cash_account_id), outlet_id=outlet),
            PostingLine(credit=body.amount, account_id=str(body.income_account_id), outlet_id=outlet),
        ),
        outlet_id=outlet,
        memo=body.description,
        created_by_account_id=actor.account_id,
    )
    post(db, request)
    result = _out(row)
    remember(db, key=key, result=result)
    db.commit()
    return result


def get(db: Session, actor: Actor, receipt_id: UUID) -> ReceiptOut:
    row = db.execute(GET, {"business": actor.business_id, "id": receipt_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "OTHER_RECEIPT_NOT_FOUND")
    return _out(row)


def _cancel(db: Session, actor: Actor, receipt_id: UUID) -> ReceiptOut:
    current = db.execute(LOCK, {"business": actor.business_id, "id": receipt_id, "reach": _reach(actor)}).first()
    if current is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "OTHER_RECEIPT_NOT_FOUND")
    if current.voided_at is not None:
        return _out(current)
    row = db.execute(VOID, {"business": actor.business_id, "id": receipt_id, "account": actor.account_id}).first()
    assert row is not None  # baris sudah dikunci dan belum dibatalkan
    reverse(db, source_type=SOURCE_TYPE, source_id=str(receipt_id), account_id=actor.account_id)
    return _out(row)


def void(db: Session, actor: Actor, receipt_id: UUID) -> ReceiptOut:
    """Membatalkan penerimaan yang salah catat; jurnalnya dibalik. Pembatalan yang diulang mengembalikan keadaan yang sama."""
    result = _cancel(db, actor, receipt_id)
    db.commit()
    return result
