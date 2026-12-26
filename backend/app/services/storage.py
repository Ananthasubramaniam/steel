from __future__ import annotations

from pathlib import Path
from typing import Protocol

from fastapi import HTTPException, status

from app.core.config import settings


class StorageBackend(Protocol):
    def put_bytes(self, key: str, data: bytes, content_type: str) -> str: ...
    def get_bytes(self, key: str) -> bytes: ...
    def exists(self, key: str) -> bool: ...


def _safe_key(key: str) -> str:
    # Prevent path traversal; keys are internal controlled names.
    safe = key.replace("\\", "/").lstrip("/")
    if not safe or ".." in safe.split("/"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage key.")
    return safe


class LocalStorage:
    def __init__(self, base_dir: str):
        self.base = Path(base_dir)
        if not self.base.is_absolute():
            self.base = Path.cwd() / self.base
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        safe = _safe_key(key)
        p = (self.base / safe).resolve()
        base = self.base.resolve()
        if base not in p.parents and p != base:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage key.")
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def put_bytes(self, key: str, data: bytes, content_type: str) -> str:  # noqa: ARG002
        path = self._path(key)
        path.write_bytes(data)
        return key

    def get_bytes(self, key: str) -> bytes:
        path = self._path(key)
        if not path.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored document file is missing.")
        return path.read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).exists()


class S3Storage:
    def __init__(self):
        try:
            import boto3  # type: ignore
            from botocore.exceptions import ClientError  # type: ignore
        except Exception as e:  # pragma: no cover
            raise RuntimeError(
                "S3 storage backend requires boto3. Install boto3 and set STORAGE_BACKEND=s3."
            ) from e

        bucket = (settings.s3_bucket or "").strip()
        if not bucket:
            raise RuntimeError("S3_BUCKET is required when STORAGE_BACKEND=s3.")
        self.bucket = bucket
        self.prefix = (settings.s3_prefix or "").strip("/")
        self._ClientError = ClientError
        self.client = boto3.client(
            "s3",
            region_name=settings.s3_region or None,
            endpoint_url=settings.s3_endpoint_url or None,
            aws_access_key_id=settings.s3_access_key_id or None,
            aws_secret_access_key=settings.s3_secret_access_key or None,
        )

    def _key(self, key: str) -> str:
        safe = _safe_key(key)
        return f"{self.prefix}/{safe}" if self.prefix else safe

    def put_bytes(self, key: str, data: bytes, content_type: str) -> str:
        self.client.put_object(Bucket=self.bucket, Key=self._key(key), Body=data, ContentType=content_type)
        return key

    def get_bytes(self, key: str) -> bytes:
        try:
            obj = self.client.get_object(Bucket=self.bucket, Key=self._key(key))
        except self._ClientError as e:
            code = str((e.response or {}).get("Error", {}).get("Code", ""))
            if code in {"NoSuchKey", "404", "NotFound"}:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored document file is missing.") from e
            raise
        return obj["Body"].read()

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=self._key(key))
            return True
        except self._ClientError as e:
            code = str((e.response or {}).get("Error", {}).get("Code", ""))
            if code in {"NoSuchKey", "404", "NotFound"}:
                return False
            return False
        except Exception:
            return False


_storage: StorageBackend | None = None


def get_storage() -> StorageBackend:
    global _storage
    if _storage is not None:
        return _storage
    backend = (settings.storage_backend or "local").strip().lower()
    if backend == "s3":
        _storage = S3Storage()
    else:
        _storage = LocalStorage(settings.upload_dir)
    return _storage


def reset_storage_cache() -> None:
    """Used by tests."""
    global _storage
    _storage = None
