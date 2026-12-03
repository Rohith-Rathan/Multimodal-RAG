"""T082: timeouts and bounded retries on every external call (constitution principle IX)."""

from __future__ import annotations

import threading
from datetime import timedelta
from typing import Any

import pytest

from app.config import Settings
from app.errors import EmbeddingFailedError
from app.limits import MAX_FILES_PER_MODALITY, STALE_PROCESSING_MINUTES
from app.processing.text_pipeline import embed_text_chunks
from app.repositories import db as db_module
from app.repositories.models import ChunkDoc, FileDoc
from app.services.embedding import EmbeddingService, build_gemini_client
from tests import fixture_factory as ff
from tests.fakes import ApiLikeError, FakeGenaiClient, unit_vector
from tests.integration.conftest import Env


# ---- every client is built with a timeout ---------------------------------------
def test_gemini_client_has_a_timeout(settings: Settings) -> None:
    client = build_gemini_client(settings)
    assert client._api_client._http_options.timeout == 60_000


def test_mongo_client_has_timeouts_and_driver_retries(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, Any] = {}

    class FakeClient:
        def __init__(self, uri: str, **kwargs: Any) -> None:
            seen.update(kwargs)

        def __getitem__(self, name: str) -> Any:
            return object()

    monkeypatch.setattr(db_module, "MongoClient", FakeClient)
    db_module.build_database(settings)
    assert seen["serverSelectionTimeoutMS"] <= 5000 and seen["connectTimeoutMS"] <= 5000
    assert 0 < seen["socketTimeoutMS"] <= 30_000
    assert seen["retryWrites"] is True and seen["retryReads"] is True


# ---- Gemini: transient recovers, permanent fails fast, timeout is mapped -----------
def service(client: FakeGenaiClient) -> EmbeddingService:
    return EmbeddingService(client, sleep=lambda _s: None)


def test_gemini_transient_fault_recovers_and_permanent_fails_fast() -> None:
    flaky = FakeGenaiClient(failures=[ApiLikeError(503), TimeoutError()])
    assert len(service(flaky).embed_text_query("x")) == 768 and len(flaky.calls) == 3
    permanent = FakeGenaiClient(failures=[ApiLikeError(400)])
    with pytest.raises(EmbeddingFailedError):
        service(permanent).embed_text_query("x")
    assert len(permanent.calls) == 1  # no retry on a client error


def test_gemini_persistent_timeout_surfaces_the_mapped_error() -> None:
    client = FakeGenaiClient(failures=[TimeoutError()] * 10)
    with pytest.raises(EmbeddingFailedError):
        service(client).embed_text_query("x")
    assert len(client.calls) == 3  # bounded


def test_multi_chunk_embedding_has_a_total_deadline() -> None:
    gate = threading.Event()

    class Hanging:
        def embed_text_document(self, filename: str, chunk: str) -> list[float]:
            gate.wait(5)
            return unit_vector("x")

    try:
        with pytest.raises(EmbeddingFailedError, match="too long"):
            embed_text_chunks(Hanging(), "a.txt", "word " * 2000, workers=2, deadline=0.2)  # type: ignore[arg-type]
    finally:
        gate.set()


# ---- S3 / Claude / Mongo faults at the route level ------------------------------
def test_s3_fault_fails_fast_with_mapped_error_and_user_retry_gets_a_new_file_id(env: Env) -> None:
    original = env.container.storage.put_original
    calls = {"n": 0}

    def flaky(*args: Any, **kwargs: Any) -> Any:
        calls["n"] += 1
        if calls["n"] == 1:
            from app.errors import StorageFailedError

            raise StorageFailedError("Could not store the file. Please try again.")
        return original(*args, **kwargs)

    env.container.storage.put_original = flaky  # type: ignore[method-assign]
    files = {"file": ("a.png", ff.image_bytes("PNG"), "image/png")}
    first = env.client.post("/api/files", files=files)
    assert first.status_code == 503 and first.json()["error"]["code"] == "STORAGE_FAILED"
    second = env.client.post("/api/files", files=files)
    assert second.status_code == 201
    failed = [d for d in env.files.docs.values() if d.status == "failed"]
    assert len(failed) == 1 and failed[0].file_id != second.json()["file_id"]
    assert env.chunks.count_by_file(failed[0].file_id) == 0


def test_claude_fault_is_mapped_and_not_retried_by_the_app(env: Env) -> None:
    from app.errors import AnswerFailedError
    from app.services.answer import Source

    class Down:
        def __init__(self) -> None:
            self.calls = 0
            from types import SimpleNamespace

            self.messages = SimpleNamespace(create=self._create)

        def _create(self, **_k: Any) -> Any:
            self.calls += 1
            raise TimeoutError()

    down = Down()
    env.container.answer._client = down  # type: ignore[attr-defined]
    with pytest.raises(AnswerFailedError):
        env.container.answer.answer("q", [Source("1", "a.txt", 0, "t")])
    assert down.calls == 1  # SDK-level retries live inside the client (max_retries=2), not here


def test_chunk_ids_are_deterministic_so_replays_never_duplicate(env: Env) -> None:
    docs = [ChunkDoc(0, unit_vector("a"), "t"), ChunkDoc(1, unit_vector("b"), "u")]
    for _ in range(3):
        env.chunks.bulk_upsert("f1", "text", docs, env.now, env.now + timedelta(days=1))
    assert sorted(env.chunks.docs) == ["f1:0", "f1:1"]


# ---- stale `processing` records ---------------------------------------------------
def test_stale_processing_is_ignored_for_counts_and_search(env: Env) -> None:
    exp = env.now + timedelta(days=7)
    stale_at = env.now - timedelta(minutes=STALE_PROCESSING_MINUTES + 1)
    for i in range(MAX_FILES_PER_MODALITY):
        env.files.insert(FileDoc(f"s{i}", f"s{i}.txt", "text", "text/plain", 1, stale_at, exp, "processing"))
    # 20 abandoned reservations do not block a new upload
    r = env.client.post("/api/files", files={"file": ("n.txt", ff.txt_bytes(50), "text/plain")})
    assert r.status_code == 201
    # a fresh processing record still counts, a stale one never shows in the library
    assert env.client.get("/api/files").json()["groups"]["text"][0]["file_id"] == r.json()["file_id"]
    assert len(env.client.get("/api/files").json()["groups"]["text"]) == 1
