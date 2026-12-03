"""S3 storage service: the only module that calls S3 and the only place keys are built."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from app.config import Settings
from app.errors import StorageFailedError
from app.limits import EXTENSION_FOR_MIME

logger = logging.getLogger("app.storage")

_FILE_ID = re.compile(r"^[0-9a-fA-F-]{32,36}$")
_ALLOWED_EXTENSIONS = frozenset(EXTENSION_FOR_MIME.values())


@dataclass(frozen=True)
class StoredObject:
    key: str
    url: str


def build_s3_client(settings: Settings) -> Any:
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        region_name=settings.aws_region,
        aws_access_key_id=settings.aws_access_key_id.get_secret_value(),
        aws_secret_access_key=settings.aws_secret_access_key.get_secret_value(),
        config=Config(
            connect_timeout=5,
            read_timeout=30,
            retries={"total_max_attempts": 3, "mode": "standard"},
        ),
    )


class StorageService:
    def __init__(self, client: Any, *, bucket: str, region: str, prefix: str) -> None:
        self._client = client
        self._bucket = bucket
        self._region = region
        self._prefix = prefix

    def build_key(self, file_id: str, extension: str) -> str:
        """The only key constructor: ``<prefix><file_id>.<ext>`` with validated parts."""
        if not _FILE_ID.match(file_id):
            raise ValueError("file_id must be a UUID-style identifier")
        ext = extension.lstrip(".").lower()
        if ext not in _ALLOWED_EXTENSIONS:
            raise ValueError(f"extension '{extension}' is not allowed")
        key = f"{self._prefix}{file_id}.{ext}"
        if not key.startswith(self._prefix) or ".." in key or key.count("/") != self._prefix.count("/"):
            raise ValueError("key escapes the authorized prefix")
        return key

    def build_url(self, key: str) -> str:
        return f"https://{self._bucket}.s3.{self._region}.amazonaws.com/{quote(key)}"

    def put_original(self, file_id: str, extension: str, data: bytes, content_type: str) -> StoredObject:
        key = self.build_key(file_id, extension)
        try:
            # No ACL argument: access is granted by bucket policy, never per object.
            self._client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)
        except Exception as exc:  # noqa: BLE001 - botocore errors are mapped, details logged without secrets
            logger.error("S3 put_object failed: %s", type(exc).__name__)
            raise StorageFailedError("Could not store the file. Please try again.") from exc
        return StoredObject(key=key, url=self.build_url(key))
