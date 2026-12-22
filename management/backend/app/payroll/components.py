"""Komponen gaji buatan owner dan pemasangannya ke karyawan; nilai yang dipakai slip disalin saat slip disusun, jadi perubahan di sini tidak mengubah slip lama."""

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
from app.payroll import employees
from app.payroll.component_schemas import (
    ComponentCreate,
    ComponentOut,
    ComponentPage,
    ComponentPatch,
    EmployeeComponentCreate,
    EmployeeComponentList,
    EmployeeComponentOut,
    EmployeeComponentPatch,
)

NAME_TAKEN_CONSTRAINT = "unique_payroll_components_business_id_name_folded_active"
# Pemasangan per karyawan tidak akan sebanyak ini; batas menjaga daftar tetap kecil tanpa halaman.
MAX_ASSIGNMENTS = 500
LIST = text(
    "SELECT id, name, name_folded, kind, amount_type, deduction_account, archived_at, version FROM payroll_components "
    "WHERE business_id = :business AND (archived_at IS NULL) = :active "
    "AND (CAST(:after_name AS text) IS NULL OR (name_folded, id) > (CAST(:after_name AS text), CAST(:after_id AS uuid))) "
    "ORDER BY name_folded, id LIMIT :limit"
)
ONE = text("SELECT id, name, kind, amount_type, deduction_account, archived_at, version FROM payroll_components WHERE business_id = :business AND id = :id")
INSERT = text(
    "INSERT INTO payroll_components (business_id, created_by_account_id, kind, amount_type, deduction_account, name, name_folded) "
    "VALUES (:business, :account, :kind, :amount_type, :deduction_account, :name, :name_folded) "
    "RETURNING id, name, kind, amount_type, deduction_account, archived_at, version"
)
UPDATE = text(
    "UPDATE payroll_components SET name = :name, name_folded = :name_folded, version = version + 1, updated_at = now() "
    "WHERE business_id = :business AND id = :id AND version = :version AND archived_at IS NULL "
    "RETURNING id, name, kind, amount_type, deduction_account, archived_at, version"
)
DELETE = text("DELETE FROM payroll_components WHERE business_id = :business AND id = :id AND version = :version RETURNING id")
SET_ARCHIVED = text(
    "UPDATE payroll_components SET archived_at = CASE WHEN :archive THEN now() END, version = version + 1, updated_at = now() "
    "WHERE business_id = :business AND id = :id AND version = :version AND (archived_at IS NULL) = :archive "
    "RETURNING id, name, kind, amount_type, deduction_account, archived_at, version"
)
ASSIGNMENTS = text(
    "SELECT id, employee_id, component_id, effective_from, effective_until, amount, rate_percent, version FROM employee_components "
    "WHERE business_id = :business AND employee_id = :employee ORDER BY effective_from DESC, id LIMIT :limit"
)
ASSIGNMENT = text(
    "SELECT id, employee_id, component_id, effective_from, effective_until, amount, rate_percent, version FROM employee_components "
    "WHERE business_id = :business AND employee_id = :employee AND id = :id"
)
ASSIGN = text(
    "INSERT INTO employee_components (business_id, employee_id, component_id, created_by_account_id, effective_from, effective_until, amount, rate_percent) "
    "VALUES (:business, :employee, :component, :account, :effective_from, :effective_until, :amount, :rate) "
    "RETURNING id, employee_id, component_id, effective_from, effective_until, amount, rate_percent, version"
)
CHANGE_ASSIGNMENT = text(
    "UPDATE employee_components SET effective_until = :effective_until, amount = :amount, rate_percent = :rate, version = version + 1, updated_at = now() "
    "WHERE business_id = :business AND employee_id = :employee AND id = :id AND version = :version "
    "RETURNING id, employee_id, component_id, effective_from, effective_until, amount, rate_percent, version"
)


def _out(row: Row[tuple[object, ...]]) -> ComponentOut:
    return ComponentOut(
        id=str(row.id),
        name=row.name,
        kind=row.kind,
        amount_type=row.amount_type,
        deduction_account=row.deduction_account,
        archived=row.archived_at is not None,
        etag=etag(row.version),
    )


def _assignment(row: Row[tuple[object, ...]]) -> EmployeeComponentOut:
    return EmployeeComponentOut(
        id=str(row.id),
        employee_id=str(row.employee_id),
        component_id=str(row.component_id),
        effective_from=row.effective_from,
        effective_until=row.effective_until,
        amount=row.amount,
        rate_percent=row.rate_percent,
        etag=etag(row.version),
    )


def _not_found() -> DomainError:
    return DomainError(messages.NOT_FOUND, NOT_FOUND, "PAYROLL_COMPONENT_NOT_FOUND")


def list_page(db: Session, actor: Actor, *, archived: bool, size: int, page_token: str | None) -> ComponentPage:
    scope = f"payroll_components:{actor.business_id}:{int(archived)}"
    after = position_after(page_token, scope)
    if after is not None and len(after) != 2:
        raise DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")
    values = {
        "business": actor.business_id,
        "active": not archived,
        "after_name": None if after is None else after[0],
        "after_id": None if after is None else after[1],
        "limit": size + 1,
    }
    rows = db.execute(LIST, values).all()
    shown = rows[:size]
    token = next_token(scope, [shown[-1].name_folded, str(shown[-1].id)]) if len(rows) > size else ""
    return ComponentPage(components=[_out(row) for row in shown], next_page_token=token)


