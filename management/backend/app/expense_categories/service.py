"""Kategori pengeluaran buatan owner; setiap kategori memiliki akun beban sendiri yang ikut berganti nama, diarsipkan, dan dipulihkan."""

from collections.abc import Mapping
from uuid import UUID

from psycopg import errors as pg_errors
from sqlalchemy import Row, TextClause, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.core.paging import next_token, position_after
from app.core.removal import remove_unused
from app.core.text_policy import folded
from app.core.versioning import etag, stale
from app.expense_categories.schemas import CategoryOut, CategoryPage, CategoryWrite
from app.ledger.accounts import DELETE_ORIGIN, archive_for, ensure_for

ORIGIN_TYPE = "expense_category"
ACCOUNT_KIND = "expense"
NAME_TAKEN_CONSTRAINT = "unique_expense_categories_business_id_name_folded_active"
NEW_ID = text("SELECT uuidv7()")
LIST = text(
    "SELECT id, name, name_folded, archived_at, version FROM expense_categories WHERE business_id = :business AND (archived_at IS NULL) = :active "
    "AND (CAST(:after_name AS text) IS NULL OR (name_folded, id) > (CAST(:after_name AS text), CAST(:after_id AS uuid))) "
    "ORDER BY name_folded, id LIMIT :limit"
)
ONE = text("SELECT id, name, archived_at, version FROM expense_categories WHERE business_id = :business AND id = :id")
INSERT = text(
    "INSERT INTO expense_categories (id, business_id, ledger_account_id, created_by_account_id, name, name_folded) "
    "VALUES (:id, :business, :account_id, :account, :name, :name_folded) RETURNING id, name, archived_at, version"
)
RENAME = text(
    "UPDATE expense_categories SET name = :name, name_folded = :name_folded, version = version + 1, updated_at = now() "
    "WHERE business_id = :business AND id = :id AND version = :version AND archived_at IS NULL RETURNING id, name, archived_at, version"
)
DELETE = text("DELETE FROM expense_categories WHERE business_id = :business AND id = :id AND version = :version RETURNING id")
SET_ARCHIVED = text(
    "UPDATE expense_categories SET archived_at = CASE WHEN :archive THEN now() END, version = version + 1, updated_at = now() "
    "WHERE business_id = :business AND id = :id AND version = :version AND (archived_at IS NULL) = :archive RETURNING id, name, archived_at, version"
)
# Pengeluaran yang selama ini ikut kategori lewat aturan nama dikunci ke kategori itu, supaya catatan lama tidak berpindah saat aturannya dilepas.
PIN_RULE_MATCHES = text(
    "INSERT INTO expense_classifications (business_id, pos_expense_id, category_id, classified_by_account_id) "
    "SELECT e.business_id, e.id, r.category_id, :account FROM expense_category_rules r "
    "JOIN pos_expenses e ON e.business_id = r.business_id AND e.item_name_folded = r.item_name_folded "
    "WHERE r.business_id = :business AND r.category_id = :id AND e.deleted_at IS NULL AND e.ingredient_external_id IS NULL "
    "ON CONFLICT (business_id, pos_expense_id) DO NOTHING"
)
# Aturan nama ke kategori yang diarsipkan dilepas, supaya pengeluaran baru tidak lagi masuk ke sana.
DROP_RULES = text("DELETE FROM expense_category_rules WHERE business_id = :business AND category_id = :id")


def _out(row: Row[tuple[object, ...]]) -> CategoryOut:
    return CategoryOut(id=str(row.id), name=row.name, archived=row.archived_at is not None, etag=etag(row.version))


def _not_found() -> DomainError:
    return DomainError(messages.NOT_FOUND, NOT_FOUND, "EXPENSE_CATEGORY_NOT_FOUND")


def _write(db: Session, statement: TextClause, values: Mapping[str, object]) -> Row[tuple[object, ...]] | None:
    try:
        row = db.execute(statement, values).first()
    except IntegrityError as error:
        db.rollback()
        if isinstance(error.orig, pg_errors.UniqueViolation) and error.orig.diag.constraint_name == NAME_TAKEN_CONSTRAINT:
            raise DomainError(messages.EXPENSE_CATEGORY_NAME_TAKEN, CONFLICT, "EXPENSE_CATEGORY_NAME_TAKEN", "name") from error
        raise
    return row


