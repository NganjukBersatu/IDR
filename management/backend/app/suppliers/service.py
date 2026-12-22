"""Pemasok satu usaha: dipakai semua cabang (outlet_id kosong) atau dibatasi satu cabang; nama aktif unik per usaha tanpa beda huruf."""

from collections.abc import Mapping
from uuid import UUID

from psycopg import errors as pg_errors
from sqlalchemy import Row, TextClause, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, CONFLICT, FORBIDDEN, NOT_FOUND, DomainError
from app.core.paging import next_token, position_after
from app.core.removal import remove_unused
from app.core.text_policy import folded, search_key
from app.core.versioning import etag, stale
from app.suppliers.schemas import SupplierCreate, SupplierOut, SupplierPage, SupplierPatch

NAME_TAKEN_CONSTRAINT = "unique_suppliers_business_id_name_folded_active"
# Baris di cabang luar jangkauan peran diperlakukan sama dengan tidak ada, supaya keberadaannya tidak bocor.
LIST = text(
    "SELECT id, outlet_id, name, phone, note, archived_at, version, name_folded FROM suppliers WHERE business_id = :business AND (archived_at IS NULL) = :active AND "
    "(cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id IS NULL OR outlet_id = ANY(CAST(:reach AS uuid[]))) "
    "AND (CAST(:outlet AS uuid) IS NULL OR outlet_id IS NULL OR outlet_id = CAST(:outlet AS uuid)) "
    "AND (CAST(:search AS text) IS NULL OR strpos(name_folded, CAST(:search AS text)) > 0 OR strpos(COALESCE(phone, ''), CAST(:search AS text)) > 0) "
    "AND (CAST(:after_name AS text) IS NULL OR (name_folded, id) > (CAST(:after_name AS text), CAST(:after_id AS uuid))) "
    "ORDER BY name_folded, id LIMIT :limit"
)
ONE = text(
    "SELECT id, outlet_id, name, phone, note, archived_at, version FROM suppliers WHERE business_id = :business AND id = :id AND "
    "(cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id IS NULL OR outlet_id = ANY(CAST(:reach AS uuid[])))"
)
OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = :business AND id = :outlet AND archived_at IS NULL")
INSERT = text(
    "INSERT INTO suppliers (business_id, outlet_id, created_by_account_id, name, name_folded, phone, note) "
    "VALUES (:business, :outlet, :account, :name, :name_folded, :phone, :note) RETURNING id, outlet_id, name, phone, note, archived_at, version"
)
UPDATE = text(
    "UPDATE suppliers SET outlet_id = :outlet, name = :name, name_folded = :name_folded, phone = :phone, note = :note, "
    "version = version + 1, updated_at = now() "
    "WHERE business_id = :business AND id = :id AND version = :version AND archived_at IS NULL RETURNING id, outlet_id, name, phone, note, archived_at, version"
)
DELETE = text("DELETE FROM suppliers WHERE business_id = :business AND id = :id AND version = :version RETURNING id")
SET_ARCHIVED = text(
    "UPDATE suppliers SET archived_at = CASE WHEN :archive THEN now() END, version = version + 1, updated_at = now() "
    "WHERE business_id = :business AND id = :id AND version = :version AND (archived_at IS NULL) = :archive RETURNING id, outlet_id, name, phone, note, archived_at, version"
)


def _out(row: Row[tuple[object, ...]]) -> SupplierOut:
    return SupplierOut(
        id=str(row.id),
        outlet_id=None if row.outlet_id is None else str(row.outlet_id),
        name=row.name,
        phone=row.phone,
        note=row.note,
        archived=row.archived_at is not None,
        etag=etag(row.version),
    )


def _reach(actor: Actor) -> list[str]:
    return sorted(actor.outlet_ids)


def _scope(actor: Actor, outlet_id: UUID | None, archived: bool) -> str:
    return f"suppliers:{actor.business_id}:{outlet_id or ''}:{int(archived)}:{','.join(_reach(actor))}"


def _not_found() -> DomainError:
    return DomainError(messages.NOT_FOUND, NOT_FOUND, "SUPPLIER_NOT_FOUND")


def _check_outlet(db: Session, actor: Actor, outlet_id: UUID | None) -> None:
    """Pemasok semua cabang hanya boleh dibuat peran tanpa batas cabang; cabang wajib milik usaha ini dan dalam jangkauan."""
    if outlet_id is None:
        if actor.outlet_ids:
            raise DomainError(messages.SUPPLIER_ALL_OUTLETS_DENIED, FORBIDDEN, "SUPPLIER_ALL_OUTLETS_DENIED", "outlet_id")
        return
    reachable = actor.reaches_outlet(str(outlet_id))
    if not reachable or db.execute(OUTLET_EXISTS, {"business": actor.business_id, "outlet": outlet_id}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "outlet_id")


