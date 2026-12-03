"""T054: live retrieval acceptance (spec acceptance 4 and 5). Run: pytest -m live.

Indexes real sample files from ../sample-media through the real pipelines (Gemini, S3, Atlas), then
searches. Records it creates are removed from Atlas afterwards; S3 objects are left to the lifecycle
rule because the app credentials cannot delete.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.config import Settings
from app.container import Container, build_container
from app.processing.base import run_ingest
from app.services.vector_search import VectorSearchService
from app.validation.detect import detect
from tests import fixture_factory as ff

pytestmark = pytest.mark.live

SAMPLES = Path(__file__).resolve().parents[3] / "sample-media"
CAT = ["cat_notes.txt", "cat01.jpg", "cat02.jpg", "cat01_visual_test.mp4", "cat-meow.mp3"]
UNRELATED = ["other_notes.txt", "other01.jpg", "Bird_image.jpg", "Rabbit_image.jpg", "rain-and-thunder.mp3"]
# other02.jpg (a dog) is a known hard negative that scores above the image threshold (research.md).


@pytest.fixture(scope="module")
def indexed(live_settings: Settings) -> Iterator[tuple[Container, dict[str, str]]]:
    missing = [n for n in CAT + UNRELATED if not (SAMPLES / n).exists()]
    if missing:
        pytest.skip(f"sample files missing: {missing}")
    container = build_container(live_settings)
    ids: dict[str, str] = {}
    try:
        files = {n: (SAMPLES / n).read_bytes() for n in CAT + UNRELATED}
        files["unrelated.pdf"] = ff.pdf_bytes(2, 80)  # placeholder words: unrelated to cats
        for name, data in files.items():
            det = detect(name, data)
            doc = run_ingest(container, container.pipelines[det.modality], name, data, det)
            ids[name] = doc.file_id
        yield container, ids
    finally:
        for file_id in ids.values():
            container.chunks.delete_by_file(file_id)
            container.files.delete(file_id)


def _search(container: Container, query: str, expected: set[str] | None = None) -> set[str]:
    svc = VectorSearchService(container.chunks, container.files, container.settings, container.clock)
    vec = container.embedding.embed_text_query(query)
    found: set[str] = set()
    for _ in range(20):  # new vectors take a few seconds to become searchable
        found = {r.file_id for r in svc.search(vec, top_k=20)}
        if expected is None or expected <= found:
            break
        time.sleep(3)
    return found


def test_show_me_cats_returns_cat_content_and_no_unrelated(indexed) -> None:  # type: ignore[no-untyped-def]
    container, ids = indexed
    expected = {ids[n] for n in CAT}
    found = _search(container, "Show me cats", expected)
    missing = [n for n in CAT if ids[n] not in found]
    assert not missing, f"cat content not returned: {missing}"
    leaked = [n for n in UNRELATED + ["unrelated.pdf"] if ids[n] in found]
    assert not leaked, f"unrelated content returned: {leaked}"


def test_unrelated_query_returns_none_of_the_indexed_files(indexed) -> None:  # type: ignore[no-untyped-def]
    container, ids = indexed
    time.sleep(5)
    found = _search(container, "how do rockets reach orbit")
    assert not (found & set(ids.values())), "unrelated query returned indexed content"
