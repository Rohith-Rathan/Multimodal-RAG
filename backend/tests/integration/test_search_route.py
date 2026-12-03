from __future__ import annotations

from datetime import timedelta

from app.errors import EmbeddingFailedError
from app.repositories.models import ChunkDoc, FileDoc
from tests.fakes import ApiLikeError, FakeGenaiClient, unit_vector
from tests.integration.conftest import Env

Q = unit_vector("cats-query")


def seed(env: Env, fid: str, modality: str, vec: list[float], text: str | None = None) -> None:
    exp = env.now + timedelta(days=5)
    env.files.insert(
        FileDoc(fid, f"{fid}.f", modality, "x/y", 1, env.now, exp, "ready", f"k/{fid}", f"https://b/{fid}")
    )
    env.chunks.bulk_upsert(fid, modality, [ChunkDoc(0, vec, text)], env.now, exp)


def use_query_vector(env: Env, vec: list[float]) -> None:
    env.container.embedding._client = FakeGenaiClient(vector=vec)  # type: ignore[attr-defined]


def test_cross_modal_results(env: Env) -> None:
    use_query_vector(env, Q)
    for fid, m in [("t", "text"), ("i", "image"), ("a", "audio"), ("v", "video")]:
        seed(env, fid, m, Q, "about cats" if m == "text" else None)
    seed(env, "junk", "image", unit_vector("zzz"))
    body = env.client.post("/api/search", json={"query": "Show me cats"}).json()
    assert {r["modality"] for r in body["results"]} == {"text", "image", "audio", "video"}
    assert body["notice"] is None and "junk" not in {r["file_id"] for r in body["results"]}
    text = next(r for r in body["results"] if r["file_id"] == "t")
    assert text["excerpt"] == "about cats" and text["preview_url"] == "https://b/t"


def test_unrelated_query_returns_empty_with_notice(env: Env) -> None:
    use_query_vector(env, unit_vector("something else entirely"))
    seed(env, "i", "image", Q)
    body = env.client.post("/api/search", json={"query": "tax law"}).json()
    assert body["results"] == [] and body["notice"]


def test_validation_errors(env: Env) -> None:
    for payload, code in [
        ({"query": "   "}, "EMPTY_QUERY"),
        ({"query": "x" * 1001}, "QUERY_TOO_LONG"),
        ({"query": "ok", "top_k": 0}, "INVALID_REQUEST"),
        ({"query": "ok", "modality": "gif"}, "INVALID_REQUEST"),
    ]:
        r = env.client.post("/api/search", json=payload)
        assert r.status_code == 400 and r.json()["error"]["code"] == code, payload
    assert env.gemini.calls == []


def test_embedding_outage_502_and_db_outage_503(env: Env) -> None:
    env.container.embedding._client = FakeGenaiClient(failures=[ApiLikeError(400)] * 5)  # type: ignore[attr-defined]
    r = env.client.post("/api/search", json={"query": "cats"})
    assert r.status_code == 502 and r.json()["error"]["code"] == EmbeddingFailedError.code
    use_query_vector(env, Q)

    def boom(*_a: object, **_k: object) -> list[object]:
        from app.errors import DatabaseFailedError

        raise DatabaseFailedError("down")

    env.chunks.vector_search = boom  # type: ignore[method-assign,assignment]
    r = env.client.post("/api/search", json={"query": "cats"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_FAILED"
