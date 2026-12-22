"""Versi baris untuk ETag dan If-Match (aturan 17.5): ubah dan hapus wajib menyebut versi yang dilihat layar, supaya tulisan orang lain tidak tertimpa diam-diam."""

import re

from fastapi import Header

from app.core import messages
from app.core.errors import BAD_REQUEST, PRECONDITION_FAILED, PRECONDITION_REQUIRED, DomainError

_STRONG_TAG = re.compile(r'^"v([1-9][0-9]{0,8})"$')


def etag(version: int) -> str:
    return f'"v{version}"'


def expected_version(if_match: str | None = Header(None, alias="If-Match")) -> int:
    """Dependensi rute ubah dan hapus: versi dari If-Match; tanpa header dijawab 428."""
    if if_match is None:
        raise DomainError(messages.VERSION_REQUIRED, PRECONDITION_REQUIRED, "VERSION_REQUIRED")
    found = _STRONG_TAG.match(if_match.strip())
    if found is None:
        raise DomainError(messages.REQUEST_INVALID, BAD_REQUEST, "VERSION_INVALID")
    return int(found.group(1))


def stale() -> DomainError:
    """Baris sudah berubah sejak dilihat; pemanggil memuat ulang lalu mencoba lagi."""
    return DomainError(messages.VERSION_STALE, PRECONDITION_FAILED, "VERSION_STALE")
