"""Pluggable object storage protocol and local filesystem implementation."""

from pathlib import Path
from typing import Protocol

from app.shared.config import Settings


class StorageService(Protocol):
    """Storage abstraction enabling seamless swap between local disk and S3/R2."""

    async def save_bytes(self, key: str, data: bytes) -> str:
        """Persist raw bytes at the normalized storage key."""
        ...

    async def read_bytes(self, key: str) -> bytes:
        """Read raw bytes from the normalized storage key."""
        ...

    async def delete(self, key: str) -> None:
        """Remove an object if it exists."""
        ...


class LocalStorageService:
    """Local filesystem storage implementation with path traversal protection."""

    def __init__(self, root_dir: str) -> None:
        self._root = Path(root_dir).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, key: str) -> Path:
        candidate = (self._root / key).resolve()
        if not candidate.is_relative_to(self._root):
            raise ValueError("Invalid storage key outside configured root.")
        return candidate

    async def save_bytes(self, key: str, data: bytes) -> str:
        """Persist bytes safely inside the root upload directory."""
        target = self._resolve_safe_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    async def read_bytes(self, key: str) -> bytes:
        """Read stored bytes by key."""
        target = self._resolve_safe_path(key)
        return target.read_bytes()

    async def delete(self, key: str) -> None:
        """Delete stored file if present."""
        target = self._resolve_safe_path(key)
        if target.exists():
            target.unlink()


def get_storage_service(settings: Settings) -> StorageService:
    """Instantiate configured storage backend (local disk for MVP)."""
    return LocalStorageService(settings.local_upload_dir)
