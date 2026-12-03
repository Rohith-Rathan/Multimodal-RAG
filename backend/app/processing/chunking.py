"""Word-based chunking: about 500 words per chunk with a 50-word overlap (spec FR-009)."""

from __future__ import annotations

CHUNK_WORDS = 500
OVERLAP_WORDS = 50


def chunk_words(text: str, size: int = CHUNK_WORDS, overlap: int = OVERLAP_WORDS) -> list[str]:
    if size <= overlap:
        raise ValueError("size must be greater than overlap")
    words = text.split()
    if not words:
        return []
    step = size - overlap
    chunks: list[str] = []
    start = 0
    while True:
        end = min(start + size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start += step
    return chunks
