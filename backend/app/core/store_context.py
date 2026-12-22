"""Mengenali toko setiap permintaan dari host yang dibuka pengguna, lalu menjalankan permintaan itu di dalam konteks toko tersebut.

Web dan PWA memanggil backend lewat jaringan internal, jadi host aslinya dikirim di X-Store-Host; header itu hanya dipercaya bila
disertai X-Store-Proxy-Key yang sama dengan STORE_PROXY_KEY, karena siapa pun bisa mengirim header ke alamat publik backend.
"""
import hmac
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from app.core import messages, stores
from app.core.database import engine
from app.core.errors import error_content
from app.core.http import files_from
from app.core.settings import settings
from app.core.store_limits import StoreLimiter

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
App = Callable[[Scope, Receive, Send], Awaitable[None]]

# Pemeriksaan kesehatan dipanggil Railway lewat alamat internal tanpa toko.
OPEN_PATHS = frozenset({"/health"})
# Jalur layanan Management membawa tokonya di permintaan dan dijaga kunci layanan, bukan host.
SERVICE_PREFIXES = ("/internal/management/",)
# Merek tidak dihitung batas laju: tanpanya web dan PWA tidak bisa menampilkan halaman apa pun, termasuk pesan batas laju itu sendiri.
UNLIMITED_PATHS = frozenset({"/v2/brand"})
HOST = b"host"
STORE_HOST = b"x-store-host"
PROXY_KEY = b"x-store-proxy-key"


def _tidy(raw: bytes) -> str:
    return raw.decode("latin-1").strip().lower().rstrip(".")


def forwarded_host(headers: dict[bytes, bytes]) -> str | None:
    """Host yang dibuka pengguna di web atau PWA, hanya bila kiriman proxy itu membawa kunci yang cocok."""
    key = settings.store_proxy_key
    forwarded = headers.get(STORE_HOST)
    sent_key = headers.get(PROXY_KEY, b"").decode("latin-1")
    trusted = bool(key) and forwarded is not None and hmac.compare_digest(sent_key, key)
    return _tidy(forwarded) if trusted else None


def host_of(headers: dict[bytes, bytes]) -> str:
    """Host huruf kecil tanpa titik di akhir; host kiriman proxy dipakai hanya bila kuncinya cocok."""
    return forwarded_host(headers) or _tidy(headers.get(HOST, b""))


def _lookup(host: str) -> stores.Store | None:
    with engine.connect() as conn:
        return stores.for_host(conn, host)


class StoreContext:
    def __init__(self, app: App, limiter: StoreLimiter) -> None:
        self.app = app
        self.limiter = limiter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        if scope["type"] != "http" or path in OPEN_PATHS or path.startswith(SERVICE_PREFIXES):
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        forwarded = forwarded_host(headers)
        store = await run_in_threadpool(_lookup, forwarded or _tidy(headers.get(HOST, b"")))
        if store is None:
            await JSONResponse(error_content(404, messages.STORE_UNKNOWN, "STORE_UNKNOWN"), status_code=404)(scope, receive, send)
            return
        if not store.active:
            await JSONResponse(error_content(403, messages.STORE_SUSPENDED, "STORE_SUSPENDED"), status_code=403)(scope, receive, send)
            return
        wait = None if scope.get("path") in UNLIMITED_PATHS else await run_in_threadpool(self.limiter.charge, store.id, scope.get("method", "GET"))
        if wait is not None:
            refused = JSONResponse(error_content(429, messages.STORE_RATE_LIMITED, "STORE_RATE_LIMITED"), status_code=429, headers={"Retry-After": str(wait)})
            await refused(scope, receive, send)
            return
        # Scheme dari permintaan yang sampai (uvicorn membaca X-Forwarded-Proto), host dari web atau PWA yang meneruskannya.
        origin = f"{scope.get('scheme', 'https')}://{forwarded}" if forwarded else None
        with stores.using(store.id), files_from(origin):
            await self.app(scope, receive, send)
