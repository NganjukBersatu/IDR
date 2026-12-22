"""Mengunduh dari alamat luar yang diketik pengguna, dengan pengaman SSRF aturan 10.9.2.

Hanya https di port 443. Nama host di-resolve di sini dan semua alamatnya wajib alamat publik; koneksi dibuat ke alamat yang sudah
diperiksa itu (nama host tetap dipakai untuk SNI dan verifikasi sertifikat), sehingga DNS yang berubah di tengah jalan tidak bisa
mengarahkan ke jaringan dalam. Redirect dimatikan, dan isi dibaca bertahap sampai batas ukuran serta tenggat total.
"""
import ipaddress
import socket
import time
from urllib.parse import urlsplit

import httpx

HTTPS = "https"
HTTPS_PORT = 443
OK = 200
MAX_URL_LENGTH = 2000
CONNECT_SECONDS = 3.0
READ_SECONDS = 10.0
DEADLINE_SECONDS = 15.0
CHUNK_BYTES = 64 * 1024
# Banyak CDN menolak user agent bawaan pustaka; nama klien generik ini tidak membawa data toko atau pengguna.
USER_AGENT = "CashierImageCopy/1.0"


class RemoteFetchError(Exception):
    """Berkas dari alamat itu tidak bisa atau tidak boleh diambil; pesannya untuk developer."""


def _target(url: str) -> tuple[str, str]:
    """Nama host (huruf kecil) dan path beserta query dari alamat yang diizinkan."""
    if len(url) > MAX_URL_LENGTH:
        raise RemoteFetchError("url too long")
    parts = urlsplit(url.strip())
    if parts.scheme.lower() != HTTPS or not parts.hostname or parts.username is not None or parts.password is not None:
        raise RemoteFetchError("only https without credentials")
    try:
        port = parts.port or HTTPS_PORT
    except ValueError as error:
        raise RemoteFetchError("invalid port") from error
    if port != HTTPS_PORT:
        raise RemoteFetchError("only port 443")
    path = parts.path or "/"
    return parts.hostname.lower(), f"{path}?{parts.query}" if parts.query else path


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    mapped = ip.ipv4_mapped if isinstance(ip, ipaddress.IPv6Address) else None
    checked = mapped or ip
    return checked.is_global and not checked.is_multicast


def _vetted_addresses(host: str) -> list[str]:
    """Semua alamat publik untuk host itu, IPv4 lebih dulu; semua alamat hasil DNS wajib publik, karena satu alamat privat sudah cukup untuk SSRF."""
    try:
        found = socket.getaddrinfo(host, HTTPS_PORT, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as error:
        raise RemoteFetchError("host does not resolve") from error
    addresses = {str(entry[4][0]) for entry in found}
    if not addresses or not all(_is_public(address) for address in addresses):
        raise RemoteFetchError("host resolves to a non-public address")
    # IPv4 lebih dulu: banyak server (termasuk container) tidak punya jalur IPv6 keluar walau DNS memberi alamat IPv6.
    return sorted(addresses, key=lambda address: (":" in address, address))


class _Unreachable(RemoteFetchError):
    """Alamat itu tidak bisa disambungi; alamat berikutnya yang sudah diperiksa boleh dicoba."""


def _download(client: httpx.Client, host: str, path: str, address: str, max_bytes: int, accept: str, deadline: float) -> bytes:
    netloc = f"[{address}]" if ":" in address else address
    headers = {"Host": host, "Accept": accept, "User-Agent": USER_AGENT}
    try:
        with client.stream("GET", f"{HTTPS}://{netloc}{path}", headers=headers, extensions={"sni_hostname": host}) as response:
            if response.status_code != OK:
                raise RemoteFetchError(f"answered {response.status_code}")
            received = bytearray()
            for chunk in response.iter_bytes(CHUNK_BYTES):
                received.extend(chunk)
                if len(received) > max_bytes:
                    raise RemoteFetchError("too large")
                if time.monotonic() > deadline:
                    raise RemoteFetchError("too slow")
            return bytes(received)
    except (httpx.ConnectError, httpx.ConnectTimeout) as error:
        raise _Unreachable(type(error).__name__) from error
    except httpx.HTTPError as error:
        raise RemoteFetchError(type(error).__name__) from error


def fetch(url: str, max_bytes: int, accept: str) -> bytes:
    """Pindah ke alamat berikutnya hanya bila alamat itu tidak bisa disambungi; jawaban apa pun dari server dipakai apa adanya."""
    host, path = _target(url)
    addresses = _vetted_addresses(host)
    deadline = time.monotonic() + DEADLINE_SECONDS
    timeout = httpx.Timeout(READ_SECONDS, connect=CONNECT_SECONDS)
    unreachable: _Unreachable | None = None
    # trust_env=False: proxy dari variabel lingkungan tidak dipakai, supaya koneksi benar-benar ke alamat yang sudah diperiksa.
    with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False) as client:
        for address in addresses:
            if time.monotonic() > deadline:
                break
            try:
                return _download(client, host, path, address, max_bytes, accept, deadline)
            except _Unreachable as error:
                unreachable = error
    raise RemoteFetchError("no vetted address reachable") from unreachable
