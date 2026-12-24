"""Latest service status cache. Redis in Docker, in-memory during tests."""

import json
import logging
import time
from typing import Protocol

import redis

from app.config import settings

logger = logging.getLogger("cloudwatchdog.cache")

REDIS_TIMEOUT_SECONDS = 1


class StatusCache(Protocol):
    def get_many(self, service_ids: list[int]) -> dict[int, dict]: ...

    def set(self, service_id: int, payload: dict) -> None: ...

    def delete(self, service_id: int) -> None: ...

    def ping(self) -> bool: ...


class MemoryStatusCache:
    def __init__(self, ttl_seconds: int) -> None:
        self._ttl = ttl_seconds
        self._items: dict[int, tuple[float, dict]] = {}

    def get_many(self, service_ids: list[int]) -> dict[int, dict]:
        found = {service_id: self._get(service_id) for service_id in service_ids}
        return {service_id: payload for service_id, payload in found.items() if payload is not None}

    def _get(self, service_id: int) -> dict | None:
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
        self._client = redis.Redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=REDIS_TIMEOUT_SECONDS,
            socket_timeout=REDIS_TIMEOUT_SECONDS,
        )

    def _key(self, service_id: int) -> str:
        return f"service_status:{service_id}"

    def get_many(self, service_ids: list[int]) -> dict[int, dict]:
        if not service_ids:
            return {}
        try:
            values = self._client.mget([self._key(service_id) for service_id in service_ids])
        except redis.RedisError:
            logger.warning("Redis get failed for services %s", service_ids, exc_info=True)
            return {}
        return {service_id: json.loads(raw) for service_id, raw in zip(service_ids, values) if raw is not None}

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
