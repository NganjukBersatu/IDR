"""Cache jumlah saldo per akun untuk laporan; kuncinya memuat generasi buku besar usaha, yang dinaikkan setiap jurnal baru ter-commit.

Nama, kode, dan jenis akun tidak ikut di-cache (selalu dibaca dari database), jadi satu-satunya pemicu pembatalan adalah jurnal baru,
dan jurnal hanya lahir lewat app.ledger.posting.
"""

import json
import secrets
from collections.abc import Callable
from datetime import date
from decimal import Decimal

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core import cache
from app.core.database import BUSINESS_KEY, SessionLocal

# Batas basi bila pembatalan gagal sampai ke Redis; dalam keadaan normal jurnal baru langsung membuat kunci lama tidak terpakai.
TTL_SECONDS = 60
# Acak sekitar 3% supaya banyak kunci tidak kedaluwarsa bersamaan (aturan 20.3.3).
TTL_JITTER_SECONDS = 2
CHANGED_KEY = "ledger_changed_businesses"

Sums = dict[str, tuple[Decimal, Decimal, Decimal]]


def _generation_key(business_id: str) -> str:
    return f"ledger-generation:{business_id}"


def mark_changed(db: Session) -> None:
    """Dipanggil saat jurnal ditulis; generasi baru dinaikkan sesudah transaksinya commit."""
    business_id = db.info.get(BUSINESS_KEY, "")
    if business_id:
        db.info.setdefault(CHANGED_KEY, set()).add(business_id)


@event.listens_for(SessionLocal, "after_commit")
def _bump_generations(session: Session) -> None:
    for business_id in session.info.pop(CHANGED_KEY, set()):
        cache.increment(_generation_key(business_id))


@event.listens_for(SessionLocal, "after_rollback")
def _forget_changes(session: Session) -> None:
    session.info.pop(CHANGED_KEY, None)


def sums(db: Session, *, start: date, end: date, outlet_id: str | None, load: Callable[[], Sums]) -> Sums:
    """Jumlah dari cache bila ada; sesi yang sedang menulis jurnal selalu membaca database supaya melihat tulisannya sendiri."""
    business_id = db.info.get(BUSINESS_KEY, "")
    if not business_id or business_id in db.info.get(CHANGED_KEY, set()):
        return load()
    generation = cache.read(_generation_key(business_id)) or "0"
    key = f"balance-sums:{business_id}:{generation}:{start.isoformat()}:{end.isoformat()}:{outlet_id or 'all'}"
    cached = cache.read(key)
    if cached is not None:
        return {account: (Decimal(opening), Decimal(debit), Decimal(credit)) for account, (opening, debit, credit) in json.loads(cached).items()}
    loaded = load()
    cache.write(key, json.dumps({account: [str(amount) for amount in amounts] for account, amounts in loaded.items()}), TTL_SECONDS + secrets.randbelow(TTL_JITTER_SECONDS + 1))
    return loaded
