"""Bentuk permintaan dan jawaban API pembukuan; uang selalu teks desimal (app.core.money.Money)."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.money import ZERO, Money

AccountKind = Literal["asset", "liability", "equity", "income", "cogs", "expense"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AccountOut(BaseModel):
    id: str
    code: str
    name: str
    kind: AccountKind
    system: bool
    # Kunci akun bawaan (misalnya owner_capital); kosong untuk akun buatan owner.
    system_key: str | None
    editable: bool
    archived: bool
    # owner: dibuat pemilik; system: dipakai pencatatan otomatis; linked: mengikuti kategori pengeluaran atau metode bayar.
    origin: Literal["owner", "system", "linked"]


class AccountDetailOut(AccountOut):
    has_entries: bool


class AccountCreate(Strict):
    name: str = Field(min_length=1, max_length=120)
    kind: AccountKind
    # Kosong berarti kode diberikan otomatis.
    code: str | None = Field(None, max_length=20)


class AccountPatch(Strict):
    name: str | None = Field(None, min_length=1, max_length=120)
    code: str | None = Field(None, min_length=1, max_length=20)
    kind: AccountKind | None = None
    archived: bool | None = None


class BalanceOut(BaseModel):
    account_id: str
    code: str
    name: str
    kind: AccountKind
    opening: Money
    debit: Money
    credit: Money
    closing: Money


class TrialBalanceOut(BaseModel):
    start: date
    end: date
    rows: list[BalanceOut]
    total_debit: Money
    total_credit: Money


class MovementOut(BaseModel):
    entry_id: str
    entry_date: date
    memo: str
    source_type: str
    reversal: bool
    debit: Money
    credit: Money
    running_balance: Money


class LedgerPageOut(BaseModel):
    account: AccountOut
    opening: Money
    rows: list[MovementOut]
    next_page_token: str | None


class EntryLineOut(BaseModel):
    account_id: str
    account_code: str
    account_name: str
    outlet_id: str | None
    debit: Money
    credit: Money


class EntryOut(BaseModel):
    id: str
    entry_date: date
    original_date: date | None
    source_type: str
    revision: int
    memo: str
    outlet_id: str | None
    reverses_entry_id: str | None
    reversed: bool
    lines: list[EntryLineOut]


class EntryPageOut(BaseModel):
    rows: list[EntryOut]
    next_page_token: str | None


class ManualLineIn(Strict):
    account_id: UUID
    debit: Money = ZERO
    credit: Money = ZERO


class ManualEntryIn(Strict):
    entry_date: date
    memo: str = Field(min_length=1, max_length=500)
    outlet_id: UUID | None = None
    lines: list[ManualLineIn] = Field(min_length=2, max_length=100)
    # Jurnal manual salah yang digantikan; dibalik bersamaan supaya pembetulan tidak pernah setengah jadi.
    replaces_id: UUID | None = None

    @model_validator(mode="after")
    def _balanced(self) -> "ManualEntryIn":
        debit = sum((line.debit for line in self.lines), ZERO)
        credit = sum((line.credit for line in self.lines), ZERO)
        if debit != credit:
            raise ValueError("Total debit dan kredit harus sama.")
        return self


class ReverseIn(Strict):
    memo: str = Field("", max_length=500)


class PeriodOut(BaseModel):
    month_start: date
    closed: bool


class PeriodChange(Strict):
    month_start: date
    closed: bool
