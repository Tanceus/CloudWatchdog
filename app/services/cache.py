"""Latest service status cache. Redis in Docker, in-memory during tests."""

import json
import logging
import time
from typing import Protocol

import redis

from app.config import settings

logger = logging.getLogger("cloudwatchdog.cache")


class StatusCache(Protocol):
    def get(self, service_id: int) -> dict | None: ...

    def set(self, service_id: int, payload: dict) -> None: ...

    def delete(self, service_id: int) -> None: ...

    def ping(self) -> bool: ...


class MemoryStatusCache:
    def __init__(self, ttl_seconds: int) -> None:
        self._ttl = ttl_seconds
        self._items: dict[int, tuple[float, dict]] = {}

    def get(self, service_id: int) -> dict | None:
        item = self._items.get(service_id)
        if item is None:
            return None
        expires_at, payload = item
        if expires_at < time.time():
            self._items.pop(service_id, None)
            return None
        return dict(payload)

    def set(self, service_id: int, payload: dict) -> None:
        self._items[service_id] = (time.time() + self._ttl, dict(payload))

    def delete(self, service_id: int) -> None:
        self._items.pop(service_id, None)

    def ping(self) -> bool:
        return True


class RedisStatusCache:
    def __init__(self, url: str, ttl_seconds: int) -> None:
        self._ttl = ttl_seconds
        self._client = redis.Redis.from_url(url, decode_responses=True, socket_connect_timeout=2)

    def _key(self, service_id: int) -> str:
        return f"service_status:{service_id}"

    def get(self, service_id: int) -> dict | None:
        try:
            raw = self._client.get(self._key(service_id))
        except redis.RedisError:
            logger.warning("Redis get failed for service %s", service_id, exc_info=True)
            return None
        if raw is None:
            return None
        return json.loads(raw)

    def set(self, service_id: int, payload: dict) -> None:
        try:
            self._client.set(self._key(service_id), json.dumps(payload), ex=self._ttl)
        except redis.RedisError:
            logger.warning("Redis set failed for service %s", service_id, exc_info=True)

    def delete(self, service_id: int) -> None:
        try:
            self._client.delete(self._key(service_id))
        except redis.RedisError:
            logger.warning("Redis delete failed for service %s", service_id, exc_info=True)

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())
        except redis.RedisError:
            logger.warning("Redis ping failed", exc_info=True)
            return False


_cache: StatusCache | None = None


def get_cache() -> StatusCache:
    global _cache
    if _cache is None:
        if settings.redis_url.startswith("memory://"):
            _cache = MemoryStatusCache(settings.cache_ttl_seconds)
        else:
            _cache = RedisStatusCache(settings.redis_url, settings.cache_ttl_seconds)
    return _cache