def _name_taken(error: IntegrityError) -> bool:
    return isinstance(error.orig, pg_errors.UniqueViolation) and error.orig.diag.constraint_name == NAME_TAKEN_CONSTRAINT


def _write(db: Session, statement: TextClause, values: Mapping[str, object]) -> Row[tuple[object, ...]] | None:
    try:
        row = db.execute(statement, values).first()
    except IntegrityError as error:
        db.rollback()
        if _name_taken(error):
            raise DomainError(messages.SUPPLIER_NAME_TAKEN, CONFLICT, "SUPPLIER_NAME_TAKEN", "name") from error
        raise
    return row


def list_page(db: Session, actor: Actor, *, outlet_id: UUID | None, archived: bool, search: str | None, size: int, page_token: str | None) -> SupplierPage:
    search = search_key(search)
    scope = f"{_scope(actor, outlet_id, archived)}:{search or ''}"
    after = position_after(page_token, scope)
    if after is not None and len(after) != 2:
        raise DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")
    rows = db.execute(
        LIST,
        {
            "business": actor.business_id,
            "active": not archived,
            "reach": _reach(actor),
            "outlet": outlet_id,
            "search": search,
            "after_name": None if after is None else after[0],
            "after_id": None if after is None else after[1],
            "limit": size + 1,
        },
    ).all()
    has_more = len(rows) > size
    shown = rows[:size]
    token = next_token(scope, [shown[-1].name_folded, str(shown[-1].id)]) if has_more else ""
    return SupplierPage(suppliers=[_out(row) for row in shown], next_page_token=token)


def get(db: Session, actor: Actor, supplier_id: UUID) -> SupplierOut:
    row = db.execute(ONE, {"business": actor.business_id, "id": supplier_id, "reach": _reach(actor)}).first()
    if row is None:
        raise _not_found()
    return _out(row)


def create(db: Session, actor: Actor, body: SupplierCreate) -> SupplierOut:
    _check_outlet(db, actor, body.outlet_id)
    values = {
        "business": actor.business_id,
        "outlet": body.outlet_id,
        "account": actor.account_id,
        "name": body.name,
        "name_folded": folded(body.name),
        "phone": body.phone,
        "note": body.note,
    }
    row = _write(db, INSERT, values)
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    db.commit()
    return _out(row)


def _editable(db: Session, actor: Actor, supplier_id: UUID) -> SupplierOut:
    """Pemasok semua cabang menyangkut cabang lain, jadi hanya diubah peran tanpa batas cabang."""
    current = get(db, actor, supplier_id)
    if current.outlet_id is None and actor.outlet_ids:
        raise DomainError(messages.SUPPLIER_ALL_OUTLETS_DENIED, FORBIDDEN, "SUPPLIER_ALL_OUTLETS_DENIED")
    return current


def _missing_or_stale(db: Session, actor: Actor, supplier_id: UUID) -> DomainError:
    get(db, actor, supplier_id)
    return stale()


def update(db: Session, actor: Actor, supplier_id: UUID, version: int, body: SupplierPatch) -> SupplierOut:
    current = _editable(db, actor, supplier_id)
    if current.archived:
        raise DomainError(messages.SUPPLIER_ARCHIVED, CONFLICT, "SUPPLIER_ARCHIVED")
    sent = body.model_fields_set
    if "name" in sent and body.name is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "name")
    name = body.name if body.name is not None else current.name
    outlet_id = body.outlet_id if "outlet_id" in sent else (None if current.outlet_id is None else UUID(current.outlet_id))
    if "outlet_id" in sent:
        _check_outlet(db, actor, outlet_id)
    values = {
        "business": actor.business_id,
        "id": supplier_id,
        "version": version,
        "outlet": outlet_id,
        "name": name,
        "name_folded": folded(name),
        "phone": body.phone if "phone" in sent else current.phone,
        "note": body.note if "note" in sent else current.note,
    }
    row = _write(db, UPDATE, values)
    if row is None:
        raise _missing_or_stale(db, actor, supplier_id)
    db.commit()
    return _out(row)


def set_archived(db: Session, actor: Actor, supplier_id: UUID, version: int, *, archive: bool) -> SupplierOut:
    """Arsip menyembunyikan pemasok dari pilihan baru; catatan lama yang merujuknya tetap utuh."""
    current = _editable(db, actor, supplier_id)
    if current.archived == archive:
        return current
    row = _write(db, SET_ARCHIVED, {"business": actor.business_id, "id": supplier_id, "version": version, "archive": archive})
    if row is None:
        raise _missing_or_stale(db, actor, supplier_id)
    db.commit()
    return _out(row)


def remove(db: Session, actor: Actor, supplier_id: UUID, version: int) -> None:
    """Menghapus permanen pemasok yang belum dipakai tagihan mana pun."""
    _editable(db, actor, supplier_id)
    remove_unused(db, (DELETE, {"business": actor.business_id, "id": supplier_id, "version": version}))
