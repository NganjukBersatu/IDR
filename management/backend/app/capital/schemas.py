"""Bentuk kiriman dan jawaban setoran modal dan prive pemilik."""

from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.money import Money
from app.core.text_policy import tidy

DESCRIPTION_MAX = 200
# Setoran modal ke usaha, atau prive (uang usaha diambil pemilik untuk keperluan pribadi).
MovementKind = Literal["deposit", "drawing"]


class MovementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: MovementKind
    outlet_id: UUID
    cash_account_id: UUID
    moved_on: date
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


class MovementOut(BaseModel):
    id: str
    kind: MovementKind
    outlet_id: str
    cash_account_id: str
    moved_on: date
    amount: Money
    description: str
    voided: bool


class MovementPage(BaseModel):
    movements: list[MovementOut]
    next_page_token: str
