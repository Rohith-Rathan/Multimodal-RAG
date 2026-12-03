"""T062: live file-based search (spec acceptance 6). Run: pytest -m live -s.

Indexes sample images (plus a video and audio clip for the cross-modal observation), then attaches a
different cat photo as the query. Prints the ranked scores so they can be recorded in research.md.
"""

from __future__ import annotations

import io
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.config import Settings
from app.container import Container, build_container
from app.processing.base import run_ingest
from app.services.query_file import QueryFileService
from app.services.vector_search import SearchHit, VectorSearchService
from app.validation.detect import detect

pytestmark = pytest.mark.live

SAMPLES = Path(__file__).resolve().parents[3] / "sample-media"
CAT_IMAGES = ["cat01.jpg", "cat02.jpg", "Cat_Photo.jpg", "Kitten_-_Tabby_1.jpg"]
OTHER_IMAGES = ["other01.jpg", "Bird_image.jpg", "Rabbit_image.jpg"]
CROSS = ["cat01_visual_test.mp4", "cat-meow.mp3", "rain-and-thunder.mp3"]
QUERY_FILE = "Cat_Picture.jpg"  # a real cat photo that is not indexed


@pytest.fixture(scope="module")
def indexed(live_settings: Settings) -> Iterator[tuple[Container, dict[str, str]]]:
    names = CAT_IMAGES + OTHER_IMAGES + CROSS + [QUERY_FILE]
    if not all((SAMPLES / n).exists() for n in names):
        pytest.skip("sample files missing")
    container = build_container(live_settings)
    ids: dict[str, str] = {}
    try:
        for name in CAT_IMAGES + OTHER_IMAGES + CROSS:
            data = (SAMPLES / name).read_bytes()
            det = detect(name, data)
            ids[name] = run_ingest(container, container.pipelines[det.modality], name, data, det).file_id
        yield container, ids
    finally:
        for file_id in ids.values():
            container.chunks.delete_by_file(file_id)
            container.files.delete(file_id)


def _search(container: Container, ids: dict[str, str]) -> list[SearchHit]:
    data = (SAMPLES / QUERY_FILE).read_bytes()
    query = QueryFileService(container.embedding, container.pipelines).embed_upload(
        QUERY_FILE, io.BytesIO(data)
    )
    svc = VectorSearchService(container.chunks, container.files, container.settings, container.clock)
    hits: list[SearchHit] = []
    for _ in range(20):  # wait for Atlas to index the new vectors
        hits = svc.search(query.vector, top_k=10)
        if {ids[n] for n in CAT_IMAGES} & {h.file_id for h in hits}:
            break
        time.sleep(3)
    return hits


def test_cat_image_query_finds_similar_cat_image_in_top_3(
    indexed: tuple[Container, dict[str, str]],
) -> None:
    container, ids = indexed
    count_before = container.files.count_active("image", container.clock())
    hits = _search(container, ids)
    names = {v: k for k, v in ids.items()}
    print("\nFILE QUERY RANKING for", QUERY_FILE)
    for h in hits:
        print(f"  {h.score:.3f}  {h.modality:<6} {names.get(h.file_id, '?')}")
    top3 = [names[h.file_id] for h in hits[:3]]
    assert any(n in CAT_IMAGES for n in top3), f"no cat image in top 3: {top3}"
    assert container.files.count_active("image", container.clock()) == count_before  # nothing stored
