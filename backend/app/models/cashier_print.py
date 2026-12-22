from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import now
from app.core.database import Base


class CashierSlot(StrEnum):
    """Empat slot cetak Mode Kasir; tidak ada hubungannya dengan stasiun Mode Stasiun."""

    RECEIPT = "receipt"
    BAR = "bar"
    KITCHEN = "kitchen"
    WAITER = "waiter"


# Slot yang menerima menu menurut kategorinya; waiter menerima seluruh pesanan.
CATEGORY_SLOTS = (CashierSlot.BAR, CashierSlot.KITCHEN)


# Pengaturan satu slot cetak pada satu tablet Mode Kasir; ref_id adalah identitas slot yang dipakai tablet untuk mengingat printernya.
class CashierPrintSlot(Base):
    __tablename__ = "cashier_print_slots"

    device_id: Mapped[str] = mapped_column(Text, primary_key=True)
    slot: Mapped[CashierSlot] = mapped_column(Text, primary_key=True)
    ref_id: Mapped[str] = mapped_column(Text, server_default=text("gen_random_uuid()::text"))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    has_cutter: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# Identitas slot Bar, Dapur, dan Waiter di satu cabang; semua tablet Mode Kasir cabang itu memakai ID yang sama untuk slot yang sama.
class CashierOutletSlot(Base):
    __tablename__ = "cashier_print_outlet_slots"

    outlet_id: Mapped[str] = mapped_column(Text, primary_key=True)
    slot: Mapped[CashierSlot] = mapped_column(Text, primary_key=True)
    id: Mapped[str] = mapped_column(Text, server_default=text("gen_random_uuid()::text"))


# Kategori menu yang masuk ke Bar atau Dapur Mode Kasir di satu cabang, menunjuk ID slotnya; satu kategori hanya di satu slot.
class CashierPrintCategory(Base):
    __tablename__ = "cashier_print_categories"

    outlet_id: Mapped[str] = mapped_column(Text, primary_key=True)
    category_id: Mapped[str] = mapped_column(Text, primary_key=True)
    slot_id: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
