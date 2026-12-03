"""Shared embedding step for chunked-text modalities (TXT and PDF)."""

from __future__ import annotations

from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait

from app.errors import EmbeddingFailedError
from app.processing.base import Inspection
from app.processing.chunking import chunk_words
from app.repositories.models import ChunkDoc
from app.services.embedding import EmbeddingService
from app.validation.detect import Detected

WORKERS = 4
DEADLINE_SECONDS = 180.0


def embed_text_chunks(
    embedding: EmbeddingService,
    filename: str,
    text: str,
    workers: int = WORKERS,
    deadline: float = DEADLINE_SECONDS,
) -> list[ChunkDoc]:
    """One embedding call per chunk (concurrency 4). Any failure fails the whole file."""
    chunks = chunk_words(text)
    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        futures = [pool.submit(embedding.embed_text_document, filename, c) for c in chunks]
        done, pending = wait(futures, timeout=deadline, return_when=FIRST_EXCEPTION)
        for f in futures:
            if f in done and f.exception() is not None:
                raise f.exception()  # type: ignore[misc]
        if pending:
            raise EmbeddingFailedError("Embedding took too long. Please try again.")
        return [ChunkDoc(i, f.result(), c) for i, (f, c) in enumerate(zip(futures, chunks, strict=True))]
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


class TextChunkPipeline:
    """Base class: subclasses implement ``inspect`` and put the extracted text in ``payload``."""

    modality = ""

    def embed(
        self,
        embedding: EmbeddingService,
        filename: str,
        data: bytes,
        detected: Detected,
        inspection: Inspection,
    ) -> list[ChunkDoc]:
        return embed_text_chunks(embedding, filename, str(inspection.payload))
