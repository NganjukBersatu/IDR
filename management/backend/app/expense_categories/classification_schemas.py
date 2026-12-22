"""Bentuk kiriman dan jawaban pengeluaran kasir beserta kategorinya."""

from datetime import date, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from app.core.money import Money

# Dari mana kategori sebuah pengeluaran berasal: dipilih, ikut nama barang, belum ada, atau pengeluaran itu melunasi tagihan.
CategorySource = Literal["chosen", "item_name", "none", "payable"]


class ClassificationWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: UUID | None = None
    # Pengeluaran ini melunasi tagihan atau hutang tersebut, jadi bukan beban baru.
    payable_id: UUID | None = None
    supplier_id: UUID | None = None
    # Pengeluaran lain dengan nama barang sama ikut kategori ini, termasuk yang masuk nanti; tidak berlaku untuk pelunasan.
    apply_to_same_name: bool = True

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if (self.category_id is None) == (self.payable_id is None):
            raise ValueError("category_id")
        return self


class ClassificationOut(BaseModel):
    expense_id: str
    category_id: str | None
    payable_id: str | None
    supplier_id: str | None
    etag: str


class ExpenseOut(BaseModel):
    id: str
    outlet_id: str
    business_day: date
    spent_at: datetime
    item_name: str
    amount: Money
    fund_source: str
    category_id: str | None
    category_source: CategorySource
    payable_id: str | None
    supplier_id: str | None
    # Kosong bila pengeluaran ini belum punya pilihan kategori sendiri.
    classification_etag: str | None


class ExpensePage(BaseModel):
    expenses: list[ExpenseOut]
    next_page_token: str
