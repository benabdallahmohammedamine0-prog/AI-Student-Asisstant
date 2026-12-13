"""Short-lived named locks, so two workers never pay twice for the same AI output.

Redis in every real environment (`SET NX EX`, released only by its owner); the
in-memory version is for unit tests.
"""

import secrets
import threading
import time
from abc import ABC, abstractmethod
from functools import lru_cache

import redis

from app.core.config import get_settings

_RELEASE = """
if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) end
return 0
"""


class Locks(ABC):
    @abstractmethod
    def acquire(self, name: str, ttl_seconds: int) -> str | None:
        """Owner token, or None when someone else holds the lock."""

    @abstractmethod
    def release(self, name: str, token: str) -> None: ...


class RedisLocks(Locks):
    def __init__(self, url: str) -> None:
        self._redis = redis.Redis.from_url(url)

    def acquire(self, name: str, ttl_seconds: int) -> str | None:
        token = secrets.token_hex(16)
        return token if self._redis.set(f"lock:{name}", token, nx=True, ex=ttl_seconds) else None

    def release(self, name: str, token: str) -> None:
        self._redis.eval(_RELEASE, 1, f"lock:{name}", token)


class InMemoryLocks(Locks):
    def __init__(self) -> None:
        self._held: dict[str, tuple[str, float]] = {}
        self._mutex = threading.Lock()

    def acquire(self, name: str, ttl_seconds: int) -> str | None:
        with self._mutex:
            held = self._held.get(name)
            if held and held[1] > time.monotonic():
                return None
            token = secrets.token_hex(16)
            self._held[name] = (token, time.monotonic() + ttl_seconds)
            return token

    def release(self, name: str, token: str) -> None:
        with self._mutex:
            if self._held.get(name, ("", 0))[0] == token:
                del self._held[name]


@lru_cache
def get_locks() -> Locks:
    return RedisLocks(get_settings().redis_url)
