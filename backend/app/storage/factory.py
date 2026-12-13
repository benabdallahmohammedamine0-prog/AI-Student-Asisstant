from app.core.config import Settings, get_settings
from app.storage.base import StorageProvider
from app.storage.local import LocalStorage


class StorageConfigError(RuntimeError):
    """The chosen storage backend is missing settings (no silent fallback to disk)."""


def get_storage(settings: Settings | None = None) -> StorageProvider:
    settings = settings or get_settings()
    if settings.storage_backend == "local":
        return LocalStorage(settings.storage_local_root)
    if settings.storage_backend == "s3":
        from app.storage.s3 import S3Storage, make_s3_client

        missing = [
            name
            for name, value in (
                ("S3_ENDPOINT_URL", settings.s3_endpoint_url),
                ("S3_BUCKET", settings.s3_bucket),
                ("S3_ACCESS_KEY_ID", settings.s3_access_key_id),
                ("S3_SECRET_ACCESS_KEY", settings.s3_secret_access_key),
            )
            if not value
        ]
        if missing:
            raise StorageConfigError("STORAGE_BACKEND=s3 needs " + ", ".join(missing))
        client = make_s3_client(
            endpoint_url=settings.s3_endpoint_url,  # type: ignore[arg-type]
            region=settings.s3_region,
            access_key_id=settings.s3_access_key_id,  # type: ignore[arg-type]
            secret_access_key=settings.s3_secret_access_key.get_secret_value(),  # type: ignore[union-attr]
        )
        return S3Storage(client, settings.s3_bucket)  # type: ignore[arg-type]
    raise ValueError(f"Unknown storage backend: {settings.storage_backend}")
