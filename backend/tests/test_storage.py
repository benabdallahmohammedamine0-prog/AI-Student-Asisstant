import pytest

from app.storage.base import StorageKeyError
from app.storage.local import LocalStorage, key_for_sha256


def test_save_read_delete_roundtrip(tmp_path):
    storage = LocalStorage(tmp_path)
    key = key_for_sha256("ab" + "c" * 62)
    storage.save(key, b"%PDF-1.7")
    assert storage.exists(key)
    assert storage.read(key) == b"%PDF-1.7"
    storage.delete(key)
    assert not storage.exists(key)


def test_content_addressed_key_layout():
    sha = "abcd" + "0" * 60
    assert key_for_sha256(sha) == f"pdf/ab/cd/{sha}.pdf"


@pytest.mark.parametrize("key", ["../outside.pdf", "pdf/../../outside.pdf"])
def test_path_traversal_is_rejected(tmp_path, key):
    storage = LocalStorage(tmp_path / "root")
    with pytest.raises(StorageKeyError):
        storage.save(key, b"x")
