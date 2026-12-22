"""Bentuk kiriman dan jawaban tagihan, pembelian tempo, dan pembayarannya."""

from datetime import date
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.money import Money
from app.core.text_policy import tidy

DESCRIPTION_MAX = 200
REFERENCE_MAX = 60
NOTE_MAX = 200

PayableKind = Literal["bill", "purchase"]
# Barang stok masuk kartu stok kasir, jadi tidak memakai kategori beban; selainnya dibebankan ke kategori.
ItemKind = Literal["stock", "non_stock"]
PayableStatus = Literal["unpaid", "partial", "paid", "void"]
StatusFilter = Literal["open", "paid", "void", "all"]
PaymentSource = Literal["manual", "pos_expense"]


def _clean(value: str | None, limit: int, field: str) -> str | None:
    if value is None:
        return None
    cleaned = tidy(value)
    if not cleaned:
        return None
    if len(cleaned) > limit:
        raise ValueError(field)
    return cleaned


def _positive(amount: Decimal) -> Decimal:
    if amount <= 0:
        raise ValueError("amount")
    return amount


class _PayableFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("description", check_fields=False)
    @classmethod
    def _description(cls, value: str | None) -> str | None:
        return _clean(value, DESCRIPTION_MAX, "description")

    @field_validator("reference", check_fields=False)
    @classmethod
    def _reference(cls, value: str | None) -> str | None:
        return _clean(value, REFERENCE_MAX, "reference")

    @field_validator("amount", check_fields=False)
    @classmethod
    def _amount(cls, value: Decimal | None) -> Decimal | None:
        return None if value is None else _positive(value)


class PayableCreate(_PayableFields):
    kind: PayableKind
    item_kind: ItemKind = "non_stock"
    outlet_id: UUID
    supplier_id: UUID | None = None
    category_id: UUID | None = None
    document_date: date
    due_date: date | None = None
    amount: Money
    description: str = Field(max_length=DESCRIPTION_MAX * 2)
    reference: str | None = Field(None, max_length=REFERENCE_MAX * 2)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.kind == "bill" and self.item_kind == "stock":
            raise ValueError("item_kind")
        if self.item_kind == "stock" and self.category_id is not None:
            raise ValueError("category_id")
        if self.due_date is not None and self.due_date < self.document_date:
            raise ValueError("due_date")
        if not self.description:
            raise ValueError("description")
        return self


class PayablePatch(_PayableFields):
    """Jenis dan cabang tidak bisa diubah; field yang tidak dikirim tetap."""

    supplier_id: UUID | None = None
    category_id: UUID | None = None
    document_date: date | None = None
    due_date: date | None = None
    amount: Money | None = None
    description: str | None = Field(None, max_length=DESCRIPTION_MAX * 2)
    reference: str | None = Field(None, max_length=REFERENCE_MAX * 2)


class PayableOut(BaseModel):
    id: str
    kind: PayableKind
    item_kind: ItemKind
    outlet_id: str
    supplier_id: str | None
    category_id: str | None
    document_date: date
    due_date: date | None
    amount: Money
    paid_amount: Money
    remaining_amount: Money
    status: PayableStatus
    description: str
    reference: str | None
    etag: str


class PayablePage(BaseModel):
    payables: list[PayableOut]
    next_page_token: str


class PaymentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paid_on: date
    amount: Money
    fund_account_id: UUID
    note: str | None = Field(None, max_length=NOTE_MAX * 2)

    @field_validator("amount")
    @classmethod
    def _amount(cls, value: Decimal) -> Decimal:
        return _positive(value)

    @field_validator("note")
    @classmethod
    def _note(cls, value: str | None) -> str | None:
        return _clean(value, NOTE_MAX, "note")


class PaymentOut(BaseModel):
    id: str
    payable_id: str
    paid_on: date
    amount: Money
    source: PaymentSource
    fund_account_id: str | None
    pos_expense_id: str | None
    note: str | None
    voided: bool


class PaymentList(BaseModel):
    payments: list[PaymentOut]


class FundAccountOut(BaseModel):
    id: str
    name: str
