import os
import uuid
from pathlib import Path
from typing import Protocol

import boto3
from botocore.exceptions import ClientError

from backend.app.core.config import Settings, get_settings


class ObjectStorage(Protocol):
    def put_bytes(self, folder: str, filename: str, data: bytes, content_type: str = "application/octet-stream") -> str: ...
    def get_bytes(self, storage_key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, base_dir: str) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def put_bytes(self, folder: str, filename: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        ext = os.path.splitext(filename)[1].lower()[:10]
        safe_folder = "".join(c for c in folder if c.isalnum() or c in ("-", "_")) or "misc"
        key = f"{safe_folder}/{uuid.uuid4().hex}{ext}"
        dest = (self.base_dir / key).resolve()
        if not str(dest).startswith(str(self.base_dir)):
            raise ValueError("Invalid storage path")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return key

    def get_bytes(self, storage_key: str) -> bytes:
        target = (self.base_dir / storage_key).resolve()
        if not str(target).startswith(str(self.base_dir)) or not target.exists():
            raise FileNotFoundError(f"Object not found: {storage_key}")
        return target.read_bytes()


class S3Storage:
    def __init__(self, settings: Settings) -> None:
        self.bucket = settings.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )
        self._ensure_bucket()

    def _ensure_bucket(self) -> None:
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self.client.create_bucket(Bucket=self.bucket)

    def put_bytes(self, folder: str, filename: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        ext = os.path.splitext(filename)[1].lower()[:10]
        safe_folder = "".join(c for c in folder if c.isalnum() or c in ("-", "_")) or "misc"
        key = f"{safe_folder}/{uuid.uuid4().hex}{ext}"
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)
        return key

    def get_bytes(self, storage_key: str) -> bytes:
        resp = self.client.get_object(Bucket=self.bucket, Key=storage_key)
        return bytes(resp["Body"].read())


def get_storage(settings: Settings | None = None) -> ObjectStorage:
    cfg = settings or get_settings()
    if cfg.storage_backend == "s3":
        return S3Storage(cfg)
    return LocalStorage(cfg.local_storage_dir)
