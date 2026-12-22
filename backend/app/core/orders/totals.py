"""Satu pintu total pesanan: subtotal dikurangi diskon, ditambah pajak dan layanan, dikurangi bagian mitra."""
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from app.core.money import ZERO, decimal_of, round_to_step
from app.core.pricing import PERCENT
from app.models.order import Order
from app.models.order_item import OrderItem


@dataclass(frozen=True)
class Totals:
    subtotal: Decimal
    discount: Decimal
    tax: Decimal
    service: Decimal
    total: Decimal


def totals_of(items: Iterable[OrderItem], discount: Decimal, covered: Decimal) -> Totals:
    """Pajak tiap baris memakai persen baris itu, diskon dibagi rata, lalu dibulatkan sekali ke Rp 100; rumusnya sama persis di tablet (OrderCharges.kt)."""
    rows = list(items)
    subtotal = sum((item.subtotal for item in rows), ZERO)
    taxable = max(ZERO, subtotal - discount)

    def charge(percents: Iterable[Decimal | None]) -> Decimal:
        if subtotal <= 0:
            return ZERO
        weighted = sum((item.subtotal * decimal_of(percent) for item, percent in zip(rows, percents)), ZERO)
        return round_to_step(weighted * taxable / subtotal / PERCENT)

    tax = charge(item.tax_percent for item in rows)
    service = charge(item.service_percent for item in rows)
    return Totals(subtotal, discount, tax, service, max(ZERO, taxable + tax + service - covered))


def apply(order: Order, items: Iterable[OrderItem], discount: Decimal) -> None:
    found = totals_of(items, discount, decimal_of(order.partner_covered))
    order.discount, order.tax_amount, order.service_amount, order.total = discount, found.tax, found.service, found.total
