"""Setoran modal dan prive: satu jurnal per catatan; salah catat dibatalkan (jurnal dibalik) lalu dicatat ulang."""

from datetime import date
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.capital.schemas import MovementCreate, MovementOut, MovementPage
from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, NOT_FOUND, DomainError
from app.core.idempotency import remember, replay
from app.core.paging import next_token, position_after
from app.ledger.accounts import cash_accounts
from app.ledger.posting import PostingLine, PostingRequest, post, reverse

SOURCE_TYPE = "capital"
EQUITY_KEY = {"deposit": "owner_capital", "drawing": "owner_drawings"}
OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = :business AND id = :outlet AND archived_at IS NULL")
LIST = text(
    "SELECT id, kind, outlet_id, cash_account_id, moved_on, amount, description, voided_at FROM capital_movements "
    "WHERE business_id = :business AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[]))) "
    "AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) AND (:include_voided OR voided_at IS NULL) "
    "AND (CAST(:after_on AS date) IS NULL OR (moved_on, id) < (CAST(:after_on AS date), CAST(:after_id AS uuid))) "
    "ORDER BY moved_on DESC, id DESC LIMIT :limit"
)
ROW = (
    "SELECT id, kind, outlet_id, cash_account_id, moved_on, amount, description, voided_at FROM capital_movements "
    "WHERE business_id = :business AND id = :id AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[])))"
)
GET = text(ROW)
LOCK = text(ROW + " FOR UPDATE")
INSERT = text(
    "INSERT INTO capital_movements (business_id, outlet_id, cash_account_id, created_by_account_id, moved_on, amount, kind, description) "
    "VALUES (:business, :outlet, :cash, :account, :moved_on, :amount, :kind, :description) "
    "RETURNING id, kind, outlet_id, cash_account_id, moved_on, amount, description, voided_at"
)
VOID = text(
    "UPDATE capital_movements SET voided_at = now(), voided_by_account_id = :account WHERE business_id = :business AND id = :id "
    "RETURNING id, kind, outlet_id, cash_account_id, moved_on, amount, description, voided_at"
)


def _reach(actor: Actor) -> list[str]:
    return sorted(actor.outlet_ids)


def _out(row: Row[tuple[object, ...]]) -> MovementOut:
    return MovementOut(
        id=str(row.id),
        kind=row.kind,
        outlet_id=str(row.outlet_id),
        cash_account_id=str(row.cash_account_id),
        moved_on=row.moved_on,
        amount=row.amount,
        description=row.description,
        voided=row.voided_at is not None,
    )


def list_page(db: Session, actor: Actor, *, outlet_id: UUID | None, include_voided: bool, size: int, page_token: str | None) -> MovementPage:
    scope = f"capital_movements:{actor.business_id}:{outlet_id or ''}:{include_voided}:{','.join(_reach(actor))}"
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
    token = next_token(scope, [shown[-1].moved_on.isoformat(), str(shown[-1].id)]) if len(rows) > size else ""
    return MovementPage(movements=[_out(row) for row in shown], next_page_token=token)


def create(db: Session, actor: Actor, body: MovementCreate, key: str) -> MovementOut:
    stored = replay(db, account_id=actor.account_id, key=key, scope="capital_movements:create", payload=body, answer=MovementOut)
    if stored is not None:
        return stored
    outlet = str(body.outlet_id)
    if not actor.reaches_outlet(outlet) or db.execute(OUTLET_EXISTS, {"business": actor.business_id, "outlet": outlet}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "outlet_id")
    if str(body.cash_account_id) not in {account_id for account_id, _ in cash_accounts(db)}:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "FUND_ACCOUNT_UNKNOWN", "cash_account_id")
    values = {
        "business": actor.business_id,
        "outlet": outlet,
        "cash": body.cash_account_id,
        "account": actor.account_id,
        "moved_on": body.moved_on,
        "amount": body.amount,
        "kind": body.kind,
        "description": body.description,
    }
    if body.replaces_id is not None:
        _cancel(db, actor, body.replaces_id)
    row = db.execute(INSERT, values).first()
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    cash_debit = body.kind == "deposit"
    lines = (
        PostingLine(debit=body.amount, account_id=str(body.cash_account_id), outlet_id=outlet) if cash_debit else PostingLine(debit=body.amount, system_key=EQUITY_KEY[body.kind], outlet_id=outlet),
        PostingLine(credit=body.amount, system_key=EQUITY_KEY[body.kind], outlet_id=outlet) if cash_debit else PostingLine(credit=body.amount, account_id=str(body.cash_account_id), outlet_id=outlet),
    )
    post(
        db,
        PostingRequest(
            source_type=SOURCE_TYPE,
            source_id=str(row.id),
            revision=1,
            entry_date=body.moved_on,
            lines=lines,
            outlet_id=outlet,
            memo=body.description,
            created_by_account_id=actor.account_id,
        ),
    )
    result = _out(row)
    remember(db, key=key, result=result)
    db.commit()
    return result


def get(db: Session, actor: Actor, movement_id: UUID) -> MovementOut:
    row = db.execute(GET, {"business": actor.business_id, "id": movement_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "CAPITAL_MOVEMENT_NOT_FOUND")
    return _out(row)


def _cancel(db: Session, actor: Actor, movement_id: UUID) -> MovementOut:
    current = db.execute(LOCK, {"business": actor.business_id, "id": movement_id, "reach": _reach(actor)}).first()
    if current is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "CAPITAL_MOVEMENT_NOT_FOUND")
    if current.voided_at is not None:
        return _out(current)
    row = db.execute(VOID, {"business": actor.business_id, "id": movement_id, "account": actor.account_id}).first()
    assert row is not None  # baris sudah dikunci dan belum dibatalkan
    reverse(db, source_type=SOURCE_TYPE, source_id=str(movement_id), account_id=actor.account_id)
    return _out(row)


def void(db: Session, actor: Actor, movement_id: UUID) -> MovementOut:
    result = _cancel(db, actor, movement_id)
    db.commit()
    return result
