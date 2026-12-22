"""Mengubah, mengarsipkan, dan menghapus akun bagan akun dengan aturan yang menjaga riwayat keuangan."""

import re
from typing import Any

from psycopg import errors as pg_errors
from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import messages
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.ledger import accounts
from app.ledger.schemas import AccountDetailOut, AccountOut, AccountPatch

OWNER_ACCOUNT = "owner_account"
# Akun yang namanya dan statusnya mengikuti data asalnya; mengubahnya di sini akan tertimpa lagi.
FOLLOWS_SOURCE = {"expense_category": "kategori pengeluaran"}
CODE_PATTERN = re.compile(r"^[0-9]{1,3}(-[0-9]{1,4}){0,3}$")
# Nama tabel pemakai akun dalam bahasa pemilik usaha, untuk pesan saat akun tidak bisa dihapus.
USERS = {
    "capital_movements": "catatan modal dan prive",
    "fixed_assets": "aset tetap",
    "loan_payments": "pembayaran pinjaman",
    "loans": "pinjaman",
    "opening_balance_lines": "saldo awal",
    "operating_expenses": "pengeluaran operasional",
    "other_receipts": "penerimaan lain",
    "payroll_payments": "pembayaran gaji",
    "tax_payments": "setoran pajak",
    "payment_method_accounts": "metode bayar",
    "expense_categories": "kategori pengeluaran",
    "journal_lines": "jurnal",
}

ONE = text("SELECT id, code, name, kind, system_key, origin_type, archived_at IS NOT NULL AS archived FROM ledger_accounts WHERE business_id = mgmt_business() AND id = :id")
ONE_LOCKED = text("SELECT id, code, name, kind, system_key, origin_type, archived_at IS NOT NULL AS archived FROM ledger_accounts WHERE business_id = mgmt_business() AND id = :id FOR UPDATE")
CODE_OWNER = text("SELECT name FROM ledger_accounts WHERE business_id = mgmt_business() AND code = :code AND id <> CAST(:id AS uuid)")
HAS_ENTRIES = text("SELECT EXISTS (SELECT 1 FROM journal_lines WHERE business_id = mgmt_business() AND account_id = :id)")
UPDATE = text(
    "UPDATE ledger_accounts SET name = :name, code = :code, kind = :kind, "
    "archived_at = CASE WHEN :archived THEN coalesce(archived_at, now()) ELSE NULL END WHERE business_id = mgmt_business() AND id = :id"
)
DELETE = text("DELETE FROM ledger_accounts WHERE business_id = mgmt_business() AND id = :id")


def origin_of(row: Row[Any]) -> str:
    if row.system_key is not None:
        return "system"
    return "owner" if row.origin_type == OWNER_ACCOUNT else "linked"


def to_out(row: Row[Any]) -> AccountOut:
    return AccountOut(
        id=str(row.id),
        code=row.code,
        name=row.name,
        kind=row.kind,
        system=row.system_key is not None,
        system_key=row.system_key,
        editable=row.origin_type == OWNER_ACCOUNT,
        archived=row.archived,
        origin=origin_of(row),  # type: ignore[arg-type]  # nilainya dibatasi origin_of
    )


def _fetch(db: Session, account_id: str, *, lock: bool = False) -> Row[Any]:
    row = db.execute(ONE_LOCKED if lock else ONE, {"id": account_id}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "ACCOUNT_NOT_FOUND")
    return row


def get(db: Session, account_id: str) -> AccountDetailOut:
    row = _fetch(db, account_id)
    used = bool(db.execute(HAS_ENTRIES, {"id": account_id}).scalar())
    return AccountDetailOut(**to_out(row).model_dump(), has_entries=used)


def check_code(db: Session, code: str, account_id: str) -> str:
    clean = code.strip()
    if not CODE_PATTERN.match(clean):
        raise DomainError(messages.ACCOUNT_CODE_INVALID, BAD_REQUEST, "ACCOUNT_CODE_INVALID", "code")
    holder = db.execute(CODE_OWNER, {"code": clean, "id": account_id}).scalar()
    if holder is not None:
        raise DomainError(messages.ACCOUNT_CODE_TAKEN.format(name=holder), CONFLICT, "ACCOUNT_CODE_TAKEN", "code")
    return clean


