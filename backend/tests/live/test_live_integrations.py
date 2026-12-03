"""Opt-in smoke tests against the real services (task T024). Run: pytest -m live.

They need backend/.env with real credentials. Findings (WebP acceptance, URL format, score ranges)
must be recorded in specs/001-multimodal-rag-app/research.md under "Live verification".
"""

from __future__ import annotations

import time
import urllib.request
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.config import Settings
from app.container import build_container
from app.repositories.models import ChunkDoc
from tests import fixture_factory as ff

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def container(live_settings: Settings):  # type: ignore[no-untyped-def]
    return build_container(live_settings)


def test_gemini_returns_768_for_text_and_png(container) -> None:  # type: ignore[no-untyped-def]
    assert len(container.embedding.embed_text_document("a.txt", "A cat sat on the mat.")) == 768
    assert len(container.embedding.embed_text_query("Show me cats")) == 768
    assert len(container.embedding.embed_media(ff.image_bytes("PNG"), "image/png")) == 768


def test_gemini_webp_direct_acceptance(container) -> None:  # type: ignore[no-untyped-def]
    """Records whether WebP is accepted directly (decides whether the PNG conversion can go)."""
    try:
        vec = container.embedding.embed_media(ff.image_bytes("WEBP"), "image/webp")
    except Exception as exc:  # noqa: BLE001
        pytest.xfail(f"WebP not accepted directly: {type(exc).__name__}")
    assert len(vec) == 768


def test_mongo_ping_and_filtered_vector_search(container) -> None:  # type: ignore[no-untyped-def]
    container.db_ping()
    file_id = str(uuid.uuid4())
    now = datetime.now(UTC)
    vec = container.embedding.embed_text_document("live.txt", "live smoke test cats")
    container.chunks.bulk_upsert(
        file_id, "text", [ChunkDoc(0, vec, "live smoke test cats")], now, now + timedelta(days=1)
    )
    try:
        hits = []
        for _ in range(30):  # a new index/document can take a few seconds to become searchable
            hits = container.chunks.vector_search(vec, 5, 100, now, modality="text")
            if any(h.file_id == file_id for h in hits):
                break
            time.sleep(2)
        assert any(h.file_id == file_id for h in hits)
        top = next(h for h in hits if h.file_id == file_id)
        print(f"observed cosine score for identical vector: {top.score:.4f}")
    finally:
        container.chunks.delete_by_file(file_id)


def test_s3_put_without_acl_then_anonymous_get(container) -> None:  # type: ignore[no-untyped-def]
    file_id = str(uuid.uuid4())
    stored = container.storage.put_original(file_id, "png", ff.image_bytes("PNG"), "image/png")
    with urllib.request.urlopen(stored.url, timeout=15) as resp:  # noqa: S310 - public URL check
        assert resp.status == 200
        assert resp.headers["Content-Type"] == "image/png"
    print(f"public URL works: {stored.url}")


def test_claude_returns_text(container) -> None:  # type: ignore[no-untyped-def]
    from app.services.answer import Source

    text = container.answer.answer(
        "What animal is mentioned?", [Source("f", "pets.txt", 0, "The cat sleeps.")]
    )
    assert "cat" in text.lower()
