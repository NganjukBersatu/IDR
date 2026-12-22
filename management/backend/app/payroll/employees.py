"""Karyawan yang digaji beserta riwayat tarif gajinya; gaji adalah data rahasia (aturan 22.2), jadi tidak pernah dicatat di log."""

from datetime import date
from uuid import UUID

from psycopg import errors as pg_errors
from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.core.paging import next_token, position_after
from app.core.removal import remove_unused
from app.core.text_policy import folded, search_key
from app.core.versioning import etag, stale
from app.payroll.employee_schemas import (
    EmployeeCreate,
    EmployeeOut,
    EmployeePage,
    EmployeePatch,
    PayTermsList,
    PayTermsOut,
    PayTermsWrite,
    PosCandidateOut,
    PosCandidatePage,
)

POS_USER_TAKEN_CONSTRAINT = "unique_employees_business_id_pos_user_id"
TERMS_DATE_TAKEN_CONSTRAINT = "unique_employee_pay_terms_employee_id_effective_from"
# Riwayat tarif satu karyawan tidak akan sebanyak ini; batas menjaga daftar tetap kecil tanpa halaman.
MAX_TERMS = 200
# Tarif berlaku = effective_from terakhir yang tidak melewati hari ini di zona usaha; dilayani indeks unik (business_id, employee_id, effective_from).
LIST = text(
    "SELECT m.id, m.outlet_id, m.pos_user_id, m.name, m.name_folded, m.joined_on, m.left_on, m.version, t.id AS terms_id, t.effective_from, t.pay_basis, "
    "t.base_amount, t.overtime_hourly_amount, t.absence_daily_amount FROM employees m LEFT JOIN LATERAL (SELECT t.id, t.effective_from, t.pay_basis, t.base_amount, "
    "t.overtime_hourly_amount, t.absence_daily_amount FROM employee_pay_terms t WHERE t.business_id = m.business_id AND t.employee_id = m.id AND t.effective_from <= "
    "CAST(now() AT TIME ZONE (SELECT b.time_zone FROM businesses b WHERE b.id = :business) AS date) ORDER BY t.effective_from DESC LIMIT 1) t ON true WHERE"
    " m.business_id = :business AND (cardinality(CAST(:reach AS uuid[])) = 0 OR m.outlet_id = ANY(CAST(:reach AS uuid[]))) AND (CAST(:outlet AS uuid) IS "
    "NULL OR m.outlet_id = CAST(:outlet AS uuid)) AND (:include_left OR m.left_on IS NULL OR m.left_on >= CAST(now() AT TIME ZONE (SELECT b.time_zone FROM "
    "businesses b WHERE b.id = :business) AS date)) AND (CAST(:search AS text) IS NULL OR strpos(m.name_folded, CAST(:search AS text)) > 0) "
    "AND (CAST(:after_name AS text) IS NULL OR (m.name_folded, m.id) > (CAST(:after_name AS text), "
    "CAST(:after_id AS uuid))) ORDER BY m.name_folded, m.id LIMIT :limit"
)
ONE = text(
    "SELECT m.id, m.outlet_id, m.pos_user_id, m.name, m.name_folded, m.joined_on, m.left_on, m.version, t.id AS terms_id, t.effective_from, t.pay_basis, "
    "t.base_amount, t.overtime_hourly_amount, t.absence_daily_amount FROM employees m LEFT JOIN LATERAL (SELECT t.id, t.effective_from, t.pay_basis, t.base_amount, "
    "t.overtime_hourly_amount, t.absence_daily_amount FROM employee_pay_terms t WHERE t.business_id = m.business_id AND t.employee_id = m.id AND t.effective_from <= "
    "CAST(now() AT TIME ZONE (SELECT b.time_zone FROM businesses b WHERE b.id = :business) AS date) ORDER BY t.effective_from DESC LIMIT 1) t ON true WHERE"
    " m.business_id = :business AND m.id = :id AND (cardinality(CAST(:reach AS uuid[])) = 0 OR m.outlet_id = ANY(CAST(:reach AS uuid[])))"
)
# shortcut: pengguna kasir satu usaha hanya puluhan, jadi urutan nama tanpa indeks; tambah indeks (business_id, name, id) bila melewati ribuan.
CANDIDATES = text(
    "SELECT u.id, u.outlet_id, u.name, u.joined_on FROM pos_users u WHERE u.business_id = :business AND u.active "
    "AND (cardinality(CAST(:reach AS uuid[])) = 0 OR u.outlet_id = ANY(CAST(:reach AS uuid[]))) "
    "AND NOT EXISTS (SELECT 1 FROM employees m WHERE m.business_id = u.business_id AND m.pos_user_id = u.id) "
    "AND (CAST(:after_name AS text) IS NULL OR (u.name, u.id) > (CAST(:after_name AS text), CAST(:after_id AS uuid))) "
    "ORDER BY u.name, u.id LIMIT :limit"
)
POS_USER = text("SELECT id, outlet_id, name, joined_on FROM pos_users WHERE business_id = :business AND id = :id")
OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = :business AND id = :outlet AND archived_at IS NULL")
INSERT = text(
    "INSERT INTO employees (business_id, outlet_id, pos_user_id, created_by_account_id, joined_on, name, name_folded) "
    "VALUES (:business, :outlet, :pos_user, :account, :joined_on, :name, :name_folded) RETURNING id"
)
UPDATE = text(
    "UPDATE employees SET outlet_id = :outlet, name = :name, name_folded = :name_folded, joined_on = :joined_on, left_on = :left_on, "
    "version = version + 1, updated_at = now() WHERE business_id = :business AND id = :id AND version = :version RETURNING id"
)
DELETE = text("DELETE FROM employees WHERE business_id = :business AND id = :id AND version = :version RETURNING id")
DELETE_TERMS = text("DELETE FROM employee_pay_terms WHERE business_id = :business AND employee_id = :id")
DELETE_COMPONENTS = text("DELETE FROM employee_components WHERE business_id = :business AND employee_id = :id")
TERMS = text(
    "SELECT id, effective_from, pay_basis, base_amount, overtime_hourly_amount, absence_daily_amount FROM employee_pay_terms "
    "WHERE business_id = :business AND employee_id = :employee ORDER BY effective_from DESC LIMIT :limit"
)
INSERT_TERMS = text(
    "INSERT INTO employee_pay_terms (business_id, employee_id, created_by_account_id, effective_from, base_amount, overtime_hourly_amount, absence_daily_amount, pay_basis) "
    "VALUES (:business, :employee, :account, :effective_from, :base_amount, :overtime_hourly_amount, :absence_daily_amount, :pay_basis) "
    "RETURNING id, effective_from, pay_basis, base_amount, overtime_hourly_amount, absence_daily_amount"
)


