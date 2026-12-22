"""Simulasi pajak penjualan: hitungan tampilan dari penjualan bulanan, daftar tarif, dan contoh harga menu; tidak menyimpan apa pun.

Penjualan dasar diketik pemilik, atau rata-rata bulan penuh terakhir (sampai 3 bulan) bila ada riwayat. Tarif sekarang hanya
diambil bila terbaca dari penjualan nyata. Biaya layanan tidak ikut dihitung. Setiap angka dibulatkan sekali di hasil akhir (21.2).
"""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core import clock
from app.core.clock import today
from app.core.money import ZERO, Money, money
from app.ledger.accounts import system
from app.sales_tax import service

HISTORY_MONTHS = 3
MONTHS_PER_YEAR = 12
HUNDRED = Decimal(100)


class Scenario(BaseModel):
    percent: Decimal
    is_current: bool
    # Pajak per bulan dan per tahun (12 bulan sama rata), serta selisih per bulan terhadap tarif sekarang bila terbaca.
    monthly_tax: Money | None
    yearly_tax: Money | None
    monthly_difference: Money | None
    # Harga naik: harga akhir tiap contoh menu. Harga tetap: penjualan bersih usaha dan pengurangannya per bulan, serta harga bersih contoh.
    final_prices: list[Money]
    absorbed_net_sales: Money | None
    absorbed_reduction: Money | None
    absorbed_net_prices: list[Money]


class TaxSimulation(BaseModel):
    history_sales: Money | None
    history_months: int
    sales: Money | None
    current_percent: Decimal | None
    # Pembanding kolom selisih: tarif sekarang bila terbaca, bila tidak tarif pertama yang diketik.
    comparison_percent: Decimal | None
    scenarios: list[Scenario]


def _history(db: Session, outlet_id: str | None) -> tuple[Decimal | None, Decimal | None, int]:
    """Rata-rata penjualan bulan penuh terakhir, tarif dari bulan terbaru yang berjualan, dan jumlah bulan yang dipakai."""
    this_month = clock.month_start(today(db.execute(service.TIME_ZONE).scalar_one()))
    start = clock.add_months(this_month, -HISTORY_MONTHS)
    accounts = system(db, {service.TAX_KEY, service.SALES_KEY})
    key_of = {account_id: key for key, account_id in accounts.items()}
    values = {"accounts": list(accounts.values()), "start": start, "end": this_month, "outlet": outlet_id, "payment_source": service.SOURCE_TYPE}
    amounts: dict[tuple[date, str], Decimal] = {(row.period, key_of[str(row.account_id)]): row.amount for row in db.execute(service.MONTHLY, values)}
    sold = [clock.add_months(start, index) for index in range(HISTORY_MONTHS) if amounts.get((clock.add_months(start, index), service.SALES_KEY), ZERO) > ZERO]
    if not sold:
        return None, None, 0
    months = clock.months_between(sold[0], this_month)
    total = sum((amounts[(month, service.SALES_KEY)] for month in sold), ZERO)
    latest = sold[-1]
    percent = money(amounts.get((latest, service.TAX_KEY), ZERO) * HUNDRED / amounts[(latest, service.SALES_KEY)])
    return money(total / months), percent, months


def _scenario(percent: Decimal, *, current: Decimal | None, baseline: Decimal | None, sales: Decimal | None, prices: list[Decimal]) -> Scenario:
    factor = 1 + percent / HUNDRED
    monthly = None if sales is None else money(sales * percent / HUNDRED)
    base = None if sales is None or baseline is None else money(sales * baseline / HUNDRED)
    net_sales = None if sales is None else money(sales / factor)
    return Scenario(
        percent=percent,
        is_current=percent == current,
        monthly_tax=monthly,
        yearly_tax=None if sales is None else money(sales * percent * MONTHS_PER_YEAR / HUNDRED),
        monthly_difference=None if monthly is None or base is None else monthly - base,
        final_prices=[money(price * factor) for price in prices],
        absorbed_net_sales=net_sales,
        absorbed_reduction=None if sales is None or net_sales is None else money(sales) - net_sales,
        absorbed_net_prices=[money(price / factor) for price in prices],
    )


def simulate(db: Session, *, outlet_id: str | None, monthly_sales: Decimal | None, rates: list[Decimal], prices: list[Decimal]) -> TaxSimulation:
    average, current, months = _history(db, outlet_id)
    sales = monthly_sales if monthly_sales is not None else average
    ordered = ([] if current is None else [current]) + [rate for rate in dict.fromkeys(rates) if rate != current]
    baseline = current if current is not None else (ordered[0] if ordered else None)
    return TaxSimulation(
        history_sales=None if average is None else money(average),
        history_months=months,
        sales=None if sales is None else money(sales),
        current_percent=current,
        comparison_percent=baseline,
        scenarios=[_scenario(rate, current=current, baseline=baseline, sales=sales, prices=prices) for rate in ordered],
    )
