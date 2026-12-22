"""Pembaca aliran data satu toko dari backend POS, dengan batas waktu, halaman keyset, dan batas jumlah halaman."""

from collections.abc import Iterator
from datetime import date, datetime
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app.core.settings import settings

EXPORT_PATH = "/internal/management/stores/{store}/{stream}"
CHANGES_PATH = "/internal/management/stores/{store}/changes"
ACKNOWLEDGE_PATH = "/internal/management/stores/{store}/changes:acknowledge"
ABSENCE_TIMES_PATH = "/internal/management/stores/{store}/absence-times"
# Jumlah catatan perubahan per halaman; sama dengan PAGE_LIMIT di template/backend/app/management_link/changes.py.
CHANGES_PAGE = 1000
SERVICE_KEY_HEADER = "X-Management-Service-Key"
# Satu halaman ditunggu paling lama 20 detik; penarik berjalan di latar, jadi lebih longgar dari permintaan pengguna (aturan 18.1).
TIMEOUT = httpx.Timeout(20.0, connect=3.0)
# Satu aliran satu rentang paling banyak 200 halaman (200.000 baris); lebih dari itu berarti rentang harus dipersempit.
MAX_PAGES = 200
OK = 200
NO_CONTENT = 204
NOT_LINKED = 403

Row = dict[str, Any]


class PosSyncError(Exception):
    """Kegagalan menarik data POS; `code` dicatat di status sinkron dan menentukan apakah layak dicoba lagi."""

    def __init__(self, code: str, retryable: bool) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable


class Change(BaseModel):
    """Satu catatan perubahan kasir; hari usaha kosong berarti seluruh riwayat sumber itu berubah."""

    id: str
    source: str
    business_day: date | None


class _Changes(BaseModel):
    changes: list[Change]


class AbsenceTimes(BaseModel):
    """Jam menurut kasir: hari yang alpa otomatisnya mulai berlaku sejak pengecekan sebelumnya, dan kapan alpa berikutnya berlaku."""

    checked_at: datetime
    due_days: list[date]
    next_at: datetime | None


class PosExportClient:
    """Satu klien HTTP untuk satu putaran penarik; ditutup pemanggil lewat with."""

    def __init__(self) -> None:
        self._http = httpx.Client(base_url=settings.pos_api_url, timeout=TIMEOUT, headers={SERVICE_KEY_HEADER: settings.pos_service_key})

    def __enter__(self) -> "PosExportClient":
        return self

    def __exit__(self, *_: object) -> None:
        self._http.close()

    def rows(self, store: str, stream: str, start: date | None = None, until: date | None = None) -> Iterator[Row]:
        params: dict[str, str] = {}
        if start is not None and until is not None:
            params = {"from": start.isoformat(), "until": until.isoformat()}
        after: str | None = None
        for _ in range(MAX_PAGES):
            page = self._page(store, stream, {**params, **({"after": after} if after else {})})
            yield from page["rows"]
            after = page.get("next_after")
            if not after:
                return
        raise PosSyncError("PAGE_LIMIT_REACHED", retryable=False)

    def changes(self, store: str) -> list[Change]:
        """Catatan perubahan toko yang belum diolah, tertua dulu (paling banyak satu halaman kasir)."""
        body = self._send("GET", CHANGES_PATH.format(store=store), OK)
        try:
            return _Changes.model_validate(body).changes
        except ValidationError as error:
            raise PosSyncError("POS_ANSWER_INVALID", retryable=False) from error

    def acknowledge(self, store: str, ids: list[str]) -> None:
        """Catatan yang sudah diolah dihapus di kasir."""
        self._send("POST", ACKNOWLEDGE_PATH.format(store=store), NO_CONTENT, {"ids": ids})

    def absence_times(self, store: str, after: datetime) -> AbsenceTimes:
        body = self._send("GET", ABSENCE_TIMES_PATH.format(store=store), OK, params={"after": after.isoformat()})
        try:
            return AbsenceTimes.model_validate(body)
        except ValidationError as error:
            raise PosSyncError("POS_ANSWER_INVALID", retryable=False) from error

    def _send(self, method: str, path: str, expected: int, payload: dict[str, Any] | None = None, params: dict[str, str] | None = None) -> object:
        try:
            response = self._http.request(method, path, json=payload, params=params)
        except httpx.HTTPError as error:
            raise PosSyncError("POS_UNREACHABLE", retryable=True) from error
        if response.status_code == NOT_LINKED:
            raise PosSyncError("STORE_NOT_LINKED", retryable=False)
        if response.status_code != expected:
            raise PosSyncError(f"POS_HTTP_{response.status_code}", retryable=response.status_code >= 500)
        return None if expected == NO_CONTENT else response.json()

    def _page(self, store: str, stream: str, params: dict[str, str]) -> dict[str, Any]:
        body = self._send("GET", EXPORT_PATH.format(store=store, stream=stream), OK, params=params)
        if not isinstance(body, dict) or not isinstance(body.get("rows"), list):
            raise PosSyncError("POS_ANSWER_INVALID", retryable=False)
        return body  # type: ignore[return-value]  # bentuk sudah diperiksa di atas
