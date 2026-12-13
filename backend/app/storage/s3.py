"""S3-compatible storage for production: Cloudflare R2 (spec §16 n° 4, ADR 0013).

Files are never public: the bucket stays private and every download goes through an
authenticated API route (spec §10.1). Keys are validated like the local backend so a
crafted key cannot reach another user's prefix through '..'.
"""

from __future__ import annotations

import posixpath
from typing import Any

from app.storage.base import StorageKeyError, StorageProvider


def check_key(key: str) -> str:
    """Same rule as the local disk: a relative path that stays inside the bucket root."""
    normalized = posixpath.normpath(key)
    if (
        not key
        or key.startswith("/")
        or "\\" in key
        or normalized != key
        or normalized.startswith("..")
    ):
        raise StorageKeyError(f"Invalid storage key: {key!r}")
    return key


class S3Storage(StorageProvider):
    """`client` is a boto3 S3 client (or any object with the same four methods)."""

    def __init__(self, client: Any, bucket: str) -> None:
        self.client = client
        self.bucket = bucket

    def save(self, key: str, data: bytes) -> None:
        key = check_key(key)
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data)

    def read(self, key: str) -> bytes:
        key = check_key(key)
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=key)
        except Exception as exc:
            if _is_missing(exc):
                raise FileNotFoundError(key) from exc
            raise
        return response["Body"].read()

    def exists(self, key: str) -> bool:
        key = check_key(key)
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
        except Exception as exc:
            if _is_missing(exc):
                return False
            raise
        return True

    def delete(self, key: str) -> None:
        # S3 delete is idempotent: deleting a missing key is not an error.
        key = check_key(key)
        self.client.delete_object(Bucket=self.bucket, Key=key)


def _is_missing(exc: Exception) -> bool:
    error = getattr(exc, "response", {}).get("Error", {})
    return str(error.get("Code")) in {"404", "NoSuchKey", "NotFound"}


def make_s3_client(
    *, endpoint_url: str, region: str, access_key_id: str, secret_access_key: str
) -> Any:
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        region_name=region,
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        config=Config(
            signature_version="s3v4",
            retries={"max_attempts": 3, "mode": "standard"},
            connect_timeout=10,
            read_timeout=60,
            # R2 rejects the optional CRC checksums newer boto3 adds by default.
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )
