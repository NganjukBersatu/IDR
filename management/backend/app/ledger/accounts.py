"""Akun buku besar untuk modul lain: akun sistem lewat kuncinya, dan akun yang lahir dari data modul (misalnya kategori pengeluaran).

Semua fungsi bekerja di usaha aktif sesi database (RLS) dan di dalam transaksi pemanggil; pemanggil yang commit.
"""

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ledger.chart import CASH_KEYS, DEFAULTS, SYSTEM_KEYS

KINDS = frozenset({"asset", "liability", "equity", "income", "cogs", "expense"})
# Akun buatan modul diberi kode di blok tersendiri per jenis, di belakang akun bawaan.
ORIGIN_CODE_PREFIX = {"asset": "1-5", "liability": "2-5", "equity": "3-5", "income": "4-5", "cogs": "5-5", "expense": "6-5"}
ORIGIN_CODE_WIDTH = 3
ORIGIN_CODE_LIMIT = 10**ORIGIN_CODE_WIDTH
NAME_LIMIT = 120

CASH = text(
    "SELECT id, name, system_key FROM ledger_accounts WHERE business_id = mgmt_business() AND archived_at IS NULL "
    "AND (system_key = ANY(:keys) OR origin_type = 'cash_account') ORDER BY code, id LIMIT 500"
)
SEED = text(
    "INSERT INTO ledger_accounts (business_id, system_key, code, kind, name) VALUES (mgmt_business(), :key, :code, :kind, :name) "
    "ON CONFLICT (business_id, system_key) WHERE system_key IS NOT NULL DO NOTHING"
)
SYSTEM_KEYS_PRESENT = text("SELECT system_key FROM ledger_accounts WHERE business_id = mgmt_business() AND system_key IS NOT NULL")
ALL_CODES = text("SELECT code FROM ledger_accounts WHERE business_id = mgmt_business()")
BY_KEYS = text("SELECT system_key, id FROM ledger_accounts WHERE business_id = mgmt_business() AND system_key = ANY(:keys)")
BY_ORIGIN = text("SELECT id, name, archived_at FROM ledger_accounts WHERE business_id = mgmt_business() AND origin_type = :type AND origin_id = :origin")
RENAME = text("UPDATE ledger_accounts SET name = :name, archived_at = NULL WHERE id = :id")
ARCHIVE = text("UPDATE ledger_accounts SET archived_at = now() WHERE business_id = mgmt_business() AND origin_type = :type AND origin_id = :origin AND archived_at IS NULL")
TAKEN_CODES = text("SELECT code FROM ledger_accounts WHERE business_id = mgmt_business() AND code LIKE :prefix")
DELETE_ORIGIN = text("DELETE FROM ledger_accounts WHERE business_id = mgmt_business() AND origin_type = :type AND origin_id = :origin")
INSERT_ORIGIN = text("INSERT INTO ledger_accounts (business_id, origin_type, origin_id, code, kind, name) VALUES (mgmt_business(), :type, :origin, :code, :kind, :name) RETURNING id")
USABLE = text("SELECT id, archived_at FROM ledger_accounts WHERE business_id = mgmt_business() AND id = ANY(CAST(:ids AS uuid[]))")


class UnknownAccountError(LookupError):
    """Kunci akun sistem yang tidak dikenal atau akun yang tidak ada/diarsipkan di usaha ini; selalu kesalahan pemanggil."""


def seed_defaults(db: Session) -> None:
    """Memasang bagan akun bawaan yang belum ada di usaha aktif; aman diulang, dan kode yang sudah dipakai akun lain diganti kode kosong berikutnya."""
    present = {row.system_key for row in db.execute(SYSTEM_KEYS_PRESENT)}
    missing = [account for account in DEFAULTS if account.system_key not in present]
    if not missing:
        return
    taken = {row.code for row in db.execute(ALL_CODES)}
    for account in missing:
        code = account.code if account.code not in taken else next_code(db, account.kind)
        taken.add(code)
        db.execute(SEED, {"key": account.system_key, "code": code, "kind": account.kind, "name": account.name})