def _row(db: Session, actor: Actor, component_id: UUID | str) -> Row[tuple[object, ...]]:
    row = db.execute(ONE, {"business": actor.business_id, "id": component_id}).first()
    if row is None:
        raise _not_found()
    return row


def get(db: Session, actor: Actor, component_id: UUID) -> ComponentOut:
    return _out(_row(db, actor, component_id))


def _write(db: Session, statement: TextClause, values: Mapping[str, object]) -> Row[tuple[object, ...]] | None:
    try:
        return db.execute(statement, values).first()
    except IntegrityError as error:
        db.rollback()
        if isinstance(error.orig, pg_errors.UniqueViolation) and error.orig.diag.constraint_name == NAME_TAKEN_CONSTRAINT:
            raise DomainError(messages.PAYROLL_COMPONENT_NAME_TAKEN, CONFLICT, "PAYROLL_COMPONENT_NAME_TAKEN", "name") from error
        raise


def create(db: Session, actor: Actor, body: ComponentCreate) -> ComponentOut:
    values = {
        "business": actor.business_id,
        "account": actor.account_id,
        "kind": body.kind,
        "amount_type": body.amount_type,
        "deduction_account": body.deduction_account,
        "name": body.name,
        "name_folded": folded(body.name),
    }
    row = _write(db, INSERT, values)
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    db.commit()
    return _out(row)


def update(db: Session, actor: Actor, component_id: UUID, version: int, body: ComponentPatch) -> ComponentOut:
    current = _row(db, actor, component_id)
    if current.archived_at is not None:
        raise DomainError(messages.PAYROLL_COMPONENT_ARCHIVED, CONFLICT, "PAYROLL_COMPONENT_ARCHIVED")
    name: str = body.name if body.name is not None else current.name
    values = {"business": actor.business_id, "id": component_id, "version": version, "name": name, "name_folded": folded(name)}
    row = _write(db, UPDATE, values)
    if row is None:
        raise stale()
    db.commit()
    return _out(row)


def set_archived(db: Session, actor: Actor, component_id: UUID, version: int, *, archive: bool) -> ComponentOut:
    """Komponen arsip tidak bisa dipasang lagi; pemasangan yang masih berlaku tetap dihitung sampai diakhiri."""
    current = _row(db, actor, component_id)
    if (current.archived_at is not None) == archive:
        return _out(current)
    row = _write(db, SET_ARCHIVED, {"business": actor.business_id, "id": component_id, "version": version, "archive": archive})
    if row is None:
        raise stale()
    db.commit()
    return _out(row)


def remove(db: Session, actor: Actor, component_id: UUID, version: int) -> None:
    """Menghapus permanen komponen yang belum pernah dipasang ke karyawan atau dihitung di penggajian."""
    _row(db, actor, component_id)
    remove_unused(db, (DELETE, {"business": actor.business_id, "id": component_id, "version": version}))


def assignments(db: Session, actor: Actor, employee_id: UUID) -> EmployeeComponentList:
    employees.get(db, actor, employee_id)
    rows = db.execute(ASSIGNMENTS, {"business": actor.business_id, "employee": employee_id, "limit": MAX_ASSIGNMENTS}).all()
    return EmployeeComponentList(components=[_assignment(row) for row in rows])


def _check_value(component: Row[tuple[object, ...]], *, amount: object, rate: object) -> None:
    wants_rate = component.amount_type == "percent_of_base"
    if wants_rate and (rate is None or amount is not None):
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "rate_percent")
    if not wants_rate and (amount is None or rate is not None):
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "amount")


def assign(db: Session, actor: Actor, employee_id: UUID, body: EmployeeComponentCreate) -> EmployeeComponentOut:
    employees.get(db, actor, employee_id)
    component = _row(db, actor, body.component_id)
    if component.archived_at is not None:
        raise DomainError(messages.PAYROLL_COMPONENT_ARCHIVED, CONFLICT, "PAYROLL_COMPONENT_ARCHIVED", "component_id")
    _check_value(component, amount=body.amount, rate=body.rate_percent)
    values = {
        "business": actor.business_id,
        "employee": employee_id,
        "component": body.component_id,
        "account": actor.account_id,
        "effective_from": body.effective_from,
        "effective_until": body.effective_until,
        "amount": body.amount,
        "rate": body.rate_percent,
    }
    row = db.execute(ASSIGN, values).first()
    assert row is not None  # INSERT ... RETURNING selalu mengembalikan satu baris
    db.commit()
    return _assignment(row)


def change_assignment(db: Session, actor: Actor, employee_id: UUID, assignment_id: UUID, version: int, body: EmployeeComponentPatch) -> EmployeeComponentOut:
    employees.get(db, actor, employee_id)
    current = db.execute(ASSIGNMENT, {"business": actor.business_id, "employee": employee_id, "id": assignment_id}).first()
    if current is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "EMPLOYEE_COMPONENT_NOT_FOUND")
    sent = body.model_fields_set
    amount = body.amount if "amount" in sent else current.amount
    rate = body.rate_percent if "rate_percent" in sent else current.rate_percent
    until = body.effective_until if "effective_until" in sent else current.effective_until
    _check_value(_row(db, actor, current.component_id), amount=amount, rate=rate)
    if until is not None and until < current.effective_from:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "VALIDATION_FAILED", "effective_until")
    values = {"business": actor.business_id, "employee": employee_id, "id": assignment_id, "version": version, "effective_until": until, "amount": amount, "rate": rate}
    row = db.execute(CHANGE_ASSIGNMENT, values).first()
    if row is None:
        raise stale()
    db.commit()
    return _assignment(row)
