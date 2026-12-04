"""Chat orchestration as separate steps: embed, retrieve, split, prepare context, answer, assemble.

Media results never pass through the answer service; only retrieved text chunks do.
"""

from __future__ import annotations

import re

from app.errors import AnswerFailedError
from app.schemas.chat import AnswerSource, ChatResponse
from app.schemas.search import NO_RESULTS_NOTICE, SearchResult
from app.services.answer import AnswerService, Source
from app.services.vector_search import TEXT_MODALITIES, SearchHit

MAX_CONTEXT_CHARS = 12_000
NO_TEXT_NOTICE = "No relevant text was found to answer from."
CITATION = re.compile(r"\[([^\[\]\n]{1,200})\]")


def split_results(hits: list[SearchHit]) -> tuple[list[SearchHit], list[SearchHit]]:
    text = [h for h in hits if h.modality in TEXT_MODALITIES]
    media = [h for h in hits if h.modality not in TEXT_MODALITIES]
    return text, media


def prepare_sources(text_hits: list[SearchHit], budget: int = MAX_CONTEXT_CHARS) -> list[Source]:
    """Numbered source blocks from the exact chunks retrieved, best first, within a character budget."""
    sources: list[Source] = []
    used = 0
    for h in text_hits:
        chunk = h.text or ""
        if not chunk or used + len(chunk) > budget:
            continue
        sources.append(Source(h.file_id, h.filename, h.chunk_index or 0, chunk))
        used += len(chunk)
    return sources


def find_unverified_citations(answer: str, sources: list[Source]) -> list[str]:
    allowed = {s.filename for s in sources}
    seen: list[str] = []
    for name in (m.group(1).strip() for m in CITATION.finditer(answer)):
        if name not in allowed and name not in seen:
            seen.append(name)
    return seen


class ChatService:
    def __init__(self, answer: AnswerService) -> None:
        self._answer = answer

    def respond(
        self, question: str | None, hits: list[SearchHit], wants_text: bool = True
    ) -> ChatResponse:
        """Build the response from retrieved hits. `question` is None for attachment-only search.

        `wants_text` is False when the question asked only for images, audio or video; then there is no
        text to answer from and no "no text found" notice either.
        """
        text_hits, media_hits = split_results(hits)
        response = ChatResponse(
            text_results=[SearchResult.from_hit(h) for h in text_hits],
            media_results=[SearchResult.from_hit(h) for h in media_hits],
        )
        if not hits:
            response.notice = NO_RESULTS_NOTICE
            return response
        sources = prepare_sources(text_hits)
        if question is None:
            return response  # attachment-only search: results, no generated answer
        if not sources:
            if wants_text:
                response.notice = NO_TEXT_NOTICE
            return response
        response.answer_sources = [
            AnswerSource(file_id=s.file_id, filename=s.filename, chunk_index=s.chunk_index) for s in sources
        ]
        try:
            response.answer = self._answer.answer(question, sources)
        except AnswerFailedError as exc:
            response.answer_sources = []
            response.answer_error = exc.code
            response.notice = exc.message
            return response
        response.unverified_citations = find_unverified_citations(response.answer, sources)
        return response
