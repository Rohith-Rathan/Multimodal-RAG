from __future__ import annotations

import uuid
from collections.abc import Iterator
from typing import Any
from unittest.mock import MagicMock

import boto3
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws

from app.config import Settings
from app.errors import StorageFailedError
from app.services.storage import StorageService, build_s3_client

BUCKET, REGION, PREFIX = "alumnx-rag-demo-media", "ap-south-1", "rag-demo/tester/"


@pytest.fixture
def s3() -> Iterator[Any]:
    with mock_aws():
        client = boto3.client("s3", region_name=REGION, aws_access_key_id="x", aws_secret_access_key="y")
        client.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION})
        yield client


def _svc(client: Any) -> StorageService:
    return StorageService(client, bucket=BUCKET, region=REGION, prefix=PREFIX)


def test_put_original_sets_content_type_and_prefix(s3: Any) -> None:
    file_id = str(uuid.uuid4())
    stored = _svc(s3).put_original(file_id, "png", b"data", "image/png")
    assert stored.key == f"{PREFIX}{file_id}.png"
    assert stored.url == f"https://{BUCKET}.s3.{REGION}.amazonaws.com/{PREFIX}{file_id}.png"
    obj = s3.get_object(Bucket=BUCKET, Key=stored.key)
    assert obj["ContentType"] == "image/png" and obj["Body"].read() == b"data"


def test_put_object_never_receives_acl(s3: Any) -> None:
    spy = MagicMock(wraps=s3)
    _svc(spy).put_original(str(uuid.uuid4()), "txt", b"x", "text/plain")
    kwargs = spy.put_object.call_args.kwargs
    assert "ACL" not in kwargs and kwargs["ContentType"] == "text/plain"
    assert set(kwargs) == {"Bucket", "Key", "Body", "ContentType"}


@pytest.mark.parametrize(
    "file_id",
    ["../../etc/passwd", "a/b", "", "x" * 10, "..", str(uuid.uuid4()) + "/../x", "ünïcödé-" + "a" * 30],
)
def test_file_id_cannot_escape_prefix(s3: Any, file_id: str) -> None:
    with pytest.raises(ValueError):
        _svc(s3).build_key(file_id, "png")


@pytest.mark.parametrize("ext", ["exe", "../x", "png/../../x", "", "html", "svg"])
def test_extension_whitelist(s3: Any, ext: str) -> None:
    with pytest.raises(ValueError):
        _svc(s3).build_key(str(uuid.uuid4()), ext)


def test_every_key_starts_with_prefix(s3: Any) -> None:
    for ext in ("txt", "pdf", "png", "jpg", "webp", "mp3", "wav", "mp4"):
        assert _svc(s3).build_key(str(uuid.uuid4()), ext).startswith(PREFIX)


def test_client_error_is_mapped() -> None:
    client = MagicMock()
    client.put_object.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "secret"}}, "PutObject"
    )
    with pytest.raises(StorageFailedError) as err:
        _svc(client).put_original(str(uuid.uuid4()), "png", b"x", "image/png")
    assert "secret" not in err.value.message


def test_client_has_timeouts_and_bounded_retries(settings: Settings) -> None:
    client = build_s3_client(settings)
    cfg = client.meta.config
    assert cfg.connect_timeout == 5 and cfg.read_timeout == 30
    assert cfg.retries["total_max_attempts"] == 3 and cfg.retries["mode"] == "standard"
