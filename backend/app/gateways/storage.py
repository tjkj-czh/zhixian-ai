"""存储网关：本地目录实现（可切 S3 兼容）。"""
from __future__ import annotations
import os
import uuid
from pathlib import Path

from ..core.config import settings


class LocalStorage:
    def __init__(self, root: str | None = None):
        self.root = Path(root or settings.STORAGE_ROOT)
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, data: bytes, prefix: str, suffix: str) -> str:
        folder = self.root / prefix
        folder.mkdir(parents=True, exist_ok=True)
        key = f"{uuid.uuid4().hex}{suffix}"
        (folder / key).write_bytes(data)
        return f"{prefix}/{key}"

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


storage = LocalStorage()
