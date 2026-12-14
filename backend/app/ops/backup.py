"""Copy a database dump to the file storage (Cloudflare R2 in production).

Run on the server by deploy/backup.sh:
    pg_dump (in the postgres container) | python -m app.ops.backup (in the api container)

The dump arrives on stdin and is stored under `backups/` in the same private bucket as
the course files. Old copies are removed by a lifecycle rule on the bucket
(docs/deployment.md), not by this command, so it never needs delete rights on backups.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime

from app.storage.base import StorageProvider

# pg_dump custom format starts with these bytes; anything else (an error message, an
# empty pipe) must not be stored as if it were a backup.
PGDMP_MAGIC = b"PGDMP"
MIN_BYTES = 1024


class BackupError(RuntimeError):
    pass


def backup_key(now: datetime) -> str:
    return f"backups/db/{now:%Y/%m}/study-{now:%Y%m%dT%H%M%SZ}.dump"


def save_backup(storage: StorageProvider, data: bytes, now: datetime | None = None) -> str:
    if not data.startswith(PGDMP_MAGIC):
        raise BackupError("stdin is not a pg_dump custom-format archive (use pg_dump -Fc)")
    if len(data) < MIN_BYTES:
        raise BackupError(f"dump is only {len(data)} bytes: refusing to store it")
    key = backup_key(now or datetime.now(UTC))
    storage.save(key, data)
    if storage.read(key)[: len(PGDMP_MAGIC)] != PGDMP_MAGIC:  # read back what was written
        raise BackupError(f"{key} could not be read back")
    return key


def main() -> int:
    from app.storage.factory import get_storage

    data = sys.stdin.buffer.read()
    try:
        key = save_backup(get_storage(), data)
    except BackupError as exc:
        print(f"backup failed: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # storage unreachable, bad keys...: one readable line for the log
        print(f"backup failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"backup stored: {key} ({len(data) / 1_048_576:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
