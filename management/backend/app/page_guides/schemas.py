"""Bentuk kiriman dan jawaban panduan halaman."""

import unicodedata

from pydantic import BaseModel, ConfigDict, Field, field_validator

PAGE_KEY_PATTERN = r"^[a-z0-9]+(?:[.-][a-z0-9]+)*$"
PAGE_KEY_MAX = 80
BODY_MAX = 4000


def _body(value: str) -> str:
    # Baris baru dipertahankan karena panduan ditulis sebagai langkah per baris; tidy() akan meleburnya.
    cleaned = unicodedata.normalize("NFC", value).replace("\r\n", "\n").strip()
    if not 1 <= len(cleaned) <= BODY_MAX:
        raise ValueError("body")
    return cleaned


class GuideCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page_key: str = Field(pattern=PAGE_KEY_PATTERN, max_length=PAGE_KEY_MAX)
    body: str = Field(max_length=BODY_MAX * 2)

    _clean_body = field_validator("body")(_body)


class GuideUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(max_length=BODY_MAX * 2)

    _clean_body = field_validator("body")(_body)


class GuideOut(BaseModel):
    page_key: str
    body: str
    etag: str