def system(db: Session, keys: set[str]) -> dict[str, str]:
    """ID akun untuk setiap kunci sistem yang diminta; bagan bawaan dipasang dulu bila usaha ini belum memilikinya."""
    unknown = keys - SYSTEM_KEYS
    if unknown:
        raise UnknownAccountError(f"system keys tidak dikenal: {sorted(unknown)}")
    found = {row.system_key: str(row.id) for row in db.execute(BY_KEYS, {"keys": sorted(keys)})}
    if len(found) < len(keys):
        seed_defaults(db)
        found = {row.system_key: str(row.id) for row in db.execute(BY_KEYS, {"keys": sorted(keys)})}
    return found


def usable(db: Session, account_ids: set[str], *, allow_archived: bool) -> None:
    """Memastikan semua akun milik usaha ini; akun arsip hanya diterima jurnal otomatis, supaya hitung ulang hari lama tetap ke akun aslinya."""
    if not account_ids:
        return
    rows = db.execute(USABLE, {"ids": sorted(account_ids)}).all()
    found = {str(row.id) for row in rows if allow_archived or row.archived_at is None}
    missing = account_ids - found
    if missing:
        raise UnknownAccountError(f"akun tidak ada atau diarsipkan: {sorted(missing)}")


def next_code(db: Session, kind: str) -> str:
    prefix = ORIGIN_CODE_PREFIX[kind]
    taken = {row.code for row in db.execute(TAKEN_CODES, {"prefix": prefix + "%"})}
    for number in range(ORIGIN_CODE_LIMIT):
        code = f"{prefix}{number:0{ORIGIN_CODE_WIDTH}d}"
        if code not in taken:
            return code
    raise UnknownAccountError(f"blok kode akun {prefix} penuh")


def ensure_for(db: Session, *, origin_type: str, origin_id: str, name: str, kind: str) -> str:
    """Akun milik satu data modul: dibuat bila belum ada, diganti nama dan dibuka lagi bila sudah ada; mengembalikan ID akun.

    Dua permintaan bersamaan untuk data yang sama diselesaikan indeks UNIQUE (business_id, origin_type, origin_id): yang kalah membaca
    akun pemenang lewat savepoint, jadi transaksi pemanggil tetap utuh.
    """
    if kind not in KINDS:
        raise ValueError(f"kind tidak dikenal: {kind}")
    clean_name = name.strip()[:NAME_LIMIT]
    existing = db.execute(BY_ORIGIN, {"type": origin_type, "origin": origin_id}).first()
    if existing is not None:
        if existing.name != clean_name or existing.archived_at is not None:
            db.execute(RENAME, {"id": existing.id, "name": clean_name})
        return str(existing.id)
    try:
        with db.begin_nested():
            created = db.execute(INSERT_ORIGIN, {"type": origin_type, "origin": origin_id, "code": next_code(db, kind), "kind": kind, "name": clean_name})
            return str(created.scalar_one())
    except IntegrityError:
        winner = db.execute(BY_ORIGIN, {"type": origin_type, "origin": origin_id}).first()
        if winner is None:
            raise
        return str(winner.id)


def archive_for(db: Session, *, origin_type: str, origin_id: str) -> None:
    """Mengarsipkan akun milik data modul yang diarsipkan; akun dan jurnalnya tetap ada untuk laporan lama."""
    db.execute(ARCHIVE, {"type": origin_type, "origin": origin_id})


def cash_accounts(db: Session) -> list[tuple[str, str]]:
    """Akun uang yang boleh dipilih sebagai sumber atau tujuan dana: kas bawaan dan rekening yang ditambahkan pemilik (origin_type cash_account)."""
    rows = db.execute(CASH, {"keys": list(CASH_KEYS)}).all()
    if sum(1 for row in rows if row.system_key is not None) < len(CASH_KEYS):
        seed_defaults(db)
        rows = db.execute(CASH, {"keys": list(CASH_KEYS)}).all()
    return [(str(row.id), row.name) for row in rows]
