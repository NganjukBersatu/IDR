"""Pintu cache Redis bersama kasir; tanpa REDIS_URL atau saat Redis bermasalah setiap bacaan dianggap tidak ada, jadi sumbernya tetap database."""

import logging

import redis

from app.core.settings import settings

log = logging.getLogger("management.cache")

# Batas pendek supaya Redis yang lambat tidak menahan permintaan; database tetap sumber kebenaran (aturan 18.1 dan 20.1).
TIMEOUT_SECONDS = 0.2
# Kunci Management diberi awalan sendiri karena Redis dipakai bersama backend kasir.
PREFIX = "mgmt:v1:"

_client = redis.Redis.from_url(settings.redis_url, socket_timeout=TIMEOUT_SECONDS, socket_connect_timeout=TIMEOUT_SECONDS, decode_responses=True) if settings.redis_url else None


def read(key: str) -> str | None:
    if _client is None:
        return None
    try:
        found = _client.get(PREFIX + key)
    except redis.RedisError:
        log.warning("cache read failed: key=%s", key, exc_info=True)
        return None
    return found if isinstance(found, str) else None


def write(key: str, value: str, ttl_seconds: int) -> None:
    if _client is None:
        return
    try:
        _client.set(PREFIX + key, value, ex=ttl_seconds)
    except redis.RedisError:
        log.warning("cache write failed: key=%s", key, exc_info=True)


def increment(key: str) -> None:
    if _client is None:
        return
    try:
        _client.incr(PREFIX + key)
    except redis.RedisError:
        log.error("cache generation bump failed, cached values stay until their TTL: key=%s", key, exc_info=True)
