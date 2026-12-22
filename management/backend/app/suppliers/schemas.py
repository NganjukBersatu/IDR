"""Bentuk kiriman dan jawaban pemasok."""

import re
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.text_policy import tidy

NAME_MAX = 120
PHONE_MAX = 30
NOTE_MAX = 500
_PHONE = re.compile(r"^\+?[0-9][0-9 -]{3,28}[0-9]$")


def _tidy_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = tidy(value)
    return cleaned or None


class _SupplierFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("name", check_fields=False)
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = tidy(value)
        if not 1 <= len(cleaned) <= NAME_MAX:
            raise ValueError("name")
        return cleaned

    @field_validator("phone", check_fields=False)
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        cleaned = _tidy_optional(value)
        if cleaned is not None and _PHONE.match(cleaned) is None:
            raise ValueError("phone")
        return cleaned

    @field_validator("note", check_fields=False)
    @classmethod
    def _note(cls, value: str | None) -> str | None:
        cleaned = _tidy_optional(value)
        if cleaned is not None and len(cleaned) > NOTE_MAX:
            raise ValueError("note")
        return cleaned


class SupplierCreate(_SupplierFields):
    name: str = Field(max_length=NAME_MAX * 2)
    # Kosong berarti dipakai semua cabang usaha.
    outlet_id: UUID | None = None
    phone: str | None = Field(None, max_length=PHONE_MAX * 2)
    note: str | None = Field(None, max_length=NOTE_MAX * 2)


class SupplierPatch(_SupplierFields):
    """Hanya field yang dikirim yang berubah; null mengosongkan field opsional."""

    name: str | None = Field(None, max_length=NAME_MAX * 2)
    outlet_id: UUID | None = None
    phone: str | None = Field(None, max_length=PHONE_MAX * 2)
    note: str | None = Field(None, max_length=NOTE_MAX * 2)


class SupplierOut(BaseModel):
    id: str
    outlet_id: str | None
    name: str
    phone: str | None
    note: str | None
    archived: bool
    etag: str


class SupplierPage(BaseModel):
    suppliers: list[SupplierOut]
    next_page_token: str
