from datetime import UTC, datetime

import pytest

from app.ops.backup import BackupError, backup_key, save_backup
from app.storage.local import LocalStorage

DUMP = b"PGDMP" + b"\x00" * 4096


def test_dump_is_stored_under_a_dated_key(tmp_path):
    storage = LocalStorage(tmp_path)
    now = datetime(2026, 12, 14, 3, 0, tzinfo=UTC)
    key = save_backup(storage, DUMP, now)
    assert key == "backups/db/2026/12/study-20261214T030000Z.dump" == backup_key(now)
    assert storage.read(key) == DUMP


@pytest.mark.parametrize(
    "data",
    [b"", b"pg_dump: error: connection to server failed", b"PGDMP-too-short"],
)
def test_errors_and_empty_pipes_are_never_stored_as_backups(tmp_path, data):
    storage = LocalStorage(tmp_path)
    with pytest.raises(BackupError):
        save_backup(storage, data)
    assert not any(tmp_path.rglob("*.dump"))
