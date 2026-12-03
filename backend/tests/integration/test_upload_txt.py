from __future__ import annotations

from tests import fixture_factory as ff
from tests.integration.conftest import Env


def _words(n: int) -> bytes:
    return (" ".join(f"w{i}" for i in range(n)) + "\n").encode()


def test_txt_end_to_end(env: Env) -> None:
    r = env.client.post("/api/files", files={"file": ("long.txt", _words(1200), "text/plain")})
    assert r.status_code == 201
    body = r.json()
    assert body["modality"] == "text" and body["chunk_count"] == 3 and body["status"] == "ready"
    stored = sorted(env.chunks.docs.values(), key=lambda d: d["chunk_index"])
    assert [d["chunk_index"] for d in stored] == [0, 1, 2]
    assert all(len(d["embedding"]) == 768 and d["file_id"] == body["file_id"] for d in stored)
    assert stored[0]["text"].split()[-50:] == stored[1]["text"].split()[:50]
    # every chunk was embedded as a document with the filename prefix
    assert all(str(c["contents"]).startswith("title: long.txt | text: ") for c in env.gemini.calls)
    assert env.s3.get_object(Bucket=env.settings.s3_bucket, Key=f"rag-demo/tester/{body['file_id']}.txt")


def test_txt_non_utf8_rejected_before_embedding(env: Env) -> None:
    r = env.client.post("/api/files", files={"file": ("a.txt", "café".encode("latin-1"), "text/plain")})
    assert r.status_code == 400 and r.json()["error"]["code"] == "CONTENT_MISMATCH"
    assert env.gemini.calls == []


def test_txt_whitespace_only_rejected(env: Env) -> None:
    r = env.client.post("/api/files", files={"file": ("a.txt", b"  \n\n  ", "text/plain")})
    assert r.status_code == 422 and r.json()["error"]["code"] == "NO_EXTRACTABLE_TEXT"
    assert env.files.docs == {}


def test_txt_partial_embedding_failure_leaves_nothing(env: Env) -> None:
    from tests.fakes import ApiLikeError

    env.gemini._failures = [ApiLikeError(400)]
    r = env.client.post("/api/files", files={"file": ("a.txt", ff.txt_bytes(1200), "text/plain")})
    assert r.status_code == 502
    assert env.chunks.docs == {} and env.files.list_ready(env.now) == []
