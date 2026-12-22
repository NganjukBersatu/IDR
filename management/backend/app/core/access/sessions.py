"""Sesi masuk berbasis cookie: token acak di cookie, hanya hash-nya yang disimpan, berakhir setelah menganggur atau mencapai batas mutlak."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import act_as
from app.core.settings import settings

COOKIE = "__Host-mgmt_session"
# 256 bit acak (aturan 10.5.7).
TOKEN_BYTES = 32
DEVICE_LABEL_LENGTH = 160
# Waktu terakhir dipakai cukup diperbarui per menit, supaya setiap permintaan tidak menulis ke database.
TOUCH_STEP = timedelta(minutes=1)

FIND = text("SELECT account_id, business_id, last_seen_at, expires_at, remembered FROM mgmt_session(:id)")
INSERT = text(
    "INSERT INTO account_sessions (id, account_id, business_id, store_link_id, expires_at, device_label, remembered) VALUES (:id, :account, :business, :link, :expires, :device, :remembered)"
)
TOUCH = text("UPDATE account_sessions SET last_seen_at = :now WHERE id = :id")
REVOKE = text("UPDATE account_sessions SET revoked_at = :now WHERE id = :id AND revoked_at IS NULL")
SWITCH = text("UPDATE account_sessions SET business_id = :business WHERE id = :id")


def _now() -> datetime:
    return datetime.now(UTC)


def hashed(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start(db: Session, *, account_id: str, business_id: str | None, store_link_id: str | None, device_label: str | None, remembered: bool) -> tuple[str, int]:
    """Membuat sesi baru (pemanggil yang commit) dan mengembalikan token beserta umur cookie dalam detik; store_link_id adalah toko tempat sesi masuk."""
    token = secrets.token_urlsafe(TOKEN_BYTES)
    lifetime = timedelta(days=settings.session_remember_days) if remembered else timedelta(minutes=settings.session_absolute_minutes)
    act_as(db, account_id=account_id, business_id=business_id)
    device = (device_label or "")[:DEVICE_LABEL_LENGTH] or None
    db.execute(INSERT, {"id": hashed(token), "account": account_id, "business": business_id, "link": store_link_id, "expires": _now() + lifetime, "device": device, "remembered": remembered})
    return token, int(lifetime.total_seconds())


def find(db: Session, token: str) -> tuple[str, str, str | None] | None:
    """(id sesi, akun, usaha aktif) untuk sesi yang masih berlaku; sesi menganggur (kecuali yang diingat) atau kedaluwarsa dicabut dan dianggap tidak ada."""
    session_id = hashed(token)
    row = db.execute(FIND, {"id": session_id}).first()
    if row is None:
        return None
    current = _now()
    idle_limit = row.last_seen_at + timedelta(minutes=settings.session_idle_minutes)
    act_as(db, account_id=str(row.account_id), business_id=None)
    if current >= row.expires_at or (not row.remembered and current >= idle_limit):
        db.execute(REVOKE, {"id": session_id, "now": current})
        db.commit()
        return None
    if current - row.last_seen_at >= TOUCH_STEP:
        db.execute(TOUCH, {"id": session_id, "now": current})
        db.commit()
    return session_id, str(row.account_id), str(row.business_id) if row.business_id else None


def end(db: Session, session_id: str) -> None:
    db.execute(REVOKE, {"id": session_id, "now": _now()})


def switch_business(db: Session, session_id: str, business_id: str) -> None:
    db.execute(SWITCH, {"id": session_id, "business": business_id})


def set_cookie(response: Response, token: str, seconds: int) -> None:
    # Lax, bukan Strict: tautan dari situs lain (misalnya web admin toko) tetap membuka halaman dalam keadaan masuk (aturan 10.8.1).
    response.set_cookie(COOKIE, token, max_age=seconds, path="/", secure=True, httponly=True, samesite="lax")


def clear_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="lax")
