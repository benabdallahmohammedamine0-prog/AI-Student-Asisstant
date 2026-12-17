"""Fixed-window rate limiting (spec §10.1: login, password reset, uploads).

Redis in every real environment, so limits hold across API processes. The in-memory
version exists for unit tests only.
"""

import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from functools import lru_cache

import redis

from app.core.config import get_settings


@dataclass(frozen=True)
class Limit:
    """At most `max_hits` within `window_seconds` for one key."""

    scope: str
    max_hits: int
    window_seconds: int


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__(f"Rate limit exceeded, retry after {retry_after}s")
        self.retry_after = retry_after


class RateLimiter(ABC):
    def hit(self, limit: Limit, key: str) -> None:
        """Count one attempt; raise RateLimitExceeded once the window is full."""
        count, ttl = self._increment(f"rl:{limit.scope}:{key}", limit.window_seconds)
        if count > limit.max_hits:
            raise RateLimitExceeded(retry_after=max(ttl, 1))

    @abstractmethod
    def _increment(self, key: str, window_seconds: int) -> tuple[int, int]:
        """Return (hits in current window, seconds until the window resets)."""

    @abstractmethod
    def reset(self) -> None:
        """Forget every counter (tests only)."""


class RedisRateLimiter(RateLimiter):
    def __init__(self, url: str) -> None:
        self.client = redis.Redis.from_url(url, socket_connect_timeout=2)

    def _increment(self, key: str, window_seconds: int) -> tuple[int, int]:
        pipe = self.client.pipeline()
        pipe.incr(key)
        pipe.expire(key, window_seconds, nx=True)  # start the window on the first hit
        pipe.ttl(key)
        count, _, ttl = pipe.execute()
        return int(count), int(ttl)

    def reset(self) -> None:
        for key in self.client.scan_iter("rl:*"):
            self.client.delete(key)


class InMemoryRateLimiter(RateLimiter):
    def __init__(self) -> None:
        self._windows: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()

    def _increment(self, key: str, window_seconds: int) -> tuple[int, int]:
        now = time.monotonic()
        with self._lock:
            count, ends_at = self._windows.get(key, (0, now + window_seconds))
            if now >= ends_at:
                count, ends_at = 0, now + window_seconds
            count += 1
            self._windows[key] = (count, ends_at)
        return count, int(ends_at - now)

    def reset(self) -> None:
        self._windows.clear()


@lru_cache
def get_rate_limiter() -> RateLimiter:
    settings = get_settings()
    if settings.rate_limit_backend == "redis":
        return RedisRateLimiter(settings.redis_url)
    return InMemoryRateLimiter()


# Limits from spec §10.1. Per-IP limits stop broad attacks; per-email limits stop
# guessing one account's password or flooding one inbox.
LOGIN_PER_IP = Limit("login-ip", 20, 15 * 60)
LOGIN_PER_EMAIL = Limit("login-email", 5, 15 * 60)
REGISTER_PER_IP = Limit("register-ip", 10, 60 * 60)
FORGOT_PER_IP = Limit("forgot-ip", 10, 60 * 60)
FORGOT_PER_EMAIL = Limit("forgot-email", 3, 60 * 60)
RESET_PER_IP = Limit("reset-ip", 10, 60 * 60)
# Phase 3: each upload costs minutes of CPU, so it is limited per account.
UPLOAD_PER_USER = Limit("upload-user", 30, 60 * 60)
SUMMARY_PER_USER = Limit("summary-user", 30, 3600)
REPORT_PER_USER = Limit("report-user", 20, 3600)
SEARCH_PER_USER = Limit("search-user", 120, 3600)
EXPORT_PER_USER = Limit("export-user", 30, 3600)
QUIZ_PER_USER = Limit("quiz-user", 300, 3600)
TUTOR_PER_USER = Limit("tutor-user", 60, 3600)
DELETE_ACCOUNT_PER_USER = Limit("delete-account", 5, 15 * 60)
