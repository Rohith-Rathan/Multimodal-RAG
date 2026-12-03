"""T083: Gemini, MongoDB and S3 failing during upload (upload half of the FR-032 matrix)."""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any

import pytest
from botocore.exceptions import ClientError
from pymongo.errors import PyMongoError

from app.main import RedactingFilter
from app.repositories.chunks_repo import MongoChunksRepository
from tests import fixture_factory as ff
from tests.conftest import TEST_SECRETS
from tests.fakes import FakeGenaiClient
from tests.integration.conftest import Env

SECRETS = list(TEST_SECRETS.values())
UPLOADS = {
    "text": ("a.txt", ff.txt_bytes(120)),
    "image": ("a.png", ff.image_bytes("PNG")),
}


def redacting(caplog: pytest.LogCaptureFixture) -> None:
    """Attach the production redaction filter to the capture handler (as install_log_redaction does)."""
    caplog.handler.addFilter(RedactingFilter(SECRETS))


def leaked(text: str) -> list[str]:
    return [s for s in SECRETS if s in text]


def post(env: Env, kind: str) -> Any:
    name, data = UPLOADS[kind]
    return env.client.post("/api/files", files={"file": (name, data, "application/octet-stream")})


def break_gemini(env: Env) -> None:
    boom = RuntimeError(f"401 invalid key {TEST_SECRETS['gemini_api_key']}")
    env.container.embedding._client = FakeGenaiClient(failures=[boom] * 5)  # type: ignore[attr-defined]


def break_s3(env: Env) -> None:
    def put_object(**_k: Any) -> None:
        raise ClientError(
            {"Error": {"Code": "AccessDenied", "Message": f"key {TEST_SECRETS['aws_access_key_id']}"}},
            "PutObject",
        )

    env.container.storage._client = SimpleNamespace(put_object=put_object)  # type: ignore[attr-defined]


def break_mongo(env: Env) -> None:
    def bulk_write(*_a: Any, **_k: Any) -> None:
        raise PyMongoError(f"connection to {TEST_SECRETS['mongodb_uri']} failed")

    db = SimpleNamespace(chunks=SimpleNamespace(bulk_write=bulk_write))
    env.container.chunks = MongoChunksRepository(db)  # type: ignore[arg-type]


@pytest.mark.parametrize("kind", ["text", "image"])
@pytest.mark.parametrize(
    ("break_it", "status", "code"),
    [
        (break_gemini, 502, "EMBEDDING_FAILED"),
        (break_s3, 503, "STORAGE_FAILED"),
        (break_mongo, 503, "DATABASE_FAILED"),
    ],
)
def test_upload_failure_matrix(
    env: Env, caplog: pytest.LogCaptureFixture, kind: str, break_it: Any, status: int, code: str
) -> None:
    caplog.set_level(logging.DEBUG)
    redacting(caplog)
    break_it(env)
    r = post(env, kind)
    assert r.status_code == status and r.json()["error"]["code"] == code
    # nothing searchable or listed is left behind
    assert [d for d in env.files.docs.values() if d.status == "ready"] == []
    assert env.client.get("/api/files").json()["groups"][kind] == []
    assert not [c for c in env.chunks.docs.values()] if hasattr(env.chunks, "docs") else True
    # no secret reaches the client or the logs, even though the underlying errors contained them
    assert leaked(r.text) == [] and leaked(caplog.text) == []
    # other endpoints keep working
    assert env.client.get("/api/health").status_code == 200
    assert env.client.get("/api/files").status_code == 200


def test_after_a_failure_a_retry_succeeds_and_the_failed_record_stays_hidden(env: Env) -> None:
    break_gemini(env)
    assert post(env, "text").status_code == 502
    env.container.embedding._client = FakeGenaiClient()  # type: ignore[attr-defined]
    ok = post(env, "text")
    assert ok.status_code == 201
    listed = env.client.get("/api/files").json()["groups"]["text"]
    assert [f["file_id"] for f in listed] == [ok.json()["file_id"]]


def test_unexpected_exception_returns_generic_error_without_internals(
    env: Env, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    redacting(caplog)

    def boom(*_a: Any, **_k: Any) -> None:
        raise RuntimeError(f"internal path C:/internal/dir {TEST_SECRETS['aws_secret_access_key']}")

    env.container.storage.put_original = boom  # type: ignore[method-assign]
    r = post(env, "image")
    assert r.status_code >= 500
    assert "Traceback" not in r.text and "internal" not in r.text
    assert leaked(r.text) == [] and leaked(caplog.text) == []
