"""T100: Gemini, MongoDB and Claude failing during search, chat and file-based chat (FR-032)."""

from __future__ import annotations

import logging
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from pymongo.errors import PyMongoError

from app.main import RedactingFilter
from app.repositories.chunks_repo import MongoChunksRepository
from app.repositories.models import ChunkDoc, FileDoc
from tests import fixture_factory as ff
from tests.conftest import TEST_SECRETS
from tests.fakes import FakeAnthropicClient, FakeGenaiClient, unit_vector
from tests.integration.conftest import Env

SECRETS = list(TEST_SECRETS.values())
Q = unit_vector("failure-query")


def seed(env: Env) -> None:
    exp = env.now + timedelta(days=5)
    for fid, name, modality, text in [
        ("t1", "cats.txt", "text", "Cats nap."),
        ("i1", "cat.png", "image", None),
    ]:
        env.files.insert(
            FileDoc(fid, name, modality, "x/y", 1, env.now, exp, "ready", f"k/{fid}", f"https://b/{fid}")
        )
        env.chunks.bulk_upsert(fid, modality, [ChunkDoc(0, Q, text)], env.now, exp)
    env.container.embedding._client = FakeGenaiClient(vector=Q)  # type: ignore[attr-defined]


def leaked(text: str) -> list[str]:
    return [s for s in SECRETS if s in text]


def calls(env: Env) -> dict[str, Any]:
    png = ff.image_bytes("PNG")
    return {
        "search": lambda: env.client.post("/api/search", json={"query": "cats"}),
        "chat": lambda: env.client.post("/api/chat", json={"message": "cats?"}),
        "search_file": lambda: env.client.post(
            "/api/search/file", files={"file": ("q.png", png, "image/png")}
        ),
        "chat_file": lambda: env.client.post(
            "/api/chat/file", files={"file": ("q.png", png, "image/png")}, data={"message": "what is this?"}
        ),
    }


@pytest.mark.parametrize("endpoint", ["search", "chat", "search_file", "chat_file"])
def test_gemini_failure_is_502_and_leaks_nothing(
    env: Env, caplog: pytest.LogCaptureFixture, endpoint: str
) -> None:
    caplog.set_level(logging.DEBUG)
    caplog.handler.addFilter(RedactingFilter(SECRETS))
    seed(env)
    boom = RuntimeError(f"401 invalid key {TEST_SECRETS['gemini_api_key']}")
    env.container.embedding._client = FakeGenaiClient(failures=[boom] * 5)  # type: ignore[attr-defined]
    r = calls(env)[endpoint]()
    assert r.status_code == 502 and r.json()["error"]["code"] == "EMBEDDING_FAILED"
    assert leaked(r.text) == [] and leaked(caplog.text) == []
    assert env.client.get("/api/health").status_code == 200


@pytest.mark.parametrize("endpoint", ["search", "chat", "search_file", "chat_file"])
def test_mongo_failure_is_503_and_leaks_nothing(
    env: Env, caplog: pytest.LogCaptureFixture, endpoint: str
) -> None:
    caplog.set_level(logging.DEBUG)
    caplog.handler.addFilter(RedactingFilter(SECRETS))
    seed(env)

    def aggregate(*_a: Any, **_k: Any) -> None:
        raise PyMongoError(f"cannot reach {TEST_SECRETS['mongodb_uri']}")

    env.container.chunks = MongoChunksRepository(SimpleNamespace(chunks=SimpleNamespace(aggregate=aggregate)))  # type: ignore[arg-type]
    r = calls(env)[endpoint]()
    assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_FAILED"
    assert leaked(r.text) == [] and leaked(caplog.text) == []


@pytest.mark.parametrize("endpoint", ["chat", "chat_file"])
def test_claude_failure_still_returns_media_and_excerpts(
    env: Env, caplog: pytest.LogCaptureFixture, endpoint: str
) -> None:
    caplog.set_level(logging.DEBUG)
    caplog.handler.addFilter(RedactingFilter(SECRETS))
    seed(env)
    env.container.answer._client = FakeAnthropicClient(  # type: ignore[attr-defined]
        error=RuntimeError(f"401 {TEST_SECRETS['anthropic_api_key']}")
    )
    r = calls(env)[endpoint]()
    body = r.json()
    assert r.status_code == 200 and body["answer"] is None and body["answer_error"] == "ANSWER_FAILED"
    assert [x["filename"] for x in body["media_results"]] == ["cat.png"]
    assert body["text_results"][0]["excerpt"] == "Cats nap."
    assert leaked(r.text) == [] and leaked(caplog.text) == []


@pytest.mark.parametrize("endpoint", ["search", "chat", "search_file", "chat_file"])
def test_empty_library_gives_an_empty_result_not_an_error(env: Env, endpoint: str) -> None:
    env.container.embedding._client = FakeGenaiClient(vector=Q)  # type: ignore[attr-defined]
    r = calls(env)[endpoint]()
    body = r.json()
    assert r.status_code == 200 and body["notice"]
    assert (body.get("results") == []) or (body["text_results"] == [] and body["media_results"] == [])
