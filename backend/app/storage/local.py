"""Local filesystem storage for development."""

from pathlib import Path

from app.storage.base import StorageKeyError, StorageProvider


class LocalStorage(StorageProvider):
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        # Refuse any key that resolves outside the root (path traversal).
        if not path.is_relative_to(self.root):
            raise StorageKeyError(f"Invalid storage key: {key!r}")
        return path

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)  # atomic on the same filesystem

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


def key_for_sha256(sha256: str) -> str:
    """Content-addressed key: pdf/ab/cd/abcd....pdf (keeps directories small)."""
    return f"pdf/{sha256[:2]}/{sha256[2:4]}/{sha256}.pdf"
