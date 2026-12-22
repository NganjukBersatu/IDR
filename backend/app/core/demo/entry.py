"""Pintu masuk demo dari aplikasi: perangkat kasir demo dan karyawan demo tanpa kode pasang, hanya saat mode demo menyala.

Pemanggil wajib memastikan saklar demo aktif, sehingga sesi database sudah membaca dan menulis skema demo; semua yang dibuat di sini
ikut terhapus saat demo dimatikan.
"""
import secrets
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import CHANNEL_BEARER, start_session
from app.core.clock import now
from app.core.devices import device_mode, print_routing
from app.core.devices.pairing import TOKEN_BYTES, Hardware
from app.core.security import hash_token
from app.models.device import MODE_CASHIER, REGISTERED, Device
from app.models.outlet import Outlet
from app.models.user import User

DEVICE_NAME = "Tablet Demo"
DEVICE_SECTION = "kasir"
SESSION_LABEL = "Perangkat demo"
# Akun kasir demo dari seed penjualan; tablet dan HP memakai orang berbeda supaya tamu melihat dua karyawan.
OPERATIONAL_USERNAME = "demo.kasir1"
EMPLOYEE_USERNAME = "demo.kasir2"


class DemoAccountMissing(Exception):
    """Snapshot demo tidak memuat akun yang dibutuhkan; snapshot dibangun ulang dengan scripts/demo_snapshot.py."""


@dataclass(frozen=True)
class OperationalEntry:
    device: Device
    device_token: str
    cashier: User
    cashier_token: str


def operational(db: Session, hardware: Hardware) -> OperationalEntry:
    """Perangkat Mode Kasir baru di cabang demo, langsung dipegang kasir demo, seperti tablet yang sudah dipasangkan lalu dipindai QR-nya."""
    cashier = _account(db, OPERATIONAL_USERNAME)
    outlet_id = cashier.outlet_id or db.scalar(select(Outlet.id).order_by(Outlet.created_at, Outlet.id).limit(1))
    if outlet_id is None:
        raise DemoAccountMissing("cabang")
    device = Device(outlet_id=outlet_id, name=DEVICE_NAME, section=DEVICE_SECTION, status=REGISTERED)
    db.add(device)
    db.flush()
    device_mode.configure(db, device, MODE_CASHIER, [])
    device_token = secrets.token_urlsafe(TOKEN_BYTES)
    device.token_hash = hash_token(device_token)
    device.android_id = hardware.android_id
    device.serial = hardware.serial
    device.brand = hardware.brand
    device.model = hardware.model
    device.paired_at = now()
    print_routing.sync_used(db, outlet_id)
    db.commit()
    cashier_token, _ = start_session(db, cashier, CHANNEL_BEARER, SESSION_LABEL)
    return OperationalEntry(device=device, device_token=device_token, cashier=cashier, cashier_token=cashier_token)


def employee(db: Session) -> tuple[User, str, int]:
    """Masuk sebagai karyawan demo di aplikasi karyawan; kembalian sama dengan masuk biasa: akun, token, dan umur sesi dalam detik."""
    person = _account(db, EMPLOYEE_USERNAME)
    token, lifetime = start_session(db, person, CHANNEL_BEARER, SESSION_LABEL)
    return person, token, lifetime


def _account(db: Session, username: str) -> User:
    user = db.scalar(select(User).where(User.username == username, User.deleted_at.is_(None), User.is_active.is_(True)))
    if user is None:
        raise DemoAccountMissing(username)
    return user
