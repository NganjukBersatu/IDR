"""Isi awal setiap toko baru: satuan standar dan stasiun Kasir, yang dulu hanya dibuat migrasi untuk toko yang sudah ada saat itu.

Dipanggil saat toko mendapat pemilik pertamanya (scripts/create_owner.write_owner), di dalam konteks toko itu; aman diulang.
"""
import uuid

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.models.category import Unit
from app.models.station import Station, StationKind

# Sama dengan migrasi t5y7q9s1m983_standard_units; migrasi tetap memegang salinannya sendiri karena riwayat migrasi tidak berubah.
STANDARD_UNITS = ("gram", "kg", "ml", "liter", "pcs", "pack", "botol", "kotak")
CASHIER_STATION_NAME = "Kasir"


def seed_defaults(db: Session) -> None:
    """Melengkapi yang belum ada di toko konteks; pemanggil yang melakukan commit."""
    known = set(db.scalars(select(func.lower(Unit.name))).all())
    for name in STANDARD_UNITS:
        if name not in known:
            db.add(Unit(id=str(uuid.uuid4()), name=name))
    if not db.scalar(select(exists().where(Station.kind == StationKind.HANDOVER))):
        last = db.scalar(select(func.max(Station.position))) or 0
        db.add(Station(name=CASHIER_STATION_NAME, kind=StationKind.HANDOVER, position=last + 1))
    db.flush()
