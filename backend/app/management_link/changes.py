"""Catatan perubahan toko tertaut yang ditulis trigger database (migrasi m3b5d7f9e24c): dibaca dan dihapus oleh layanan Management.

Dibaca dalam konteks toko (RLS), jadi hanya catatan toko itu yang terlihat; catatan transaksi yang belum commit belum terlihat dan
baru terbaca setelah transaksinya selesai, sehingga penghapusan per ID tidak pernah membuang catatan yang belum diolah.
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

PAGE_LIMIT = 1000
PENDING = text("SELECT id, source, business_day FROM management_changes ORDER BY id LIMIT :limit")
DONE = text("DELETE FROM management_changes WHERE id = ANY(CAST(:ids AS text[]))")
FORGET = text("DELETE FROM management_changes")


@dataclass(frozen=True)
class Change:
    id: str
    source: str
    # Kosong berarti seluruh riwayat sumber itu berubah.
    business_day: date | None


def pending(db: Session) -> list[Change]:
    """Catatan tertua toko konteks transaksi ini, paling banyak PAGE_LIMIT."""
    return [Change(row.id, row.source, row.business_day) for row in db.execute(PENDING, {"limit": PAGE_LIMIT})]


def acknowledge(db: Session, ids: list[str]) -> None:
    """Menghapus catatan yang sudah diolah Management."""
    db.execute(DONE, {"ids": ids})
    db.commit()


def forget(db: Session) -> None:
    """Toko dilepas dari Management: catatan yang belum diolah tidak dibutuhkan lagi, karena tautan baru memulai setup dari awal."""
    db.execute(FORGET)
