"""T058: live chat acceptance with real Gemini + Claude. Run: pytest -m live."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.config import Settings
from app.container import Container, build_container
from app.processing.base import run_ingest
from app.schemas.chat import ChatResponse
from app.services.chat import ChatService
from app.services.vector_search import VectorSearchService
from app.validation.detect import detect

pytestmark = pytest.mark.live

SAMPLES = Path(__file__).resolve().parents[3] / "sample-media"
FILES = ["cat_notes.txt", "cat01.jpg"]


@pytest.fixture(scope="module")
def indexed(live_settings: Settings) -> Iterator[Container]:
    if not all((SAMPLES / n).exists() for n in FILES):
        pytest.skip("sample files missing")
    container = build_container(live_settings)
    ids: list[str] = []
    try:
        for name in FILES:
            data = (SAMPLES / name).read_bytes()
            det = detect(name, data)
            ids.append(run_ingest(container, container.pipelines[det.modality], name, data, det).file_id)
        yield container
    finally:
        for file_id in ids:
            container.chunks.delete_by_file(file_id)
            container.files.delete(file_id)


def _chat(container: Container, message: str, wait_for_text: bool) -> ChatResponse:
    svc = VectorSearchService(container.chunks, container.files, container.settings, container.clock)
    vec = container.embedding.embed_text_query(message)
    for _ in range(20):  # wait for Atlas to index the new vectors
        hits = svc.search(vec)
        if not wait_for_text or any(h.filename == "cat_notes.txt" for h in hits):
            break
        time.sleep(3)
    return ChatService(container.answer).respond(message, hits)


def test_answer_cites_the_cat_note_and_media_is_separate(indexed: Container) -> None:
    r = _chat(indexed, "What cats are described and where are they?", wait_for_text=True)
    assert r.answer_error is None, r.notice
    assert r.answer and "cat_notes.txt" in r.answer
    assert [s.filename for s in r.answer_sources] == ["cat_notes.txt"]
    assert r.unverified_citations == []
    lowered = r.answer.lower()
    assert "tabby" in lowered or "black" in lowered  # facts that exist in the source
    assert "cat_notes.txt" not in [m.filename for m in r.media_results]


def test_unrelated_question_skips_claude(indexed: Container) -> None:
    time.sleep(5)
    r = _chat(indexed, "how do rockets reach orbit", wait_for_text=False)
    assert r.answer is None and r.answer_error is None and r.answer_sources == []
    assert r.notice
