"""Panggilan ke backend POS untuk memeriksa akun toko saat masuk; satu-satunya tempat produk mempercayai identitas dari POS."""

import logging
import re
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.core import messages
from app.core.errors import BAD_GATEWAY, BAD_REQUEST, FORBIDDEN, TOO_MANY_REQUESTS, UNAUTHENTICATED, DomainError
from app.core.settings import settings

SIGN_IN_PATH = "/internal/management/sign-ins"
GROUP_STORES_PATH = "/internal/management/group-stores"
LINK_PATH = "/internal/management/stores/{store}/link"
# Pemeriksaan harus cepat; lebih lama dari ini pengguna lebih baik diminta mencoba lagi (aturan 18.1).
TIMEOUT = httpx.Timeout(5.0, connect=2.0)
SERVICE_KEY_HEADER = "X-Management-Service-Key"
OK = 200
COLOR_KEYS = frozenset(
    {
        "primary",
        "primary_deep",
        "accent",
        "accent_deep",
        "accent_soft",
        "accent_line",
        "soft",
        "surface",
        "tint",
        "line",
        "page",
        "on_primary",
        "ink",
        "ink_soft",
        "ink_line",
        "muted",
        "chrome",
        "on_chrome",
    }
)
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
ASSET_URL_MAX_LENGTH = 2000

logger = logging.getLogger(__name__)


