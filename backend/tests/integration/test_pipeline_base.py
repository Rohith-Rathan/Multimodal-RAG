from __future__ import annotations

import pytest

from app.errors import EmbeddingFailedError
from app.processing.base import run_ingest
from app.validation.detect import Detected
from tests.integration.conftest import Env
from tests.stubs import StubPipeline

DETECTED = Detected("text", "text/plain", "txt")


def _ingest(env: Env, pipeline: StubPipeline | None = None, data: bytes = b"hello"):  # type: ignore[no-untyped-def]
    return run_ingest(env.container, pipeline or StubPipeline(chunks=3), "cats.txt", data, DETECTED)


def test_success_order_and_state(env: Env) -> None:
    doc = _ingest(env)
    assert doc.status == "ready" and doc.chunk_count == 3
    assert doc.s3_key == f"rag-demo/tester/{doc.file_id}.txt"
    assert doc.s3_url and doc.s3_url.endswith(doc.s3_key)
    assert env.chunks.count_by_file(doc.file_id) == 3
    obj = env.s3.get_object(Bucket=env.settings.s3_bucket, Key=doc.s3_key)
    assert obj["Body"].read() == b"hello" and obj["ContentType"] == "text/plain"
    assert (doc.expires_at - doc.uploaded_at).days == 7


def test_inspection_failure_stores_nothing(env: Env) -> None:
    class Bad(StubPipeline):
        def inspect(self, data, detected):  # type: ignore[no-untyped-def]
            raise EmbeddingFailedError("nope")

    with pytest.raises(EmbeddingFailedError):
        _ingest(env, Bad())
    assert env.files.docs == {} and env.chunks.docs == {}
    assert env.s3.list_objects_v2(Bucket=env.settings.s3_bucket).get("KeyCount", 0) == 0
