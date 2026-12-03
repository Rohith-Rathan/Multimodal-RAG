from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.repositories.chunks_repo import InMemoryChunksRepository
from app.repositories.files_repo import InMemoryFilesRepository
from app.repositories.models import ChunkDoc, FileDoc, chunk_id
from tests.fakes import unit_vector

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


def _file(
    fid: str, modality: str = "image", status: str = "ready", age_min: int = 0, ttl_days: int = 7
) -> FileDoc:
    up = NOW - timedelta(minutes=age_min)
    return FileDoc(
        fid, f"{fid}.png", modality, "image/png", 10, up, up + timedelta(days=ttl_days), status=status
    )


def test_files_lifecycle() -> None:
    repo = InMemoryFilesRepository()
    repo.insert(_file("a", status="processing"))
    assert repo.get("a") is not None and repo.get("a").status == "processing"  # type: ignore[union-attr]
    repo.mark_ready("a", s3_key="k", s3_url="u", chunk_count=2, page_count=3)
    got = repo.get("a")
    assert (
        got and got.status == "ready" and got.chunk_count == 2 and got.s3_url == "u" and got.page_count == 3
    )
    repo.mark_failed("a", "EMBEDDING_FAILED")
    assert repo.get("a").error_code == "EMBEDDING_FAILED"  # type: ignore[union-attr]
    repo.delete("a")
    assert repo.get("a") is None


def test_list_ready_excludes_failed_processing_and_expired() -> None:
    repo = InMemoryFilesRepository()
    repo.insert(_file("ok"))
    repo.insert(_file("proc", status="processing"))
    repo.insert(_file("bad", status="failed"))
    repo.insert(_file("old", ttl_days=-1))
    assert [f.file_id for f in repo.list_ready(NOW)] == ["ok"]
    assert repo.list_ready(NOW, modality="audio") == []


def test_count_active_rules() -> None:
    repo = InMemoryFilesRepository()
    repo.insert(_file("ready"))
    repo.insert(_file("fresh", status="processing", age_min=5))
    repo.insert(_file("stale", status="processing", age_min=30))
    repo.insert(_file("failed", status="failed"))
    repo.insert(_file("expired", ttl_days=-1))
    repo.insert(_file("other", modality="audio"))
    assert repo.count_active("image", NOW) == 2


def test_chunk_upsert_is_idempotent_and_deterministic() -> None:
    repo = InMemoryChunksRepository()
    chunks = [ChunkDoc(i, unit_vector(f"c{i}"), f"text {i}") for i in range(3)]
    for _ in range(2):  # replay
        repo.bulk_upsert("f1", "text", chunks, NOW, NOW + timedelta(days=7))
    assert repo.count_by_file("f1") == 3
    assert set(repo.docs) == {chunk_id("f1", i) for i in range(3)} == {"f1:0", "f1:1", "f1:2"}
    repo.delete_by_file("f1")
    assert repo.count_by_file("f1") == 0


@pytest.mark.parametrize("bad", [unit_vector("x", 767), unit_vector("x", 769), [float("inf")] * 768])
def test_bad_vectors_rejected(bad: list[float]) -> None:
    repo = InMemoryChunksRepository()
    with pytest.raises(ValueError):
        repo.bulk_upsert("f1", "text", [ChunkDoc(0, bad, "t")], NOW, NOW + timedelta(days=7))
    assert repo.count_by_file("f1") == 0


def test_vector_search_orders_filters_and_expires() -> None:
    repo = InMemoryChunksRepository()
    exp = NOW + timedelta(days=7)
    q = unit_vector("query")
    repo.bulk_upsert("near", "image", [ChunkDoc(0, q)], NOW, exp)
    repo.bulk_upsert("far", "audio", [ChunkDoc(0, unit_vector("other"))], NOW, exp)
    repo.bulk_upsert("gone", "image", [ChunkDoc(0, q)], NOW, NOW - timedelta(seconds=1))
    hits = repo.vector_search(q, limit=10, num_candidates=100, now=NOW)
    assert [h.file_id for h in hits] == ["near", "far"]
    assert hits[0].score == pytest.approx(1.0)
    assert [h.file_id for h in repo.vector_search(q, 10, 100, NOW, modality="audio")] == ["far"]
