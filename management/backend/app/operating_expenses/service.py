"""Pengeluaran operasional: satu formulir singkat, satu jurnal (debit akun kategori, kredit akun kas); salah catat dibatalkan lalu dicatat ulang."""

from datetime import date
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, NOT_FOUND, DomainError
from app.core.idempotency import remember, replay
from app.core.paging import next_token, position_after
from app.ledger.accounts import cash_accounts
from app.ledger.posting import PostingLine, PostingRequest, post, reverse
from app.operating_expenses.schemas import Choice, ExpenseCreate, ExpenseOut, ExpensePage, FormChoices

SOURCE_TYPE = "operating_expense"
UNCATEGORIZED_KEY = "other_operating_expense"
OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = :business AND id = :outlet AND archived_at IS NULL")
CATEGORIES = text("SELECT id, name FROM expense_categories WHERE business_id = :business AND archived_at IS NULL ORDER BY name_folded, id LIMIT 200")
CATEGORY_ACCOUNT = text("SELECT ledger_account_id FROM expense_categories WHERE business_id = :business AND id = :id AND archived_at IS NULL")
LIST = text(
    "SELECT id, outlet_id, cash_account_id, category_id, spent_on, amount, description, voided_at FROM operating_expenses "
    "WHERE business_id = :business AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[]))) "
    "AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) AND (:include_voided OR voided_at IS NULL) "
    "AND (CAST(:after_on AS date) IS NULL OR (spent_on, id) < (CAST(:after_on AS date), CAST(:after_id AS uuid))) "
    "ORDER BY spent_on DESC, id DESC LIMIT :limit"
)
ROW = (
    "SELECT id, outlet_id, cash_account_id, category_id, spent_on, amount, description, voided_at FROM operating_expenses "
    "WHERE business_id = :business AND id = :id AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[])))"
)
GET = text(ROW)
LOCK = text(ROW + " FOR UPDATE")
INSERT = text(
    "INSERT INTO operating_expenses (business_id, outlet_id, cash_account_id, category_id, created_by_account_id, spent_on, amount, description) "
    "VALUES (:business, :outlet, :cash, :category, :account, :spent_on, :amount, :description) "
    "RETURNING id, outlet_id, cash_account_id, category_id, spent_on, amount, description, voided_at"
)
VOID = text(
    "UPDATE operating_expenses SET voided_at = now(), voided_by_account_id = :account WHERE business_id = :business AND id = :id "
    "RETURNING id, outlet_id, cash_account_id, category_id, spent_on, amount, description, voided_at"
)


def _reach(actor: Actor) -> list[str]:
    return sorted(actor.outlet_ids)


def _out(row: Row[tuple[object, ...]]) -> ExpenseOut:
    return ExpenseOut(
        id=str(row.id),
        outlet_id=str(row.outlet_id),
        cash_account_id=str(row.cash_account_id),
        category_id=None if row.category_id is None else str(row.category_id),
        spent_on=row.spent_on,
        amount=row.amount,
        description=row.description,
        voided=row.voided_at is not None,
    )


def choices(db: Session, actor: Actor) -> FormChoices:
    cash = [Choice(id=account_id, name=name) for account_id, name in cash_accounts(db)]
    rows = db.execute(CATEGORIES, {"business": actor.business_id}).all()
    return FormChoices(cash_accounts=cash, categories=[Choice(id=str(row.id), name=row.name) for row in rows])


def list_page(db: Session, actor: Actor, *, outlet_id: UUID | None, include_voided: bool, size: int, page_token: str | None) -> ExpensePage:
    scope = f"operating_expenses:{actor.business_id}:{outlet_id or ''}:{include_voided}:{','.join(_reach(actor))}"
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
    token = next_token(scope, [shown[-1].spent_on.isoformat(), str(shown[-1].id)]) if len(rows) > size else ""
    return ExpensePage(expenses=[_out(row) for row in shown], next_page_token=token)


def _debit_line(db: Session, actor: Actor, body: ExpenseCreate, outlet: str) -> PostingLine:
    if body.category_id is None:
        return PostingLine(debit=body.amount, system_key=UNCATEGORIZED_KEY, outlet_id=outlet)
    account = db.execute(CATEGORY_ACCOUNT, {"business": actor.business_id, "id": body.category_id}).scalar()
    if account is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "EXPENSE_CATEGORY_UNKNOWN", "category_id")
    return PostingLine(debit=body.amount, account_id=str(account), outlet_id=outlet)


def create(db: Session, actor: Actor, body: ExpenseCreate, key: str) -> ExpenseOut:
    stored = replay(db, account_id=actor.account_id, key=key, scope="operating_expenses:create", payload=body, answer=ExpenseOut)
    if stored is not None:
        return stored
    outlet = str(body.outlet_id)
    if not actor.reaches_outlet(outlet) or db.execute(OUTLET_EXISTS, {"business": actor.business_id, "outlet": outlet}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "outlet_id")
    if str(body.cash_account_id) not in {account_id for account_id, _ in cash_accounts(db)}:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "FUND_ACCOUNT_UNKNOWN", "cash_account_id")
    debit = _debit_line(db, actor, body, outlet)
    values = {
        "business": actor.business_id,
        "outlet": outlet,
        "cash": body.cash_account_id,
        "category": body.category_id,
        "account": actor.account_id,
        "spent_on": body.spent_on,
        "amount": body.amount,
        "description": body.description,
    }
    if body.replaces_id is not None:
        _cancel(db, actor, body.replaces_id)
    row = db.execute(INSERT, values).first()
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    request = PostingRequest(
        source_type=SOURCE_TYPE,
        source_id=str(row.id),
        revision=1,
        entry_date=body.spent_on,
        lines=(debit, PostingLine(credit=body.amount, account_id=str(body.cash_account_id), outlet_id=outlet)),
        outlet_id=outlet,
        memo=body.description,
        created_by_account_id=actor.account_id,
    )
    post(db, request)
    result = _out(row)
    remember(db, key=key, result=result)
    db.commit()
    return result


def get(db: Session, actor: Actor, expense_id: UUID) -> ExpenseOut:
    row = db.execute(GET, {"business": actor.business_id, "id": expense_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "OPERATING_EXPENSE_NOT_FOUND")
    return _out(row)


def _cancel(db: Session, actor: Actor, expense_id: UUID) -> ExpenseOut:
    current = db.execute(LOCK, {"business": actor.business_id, "id": expense_id, "reach": _reach(actor)}).first()
    if current is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "OPERATING_EXPENSE_NOT_FOUND")
    if current.voided_at is not None:
        return _out(current)
    row = db.execute(VOID, {"business": actor.business_id, "id": expense_id, "account": actor.account_id}).first()
    assert row is not None  # baris sudah dikunci dan belum dibatalkan
    reverse(db, source_type=SOURCE_TYPE, source_id=str(expense_id), account_id=actor.account_id)
    return _out(row)


def void(db: Session, actor: Actor, expense_id: UUID) -> ExpenseOut:
    """Membatalkan pengeluaran yang salah catat; jurnalnya dibalik. Pembatalan yang diulang mengembalikan keadaan yang sama."""
    result = _cancel(db, actor, expense_id)
    db.commit()
    return result
