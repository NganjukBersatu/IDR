"""Uang di seluruh produk: Decimal dua digit (IDR dan tabel mata uang lain menyusul), pembulatan setengah ke genap, teks desimal di JSON."""

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from typing import Annotated

from pydantic import BeforeValidator, PlainSerializer

CENT = Decimal("0.01")
# Numeric(14,2): batas yang muat di kolom uang.
LIMIT = Decimal("999999999999.99")
ZERO = Decimal("0.00")


def money(value: Decimal | int | str) -> Decimal:
    """Nilai uang yang sudah dibulatkan sekali ke sen dengan setengah ke genap (aturan 21.2.6); float ditolak."""
    if isinstance(value, float):
        raise TypeError("money tidak menerima float")
    try:
        amount = Decimal(value).quantize(CENT, rounding=ROUND_HALF_EVEN)
    except InvalidOperation as error:
        raise ValueError("bukan angka uang") from error
    if not amount.is_finite() or abs(amount) > LIMIT:
        raise ValueError("angka uang di luar batas")
    return amount


def _from_json(value: object) -> Decimal:
    # JSON membawa uang sebagai teks desimal atau bilangan bulat; angka pecahan ditolak supaya tidak ada pembulatan biner diam-diam.
    if isinstance(value, (bool, float)):
        raise ValueError('uang dikirim sebagai teks desimal, misalnya "12500.00"')
    if isinstance(value, (int, str, Decimal)):
        return money(value)
    raise ValueError('uang dikirim sebagai teks desimal, misalnya "12500.00"')


# Tipe Pydantic untuk uang di permintaan dan jawaban API: masuk teks atau bilangan bulat, keluar selalu teks "12500.00".
Money = Annotated[Decimal, BeforeValidator(_from_json), PlainSerializer(lambda amount: f"{amount:.2f}", return_type=str)]


def split(total: Decimal, parts: int) -> list[Decimal]:
    """Membagi total ke beberapa bagian; sisa sen diberikan ke bagian terakhir supaya jumlahnya selalu sama dengan total (aturan 21.2.7)."""
    if parts < 1:
        raise ValueError("parts minimal 1")
    base = (total / parts).quantize(CENT, rounding=ROUND_HALF_EVEN)
    shares = [base] * (parts - 1)
    shares.append(total - base * (parts - 1))
    return shares
