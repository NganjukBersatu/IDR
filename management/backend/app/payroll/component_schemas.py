"""Bentuk kiriman dan jawaban komponen gaji (tunjangan dan potongan) serta pemasangannya ke karyawan."""

from datetime import date
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.money import Money
from app.core.text_policy import tidy

NAME_MAX = 60
ComponentKind = Literal["allowance", "deduction"]
# Nominal tetap per periode, nominal per hari hadir (misalnya uang makan), atau persen dari upah pokok.
AmountType = Literal["fixed_amount", "per_attendance_day", "percent_of_base"]
# Akun yang dikredit potongan: pelunasan kasbon, denda yang menjadi pendapatan usaha, atau uang yang dipotong untuk disetor (iuran jaminan sosial, pajak karyawan).
DeductionAccount = Literal["employee_receivables", "other_income", "social_security_payable", "employee_income_tax_payable"]


def _name(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = tidy(value)
    if not 1 <= len(cleaned) <= NAME_MAX:
        raise ValueError("name")
    return cleaned


class ComponentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=NAME_MAX * 2)
    kind: ComponentKind
    amount_type: AmountType
    # Wajib untuk potongan, kosong untuk tunjangan; tidak bisa diubah supaya jurnal slip lama tetap konsisten.
    deduction_account: DeductionAccount | None = None

    _clean_name = field_validator("name")(_name)

    @model_validator(mode="after")
    def _deduction_has_account(self) -> Self:
        if (self.kind == "deduction") != (self.deduction_account is not None):
            raise ValueError("deduction_account")
        return self


class ComponentPatch(BaseModel):
    """Jenis dan cara hitung tidak bisa diubah, karena nilai yang sudah dipasang ke karyawan bergantung padanya."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, max_length=NAME_MAX * 2)

    _clean_name = field_validator("name")(_name)


class ComponentOut(BaseModel):
    id: str
    name: str
    kind: ComponentKind
    amount_type: AmountType
    deduction_account: DeductionAccount | None
    archived: bool
    etag: str


class ComponentPage(BaseModel):
    components: list[ComponentOut]
    next_page_token: str


def _positive(value: Decimal | None, field: str) -> Decimal | None:
    if value is not None and value <= 0:
        raise ValueError(field)
    return value


class EmployeeComponentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component_id: UUID
    effective_from: date
    effective_until: date | None = None
    amount: Money | None = None
    rate_percent: Decimal | None = Field(None, max_digits=7, decimal_places=4, le=100)

    @model_validator(mode="after")
    def _value(self) -> Self:
        if (self.amount is None) == (self.rate_percent is None):
            raise ValueError("amount")
        _positive(self.amount, "amount")
        _positive(self.rate_percent, "rate_percent")
        if self.effective_until is not None and self.effective_until < self.effective_from:
            raise ValueError("effective_until")
        return self


class EmployeeComponentPatch(BaseModel):
    """Mengakhiri pemasangan atau mengganti nilainya; nilai baru sebaiknya dipasang sebagai baris baru supaya slip lama tetap terjelaskan."""

    model_config = ConfigDict(extra="forbid")

    effective_until: date | None = None
    amount: Money | None = None
    rate_percent: Decimal | None = Field(None, max_digits=7, decimal_places=4, le=100)

    @model_validator(mode="after")
    def _value(self) -> Self:
        _positive(self.amount, "amount")
        _positive(self.rate_percent, "rate_percent")
        return self


class EmployeeComponentOut(BaseModel):
    id: str
    employee_id: str
    component_id: str
    effective_from: date
    effective_until: date | None
    amount: Money | None
    rate_percent: Decimal | None
    etag: str


class EmployeeComponentList(BaseModel):
    components: list[EmployeeComponentOut]
