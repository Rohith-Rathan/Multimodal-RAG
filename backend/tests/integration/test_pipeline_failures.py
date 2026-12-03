from __future__ import annotations

from typing import Any

import pytest

from app.errors import AppError, DatabaseFailedError, EmbeddingFailedError, StorageFailedError
from app.processing.base import run_ingest
from app.validation.detect import Detected
from tests.fakes import ApiLikeError
from tests.integration.conftest import Env
from tests.stubs import StubPipeline

DETECTED = Detected("text", "text/plain", "txt")


def _run(env: Env, pipeline: StubPipeline) -> Any:
    return run_ingest(env.container, pipeline, "cats.txt", b"hello", DETECTED)


def _only_file(env: Env) -> Any:
    assert len(env.files.docs) == 1
    return next(iter(env.files.docs.values()))


def _assert_clean_failure(env: Env, code: str) -> None:
    doc = _only_file(env)
    assert doc.status == "failed" and doc.error_code == code
    assert env.chunks.count_by_file(doc.file_id) == 0
    assert env.files.list_ready(env.now) == []  # never searchable or listed


def test_failure_at_embed(env: Env) -> None:
    env.gemini._failures = [ApiLikeError(400)]
    with pytest.raises(EmbeddingFailedError):
        _run(env, StubPipeline(chunks=3))
    _assert_clean_failure(env, "EMBEDDING_FAILED")
    assert env.s3.list_objects_v2(Bucket=env.settings.s3_bucket).get("KeyCount", 0) == 0


def test_failure_at_s3(env: Env) -> None:
    def boom(**_: Any) -> None:
        raise RuntimeError("s3 down")

    env.container.storage._client = type("C", (), {"put_object": staticmethod(boom)})()
    with pytest.raises(StorageFailedError):
        _run(env, StubPipeline(chunks=2))
    _assert_clean_failure(env, "STORAGE_FAILED")


def test_failure_at_chunk_write(env: Env) -> None:
    def boom(*a: Any, **k: Any) -> None:
        raise DatabaseFailedError("db down")

    env.chunks.bulk_upsert = boom  # type: ignore[method-assign]
    with pytest.raises(DatabaseFailedError):
        _run(env, StubPipeline(chunks=2))
    _assert_clean_failure(env, "DATABASE_FAILED")


def test_failure_at_final_update(env: Env) -> None:
    def boom(*a: Any, **k: Any) -> None:
        raise DatabaseFailedError("db down")

    env.files.mark_ready = boom  # type: ignore[method-assign]
    with pytest.raises(DatabaseFailedError):
        _run(env, StubPipeline(chunks=2))
    doc = _only_file(env)
    assert doc.status == "failed" and env.chunks.count_by_file(doc.file_id) == 0


def test_unexpected_error_becomes_typed_error_without_details(env: Env) -> None:
    with pytest.raises(AppError) as err:
        _run(env, StubPipeline(fail_after_embed=ZeroDivisionError("internal secret")))
    assert "internal secret" not in err.value.message
    _assert_clean_failure(env, "INTERNAL_ERROR")


def test_replay_after_chunk_write_failure_has_no_duplicates(env: Env) -> None:
    real = env.chunks.bulk_upsert
    calls = {"n": 0}

    def flaky(*a: Any, **k: Any) -> None:
        calls["n"] += 1
        real(*a, **k)  # the write lands...
        if calls["n"] == 1:
            raise DatabaseFailedError("lost the ack")  # ...but the caller sees a failure

    env.chunks.bulk_upsert = flaky  # type: ignore[method-assign]
    with pytest.raises(DatabaseFailedError):
        _run(env, StubPipeline(chunks=3))
    failed = _only_file(env)
    assert env.chunks.count_by_file(failed.file_id) == 0  # cleaned up
    # a user retry gets a brand new file id; the same deterministic ids are never reused
    doc = _run(env, StubPipeline(chunks=3))
    assert doc.status == "ready" and doc.file_id != failed.file_id
    assert env.chunks.count_by_file(doc.file_id) == 3
    ids = list(env.chunks.docs)
    assert len(ids) == len(set(ids)) == 3
