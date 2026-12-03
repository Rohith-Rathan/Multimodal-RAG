from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.config import Settings
from app.repositories.chunks_repo import InMemoryChunksRepository
from app.repositories.files_repo import InMemoryFilesRepository
from app.repositories.models import ChunkDoc, FileDoc
from app.services.vector_search import EXCERPT_CHARS, VectorSearchService
from tests.fakes import unit_vector

NOW = datetime(2026, 12, 3, tzinfo=UTC)
Q = unit_vector("query")


def blend(weight: float, seed: str) -> list[float]:
    """A vector whose cosine similarity to Q is about `weight` (Q mixed with noise)."""
    noise = unit_vector(seed)
    raw = [weight * q + (1 - weight**2) ** 0.5 * n for q, n in zip(Q, noise, strict=True)]
    norm = sum(x * x for x in raw) ** 0.5
    return [x / norm for x in raw]


class World:
    def __init__(self, settings: Settings) -> None:
        self.chunks = InMemoryChunksRepository()
        self.files = InMemoryFilesRepository()
        self.svc = VectorSearchService(self.chunks, self.files, settings, lambda: NOW)

    def add(
        self,
        fid: str,
        modality: str,
        vecs: list[list[float]],
        *,
        status: str = "ready",
        expires: datetime | None = None,
        text: str | None = None,
        name: str | None = None,
    ) -> None:
        exp = expires or NOW + timedelta(days=3)
        self.files.insert(
            FileDoc(
                fid, name or f"{fid}.x", modality, "x/y", 1, NOW, exp, status, f"k/{fid}", f"https://b/{fid}"
            )
        )
        self.chunks.bulk_upsert(fid, modality, [ChunkDoc(i, v, text) for i, v in enumerate(vecs)], NOW, exp)


def test_exact_match_scores_one_and_unrelated_is_dropped(settings: Settings) -> None:
    w = World(settings)
    w.add("cat", "image", [Q])
    w.add("junk", "image", [unit_vector("unrelated")])  # cosine ~0 -> score ~0.5 < 0.55
    res = w.svc.search(Q)
    assert [r.file_id for r in res] == ["cat"] and res[0].score == 1.0


def test_threshold_is_per_modality(settings: Settings) -> None:
    s = settings.model_copy(update={"similarity_threshold_text": 0.95, "similarity_threshold_image": 0.7})
    w = World(s)
    v = blend(0.7, "mid")  # score ~0.85
    w.add("img", "image", [v])
    w.add("doc", "text", [v], text="hello")
    assert [r.file_id for r in w.svc.search(Q)] == ["img"]


def test_empty_result_when_nothing_qualifies(settings: Settings) -> None:
    w = World(settings)
    w.add("junk", "text", [unit_vector("other")], text="x")
    assert w.svc.search(Q) == []
    assert World(settings).svc.search(Q) == []


def test_modality_filter(settings: Settings) -> None:
    w = World(settings)
    w.add("a", "image", [Q])
    w.add("b", "audio", [Q])
    assert [r.file_id for r in w.svc.search(Q, modality="audio")] == ["b"]


def test_many_chunks_of_one_file_become_one_result_with_best_chunk(settings: Settings) -> None:
    w = World(settings)
    w.add("doc", "text", [blend(0.8, "c0"), Q, blend(0.9, "c2")], text="best chunk text")
    res = w.svc.search(Q)
    assert len(res) == 1 and res[0].chunk_index == 1 and res[0].score == 1.0
    assert res[0].excerpt == "best chunk text"


def test_unready_failed_expired_and_orphan_dropped(settings: Settings) -> None:
    w = World(settings)
    w.add("ok", "image", [Q])
    w.add("proc", "image", [Q], status="processing")
    w.add("bad", "image", [Q], status="failed")
    w.add("old", "image", [Q], expires=NOW - timedelta(minutes=1))
    w.chunks.bulk_upsert("orphan", "image", [ChunkDoc(0, Q)], NOW, NOW + timedelta(days=1))
    assert [r.file_id for r in w.svc.search(Q)] == ["ok"]


