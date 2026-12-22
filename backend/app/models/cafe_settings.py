from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, DateTime, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import now
from app.core.database import Base


class CafeSettings(Base):
    __tablename__ = "cafe_settings"

    outlet_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    complaint_number: Mapped[str] = mapped_column(String(40), default="")
    wifi: Mapped[list] = mapped_column(JSON, default=list)
    wifi_password: Mapped[str] = mapped_column(String(120), default="")
    social: Mapped[list] = mapped_column(JSON, default=list)
    receipt_greeting: Mapped[str] = mapped_column(String(200), default="")
    # Serving stages of the branch board; empty means the default pair, see app.core.orders.stages.
    order_stages: Mapped[list | None] = mapped_column(JSON, nullable=True)
    late_tolerance_minutes: Mapped[int] = mapped_column(Integer)
    late_penalty_per_minute: Mapped[int] = mapped_column(Integer)
    auto_close_after_hours: Mapped[int] = mapped_column(Integer)
    cost_markup_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    target_margin_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    tax_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    service_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    # Jenis yang dipilih kasir saat pesanan baru dimulai; kode sama dengan app.core.orders.order_types.
    default_order_type: Mapped[str] = mapped_column(Text, default="free_table", server_default="free_table")
    # Logo struk unggahan cabang (PNG hitam-putih selebar 200 titik, tinggi kelipatan 8); kosong berarti logo bawaan aplikasi tablet.
    receipt_logo_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Naik setiap logo diganti atau dihapus, supaya tablet tahu printer harus menyimpan logo baru.
    receipt_logo_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