def list_page(db: Session, actor: Actor, *, archived: bool, size: int, page_token: str | None) -> CategoryPage:
    scope = f"expense_categories:{actor.business_id}:{int(archived)}"
    after = position_after(page_token, scope)
    if after is not None and len(after) != 2:
        raise DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")
    rows = db.execute(
        LIST,
        {
            "business": actor.business_id,
            "active": not archived,
            "after_name": None if after is None else after[0],
            "after_id": None if after is None else after[1],
            "limit": size + 1,
        },
    ).all()
    shown = rows[:size]
    token = next_token(scope, [shown[-1].name_folded, str(shown[-1].id)]) if len(rows) > size else ""
    return CategoryPage(categories=[_out(row) for row in shown], next_page_token=token)


def get(db: Session, actor: Actor, category_id: UUID) -> CategoryOut:
    row = db.execute(ONE, {"business": actor.business_id, "id": category_id}).first()
    if row is None:
        raise _not_found()
    return _out(row)


def create(db: Session, actor: Actor, body: CategoryWrite) -> CategoryOut:
    category_id = str(db.execute(NEW_ID).scalar_one())
    account_id = ensure_for(db, origin_type=ORIGIN_TYPE, origin_id=category_id, name=body.name, kind=ACCOUNT_KIND)
    values = {"id": category_id, "business": actor.business_id, "account_id": account_id, "account": actor.account_id, "name": body.name, "name_folded": folded(body.name)}
    row = _write(db, INSERT, values)
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    db.commit()
    return _out(row)


def rename(db: Session, actor: Actor, category_id: UUID, version: int, body: CategoryWrite) -> CategoryOut:
    current = get(db, actor, category_id)
    if current.archived:
        raise DomainError(messages.EXPENSE_CATEGORY_ARCHIVED, CONFLICT, "EXPENSE_CATEGORY_ARCHIVED")
    values = {"business": actor.business_id, "id": category_id, "version": version, "name": body.name, "name_folded": folded(body.name)}
    row = _write(db, RENAME, values)
    if row is None:
        get(db, actor, category_id)
        raise stale()
    ensure_for(db, origin_type=ORIGIN_TYPE, origin_id=str(category_id), name=body.name, kind=ACCOUNT_KIND)
    db.commit()
    return _out(row)


def set_archived(db: Session, actor: Actor, category_id: UUID, version: int, *, archive: bool) -> CategoryOut:
    """Arsip menyembunyikan kategori dari pilihan baru; pengeluaran yang sudah dikategorikan tetap tercatat di akunnya."""
    current = get(db, actor, category_id)
    if current.archived == archive:
        return current
    row = _write(db, SET_ARCHIVED, {"business": actor.business_id, "id": category_id, "version": version, "archive": archive})
    if row is None:
        get(db, actor, category_id)
        raise stale()
    if archive:
        db.execute(PIN_RULE_MATCHES, {"business": actor.business_id, "id": category_id, "account": actor.account_id})
        db.execute(DROP_RULES, {"business": actor.business_id, "id": category_id})
        archive_for(db, origin_type=ORIGIN_TYPE, origin_id=str(category_id))
    else:
        ensure_for(db, origin_type=ORIGIN_TYPE, origin_id=str(category_id), name=row.name, kind=ACCOUNT_KIND)
    db.commit()
    return _out(row)


def remove(db: Session, actor: Actor, category_id: UUID, version: int) -> None:
    """Menghapus permanen kategori yang belum dipakai pengeluaran mana pun, beserta aturan nama dan akun bebannya."""
    get(db, actor, category_id)
    scope = {"business": actor.business_id, "id": category_id}
    remove_unused(db, (DELETE, {**scope, "version": version}), before=[(DROP_RULES, scope)], after=[(DELETE_ORIGIN, {"type": ORIGIN_TYPE, "origin": str(category_id)})])