def _terms(row: Row[tuple[object, ...]], id_column: str = "id") -> PayTermsOut:
    return PayTermsOut(
        id=str(getattr(row, id_column)),
        effective_from=row.effective_from,
        pay_basis=row.pay_basis,
        base_amount=row.base_amount,
        overtime_hourly_amount=row.overtime_hourly_amount,
        absence_daily_amount=row.absence_daily_amount,
    )


def _out(row: Row[tuple[object, ...]]) -> EmployeeOut:
    return EmployeeOut(
        id=str(row.id),
        outlet_id=str(row.outlet_id),
        pos_user_id=None if row.pos_user_id is None else str(row.pos_user_id),
        name=row.name,
        joined_on=row.joined_on,
        left_on=row.left_on,
        current_pay_terms=None if row.terms_id is None else _terms(row, "terms_id"),
        etag=etag(row.version),
    )


def _reach(actor: Actor) -> list[str]:
    return sorted(actor.outlet_ids)


def _after(page_token: str | None, scope: str) -> tuple[str | None, str | None]:
    after = position_after(page_token, scope)
    if after is None:
        return None, None
    if len(after) != 2:
        raise DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")
    return after[0], after[1]


def list_page(db: Session, actor: Actor, *, outlet_id: UUID | None, include_left: bool, search: str | None, size: int, page_token: str | None) -> EmployeePage:
    search = search_key(search)
    scope = f"employees:{actor.business_id}:{outlet_id or ''}:{int(include_left)}:{','.join(_reach(actor))}:{search or ''}"
    after_name, after_id = _after(page_token, scope)
    values = {
        "business": actor.business_id,
        "reach": _reach(actor),
        "outlet": outlet_id,
        "include_left": include_left,
        "search": search,
        "after_name": after_name,
        "after_id": after_id,
        "limit": size + 1,
    }
    rows = db.execute(LIST, values).all()
    shown = rows[:size]
    token = next_token(scope, [shown[-1].name_folded, str(shown[-1].id)]) if len(rows) > size else ""
    return EmployeePage(employees=[_out(row) for row in shown], next_page_token=token)


def pos_candidates(db: Session, actor: Actor, *, size: int, page_token: str | None) -> PosCandidatePage:
    """Pengguna kasir aktif yang belum dicatat sebagai karyawan, supaya owner cukup memilih tanpa mengetik ulang."""
    scope = f"employee_candidates:{actor.business_id}:{','.join(_reach(actor))}"
    after_name, after_id = _after(page_token, scope)
    values = {"business": actor.business_id, "reach": _reach(actor), "after_name": after_name, "after_id": after_id, "limit": size + 1}
    rows = db.execute(CANDIDATES, values).all()
    shown = rows[:size]
    token = next_token(scope, [shown[-1].name, str(shown[-1].id)]) if len(rows) > size else ""
    candidates = [PosCandidateOut(pos_user_id=str(row.id), outlet_id=None if row.outlet_id is None else str(row.outlet_id), name=row.name, joined_on=row.joined_on) for row in shown]
    return PosCandidatePage(candidates=candidates, next_page_token=token)


