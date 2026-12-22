"""Perhitungan satu slip gaji sebagai fungsi murni: masukan lengkap dari pemanggil, hasil berupa baris-baris slip yang sudah dibulatkan sekali per baris.

Semua angka berasal dari isian pengelola usaha (upah, upah lembur, potongan tidak masuk, tunjangan, potongan) dan dari kasir (hadir, lembur, denda terlambat).
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

from app.core.money import ZERO, money

ItemKind = Literal["earning", "deduction"]
MissingInput = Literal["pay_terms"]
HUNDRED = Decimal("100")
DeductionAccount = Literal["employee_receivables", "other_income", "social_security_payable", "employee_income_tax_payable"]
# Potongan yang mengurangi beban gaji, bukan dipindahkan ke akun lain.
SALARY_REDUCTION_CODES = frozenset({"unpaid_absence", "late_penalty"})


@dataclass(frozen=True)
class Component:
    component_id: str
    name: str
    kind: Literal["allowance", "deduction"]
    amount_type: Literal["fixed_amount", "per_attendance_day", "percent_of_base"]
    amount: Decimal | None
    rate_percent: Decimal | None
    deduction_account: DeductionAccount | None


@dataclass(frozen=True)
class SlipInput:
    pay_basis: Literal["monthly", "daily", "hourly"] | None
    base_amount: Decimal
    overtime_hourly_amount: Decimal | None
    absence_daily_amount: Decimal | None
    # Bagian periode saat karyawan masih bekerja, untuk karyawan yang masuk atau keluar di tengah periode.
    employed_ratio: Decimal
    days_present: int
    days_unpaid_absence: int
    hours_worked: Decimal
    overtime_hours: Decimal
    late_minutes: int
    late_penalty: Decimal
    components: tuple[Component, ...]


@dataclass(frozen=True)
class Item:
    code: str
    kind: ItemKind
    label: str
    amount: Decimal
    component_id: str | None = None
    quantity: Decimal | None = None
    deduction_account: DeductionAccount | None = None


@dataclass
class Slip:
    items: list[Item] = field(default_factory=list[Item])
    missing: list[MissingInput] = field(default_factory=list[MissingInput])

    def total(self, kind: ItemKind) -> Decimal:
        return sum((item.amount for item in self.items if item.kind == kind), ZERO)

    @property
    def net_pay(self) -> Decimal:
        return self.total("earning") - self.total("deduction")


def _base_pay(slip: Slip, slip_input: SlipInput) -> Decimal:
    if slip_input.pay_basis == "daily":
        base = money(slip_input.base_amount * slip_input.days_present)
        slip.items.append(Item("base_pay", "earning", "Upah harian", base, quantity=Decimal(slip_input.days_present)))
        return base
    if slip_input.pay_basis == "hourly":
        base = money(slip_input.base_amount * slip_input.hours_worked)
        slip.items.append(Item("base_pay", "earning", "Upah per jam", base, quantity=slip_input.hours_worked))
        return base
    base = money(slip_input.base_amount * slip_input.employed_ratio)
    slip.items.append(Item("base_pay", "earning", "Gaji pokok", base))
    return base


def _overtime(slip: Slip, slip_input: SlipInput) -> None:
    if slip_input.overtime_hourly_amount is None or slip_input.overtime_hours <= ZERO:
        return
    amount = money(slip_input.overtime_hourly_amount * slip_input.overtime_hours)
    slip.items.append(Item("overtime", "earning", "Upah lembur", amount, quantity=slip_input.overtime_hours))


def _components(slip: Slip, slip_input: SlipInput, base: Decimal) -> None:
    for component in slip_input.components:
        if component.amount_type == "percent_of_base":
            amount = money(base * (component.rate_percent or ZERO) / HUNDRED)
            quantity = None
        elif component.amount_type == "per_attendance_day":
            amount = money((component.amount or ZERO) * slip_input.days_present)
            quantity = Decimal(slip_input.days_present)
        else:
            amount = money(component.amount or ZERO)
            quantity = None
        if amount == ZERO:
            continue
        kind: ItemKind = "earning" if component.kind == "allowance" else "deduction"
        slip.items.append(Item(f"{component.kind}:{component.component_id}", kind, component.name, amount, component.component_id, quantity, component.deduction_account))


def _attendance_deductions(slip: Slip, slip_input: SlipInput, base: Decimal) -> None:
    """Potongan tidak masuk dan denda terlambat tidak pernah melebihi upah pokok periode ini."""
    room = base
    if slip_input.absence_daily_amount is not None and slip_input.days_unpaid_absence > 0 and slip_input.pay_basis == "monthly":
        absence = min(money(slip_input.absence_daily_amount * slip_input.days_unpaid_absence), room)
        if absence > ZERO:
            slip.items.append(Item("unpaid_absence", "deduction", "Potongan tidak masuk tanpa keterangan", absence, quantity=Decimal(slip_input.days_unpaid_absence)))
            room -= absence
    penalty = min(money(slip_input.late_penalty), room)
    if penalty > ZERO:
        slip.items.append(Item("late_penalty", "deduction", f"Potongan terlambat ({slip_input.late_minutes} menit)", penalty))


def calculate(slip_input: SlipInput) -> Slip:
    slip = Slip()
    if slip_input.pay_basis is None:
        slip.missing.append("pay_terms")
        return slip
    base = _base_pay(slip, slip_input)
    _overtime(slip, slip_input)
    _components(slip, slip_input, base)
    _attendance_deductions(slip, slip_input, base)
    return slip
