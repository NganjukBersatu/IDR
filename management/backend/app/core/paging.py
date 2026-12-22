"""Halaman keyset (aturan 4.9 dan 17.3): ukuran halaman terbatas dan token posisi buram yang ditandatangani, terikat ke daftar dan filternya."""

import base64
import hashlib
import hmac
import json
from typing import cast

from app.core import messages
from app.core.errors import BAD_REQUEST, DomainError
from app.core.settings import settings

DEFAULT_SIZE = 50
MAX_SIZE = 100
# Token sah tidak pernah sepanjang ini; batas mencegah kerja HMAC atas kiriman raksasa.
TOKEN_MAX_LENGTH = 1024
_KEY = settings.page_token_key.encode()


def _invalid() -> DomainError:
    return DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")


def page_size(requested: int | None) -> int:
    """Kosong memakai bawaan, di atas maksimal diturunkan ke maksimal, nol atau negatif ditolak."""
    if requested is None:
        return DEFAULT_SIZE
    if requested < 1:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "PAGE_SIZE_INVALID", "page_size")
    return min(requested, MAX_SIZE)


def _signature(body: bytes) -> bytes:
    return hmac.new(_KEY, body, hashlib.sha256).digest()


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def next_token(scope: str, position: list[str]) -> str:
    """`scope` menyebut daftar, usaha, filter, dan urutan; token dari daftar atau filter lain ditolak."""
    body = json.dumps({"s": scope, "p": position}, separators=(",", ":")).encode()
    return f"{_encode(body)}.{_encode(_signature(body))}"


def position_after(token: str | None, scope: str) -> list[str] | None:
    """Posisi terakhir halaman sebelumnya, atau None untuk halaman pertama."""
    if token is None or token == "":
        return None
    if len(token) > TOKEN_MAX_LENGTH or token.count(".") != 1:
        raise _invalid()
    body_text, signature_text = token.split(".")
    try:
        body = _decode(body_text)
        signature = _decode(signature_text)
    except ValueError as error:
        raise _invalid() from error
    if not hmac.compare_digest(signature, _signature(body)):
        raise _invalid()
    payload: object = json.loads(body)
    if not isinstance(payload, dict):
        raise _invalid()
    fields = cast(dict[str, object], payload)
    position = fields.get("p")
    if fields.get("s") != scope or not isinstance(position, list):
        raise _invalid()
    parts = cast(list[object], position)
    if not all(isinstance(part, str) for part in parts):
        raise _invalid()
    return [str(part) for part in parts]
