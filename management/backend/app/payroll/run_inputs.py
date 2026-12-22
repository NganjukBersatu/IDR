"""Bahan perhitungan slip satu cabang untuk satu periode, dibaca sekaligus per jenis data (tanpa query per karyawan)."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal, cast

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import CONFLICT, DomainError
from app.payroll.calculation import Component, SlipInput

PayBasis = Literal["monthly", "daily", "hourly"]
# Satu cabang tidak akan mempekerjakan sebanyak ini; batas menjaga satu penyusunan tetap dalam batas waktu permintaan.
MAX_EMPLOYEES = 500
SECONDS_PER_HOUR = Decimal("3600")
HOUR_PLACES = Decimal("0.01")

EMPLOYEES = text(
    "SELECT id, name, pos_user_id, joined_on, left_on FROM employees WHERE business_id = :business AND outlet_id = :outlet "
    "AND (joined_on IS NULL OR joined_on <= :end) AND (left_on IS NULL OR left_on >= :start) ORDER BY name_folded, id LIMIT :limit"
)
# shortcut: tarif yang berubah di tengah periode memakai tarif terakhir untuk seluruh periode, cukup selama periode gaji satu bulan.
TERMS = text(
    "SELECT DISTINCT ON (employee_id) employee_id, pay_basis, base_amount, overtime_hourly_amount, absence_daily_amount FROM employee_pay_terms "
    "WHERE business_id = :business AND employee_id = ANY(CAST(:ids AS uuid[])) AND effective_from <= :end ORDER BY employee_id, effective_from DESC"
)
COMPONENTS = text(
    "SELECT DISTINCT ON (ec.employee_id, ec.component_id) ec.employee_id, c.id, c.name, c.name_folded, c.kind, c.amount_type, "
    "c.deduction_account, ec.amount, ec.rate_percent FROM employee_components ec "
    "JOIN payroll_components c ON c.business_id = ec.business_id AND c.id = ec.component_id "
    "WHERE ec.business_id = :business AND ec.employee_id = ANY(CAST(:ids AS uuid[])) AND ec.effective_from <= :end "
    "AND (ec.effective_until IS NULL OR ec.effective_until >= :start) AND c.archived_at IS NULL "
    "ORDER BY ec.employee_id, ec.component_id, ec.effective_from DESC"
)
ATTENDANCE = text(
    "SELECT pos_user_id, count(DISTINCT work_date) FILTER (WHERE status IN ('hadir', 'telat')) AS present, "
    "count(DISTINCT work_date) FILTER (WHERE status = 'alfa') AS unpaid, "
    "COALESCE(sum(EXTRACT(EPOCH FROM clock_out_at - clock_in_at)) FILTER (WHERE status IN ('hadir', 'telat') AND clock_out_at > clock_in_at), 0) AS seconds, "
    "COALESCE(sum(late_minutes), 0) AS late_minutes, COALESCE(sum(late_penalty), 0) AS late_penalty "
    "FROM pos_attendance WHERE business_id = :business AND pos_user_id = ANY(CAST(:users AS uuid[])) AND work_date >= :start AND work_date < :end_exclusive "
    "AND deleted_at IS NULL GROUP BY pos_user_id"
)
OVERTIME = text(
    "SELECT pos_user_id, sum(EXTRACT(EPOCH FROM end_at - start_at)) AS seconds FROM pos_overtime "
    "WHERE business_id = :business AND pos_user_id = ANY(CAST(:users AS uuid[])) AND work_date >= :start AND work_date < :end_exclusive "
    "AND deleted_at IS NULL AND end_at > start_at GROUP BY pos_user_id"
)


@dataclass(frozen=True)
class EmployeeSlip:
    employee_id: str
    name: str
    slip_input: SlipInput
    # Masukan yang disimpan di slip supaya hasilnya tetap bisa dijelaskan setelah data kasir berubah.
    snapshot: dict[str, object]


def _employed_ratio(start: date, end: date, joined_on: date | None, left_on: date | None) -> Decimal:
    first = max(start, joined_on) if joined_on is not None else start
    last = min(end, left_on) if left_on is not None else end
    return Decimal((last - first).days + 1) / Decimal((end - start).days + 1)


def _hours(seconds: object) -> Decimal:
    return (Decimal(str(seconds)) / SECONDS_PER_HOUR).quantize(HOUR_PLACES)


def load(db: Session, actor: Actor, *, outlet_id: str, start: date, end: date) -> list[EmployeeSlip]:
    rows = db.execute(EMPLOYEES, {"business": actor.business_id, "outlet": outlet_id, "start": start, "end": end, "limit": MAX_EMPLOYEES + 1}).all()
    if len(rows) > MAX_EMPLOYEES:
        raise DomainError(messages.PAYROLL_TOO_MANY_EMPLOYEES, CONFLICT, "PAYROLL_TOO_MANY_EMPLOYEES")
    ids = [str(row.id) for row in rows]
    users = [str(row.pos_user_id) for row in rows if row.pos_user_id is not None]
    window = {"business": actor.business_id, "start": start, "end": end, "end_exclusive": end + timedelta(days=1), "ids": ids, "users": users}
    terms = {str(row.employee_id): row for row in db.execute(TERMS, window)}
    components: dict[str, list[Component]] = {}
    for row in sorted(db.execute(COMPONENTS, window).all(), key=lambda item: (item.name_folded, str(item.id))):
        components.setdefault(str(row.employee_id), []).append(Component(str(row.id), row.name, row.kind, row.amount_type, row.amount, row.rate_percent, row.deduction_account))
    attendance = {str(row.pos_user_id): row for row in db.execute(ATTENDANCE, window)}
    overtime = {str(row.pos_user_id): _hours(row.seconds) for row in db.execute(OVERTIME, window)}
    slips: list[EmployeeSlip] = []
    for row in rows:
        employee_id = str(row.id)
        user = None if row.pos_user_id is None else str(row.pos_user_id)
        term = terms.get(employee_id)
        presence = attendance.get(user) if user is not None else None
        slip_input = SlipInput(
            pay_basis=None if term is None else cast(PayBasis, term.pay_basis),
            base_amount=Decimal(0) if term is None else term.base_amount,
            overtime_hourly_amount=None if term is None else term.overtime_hourly_amount,
            absence_daily_amount=None if term is None else term.absence_daily_amount,
            employed_ratio=_employed_ratio(start, end, row.joined_on, row.left_on),
            days_present=0 if presence is None else int(presence.present),
            days_unpaid_absence=0 if presence is None else int(presence.unpaid),
            hours_worked=Decimal(0) if presence is None else _hours(presence.seconds),
            overtime_hours=overtime.get(user, Decimal(0)) if user is not None else Decimal(0),
            late_minutes=0 if presence is None else int(presence.late_minutes),
            late_penalty=Decimal(0) if presence is None else presence.late_penalty,
            components=tuple(components.get(employee_id, [])),
        )
        snapshot: dict[str, object] = {
            "pay_basis": slip_input.pay_basis,
            "base_amount": str(slip_input.base_amount),
            "overtime_hourly_amount": None if slip_input.overtime_hourly_amount is None else str(slip_input.overtime_hourly_amount),
            "absence_daily_amount": None if slip_input.absence_daily_amount is None else str(slip_input.absence_daily_amount),
            "employed_ratio": str(slip_input.employed_ratio.quantize(Decimal("0.0001"))),
            "days_present": slip_input.days_present,
            "days_unpaid_absence": slip_input.days_unpaid_absence,
            "hours_worked": str(slip_input.hours_worked),
            "overtime_hours": str(slip_input.overtime_hours),
            "late_minutes": slip_input.late_minutes,
            "linked_to_cashier": user is not None,
        }
        slips.append(EmployeeSlip(employee_id, row.name, slip_input, snapshot))
    return slips
