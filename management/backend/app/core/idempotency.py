"""Kunci idempotensi untuk POST dan PATCH yang bisa diulang (aturan 4.13 dan 17.5.2).

Baris kunci ditulis di transaksi yang sama dengan perubahannya, jadi jawaban tersimpan hanya ada bila perubahan benar-benar commit;
permintaan yang gagal validasi ikut tergulung dan bisa dicoba lagi dengan kunci yang sama. Dua kiriman bersamaan dengan kunci sama
diwasiti indeks UNIQUE: yang kedua menunggu paling lama lock_timeout, lalu dijawab 409 tanpa menyimpan apa pun (aturan 17.5.3).
"""

import hashlib
import json
import re
from typing import TypeVar

from fastapi import Header
from psycopg import errors as pg_errors
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core import messages
from app.core.errors import BAD_REQUEST, CONFLICT, DomainError

KEY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,255}$")
# Kunci kedaluwarsa boleh dipakai ulang; isinya ditimpa di baris yang sama.
CLAIM = text(
    "INSERT INTO idempotency_keys (business_id, account_id, idempotency_key, request_hash) VALUES (mgmt_business(), :account, :key, :hash) "
    "ON CONFLICT (business_id, idempotency_key) DO UPDATE SET account_id = excluded.account_id, request_hash = excluded.request_hash, "
    "created_at = now(), expires_at = now() + interval '24 hours', response_body = NULL "
    "WHERE idempotency_keys.expires_at <= now() RETURNING id"
)
STORED = text("SELECT account_id, request_hash, response_body FROM idempotency_keys WHERE business_id = mgmt_business() AND idempotency_key = :key")
# Indeks expires_at membuat setiap putaran hanya membaca baris yang memang kedaluwarsa.
CLEANUP = text(
    "DELETE FROM idempotency_keys WHERE id IN (SELECT id FROM idempotency_keys WHERE business_id = mgmt_business() AND expires_at <= now() "
    "ORDER BY expires_at LIMIT :limit FOR UPDATE SKIP LOCKED) RETURNING id"
)
T = TypeVar("T", bound=BaseModel)
REMEMBER = text("UPDATE idempotency_keys SET response_body = CAST(:body AS jsonb) WHERE business_id = mgmt_business() AND idempotency_key = :key")


def idempotency_key(key: str = Header(alias="Idempotency-Key", max_length=255)) -> str:
    """Dependensi rute: kunci acak dari klien, dibuat sekali per niat pengguna dan dipakai ulang saat mencoba lagi."""
    if KEY_PATTERN.match(key) is None:
        raise DomainError(messages.REQUEST_INVALID, BAD_REQUEST, "IDEMPOTENCY_KEY_INVALID")
    return key


def _fingerprint(scope: str, payload: BaseModel) -> str:
    canonical = json.dumps({"scope": scope, "body": payload.model_dump(mode="json")}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def replay(db: Session, *, account_id: str, key: str, scope: str, payload: BaseModel, answer: type[T]) -> T | None:
    """Mengklaim kunci untuk permintaan ini; mengembalikan jawaban tersimpan bila permintaan yang sama sudah pernah selesai."""
    fingerprint = _fingerprint(scope, payload)
    try:
        claimed = db.execute(CLAIM, {"account": account_id, "key": key, "hash": fingerprint}).first()
    except OperationalError as error:
        db.rollback()
        if not isinstance(error.orig, pg_errors.LockNotAvailable):
            raise
        raise DomainError(messages.REQUEST_IN_PROGRESS, CONFLICT, "IDEMPOTENCY_IN_PROGRESS") from error
    if claimed is not None:
        return None
    stored = db.execute(STORED, {"key": key}).first()
    if stored is None or str(stored.account_id) != account_id or stored.request_hash != fingerprint or stored.response_body is None:
        db.rollback()
        raise DomainError(messages.IDEMPOTENCY_KEY_REUSED, CONFLICT, "IDEMPOTENCY_KEY_REUSED")
    db.rollback()
    return answer.model_validate(stored.response_body)


def remember(db: Session, *, key: str, result: BaseModel) -> None:
    """Menyimpan jawaban di transaksi perubahan; pemanggil yang commit."""
    db.execute(REMEMBER, {"key": key, "body": result.model_dump_json()})


def cleanup_expired(db: Session, limit: int) -> int:
    """Satu batch pembersihan kunci kedaluwarsa di usaha aktif; mengembalikan jumlah yang dihapus, pemanggil yang commit dan mengulang."""
    if limit < 1:
        raise ValueError("limit minimal 1")
    return len(db.execute(CLEANUP, {"limit": limit}).all())
