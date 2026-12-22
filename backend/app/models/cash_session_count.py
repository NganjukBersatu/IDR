import uuid

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CashSessionCount(Base):
    """Jumlah lembar atau keping satu pecahan yang dihitung kasir saat menutup sesi; store_id diisi database dari konteks toko."""

    __tablename__ = "cash_session_counts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    cash_session_id: Mapped[str] = mapped_column(String)
    kind: Mapped[str] = mapped_column(String)
    denomination: Mapped[int] = mapped_column(Integer)
    quantity: Mapped[int] = mapped_column(Integer)
    remark: Mapped[str | None] = mapped_column(String, nullable=True)
