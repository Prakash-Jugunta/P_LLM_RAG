"""AWS S3 implementation of FileStorage using boto3."""

import boto3
from botocore.exceptions import ClientError

from rag_platform.core.exceptions import NotFoundError, ProviderError


class S3FileStorage:
    """Stores uploaded documents in an S3 bucket behind the FileStorage protocol."""

    def __init__(self, bucket: str, region: str = "us-east-1", prefix: str = "documents/") -> None:
        if not bucket:
            raise ValueError("S3_BUCKET must be configured when STORAGE_BACKEND=s3.")
        self.bucket = bucket
        self.prefix = prefix.strip("/")
        self.client = boto3.client("s3", region_name=region)

    def _key(self, storage_key: str) -> str:
        return f"{self.prefix}/{storage_key}" if self.prefix else storage_key

    def save(self, storage_key: str, data: bytes) -> str:
        try:
            self.client.put_object(Bucket=self.bucket, Key=self._key(storage_key), Body=data)
            return storage_key
        except ClientError as exc:
            raise ProviderError(f"Failed to upload file to S3: {exc}") from exc

    def load(self, storage_key: str) -> bytes:
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=self._key(storage_key))
            return response["Body"].read()
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in {"NoSuchKey", "404"}:
                raise NotFoundError(f"S3 object not found: {storage_key}") from exc
            raise ProviderError(f"Failed to read file from S3: {exc}") from exc

    def delete(self, storage_key: str) -> None:
        try:
            self.client.delete_object(Bucket=self.bucket, Key=self._key(storage_key))
        except ClientError as exc:
            raise ProviderError(f"Failed to delete S3 object: {exc}") from exc
