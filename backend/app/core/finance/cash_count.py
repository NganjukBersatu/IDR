"""Rincian hitung uang per pecahan saat tutup sesi: fitur khusus per toko (store_modules.CASH_COUNT)."""
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import store_modules
from app.core.errors import DomainError
from app.models.cash_session_count import CashSessionCount

NOTE = "note"
COIN = "coin"
# Pecahan rupiah yang beredar, terbesar dulu; Rp1.000 ada sebagai kertas dan logam.
DENOMINATIONS: tuple[tuple[str, int], ...] = (
    (NOTE, 100_000),
    (NOTE, 50_000),
    (NOTE, 20_000),
    (NOTE, 10_000),
    (NOTE, 5_000),
    (NOTE, 2_000),
    (NOTE, 1_000),
    (COIN, 1_000),
    (COIN, 500),
    (COIN, 200),
    (COIN, 100),
)
MAX_QUANTITY = 100_000
MAX_REMARK_LENGTH = 100
FORBIDDEN = 403

NOT_AVAILABLE = "Rincian hitung uang tidak tersedia untuk toko ini."
UNKNOWN_DENOMINATION = "Pecahan uang tidak dikenal. Perbarui aplikasi, lalu coba lagi."
DUPLICATE_DENOMINATION = "Satu pecahan hanya boleh diisi sekali."
TOTAL_MISMATCH = "Total rincian pecahan tidak sama dengan uang yang dihitung. Periksa lagi jumlah lembar dan keping."


@dataclass(frozen=True)
class CountLine:
    kind: str
    denomination: int
    quantity: int
    remark: str | None = None


def total_of(lines: tuple[CountLine, ...]) -> Decimal:
    return Decimal(sum(line.denomination * line.quantity for line in lines))


def checked(db: Session, lines: tuple[CountLine, ...], counted_cash: Decimal) -> tuple[CountLine, ...]:
    """Rincian yang boleh disimpan: toko memakai fitur ini, pecahannya dikenal dan tidak ganda, dan totalnya sama dengan uang yang dihitung."""
    if not store_modules.enabled(db, store_modules.CASH_COUNT):
        raise DomainError(NOT_AVAILABLE, status=FORBIDDEN, field="cash_count")
    keys = [(line.kind, line.denomination) for line in lines]
    if any(key not in DENOMINATIONS for key in keys):
        raise DomainError(UNKNOWN_DENOMINATION, field="cash_count")
    if len(set(keys)) != len(keys):
        raise DomainError(DUPLICATE_DENOMINATION, field="cash_count")
    if total_of(lines) != counted_cash:
        raise DomainError(TOTAL_MISMATCH, field="cash_count")
    return tuple(CountLine(line.kind, line.denomination, line.quantity, (line.remark or "").strip() or None) for line in lines)


def record(db: Session, session_id: str, lines: tuple[CountLine, ...]) -> None:
    """Menambah baris ke transaksi pemanggil; pecahan tanpa lembar dan tanpa keterangan tidak disimpan."""
    db.add_all(
        CashSessionCount(cash_session_id=session_id, kind=line.kind, denomination=line.denomination, quantity=line.quantity, remark=line.remark)
        for line in lines
        if line.quantity > 0 or line.remark
    )


def lines_of(db: Session, session_id: str) -> list[CountLine]:
    """Rincian tersimpan sebuah sesi, dalam urutan pecahan terbesar dulu dan kertas sebelum logam."""
    rows = db.execute(
        select(CashSessionCount.kind, CashSessionCount.denomination, CashSessionCount.quantity, CashSessionCount.remark).where(CashSessionCount.cash_session_id == session_id)
    ).all()
    order = {key: position for position, key in enumerate(DENOMINATIONS)}
    return [CountLine(row.kind, row.denomination, row.quantity, row.remark) for row in sorted(rows, key=lambda row: order.get((row.kind, row.denomination), len(order)))]
