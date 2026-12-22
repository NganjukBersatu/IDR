"""Batas laju per toko (aturan 24.5): satu toko yang lepas kendali tidak boleh melambatkan toko lain di sistem yang sama.

Setiap permintaan dihitung per toko per menit; tulis lebih mahal daripada baca (aturan 17.7.1). Dengan REDIS_URL hitungannya dibagi
semua worker; tanpanya hitungan per proses. Redis yang lambat atau mati tidak pernah menolak permintaan: batas dilewati dan dicatat,
karena pembatas laju tidak boleh menjadi sebab layanan berhenti (aturan 20.7.2).
"""
import logging
import threading
import time

from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.core.cache_store import TIMEOUT_SECONDS

WINDOW_SECONDS = 60
READ_WEIGHT = 1
WRITE_WEIGHT = 5
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
PREFIX = "cafe:limit"
# Peringatan Redis mati dicatat paling sering sekali semenit, supaya log tidak banjir saat setiap permintaan melewatinya.
WARN_EVERY_SECONDS = 60

log = logging.getLogger("cafe.limits")


class StoreLimiter:
    def __init__(self, per_minute: int, redis_url: str = "") -> None:
        self._limit = per_minute
        self._redis = (
            Redis.from_url(redis_url, socket_timeout=TIMEOUT_SECONDS, socket_connect_timeout=TIMEOUT_SECONDS, retry=Retry(NoBackoff(), 0))
            if redis_url
            else None
        )
        # Hanya jendela menit berjalan yang disimpan, jadi ukurannya sebanyak toko yang aktif dalam semenit.
        self._local: dict[tuple[str, int], int] = {}
        self._lock = threading.Lock()
        self._next_warning = 0.0

    def charge(self, store_id: str, method: str) -> int | None:
        """Mencatat satu permintaan; detik tunggu bila batas toko itu terlampaui, None bila boleh dilayani."""
        weight = READ_WEIGHT if method.upper() in SAFE_METHODS else WRITE_WEIGHT
        # Jendela memakai jam dinding karena dibagi antarproses lewat Redis; hasilnya perkiraan beban, bukan keputusan kebenaran data.
        now = time.time()
        window = int(now // WINDOW_SECONDS)
        used = self._shared(store_id, window, weight) if self._redis is not None else self._own(store_id, window, weight)
        if used is None or used <= self._limit:
            return None
        # Dicatat sekali per toko per menit, saat batas pertama kali terlampaui, supaya lonjakan tidak membanjiri log.
        if used - weight <= self._limit:
            log.warning("store over rate limit: store=%s limit=%d per %ds", store_id, self._limit, WINDOW_SECONDS)
        return max(1, int(WINDOW_SECONDS - now % WINDOW_SECONDS))

    def _shared(self, store_id: str, window: int, weight: int) -> int | None:
        key = f"{PREFIX}:{store_id}:{window}"
        try:
            pipe = self._redis.pipeline()
            pipe.incrby(key, weight)
            pipe.expire(key, WINDOW_SECONDS * 2)
            used, _ = pipe.execute()
        except RedisError:
            started = time.monotonic()
            if started >= self._next_warning:
                self._next_warning = started + WARN_EVERY_SECONDS
                log.warning("store rate limit skipped: redis unreachable")
            return None
        return int(used)

    def _own(self, store_id: str, window: int, weight: int) -> int:
        with self._lock:
            for stale in [key for key in self._local if key[1] != window]:
                del self._local[stale]
            used = self._local.get((store_id, window), 0) + weight
            self._local[(store_id, window)] = used
            return used
