"""Bentuk kiriman dan jawaban pinjaman beserta cicilannya."""

from datetime import date
from decimal import Decimal
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.money import Money
from app.core.text_policy import tidy

LENDER_MAX = 120
DESCRIPTION_MAX = 200


def _text(value: str, limit: int, *, required: bool) -> str:
    cleaned = tidy(value)
    if len(cleaned) > limit or (required and not cleaned):
        raise ValueError("text")
    return cleaned


class LoanCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outlet_id: UUID
    lender: str = Field(max_length=LENDER_MAX * 2)
    principal: Money
    received_on: date
    due_on: date | None = None
    # Kosong berarti pinjaman lama yang sudah dimasukkan di Saldo Awal, jadi tidak ada uang masuk yang dicatat lagi.
    cash_account_id: UUID | None = None
    description: str = Field("", max_length=DESCRIPTION_MAX * 2)
    # Catatan salah yang digantikan; dibatalkan bersamaan supaya pembetulan tidak pernah setengah jadi.
    replaces_id: UUID | None = None

    @field_validator("lender")
    @classmethod
    def _lender(cls, value: str) -> str:
        return _text(value, LENDER_MAX, required=True)

    @field_validator("description")
    @classmethod
    def _description(cls, value: str) -> str:
        return _text(value, DESCRIPTION_MAX, required=False)

    @model_validator(mode="after")
    def _values(self) -> Self:
        if self.principal <= 0:
            raise ValueError("principal")
        if self.due_on is not None and self.due_on < self.received_on:
            raise ValueError("due_on")
        return self


class LoanOut(BaseModel):
    id: str
    outlet_id: str
    lender: str
    principal: Money
    paid_principal: Money
    remaining: Money
    received_on: date
    due_on: date | None
    in_opening_balance: bool
    cash_account_id: str | None
    description: str
    voided: bool
    etag: str


class LoanPage(BaseModel):
    loans: list[LoanOut]
    next_page_token: str


class LoanPaymentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cash_account_id: UUID
    paid_on: date
    principal: Money = Decimal("0.00")
    interest: Money = Decimal("0.00")

    @model_validator(mode="after")
    def _amounts(self) -> Self:
        if self.principal < 0 or self.interest < 0 or self.principal + self.interest <= 0:
            raise ValueError("principal")
        return self


class LoanPaymentOut(BaseModel):
    id: str
    loan_id: str
    cash_account_id: str
    paid_on: date
    principal: Money
    interest: Money
    voided: bool


class LoanPaymentList(BaseModel):
    payments: list[LoanPaymentOut]