def create(db: Session, *, name: str, kind: str, code: str | None, origin_id: str) -> str:
    clean_code = check_code(db, code, "00000000-0000-0000-0000-000000000000") if code else None
    account_id = accounts.ensure_for(db, origin_type=OWNER_ACCOUNT, origin_id=origin_id, name=name, kind=kind)
    if clean_code is not None:
        db.execute(text("UPDATE ledger_accounts SET code = :code WHERE business_id = mgmt_business() AND id = :id"), {"code": clean_code, "id": account_id})
    return account_id


def change(db: Session, account_id: str, body: AccountPatch) -> AccountDetailOut:
    row = _fetch(db, account_id, lock=True)
    source = FOLLOWS_SOURCE.get(row.origin_type or "")
    origin = origin_of(row)
    name = row.name if body.name is None else body.name.strip()
    if name != row.name and source is not None:
        raise DomainError(messages.ACCOUNT_NAME_FOLLOWS_SOURCE.format(source=source), CONFLICT, "ACCOUNT_NAME_FOLLOWS_SOURCE", "name")
    archived = row.archived if body.archived is None else body.archived
    # Akun pencatatan otomatis boleh diganti nama dan kodenya, tetapi harus tetap aktif.
    if archived != row.archived and origin == "system":
        raise DomainError(messages.ACCOUNT_NOT_EDITABLE, CONFLICT, "ACCOUNT_NOT_EDITABLE", "archived")
    if archived != row.archived and source is not None:
        raise DomainError(messages.ACCOUNT_ARCHIVE_FOLLOWS_SOURCE.format(source=source), CONFLICT, "ACCOUNT_ARCHIVE_FOLLOWS_SOURCE", "archived")
    code = row.code if body.code is None else check_code(db, body.code, account_id)
    kind = row.kind if body.kind is None else body.kind
    if kind != row.kind and (origin != "owner" or db.execute(HAS_ENTRIES, {"id": account_id}).scalar() or _in_use_elsewhere(db, account_id)):
        raise DomainError(messages.ACCOUNT_KIND_LOCKED, CONFLICT, "ACCOUNT_KIND_LOCKED", "kind")
    db.execute(UPDATE, {"id": account_id, "name": name, "code": code, "kind": kind, "archived": archived})
    db.commit()
    return get(db, account_id)


def _blocking_table(db: Session, account_id: str, *, keep: bool) -> str | None:
    """Tabel pertama yang masih merujuk akun ini; penghapusan dicoba di savepoint dan dibatalkan bila keep=False."""
    try:
        with db.begin_nested() as attempt:
            db.execute(DELETE, {"id": account_id})
            if not keep:
                attempt.rollback()
    except IntegrityError as error:
        if isinstance(error.orig, pg_errors.ForeignKeyViolation):
            return error.orig.diag.table_name or ""
        raise
    return None


def _in_use_elsewhere(db: Session, account_id: str) -> bool:
    return _blocking_table(db, account_id, keep=False) is not None


def remove(db: Session, account_id: str) -> None:
    """Menghapus permanen akun buatan pemilik yang belum punya catatan; selain itu ditolak dengan alasan yang jelas."""
    row = _fetch(db, account_id, lock=True)
    origin = origin_of(row)
    if origin == "system":
        raise DomainError(messages.ACCOUNT_DELETE_NOT_ALLOWED, CONFLICT, "ACCOUNT_DELETE_NOT_ALLOWED")
    if origin == "linked":
        source = FOLLOWS_SOURCE.get(row.origin_type or "", "pengaturan asalnya")
        raise DomainError(messages.ACCOUNT_DELETE_LINKED.format(source=source), CONFLICT, "ACCOUNT_DELETE_LINKED")
    if db.execute(HAS_ENTRIES, {"id": account_id}).scalar():
        raise DomainError(messages.ACCOUNT_HAS_ENTRIES, CONFLICT, "ACCOUNT_HAS_ENTRIES")
    blocker = _blocking_table(db, account_id, keep=True)
    if blocker is not None:
        db.rollback()
        users = USERS.get(blocker, "catatan lain")
        raise DomainError(messages.ACCOUNT_IN_USE.format(users=users), CONFLICT, "ACCOUNT_IN_USE")
    db.commit()
