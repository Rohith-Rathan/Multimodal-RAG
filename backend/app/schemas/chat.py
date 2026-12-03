from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.search import SearchResult


class ChatRequest(BaseModel):
    message: str


class AnswerSource(BaseModel):
    file_id: str
    filename: str
    chunk_index: int | None = None


class ChatResponse(BaseModel):
    answer: str | None = None
    answer_sources: list[AnswerSource] = Field(default_factory=list)
    answer_error: str | None = None
    text_results: list[SearchResult] = Field(default_factory=list)
    media_results: list[SearchResult] = Field(default_factory=list)
    unverified_citations: list[str] = Field(default_factory=list)
    notice: str | None = None
