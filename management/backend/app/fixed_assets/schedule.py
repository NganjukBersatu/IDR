"""Jadwal penyusutan garis lurus per bulan sebagai fungsi murni: (harga − nilai sisa − penyusutan sebelumnya) dibagi rata
ke bulan yang tersisa; bulan terakhir mengambil sisa pembulatan supaya jumlahnya tepat sama dengan dasar penyusutan.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.core.clock import add_months, month_start, months_between
from app.core.money import ZERO, money


@dataclass(frozen=True)
class Plan:
    in_service_on: date
    depreciation_from: date
    useful_life_months: int
    cost: Decimal
    salvage_value: Decimal
    accumulated_before: Decimal


def last_month(plan: Plan) -> date:
    """Bulan terakhir umur manfaat, dihitung dari bulan mulai dipakai."""
    return add_months(month_start(plan.in_service_on), plan.useful_life_months - 1)


def _base(plan: Plan) -> Decimal:
    return plan.cost - plan.salvage_value - plan.accumulated_before


def _count(plan: Plan) -> int:
    return months_between(plan.depreciation_from, last_month(plan)) + 1


def regular_amount(plan: Plan) -> Decimal:
    count = _count(plan)
    return ZERO if count <= 0 else money(_base(plan) / count)


def amount_for(plan: Plan, month: date) -> Decimal:
    count = _count(plan)
    index = months_between(plan.depreciation_from, month)
    if count <= 0 or index < 0 or index >= count:
        return ZERO
    regular = regular_amount(plan)
    return _base(plan) - regular * (count - 1) if index == count - 1 else regular


def booked_through(plan: Plan, month: date | None) -> Decimal:
    """Jumlah penyusutan yang dibukukan sistem dari bulan pertama sampai bulan itu (termasuk)."""
    if month is None:
        return ZERO
    count = _count(plan)
    done = min(months_between(plan.depreciation_from, month) + 1, count)
    if done <= 0:
        return ZERO
    return _base(plan) if done == count else regular_amount(plan) * done