def test_ordering_top_k_cut_and_media_has_no_excerpt(settings: Settings) -> None:
    w = World(settings)
    for i, wt in enumerate([0.99, 0.95, 0.9, 0.85]):
        w.add(f"f{i}", "image", [blend(wt, f"n{i}")])
    res = w.svc.search(Q, top_k=3)
    assert [r.file_id for r in res] == ["f0", "f1", "f2"]
    assert all(r.excerpt is None and r.chunk_index is None for r in res)
    assert [r.score for r in res] == sorted((r.score for r in res), reverse=True)


def test_text_excerpt_is_trimmed_and_keeps_source_filename(settings: Settings) -> None:
    w = World(settings)
    w.add("t", "text", [Q], text="word " * 400, name="cats.txt")
    r = w.svc.search(Q)[0]
    assert r.filename == "cats.txt" and r.excerpt is not None and len(r.excerpt) <= EXCERPT_CHARS
    assert r.preview_url == "https://b/t"


def test_search_passes_overfetch_and_candidates(settings: Settings) -> None:
    w = World(settings)
    seen: dict[str, int] = {}
    orig = w.chunks.vector_search

    def spy(vec, limit, cands, now, modality=None):  # type: ignore[no-untyped-def]
        seen.update(limit=limit, cands=cands)
        return orig(vec, limit, cands, now, modality)

    w.chunks.vector_search = spy  # type: ignore[method-assign]
    w.svc.search(Q, top_k=5)
    assert seen == {"limit": 5 * settings.overfetch, "cands": max(20 * 5 * settings.overfetch, 100)}


def test_modalities_restriction_changes_results(settings: Settings) -> None:
    w = World(settings)
    w.add("img", "image", [Q])
    w.add("vid", "video", [Q])
    w.add("aud", "audio", [Q])
    assert {r.file_id for r in w.svc.search(Q)} == {"img", "vid", "aud"}
    assert {r.file_id for r in w.svc.search(Q, modalities=("image",))} == {"img"}
    w.add("t", "text", [Q], text="x")
    w.add("p", "pdf", [Q], text="y")
    assert {r.file_id for r in w.svc.search(Q, modalities=("text", "pdf"))} == {"t", "p"}


# ---- relative margin (text queries): near-misses of the same media type are dropped --------------------
def _media_world(settings: Settings, **update: object) -> World:
    w = World(settings.model_copy(update=update))
    w.add("best", "image", [blend(0.7, "a")])  # score ~0.85
    w.add("close", "image", [blend(0.66, "b")])  # ~0.83: within the margin
    w.add("near_miss", "image", [blend(0.56, "c")])  # ~0.78: above the 0.76 threshold, far below the best
    return w


def test_relative_margin_drops_near_misses_when_asked(settings: Settings) -> None:
    w = _media_world(settings, relative_margin_media=0.025)
    assert {r.file_id for r in w.svc.search(Q)} == {"best", "close", "near_miss"}  # off unless requested
    assert {r.file_id for r in w.svc.search(Q, relative=True)} == {"best", "close"}


def test_relative_margin_zero_turns_it_off(settings: Settings) -> None:
    w = _media_world(settings, relative_margin_media=0.0)
    assert len(w.svc.search(Q, relative=True)) == 3


def test_relative_margin_is_per_type_and_never_touches_text(settings: Settings) -> None:
    w = _media_world(settings, relative_margin_media=0.025)
    w.add("song", "audio", [blend(0.56, "d")])  # weaker than the best image but the best audio
    w.add("doc", "text", [blend(0.7, "e")], text="hello")
    w.add("doc2", "text", [blend(0.66, "f")], text="hello again")
    ids = {r.file_id for r in w.svc.search(Q, relative=True)}
    assert "song" in ids and {"doc", "doc2"} <= ids and "near_miss" not in ids
