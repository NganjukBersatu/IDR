"""Bentuk kiriman dan jawaban aset tetap."""

from datetime import date
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.money import Money
from app.core.text_policy import tidy

NAME_MAX = 120
Category = Literal["equipment", "furniture", "renovation", "building", "vehicle", "other"]


class AssetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outlet_id: UUID
    name: str = Field(max_length=NAME_MAX * 2)
    category: Category
    cost: Money
    salvage_value: Money = Decimal("0.00")
    useful_life_months: int = Field(ge=1, le=600)
    in_service_on: date
    # Kosong berarti aset lama yang harga dan akumulasi penyusutannya sudah dimasukkan di Saldo Awal.
    cash_account_id: UUID | None = None
    # Hanya untuk aset lama: penyusutan yang sudah berjalan sampai tanggal saldo awal.
    accumulated_before: Money = Decimal("0.00")
    # Catatan salah yang digantikan; dibatalkan bersamaan supaya pembetulan tidak pernah setengah jadi.
    replaces_id: UUID | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        cleaned = tidy(value)
        if not cleaned or len(cleaned) > NAME_MAX:
            raise ValueError("name")
        return cleaned

    @model_validator(mode="after")
    def _amounts(self) -> Self:
        if self.cost <= 0 or self.salvage_value < 0 or self.accumulated_before < 0:
            raise ValueError("cost")
        if self.salvage_value + self.accumulated_before > self.cost:
            raise ValueError("salvage_value")
        if self.cash_account_id is not None and self.accumulated_before > 0:
            raise ValueError("accumulated_before")
        return self


class AssetDispose(BaseModel):
    model_config = ConfigDict(extra="forbid")

    disposed_on: date
    proceeds: Money = Decimal("0.00")
    # Wajib bila ada uang hasil penjualan aset.
    cash_account_id: UUID | None = None

    @model_validator(mode="after")
    def _proceeds(self) -> Self:
        if self.proceeds < 0 or (self.proceeds > 0) != (self.cash_account_id is not None):
            raise ValueError("cash_account_id")
        return self


class AssetOut(BaseModel):
    id: str
    outlet_id: str
    name: str
    category: Category
    acquisition: Literal["purchase", "opening"]
    cost: Money
    salvage_value: Money
    useful_life_months: int
    in_service_on: date
    cash_account_id: str | None
    # Penyusutan yang sudah dibukukan, termasuk yang dibawa dari Saldo Awal.
    accumulated_depreciation: Money
    accumulated_before: Money
    book_value: Money
    monthly_depreciation: Money
    disposed_on: date | None
    disposal_proceeds: Money | None
    voided: bool
    etag: str


class AssetPage(BaseModel):
    assets: list[AssetOut]
    next_page_token: str
