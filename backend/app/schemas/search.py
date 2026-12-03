from __future__ import annotations

from pydantic import BaseModel

from app.services.vector_search import SearchHit

NO_RESULTS_NOTICE = "No relevant content found."
CROSS_MODAL_OFF_NOTICE = "Cross-modal matching is unavailable; showing results of the same type only."


class SearchResult(BaseModel):
    file_id: str
    filename: str
    modality: str
    score: float
    preview_url: str
    excerpt: str | None = None
    chunk_index: int | None = None

    @classmethod
    def from_hit(cls, hit: SearchHit) -> SearchResult:
        return cls(
            file_id=hit.file_id,
            filename=hit.filename,
            modality=hit.modality,
            score=hit.score,
            preview_url=hit.preview_url,
            excerpt=hit.excerpt,
            chunk_index=hit.chunk_index,
        )


class SearchRequest(BaseModel):
    query: str
    top_k: int | None = None
    modality: str | None = None


class SearchResponse(BaseModel):
    results: list[SearchResult]
    notice: str | None = None
