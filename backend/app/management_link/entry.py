"""Masuk ke Management dengan akun toko: toko dikenali dari alamat Management yang dibuka, lalu nama pengguna dan kata sandinya diperiksa.

Aturan pemeriksaannya sama dengan masuk web admin (hitungan salah yang sama, jawaban seragam), tetapi tidak membuat sesi POS: sesinya
milik Management. Izin dibaca setelah kata sandi benar, jadi akun tanpa izin tidak bisa ditemukan dengan menebak nama pengguna.
"""
from dataclasses import dataclass
from urllib.parse import urlsplit

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.auth import service as auth
from app.core import stores
from app.core.errors import DomainError
from app.core.settings import settings
from app.management_link import changes
from app.models.outlet import Outlet

PERMISSION_ENTER = "management.masuk"
PERMISSION_LINK = "management.tautkan"
BAD_REQUEST = 400
FORBIDDEN = 403
STORE_REQUIRED = "Several stores share this Management address; the store code is required"
ACCESS_DENIED = "This account may not enter Management"
# Toko yang boleh ditautkan usaha pemilik toko `via`: toko itu sendiri dan yang segrup menurut operator.
GROUP_STORES = text(
    "SELECT id, name FROM stores WHERE management_enabled AND status = :active AND (id = ANY(:via) "
    "OR management_group IN (SELECT v.management_group FROM stores v WHERE v.id = ANY(:via) AND v.management_group IS NOT NULL)) ORDER BY name, id LIMIT 100"
)
# Toko aktif yang Management-nya menyala di alamat itu; dua baris cukup untuk tahu apakah tokonya tunggal.
STORES_AT = text(
    "SELECT id FROM stores WHERE management_enabled AND status = :active AND coalesce(management_web_url, :shared) = :origin "
    "AND (CAST(:slug AS text) IS NULL OR slug = CAST(:slug AS text)) ORDER BY id LIMIT 2"
)
STORE_NAME = text("SELECT name FROM stores WHERE id = :store")
# Pengguna yang boleh mengaktifkan toko menandai toko ini terbuka bagi penarik data Management; tanda yang sudah ada tidak diubah.
MARK_LINKED = text("INSERT INTO management_links (linked_by_id) VALUES (:user) ON CONFLICT (store_id) DO NOTHING")
IS_LINKED = text("SELECT 1 FROM management_links")
IS_ENABLED = text("SELECT management_enabled FROM stores WHERE id = current_setting('app.store_id', true)")
WEB_URL = text("SELECT coalesce(management_web_url, nullif(:shared, '')) FROM stores WHERE management_enabled AND id = current_setting('app.store_id', true)")
UNLINK = text("DELETE FROM management_links")
OUTLET_LIMIT = 500


@dataclass(frozen=True)
class Linked:
    store_name: str
    outlets: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Entry:
    store_id: str
    store_name: str
    user_id: str
    user_name: str
    can_link: bool
    outlets: tuple[tuple[str, str], ...]
    remembered: bool


def store_at(db: Session, origin: str, slug: str | None) -> str | None:
    """Toko yang dibuka alamat Management itu; kode toko diminta bila hasilnya lebih dari satu."""
    found = db.execute(STORES_AT, {"active": stores.ACTIVE, "shared": settings.management_web_url, "origin": origin, "slug": slug}).scalars().all()
    # Transaksi berikutnya dibuka pemanggil di dalam konteks toko yang ditemukan.
    db.rollback()
    if len(found) > 1:
        raise DomainError(STORE_REQUIRED, status=BAD_REQUEST, code="STORE_REQUIRED", field="store")
    return found[0] if found else None


def admin_url(db: Session, claimed: str | None, store_id: str) -> str | None:
    """Alamat web admin kiriman Management, diterima hanya bila host-nya terdaftar milik toko itu; dipanggil di luar konteks toko."""
    if claimed is None:
        return None
    # Hanya host terdaftar: kelonggaran deploy satu toko di stores.for_host akan menerima alamat asing sebagai tujuan tautan.
    owner = db.execute(stores.BY_HOST, {"host": urlsplit(claimed).netloc}).first()
    db.rollback()
    return claimed if owner is not None and owner.id == store_id else None


def sign_in(db: Session, store_id: str, username: str, password: str, remembered: bool) -> Entry:
    """Dipanggil di dalam konteks toko itu; menolak dengan aturan masuk web admin, lalu memeriksa izin Management."""
    user = auth.authenticate(db, username, password)
    db.commit()
    if not user.allows(PERMISSION_ENTER):
        raise DomainError(ACCESS_DENIED, status=FORBIDDEN, code="MANAGEMENT_ACCESS_DENIED")
    can_link = user.allows(PERMISSION_LINK)
    if can_link:
        db.execute(MARK_LINKED, {"user": user.id})
        db.commit()
    store_name = db.execute(STORE_NAME, {"store": store_id}).scalar_one()
    return Entry(store_id, store_name, user.id, user.name or user.username, can_link, _outlets(db), remembered)


def is_enabled(db: Session) -> bool:
    """Apakah operator menyalakan Management untuk toko konteks transaksi ini; mati bagi toko yang hanya memakai kasir."""
    return db.execute(IS_ENABLED).scalar() is True


def web_url(db: Session) -> str | None:
    """Alamat web Management toko konteks transaksi ini; kosong bila Management belum dinyalakan atau alamatnya belum dipasang."""
    return db.execute(WEB_URL, {"shared": settings.management_web_url}).scalar() or None


def is_linked(db: Session) -> bool:
    """Apakah toko konteks transaksi ini sudah diaktifkan di Management."""
    return db.execute(IS_LINKED).first() is not None


def group_stores(db: Session, via: list[str]) -> list[tuple[str, str]]:
    """Dibaca di luar konteks toko; `via` berisi toko yang sudah dimiliki usaha peminta."""
    found = db.execute(GROUP_STORES, {"active": stores.ACTIVE, "via": via}).all()
    db.rollback()
    return [(row.id, row.name) for row in found]


def link(db: Session, store_id: str) -> Linked:
    """Menyalakan tanda aktif toko konteks transaksi ini; haknya sudah diperiksa lewat grup toko."""
    db.execute(MARK_LINKED, {"user": None})
    db.commit()
    return Linked(db.execute(STORE_NAME, {"store": store_id}).scalar_one(), _outlets(db))


def _outlets(db: Session) -> tuple[tuple[str, str], ...]:
    rows = db.execute(select(Outlet.id, Outlet.name).where(Outlet.is_active.is_(True)).order_by(Outlet.name, Outlet.id).limit(OUTLET_LIMIT)).all()
    return tuple((row.id, row.name) for row in rows)


def unlink(db: Session) -> None:
    """Mencabut tanda aktif toko konteks transaksi ini (RLS membatasi ke toko itu)."""
    db.execute(UNLINK)
    changes.forget(db)
    db.commit()
