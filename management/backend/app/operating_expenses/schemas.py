"""Bentuk kiriman dan jawaban pengeluaran operasional: jumlah, keterangan, dibayar dari kas mana, dan masuk kategori apa."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.money import Money
from app.core.text_policy import tidy

DESCRIPTION_MAX = 200


class ExpenseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outlet_id: UUID
    cash_account_id: UUID
    category_id: UUID | None = None
    spent_on: date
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


class ExpenseOut(BaseModel):
    id: str
    outlet_id: str
    cash_account_id: str
    category_id: str | None
    spent_on: date
    amount: Money
    description: str
    voided: bool


class ExpensePage(BaseModel):
    expenses: list[ExpenseOut]
    next_page_token: str


class Choice(BaseModel):
    id: str
    name: str


class FormChoices(BaseModel):
    """Pilihan formulir: akun kas sumber dan kategori pengeluaran; tanpa kategori, biaya masuk Beban Operasional Lainnya."""

    cash_accounts: list[Choice]
    categories: list[Choice]
