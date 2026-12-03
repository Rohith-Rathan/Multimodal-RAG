from __future__ import annotations

from typing import Any

from app.limits import MB
from tests import fixture_factory as ff
from tests.fakes import ApiLikeError
from tests.integration.conftest import Env
from tests.stubs import StubPipeline


def _upload(env: Env, name: str, data: bytes, ctype: str = "application/octet-stream") -> Any:
    return env.client.post("/api/files", files={"file": (name, data, ctype)})


def _stub(env: Env, chunks: int = 2) -> None:
    env.container.pipelines["text"] = StubPipeline("text", chunks)


def test_201_ready_and_original_stored_under_prefix(env: Env) -> None:
    _stub(env)
    r = _upload(env, "cats.txt", ff.txt_bytes(50))
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "ready" and body["modality"] == "text" and body["chunk_count"] == 2
    assert body["s3_url"].startswith(
        "https://alumnx-rag-demo-media.s3.ap-south-1.amazonaws.com/rag-demo/tester/"
    )
    obj = env.s3.get_object(Bucket=env.settings.s3_bucket, Key=f"rag-demo/tester/{body['file_id']}.txt")
    assert obj["ContentType"] == "text/plain"


def test_unsupported_type_400(env: Env) -> None:
    r = _upload(env, "virus.exe", b"MZ....")
    assert r.status_code == 400 and r.json()["error"]["code"] == "UNSUPPORTED_TYPE"


def test_content_mismatch_400(env: Env) -> None:
    r = _upload(env, "fake.png", ff.executable_disguised_as_image())
    assert r.status_code == 400 and r.json()["error"]["code"] == "CONTENT_MISMATCH"


def test_empty_400(env: Env) -> None:
    r = _upload(env, "a.txt", b"")
    assert r.status_code == 400 and r.json()["error"]["code"] == "EMPTY_FILE"


def test_oversized_413_with_clear_message(env: Env) -> None:
    r = _upload(env, "big.txt", b"a" * (1 * MB + 10))
    assert r.status_code == 413
    err = r.json()["error"]
    assert err["code"] == "FILE_TOO_LARGE" and "1 MB" in err["message"]
    assert env.files.docs == {}


def test_request_body_guard_413_before_parsing(env: Env) -> None:
    r = env.client.post(
        "/api/files", content=b"x", headers={"content-length": str(50 * MB), "content-type": "text/plain"}
    )
    assert r.status_code == 413


def test_missing_pipeline_400(env: Env) -> None:
    env.container.pipelines.clear()
    r = _upload(env, "a.png", ff.image_bytes("PNG"))
    assert r.status_code == 400 and r.json()["error"]["code"] == "UNSUPPORTED_TYPE"


def test_count_cap_409_and_other_types_unaffected(env: Env) -> None:
    _stub(env, 1)
    env.container.pipelines["image"] = StubPipeline("image", 1)
    for i in range(20):
        assert _upload(env, f"n{i}.txt", ff.txt_bytes(10)).status_code == 201
    r = _upload(env, "n21.txt", ff.txt_bytes(10))
    assert r.status_code == 409 and r.json()["error"]["code"] == "FILE_COUNT_EXCEEDED"
    assert _upload(env, "pic.png", ff.image_bytes("PNG")).status_code == 201


def test_embedding_outage_502_and_nothing_left(env: Env) -> None:
    _stub(env)
    env.gemini._failures = [ApiLikeError(400)]
    r = _upload(env, "a.txt", ff.txt_bytes(10))
    assert r.status_code == 502 and r.json()["error"]["code"] == "EMBEDDING_FAILED"
    assert env.files.list_ready(env.now) == [] and env.chunks.docs == {}


def test_storage_outage_503(env: Env) -> None:
    _stub(env)
    env.container.storage._client = type("C", (), {"put_object": staticmethod(lambda **_: 1 / 0)})()
    r = _upload(env, "a.txt", ff.txt_bytes(10))
    assert r.status_code == 503 and r.json()["error"]["code"] == "STORAGE_FAILED"
    assert env.chunks.docs == {}


def test_filename_with_path_is_sanitized(env: Env) -> None:
    _stub(env)
    r = _upload(env, "../../evil/cats.txt", ff.txt_bytes(10))
    assert r.status_code == 201 and r.json()["filename"] == "cats.txt"
    assert ".." not in r.json()["s3_url"]
