"""Bentuk kiriman dan jawaban penyusunan gaji beserta slip per karyawan."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from app.core.money import Money

RunStatus = Literal["draft", "approved", "voided"]
# Sama dengan CHECK di tabel: satu penyusunan mencakup paling lama dua bulan.
MAX_PERIOD_DAYS = 62


class RunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outlet_id: UUID
    period_start: date
    period_end: date

    @model_validator(mode="after")
    def _period(self) -> Self:
        if self.period_end < self.period_start or (self.period_end - self.period_start).days >= MAX_PERIOD_DAYS:
            raise ValueError("period_end")
        return self


class RunItemOut(BaseModel):
    code: str
    kind: Literal["earning", "deduction"]
    label: str
    amount: Money
    quantity: Decimal | None
    component_id: str | None


class RunLineOut(BaseModel):
    id: str
    employee_id: str
    employee_name: str
    earnings: Money
    deductions: Money
    net_pay: Money
    # Isian yang belum lengkap (tarif gaji); slip dengan isian kosong menahan persetujuan.
    missing: list[str]
    inputs: dict[str, object]
    items: list[RunItemOut]


class RunSummary(BaseModel):
    id: str
    outlet_id: str
    period_start: date
    period_end: date
    status: RunStatus
    total_net: Money
    paid_amount: Money
    employee_count: int
    incomplete_count: int
    etag: str


class RunPage(BaseModel):
    runs: list[RunSummary]
    next_page_token: str


class RunOut(RunSummary):
    calculated_at: datetime
    approved_at: datetime | None
    lines: list[RunLineOut]


class FundAccountOut(BaseModel):
    id: str
    name: str
