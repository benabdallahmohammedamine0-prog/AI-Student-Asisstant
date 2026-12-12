"""File storage abstraction (spec §8.4): local disk in development, S3-compatible in production.

MinIO is deliberately not used (archived upstream in 2026) — see docs/decisions/0002.
"""

from abc import ABC, abstractmethod


class StorageProvider(ABC):
    @abstractmethod
    def save(self, key: str, data: bytes) -> None: ...

    @abstractmethod
    def read(self, key: str) -> bytes: ...

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...


class StorageKeyError(ValueError):
    """Raised for keys that could escape the storage root (e.g. '../')."""
