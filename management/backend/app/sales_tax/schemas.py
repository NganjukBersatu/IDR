"""Bentuk kiriman dan jawaban setoran pajak penjualan dan rekap per masa pajak."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.money import Money
from app.core.text_policy import tidy

REFERENCE_MAX = 120


class PaymentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outlet_id: UUID
    cash_account_id: UUID
    paid_on: date
    # Tanggal apa pun di bulan masa pajak; disimpan sebagai awal bulan.
    tax_period: date
    amount: Money
    # Nomor bukti setor dari daerah, opsional.
    reference: str = Field("", max_length=REFERENCE_MAX * 2)

    @field_validator("amount")
    @classmethod
    def _positive(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("amount")
        return value

    @field_validator("reference")
    @classmethod
    def _reference(cls, value: str) -> str:
        cleaned = tidy(value)
        if len(cleaned) > REFERENCE_MAX:
            raise ValueError("reference")
        return cleaned


class PaymentOut(BaseModel):
    id: str
    outlet_id: str
    cash_account_id: str
    paid_on: date
    tax_period: date
    amount: Money
    reference: str
    voided: bool


class PaymentPage(BaseModel):
    payments: list[PaymentOut]
    next_page_token: str


class TaxPeriod(BaseModel):
    # Awal bulan masa pajak.
    tax_period: date
    # Penjualan bersih tanpa pajak, dan biaya layanan, sesuai buku besar.
    sales: Money
    service_charges: Money
    tax_collected: Money
    # Pajak dibagi penjualan, dalam persen; kosong bila tidak ada penjualan.
    effective_percent: Decimal | None
    tax_paid: Money
    tax_unpaid: Money
    # True untuk masa yang sedang berjalan: angka sampai hari ini, projected_tax perkiraan sampai akhir masa.
    in_progress: bool
    projected_tax: Money | None


class TaxYear(BaseModel):
    year: int
    periods: list[TaxPeriod]
    # Saldo Hutang Pajak Penjualan per hari ini.
    unpaid_balance: Money