class _Brand(BaseModel):
    """Nama, palet, logo, dan ikon toko; foto depan toko tidak dibawa karena hanya dipakai halaman masuk kasir."""

    name: str = Field(min_length=1, max_length=40)
    short_name: str = Field(min_length=1, max_length=12)
    slug: str = Field(pattern=r"^[a-z][a-z0-9]{1,19}$")
    storefront_caption: str = Field(min_length=1, max_length=100)
    colors: dict[str, str]
    dark_colors: dict[str, str] | None = None
    logo_url: str | None = None
    icon_url: str | None = None

    @field_validator("logo_url", "icon_url", mode="before")
    @classmethod
    def _asset_url(cls, value: object) -> str | None:
        """Alamat gambar yang bukan https atau terlalu panjang dibuang saja, supaya palet tetap terpakai tanpa logonya."""
        return value if isinstance(value, str) and value.startswith("https://") and len(value) <= ASSET_URL_MAX_LENGTH else None

    @field_validator("colors", "dark_colors")
    @classmethod
    def _palette(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        if frozenset(value) != COLOR_KEYS or not all(HEX_COLOR.fullmatch(color) for color in value.values()):
            raise ValueError("palette must hold every color key as #rrggbb")
        return {key: color.lower() for key, color in value.items()}


class _Named(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)


class _User(_Named):
    can_link: bool


class _Redeemed(BaseModel):
    store: _Named
    user: _User
    outlets: list[_Named] = Field(max_length=500)
    # Diperiksa terpisah di brand_of: merek yang rusak hanya membuat tampilan memakai merek platform, bukan menggagalkan masuk.
    brand: dict[str, object] | None = None
    remembered: bool = False
    # Alamat web admin kasir yang sudah diperiksa POS milik toko ini; kosong bila pengguna tidak datang dari web admin.
    admin_url: str | None = Field(None, max_length=300, pattern=r"^https?://[a-z0-9.-]+(:\d+)?$")


@dataclass(frozen=True, kw_only=True)
class PosStore:
    store_id: str
    store_name: str
    outlets: tuple[tuple[str, str], ...]
    brand: dict[str, object] | None = None
    admin_url: str | None = None


@dataclass(frozen=True, kw_only=True)
class PosEntry(PosStore):
    user_id: str
    user_name: str
    can_link: bool
    remembered: bool = False


def brand_of(raw: dict[str, object] | None) -> dict[str, object] | None:
    """Merek toko dari POS yang sudah diperiksa bentuknya; None bila POS belum mengirimnya atau isinya tidak sah."""
    if raw is None:
        return None
    try:
        return _Brand.model_validate(raw).model_dump()
    except ValidationError:
        logger.warning("POS sent a store brand that failed validation; the platform brand is used instead")
        return None


class _Refusal(BaseModel):
    code: str = ""


# Penolakan POS yang diteruskan apa adanya ke layar masuk: (status, kode) menjadi kalimat dan field yang ditolak.
_SIGN_IN_REFUSALS: dict[tuple[int, str], tuple[str, str | None]] = {
    (UNAUTHENTICATED, "INVALID_CREDENTIALS"): (messages.INVALID_CREDENTIALS, None),
    (FORBIDDEN, "ACCOUNT_DISABLED"): (messages.ACCOUNT_DISABLED, None),
    (FORBIDDEN, "MANAGEMENT_ACCESS_DENIED"): (messages.MANAGEMENT_ACCESS_DENIED, None),
    (BAD_REQUEST, "STORE_REQUIRED"): (messages.STORE_REQUIRED, "store"),
    (TOO_MANY_REQUESTS, "TOO_MANY_LOGIN_ATTEMPTS"): (messages.TOO_MANY_LOGIN_ATTEMPTS, None),
}


def _wait_seconds(response: httpx.Response) -> int | None:
    raw = response.headers.get("retry-after", "")
    return int(raw) if raw.isascii() and raw.isdigit() else None


def _entry(response: httpx.Response) -> PosEntry:
    try:
        body = _Redeemed.model_validate_json(response.content)
    except ValidationError as error:
        raise DomainError(messages.POS_UNREACHABLE, BAD_GATEWAY, "POS_ANSWER_INVALID") from error
    outlets = tuple((outlet.id, outlet.name) for outlet in body.outlets)
    return PosEntry(
        store_id=body.store.id,
        store_name=body.store.name,
        user_id=body.user.id,
        user_name=body.user.name,
        can_link=body.user.can_link,
        outlets=outlets,
        brand=brand_of(body.brand),
        admin_url=body.admin_url,
        remembered=body.remembered,
    )


def sign_in(*, origin: str, store: str | None, username: str, password: str, remember: bool, admin_url: str | None) -> PosEntry:
    """Nama pengguna dan kata sandi akun toko diperiksa POS; toko dikenali POS dari alamat Management yang dibuka pengguna."""
    payload = {"origin": origin, "store": store, "username": username, "password": password, "remember": remember, "admin_url": admin_url}
    try:
        response = httpx.post(settings.pos_api_url + SIGN_IN_PATH, json=payload, headers={SERVICE_KEY_HEADER: settings.pos_service_key}, timeout=TIMEOUT)
    except httpx.HTTPError as error:
        raise DomainError(messages.POS_UNREACHABLE, BAD_GATEWAY, "POS_UNREACHABLE") from error
    if response.status_code == OK:
        return _entry(response)
    try:
        code = _Refusal.model_validate_json(response.content).code
    except ValidationError:
        code = ""
    refused = _SIGN_IN_REFUSALS.get((response.status_code, code))
    if refused is None:
        raise DomainError(messages.POS_UNREACHABLE, BAD_GATEWAY, "POS_UNREACHABLE")
    sentence, field = refused
    raise DomainError(sentence, response.status_code, code, field, _wait_seconds(response))


class _GroupStores(BaseModel):
    stores: list[_Named] = Field(max_length=100)


class _Linked(BaseModel):
    store: _Named
    outlets: list[_Named] = Field(max_length=500)
    brand: dict[str, object] | None = None


def _service_headers() -> dict[str, str]:
    return {SERVICE_KEY_HEADER: settings.pos_service_key}


def _unreachable() -> DomainError:
    return DomainError(messages.POS_UNREACHABLE, BAD_GATEWAY, "POS_UNREACHABLE")


def group_stores(via: list[str]) -> list[tuple[str, str]]:
    """Toko (id, nama) yang menurut operator POS satu usaha dengan toko `via`."""
    try:
        response = httpx.get(settings.pos_api_url + GROUP_STORES_PATH, params={"via": via}, headers=_service_headers(), timeout=TIMEOUT)
        response.raise_for_status()
        found = _GroupStores.model_validate_json(response.content)
    except (httpx.HTTPError, ValidationError) as error:
        raise _unreachable() from error
    return [(store.id, store.name) for store in found.stores]


def link_group_store(store: str, via: list[str]) -> PosStore:
    try:
        response = httpx.put(settings.pos_api_url + LINK_PATH.format(store=store), json={"via": via}, headers=_service_headers(), timeout=TIMEOUT)
        response.raise_for_status()
        linked = _Linked.model_validate_json(response.content)
    except (httpx.HTTPError, ValidationError) as error:
        raise _unreachable() from error
    outlets = tuple((outlet.id, outlet.name) for outlet in linked.outlets)
    return PosStore(store_id=linked.store.id, store_name=linked.store.name, outlets=outlets, brand=brand_of(linked.brand))
