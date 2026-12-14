"""存储网关：本地目录实现（可切 S3 兼容）。"""
from __future__ import annotations
import os
import uuid
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryFile

from ..core.config import settings


class LocalStorage:
    def __init__(self, root: str | None = None):
        self.root = Path(root or settings.STORAGE_ROOT)
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, data: bytes, prefix: str, suffix: str) -> str:
        folder = self.root / prefix
        key = f"{uuid.uuid4().hex}{suffix}"
        self._write(data, folder / key)
        return f"{prefix}/{key}"

    def write(self, key: str, data: bytes) -> None:
        self._write(data, self.path(key))

    def _write(self, data: bytes, destination: Path) -> None:
        folder = destination.parent
        folder.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(dir=folder, prefix=".upload-", suffix=".tmp", delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            temporary.replace(destination)
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)

    def read(self, key: str) -> bytes:
        return (self.root / key).read_bytes()

    def path(self, key: str) -> Path:
        return self.root / key

    def delete(self, key: str) -> bool:
        p = self.root / key
        if p.exists():
            p.unlink()
            return True
        return False

    def check(self) -> None:
        with TemporaryFile(dir=self.root) as file:
            file.write(b"ready")
            file.seek(0)
            if file.read() != b"ready":
                raise OSError("storage read/write check failed")


storage = LocalStorage()
