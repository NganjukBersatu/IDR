"""Bentuk kiriman dan jawaban karyawan serta tarif gajinya."""

from datetime import date
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.money import Money
from app.core.text_policy import tidy

NAME_MAX = 120
PayBasis = Literal["monthly", "daily", "hourly"]


def _name(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = tidy(value)
    if not 1 <= len(cleaned) <= NAME_MAX:
        raise ValueError("name")
    return cleaned


class EmployeeCreate(BaseModel):
    """Dari pengguna kasir (nama, cabang, dan tanggal masuk diambil dari kasir bila tidak dikirim) atau karyawan tanpa akun kasir."""

    model_config = ConfigDict(extra="forbid")

    pos_user_id: UUID | None = None
    outlet_id: UUID | None = None
    name: str | None = Field(None, max_length=NAME_MAX * 2)
    joined_on: date | None = None

    _clean_name = field_validator("name")(_name)

    @model_validator(mode="after")
    def _source(self) -> Self:
        if self.pos_user_id is None and (self.name is None or self.outlet_id is None):
            raise ValueError("name")
        return self


class EmployeePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outlet_id: UUID | None = None
    name: str | None = Field(None, max_length=NAME_MAX * 2)
    joined_on: date | None = None
    left_on: date | None = None

    _clean_name = field_validator("name")(_name)


class PayTermsWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    effective_from: date
    pay_basis: PayBasis
    base_amount: Money
    # Kosong berarti lembur tidak dibayar lewat slip.
    overtime_hourly_amount: Money | None = None
    # Kosong berarti tidak masuk tanpa keterangan tidak dipotong.
    absence_daily_amount: Money | None = None

    @field_validator("base_amount", "overtime_hourly_amount", "absence_daily_amount")
    @classmethod
    def _positive(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and value <= 0:
            raise ValueError("amount")
        return value


class PayTermsOut(BaseModel):
    id: str
    effective_from: date
    pay_basis: PayBasis
    base_amount: Money
    overtime_hourly_amount: Money | None
    absence_daily_amount: Money | None


class EmployeeOut(BaseModel):
    id: str
    outlet_id: str
    pos_user_id: str | None
    name: str
    joined_on: date | None
    left_on: date | None
    # Tarif yang berlaku hari ini; kosong berarti tarif gaji belum diatur.
    current_pay_terms: PayTermsOut | None
    etag: str


class EmployeePage(BaseModel):
    employees: list[EmployeeOut]
    next_page_token: str


class PosCandidateOut(BaseModel):
    pos_user_id: str
    outlet_id: str | None
    name: str
    joined_on: date | None


class PosCandidatePage(BaseModel):
    candidates: list[PosCandidateOut]
    next_page_token: str


class PayTermsList(BaseModel):
    pay_terms: list[PayTermsOut]
