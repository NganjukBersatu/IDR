# Pintu uang untuk semua harga dan laporan: selalu Decimal, dibulatkan hanya lewat round_rupiah.
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

ZERO = Decimal("0")
RUPIAH = Decimal("1")
# Harga jual, pajak, dan layanan dibulatkan ke kelipatan ini, karena uang receh di bawahnya tidak dipegang siapa pun.
PRICE_STEP = Decimal("100")


def round_rupiah(amount: Decimal) -> Decimal:
    return amount.quantize(RUPIAH, rounding=ROUND_HALF_EVEN)


def round_to_step(amount: Decimal) -> Decimal:
    """Kelipatan PRICE_STEP terdekat dengan setengah ke atas; keputusan Safjar karena pelanggan melihat Rp 16.650 menjadi Rp 16.700, bukan pembulatan bankir 21.2."""
    return (amount / PRICE_STEP).quantize(RUPIAH, rounding=ROUND_HALF_UP) * PRICE_STEP


def round_price(amount: Decimal) -> Decimal:
    """Harga jual dalam kelipatan PRICE_STEP; tidak pernah nol untuk harga di atas nol supaya menu murah tidak jadi gratis."""
    stepped = round_to_step(amount)
    return max(stepped, PRICE_STEP) if amount > 0 else stepped


# Jumlah dari database bisa None, int, float, atau Decimal.
def decimal_of(value) -> Decimal:
    return Decimal(str(value or 0))
