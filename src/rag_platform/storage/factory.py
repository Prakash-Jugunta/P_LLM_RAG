"""Factory for creating the configured FileStorage backend."""

from rag_platform.config import Settings
from rag_platform.core.interfaces import FileStorage
from rag_platform.storage.local import LocalFileStorage
from rag_platform.storage.s3 import S3FileStorage


def create_file_storage(settings: Settings) -> FileStorage:
    if settings.storage_backend == "s3":
        return S3FileStorage(
            bucket=settings.s3_bucket,
            region=settings.s3_region,
            prefix=settings.s3_prefix,
        )
    return LocalFileStorage(settings.local_storage_dir)
