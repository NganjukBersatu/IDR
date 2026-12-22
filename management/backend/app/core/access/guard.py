"""Penjaga setiap permintaan: sesi, usaha aktif, izin peran, dan perlindungan tulis lintas situs, di satu tempat."""

from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access import sessions
from app.core.access.actor import Actor
from app.core.access.permissions import ALL_KEYS, OWNER_ROLE_KEY, effective
from app.core.database import SessionLocal, act_as, get_db
from app.core.errors import FORBIDDEN, UNAUTHENTICATED, DomainError

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
OWN_SITE = frozenset({"same-origin", "none"})
MEMBERSHIP = text(
    "SELECT r.permissions, r.system_key, m.outlet_ids FROM business_members m JOIN roles r ON r.business_id = m.business_id AND r.id = m.role_id "
    "WHERE m.business_id = :business AND m.account_id = :account AND m.revoked_at IS NULL AND r.archived_at IS NULL"
)


def refuse_cross_site_write(request: Request) -> None:
    """Tulis hanya dari halaman produk sendiri (aturan 10.9.1); peramban lama tanpa Sec-Fetch-Site diperiksa dari Origin."""
    if request.method in SAFE_METHODS:
        return
    fetch_site = request.headers.get("sec-fetch-site")
    if fetch_site is not None:
        if fetch_site not in OWN_SITE:
            raise DomainError(messages.PERMISSION_DENIED, FORBIDDEN, "CROSS_SITE_WRITE")
        return
    origin = request.headers.get("origin")
    if origin is not None and origin != f"{request.url.scheme}://{request.headers.get('host', '')}":
        raise DomainError(messages.PERMISSION_DENIED, FORBIDDEN, "CROSS_SITE_WRITE")


def _actor(request: Request, db: Session) -> Actor:
    token = request.cookies.get(sessions.COOKIE)
    found = sessions.find(db, token) if token else None
    if found is None:
        raise DomainError(messages.SESSION_ENDED, UNAUTHENTICATED, "SESSION_ENDED")
    session_id, account_id, business_id = found
    if business_id is None:
        return Actor(account_id, session_id, None, frozenset(), frozenset())
    act_as(db, account_id=account_id, business_id=business_id)
    membership = db.execute(MEMBERSHIP, {"business": business_id, "account": account_id}).first()
    db.commit()
    if membership is None:
        act_as(db, account_id=account_id, business_id=None)
        return Actor(account_id, session_id, None, frozenset(), frozenset())
    permissions = ALL_KEYS if membership.system_key == OWNER_ROLE_KEY else effective(frozenset(membership.permissions))
    return Actor(account_id, session_id, business_id, permissions, frozenset(str(outlet) for outlet in membership.outlet_ids))


def signed_in_briefly(request: Request) -> Actor:
    """Untuk aliran panjang: sesi diperiksa dengan koneksi database sendiri yang langsung dilepas, bukan ditahan selama aliran terbuka."""
    with SessionLocal() as db:
        return _actor(request, db)


def signed_in(request: Request, db: Session = Depends(get_db)) -> Actor:
    """Akun yang sudah masuk, dengan atau tanpa usaha aktif; transaksi berikutnya di `db` membawa akun dan usahanya."""
    refuse_cross_site_write(request)
    return _actor(request, db)


def requires(permission: str) -> Callable[..., Actor]:
    """Dependensi rute: akun anggota usaha aktif yang perannya memuat izin itu."""

    def check(actor: Actor = Depends(signed_in)) -> Actor:
        if actor.business_id is None:
            raise DomainError(messages.BUSINESS_UNKNOWN, FORBIDDEN, "NO_ACTIVE_BUSINESS")
        if not actor.can(permission):
            raise DomainError(messages.PERMISSION_DENIED, FORBIDDEN, "PERMISSION_DENIED")
        return actor

    return check
