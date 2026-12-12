from app.core.config import Settings, get_settings
from app.storage.base import StorageProvider
from app.storage.local import LocalStorage


def get_storage(settings: Settings | None = None) -> StorageProvider:
    settings = settings or get_settings()
    if settings.storage_backend == "local":
        return LocalStorage(settings.storage_local_root)
    raise ValueError(f"Unknown storage backend: {settings.storage_backend}")
