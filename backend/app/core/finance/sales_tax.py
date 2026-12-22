# Satu pintu pajak penjualan yang dipungut, supaya semua laporan memakai angka yang sama.
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.business_days import valid_orders_in
from app.core.money import ZERO, decimal_of
from app.models.order import Order


def tax_by_day(db: Session, start: date, end: date, outlet_id: str | None) -> dict[date, Decimal]:
    rows = db.execute(
        select(Order.business_day, func.sum(Order.tax_amount)).where(*valid_orders_in(start, end, outlet_id)).group_by(Order.business_day)
    ).all()
    return {day: decimal_of(tax) for day, tax in rows}


def tax_total(db: Session, start: date, end: date, outlet_id: str | None) -> Decimal:
    return sum(tax_by_day(db, start, end, outlet_id).values(), ZERO)
