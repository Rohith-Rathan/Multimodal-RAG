from __future__ import annotations

from datetime import timedelta

from app.repositories.models import ChunkDoc, FileDoc
from tests.fakes import ApiLikeError, FakeAnthropicClient, FakeGenaiClient, unit_vector
from tests.integration.conftest import Env

Q = unit_vector("chat-query")


def seed(env: Env, fid: str, name: str, modality: str, text: str | None = None) -> None:
    exp = env.now + timedelta(days=5)
    env.files.insert(
        FileDoc(fid, name, modality, "x/y", 1, env.now, exp, "ready", f"k/{fid}", f"https://b/{fid}")
    )
    env.chunks.bulk_upsert(fid, modality, [ChunkDoc(0, Q, text)], env.now, exp)


def setup(env: Env, **claude: object) -> None:
    env.container.embedding._client = FakeGenaiClient(vector=Q)  # type: ignore[attr-defined]
    env.container.answer._client = FakeAnthropicClient(**claude)  # type: ignore[attr-defined,arg-type]


def test_full_flow_text_answer_and_separate_media(env: Env) -> None:
    setup(env, text="Cats nap a lot [cats.txt].")
    seed(env, "t1", "cats.txt", "text", "Cats nap a lot in the sun.")
    seed(env, "i1", "cat.png", "image")
    seed(env, "a1", "meow.mp3", "audio")
    r = env.client.post("/api/chat", json={"message": "What do cats do?"})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == "Cats nap a lot [cats.txt]."
    assert [s["filename"] for s in body["answer_sources"]] == ["cats.txt"]
    assert [x["filename"] for x in body["text_results"]] == ["cats.txt"]
    assert sorted(x["filename"] for x in body["media_results"]) == ["cat.png", "meow.mp3"]
    assert body["unverified_citations"] == [] and body["answer_error"] is None
    # no fabricated media: every returned file exists in the seeded data
    returned = {x["file_id"] for x in body["text_results"] + body["media_results"]}
    assert returned <= set(env.files.docs)


def test_unrelated_message_skips_claude(env: Env) -> None:
    setup(env)
    env.container.embedding._client = FakeGenaiClient(vector=unit_vector("something else"))  # type: ignore[attr-defined]
    seed(env, "t1", "cats.txt", "text", "Cats nap.")
    body = env.client.post("/api/chat", json={"message": "tax law"}).json()
    assert body["answer"] is None and body["text_results"] == [] and body["notice"]
    assert env.container.answer._client.calls == []  # type: ignore[attr-defined]


def test_empty_and_overlong_message(env: Env) -> None:
    setup(env)
    r = env.client.post("/api/chat", json={"message": "  "})
    assert r.status_code == 400 and r.json()["error"]["code"] == "EMPTY_QUERY"
    r = env.client.post("/api/chat", json={"message": "x" * 1001})
    assert r.status_code == 400 and r.json()["error"]["code"] == "QUERY_TOO_LONG"


def test_claude_failure_returns_200_with_answer_error_and_results(env: Env) -> None:
    setup(env, error=RuntimeError("anthropic down"))
    seed(env, "t1", "cats.txt", "text", "Cats nap.")
    seed(env, "i1", "cat.png", "image")
    r = env.client.post("/api/chat", json={"message": "cats?"})
    body = r.json()
    assert r.status_code == 200 and body["answer"] is None and body["answer_error"] == "ANSWER_FAILED"
    assert len(body["text_results"]) == 1 and len(body["media_results"]) == 1


def test_embedding_and_database_failures(env: Env) -> None:
    setup(env)
    env.container.embedding._client = FakeGenaiClient(failures=[ApiLikeError(400)] * 5)  # type: ignore[attr-defined]
    r = env.client.post("/api/chat", json={"message": "cats?"})
    assert r.status_code == 502 and r.json()["error"]["code"] == "EMBEDDING_FAILED"
    env.container.embedding._client = FakeGenaiClient(vector=Q)  # type: ignore[attr-defined]

    def boom(*_a: object, **_k: object) -> list[object]:
        from app.errors import DatabaseFailedError

        raise DatabaseFailedError("down")

    env.chunks.vector_search = boom  # type: ignore[method-assign,assignment]
    r = env.client.post("/api/chat", json={"message": "cats?"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_FAILED"


def test_unverified_citation_surfaces_in_response(env: Env) -> None:
    setup(env, text="Cats fly [invented.pdf].")
    seed(env, "t1", "cats.txt", "text", "Cats nap.")
    body = env.client.post("/api/chat", json={"message": "cats?"}).json()
    assert body["unverified_citations"] == ["invented.pdf"]
