"""Bentuk kiriman dan jawaban penerimaan lain: jumlah, keterangan, masuk ke akun kas mana, dan dicatat sebagai pendapatan apa."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.money import Money
from app.core.text_policy import tidy

DESCRIPTION_MAX = 200


class ReceiptCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outlet_id: UUID
    cash_account_id: UUID
    income_account_id: UUID
    received_on: date
    amount: Money
    description: str = Field(max_length=DESCRIPTION_MAX * 2)
    # Catatan salah yang digantikan; dibatalkan bersamaan supaya pembetulan tidak pernah setengah jadi.
    replaces_id: UUID | None = None

    @field_validator("amount")
    @classmethod
    def _positive(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("amount")
        return value

    @field_validator("description")
    @classmethod
    def _description(cls, value: str) -> str:
        cleaned = tidy(value)
        if not 1 <= len(cleaned) <= DESCRIPTION_MAX:
            raise ValueError("description")
        return cleaned


class ReceiptOut(BaseModel):
    id: str
    outlet_id: str
    cash_account_id: str
    income_account_id: str
    received_on: date
    amount: Money
    description: str
    voided: bool


class ReceiptPage(BaseModel):
    receipts: list[ReceiptOut]
    next_page_token: str


class AccountChoice(BaseModel):
    id: str
    name: str


class FormChoices(BaseModel):
    """Pilihan formulir: akun kas tujuan dan akun pendapatan (selain pendapatan penjualan yang datang dari kasir)."""

    cash_accounts: list[AccountChoice]
    income_accounts: list[AccountChoice]


class Suggestion(BaseModel):
    """Akun pendapatan yang terakhir dipakai untuk keterangan yang sama; kosong bila belum pernah."""

    income_account_id: str | None
