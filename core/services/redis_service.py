"""Redis / Cache service wrapper with locking, JSON helpers, and health checks."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from django.conf import settings
from django.core.cache import cache

from core.logging import get_logger

logger = get_logger(__name__)


class RedisService:
    """High-level wrapper over Django's configured Redis cache backend."""

    def __init__(self, default_ttl: int | None = None) -> None:
        self.default_ttl = default_ttl or getattr(settings, "REDIS_CACHE_TTL", 300)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return cache.get(key, default)
        except Exception:
            logger.warning("redis_get_failed", key=key, exc_info=True)
            return default

    def set(self, key: str, value: Any, ttl: int | None = None) -> bool:
        try:
            cache.set(key, value, timeout=ttl if ttl is not None else self.default_ttl)
            return True
        except Exception:
            logger.warning("redis_set_failed", key=key, exc_info=True)
            return False

    def delete(self, key: str) -> bool:
        try:
            cache.delete(key)
            return True
        except Exception:
            logger.warning("redis_delete_failed", key=key, exc_info=True)
            return False

    def get_or_set(self, key: str, loader: Any, ttl: int | None = None) -> Any:
        cached = self.get(key)
        if cached is not None:
            return cached
        value = loader() if callable(loader) else loader
        self.set(key, value, ttl=ttl)
        return value

    def increment(self, key: str, delta: int = 1, ttl: int | None = None) -> int:
        """Atomically increment a counter key (initializing it if absent)."""
        if cache.add(key, delta, timeout=ttl if ttl is not None else self.default_ttl):
            return delta
        return int(cache.incr(key, delta))

    @contextmanager
    def distributed_lock(self, lock_name: str, timeout: int = 30) -> Iterator[bool]:
        """Lightweight cache-backed distributed lock using atomic add."""
        lock_key = f"lock:{lock_name}"
        acquired = bool(cache.add(lock_key, "1", timeout=timeout))
        try:
            yield acquired
        finally:
            if acquired:
                cache.delete(lock_key)

    def health_check(self) -> bool:
        probe_key = "health:ping"
        try:
            cache.set(probe_key, "pong", timeout=10)
            return cache.get(probe_key) == "pong"
        except Exception:
            logger.warning("redis_health_check_failed", exc_info=True)
            return False


redis_service = RedisService()