def _row(db: Session, actor: Actor, employee_id: UUID | str) -> Row[tuple[object, ...]]:
    row = db.execute(ONE, {"business": actor.business_id, "id": employee_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "EMPLOYEE_NOT_FOUND")
    return row


def get(db: Session, actor: Actor, employee_id: UUID) -> EmployeeOut:
    return _out(_row(db, actor, employee_id))


def _check_outlet(db: Session, actor: Actor, outlet_id: object) -> None:
    if outlet_id is None or not actor.reaches_outlet(str(outlet_id)) or db.execute(OUTLET_EXISTS, {"business": actor.business_id, "outlet": outlet_id}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "outlet_id")


def create(db: Session, actor: Actor, body: EmployeeCreate) -> EmployeeOut:
    name, outlet_id, joined_on = body.name, body.outlet_id, body.joined_on
    if body.pos_user_id is not None:
        pos_user = db.execute(POS_USER, {"business": actor.business_id, "id": body.pos_user_id}).first()
        if pos_user is None:
            raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "POS_USER_UNKNOWN", "pos_user_id")
        name = name or pos_user.name
        outlet_id = outlet_id or pos_user.outlet_id
        joined_on = joined_on or pos_user.joined_on
    _check_outlet(db, actor, outlet_id)
    assert name is not None  # skema mewajibkan nama bila tidak dari pengguna kasir, dan nama kasir tidak pernah kosong
    values = {
        "business": actor.business_id,
        "outlet": outlet_id,
        "pos_user": body.pos_user_id,
        "account": actor.account_id,
        "joined_on": joined_on,
        "name": name,
        "name_folded": folded(name),
    }
    try:
        employee_id = db.execute(INSERT, values).scalar_one()
    except IntegrityError as error:
        db.rollback()
        if isinstance(error.orig, pg_errors.UniqueViolation) and error.orig.diag.constraint_name == POS_USER_TAKEN_CONSTRAINT:
            raise DomainError(messages.EMPLOYEE_POS_USER_TAKEN, CONFLICT, "EMPLOYEE_POS_USER_TAKEN", "pos_user_id") from error
        raise
    result = _out(_row(db, actor, employee_id))
    db.commit()
    return result


def update(db: Session, actor: Actor, employee_id: UUID, version: int, body: EmployeePatch) -> EmployeeOut:
    current = _row(db, actor, employee_id)
    sent = body.model_fields_set
    if "name" in sent and body.name is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "name")
    outlet_id = body.outlet_id if "outlet_id" in sent else current.outlet_id
    if "outlet_id" in sent:
        _check_outlet(db, actor, outlet_id)
    name: str = body.name if body.name is not None else current.name
    joined_on: date | None = body.joined_on if "joined_on" in sent else current.joined_on
    left_on: date | None = body.left_on if "left_on" in sent else current.left_on
    if left_on is not None and joined_on is not None and left_on < joined_on:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "left_on")
    values = {
        "business": actor.business_id,
        "id": employee_id,
        "version": version,
        "outlet": outlet_id,
        "name": name,
        "name_folded": folded(name),
        "joined_on": joined_on,
        "left_on": left_on,
    }
    if db.execute(UPDATE, values).first() is None:
        raise stale()
    result = _out(_row(db, actor, employee_id))
    db.commit()
    return result


def pay_terms(db: Session, actor: Actor, employee_id: UUID) -> PayTermsList:
    _row(db, actor, employee_id)
    rows = db.execute(TERMS, {"business": actor.business_id, "employee": employee_id, "limit": MAX_TERMS}).all()
    return PayTermsList(pay_terms=[_terms(row) for row in rows])


def add_pay_terms(db: Session, actor: Actor, employee_id: UUID, body: PayTermsWrite) -> PayTermsOut:
    """Tarif baru berlaku mulai tanggalnya; tarif lama tetap tersimpan untuk slip yang sudah dibuat."""
    _row(db, actor, employee_id)
    values = {
        "business": actor.business_id,
        "employee": employee_id,
        "account": actor.account_id,
        "effective_from": body.effective_from,
        "base_amount": body.base_amount,
        "pay_basis": body.pay_basis,
        "overtime_hourly_amount": body.overtime_hourly_amount,
        "absence_daily_amount": body.absence_daily_amount,
    }
    try:
        row = db.execute(INSERT_TERMS, values).first()
    except IntegrityError as error:
        db.rollback()
        if isinstance(error.orig, pg_errors.UniqueViolation) and error.orig.diag.constraint_name == TERMS_DATE_TAKEN_CONSTRAINT:
            raise DomainError(messages.PAY_TERMS_DATE_TAKEN, CONFLICT, "PAY_TERMS_DATE_TAKEN", "effective_from") from error
        raise
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    result = _terms(row)
    db.commit()
    return result


def remove(db: Session, actor: Actor, employee_id: UUID, version: int) -> None:
    """Menghapus permanen karyawan yang belum pernah masuk perhitungan gaji, beserta tarif gaji dan komponen yang dipasang padanya."""
    _row(db, actor, employee_id)
    scope = {"business": actor.business_id, "id": employee_id}
    remove_unused(db, (DELETE, {**scope, "version": version}), before=[(DELETE_TERMS, scope), (DELETE_COMPONENTS, scope)])
