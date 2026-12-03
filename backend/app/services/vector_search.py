"""Thresholded, grouped, cross-modal retrieval over the shared embedding space."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.config import Settings
from app.repositories.chunks_repo import ChunksRepository
from app.repositories.files_repo import FilesRepository
from app.repositories.models import ChunkHit

EXCERPT_CHARS = 500
TEXT_MODALITIES = ("text", "pdf")
MEDIA_MODALITIES = ("image", "audio", "video")


@dataclass
class SearchHit:
    file_id: str
    filename: str
    modality: str
    score: float
    preview_url: str
    excerpt: str | None
    chunk_index: int | None
    text: str | None = None  # full best-matching chunk; used for answer context, never sent to the client


def make_excerpt(text: str | None) -> str | None:
    if not text:
        return None
    text = " ".join(text.split())
    return text if len(text) <= EXCERPT_CHARS else text[: EXCERPT_CHARS - 1].rstrip() + "…"


class VectorSearchService:
    def __init__(
        self,
        chunks: ChunksRepository,
        files: FilesRepository,
        settings: Settings,
        clock: Callable[[], datetime],
    ) -> None:
        self._chunks = chunks
        self._files = files
        self._settings = settings
        self._clock = clock

    def thresholded_hits(
        self,
        query_vector: list[float],
        top_k: int | None = None,
        modality: str | None = None,
        modalities: tuple[str, ...] | None = None,
        relative: bool = False,
    ) -> list[ChunkHit]:
        """Raw chunk hits that clear their own modality's threshold (T051).

        `modalities` restricts the search to those types (one filtered query each, so other types
        cannot use up the over-fetch); used when cross-modal matching is disabled.

        With `relative=True` (text queries) a media hit must also be within `relative_margin_media` of
        the best media hit of its own type, which removes near-misses such as a dog photo for "cats".
        File queries leave it off: the best match there can be the same picture at about 1.0.
        """
        k = top_k or self._settings.top_k
        limit = k * self._settings.overfetch
        num_candidates = max(20 * limit, 100)
        now = self._clock()
        hits: list[ChunkHit] = []
        for m in modalities if modalities else (modality,):
            hits.extend(self._chunks.vector_search(query_vector, limit, num_candidates, now, m))
        kept = [h for h in hits if h.score >= self._settings.threshold_for(h.modality)]
        margin = self._settings.relative_margin_media
        if relative and margin > 0:
            top: dict[str, float] = {}
            for h in kept:
                if h.modality in MEDIA_MODALITIES:
                    top[h.modality] = max(top.get(h.modality, 0.0), h.score)
            kept = [h for h in kept if h.modality not in top or h.score >= top[h.modality] - margin]
        return kept

    def search(
        self,
        query_vector: list[float],
        top_k: int | None = None,
        modality: str | None = None,
        modalities: tuple[str, ...] | None = None,
        relative: bool = False,
    ) -> list[SearchHit]:
        """One result per ready, unexpired file, best score first (T098)."""
        k = top_k or self._settings.top_k
        best: dict[str, ChunkHit] = {}
        for h in self.thresholded_hits(query_vector, k, modality, modalities, relative):
            if h.file_id not in best or h.score > best[h.file_id].score:
                best[h.file_id] = h
        if not best:
            return []
        now = self._clock()
        files = self._files.get_many(list(best))
        results: list[SearchHit] = []
        for file_id, h in best.items():
            f = files.get(file_id)
            if f is None or f.status != "ready" or f.expires_at <= now or not f.s3_url:
                continue
            is_text = f.modality in TEXT_MODALITIES
            results.append(
                SearchHit(
                    file_id=file_id,
                    filename=f.filename,
                    modality=f.modality,
                    score=round(min(max(h.score, 0.0), 1.0), 4),
                    preview_url=f.s3_url,
                    excerpt=make_excerpt(h.text) if is_text else None,
                    chunk_index=h.chunk_index if is_text else None,
                    text=h.text if is_text else None,
                )
            )
        results.sort(key=lambda r: r.score, reverse=True)
        return results[:k]
