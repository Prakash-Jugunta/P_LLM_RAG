"""Local filesystem implementation of FileStorage."""

from pathlib import Path

from rag_platform.core.exceptions import NotFoundError, ValidationError


class LocalFileStorage:
    """Stores uploaded files under a root directory with path-traversal protection."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir.resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, storage_key: str) -> Path:
        target = (self.root_dir / storage_key).resolve()
        # Prevent path traversal outside the configured storage directory.
        if not str(target).startswith(str(self.root_dir)):
            raise ValidationError("Invalid storage key.")
        return target

    def save(self, storage_key: str, data: bytes) -> str:
        path = self._resolve_safe_path(storage_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return storage_key

    def load(self, storage_key: str) -> bytes:
        path = self._resolve_safe_path(storage_key)
        if not path.exists():
            raise NotFoundError(f"Stored file not found: {storage_key}")
        return path.read_bytes()

    def delete(self, storage_key: str) -> None:
        path = self._resolve_safe_path(storage_key)
        if path.exists():
            path.unlink()
