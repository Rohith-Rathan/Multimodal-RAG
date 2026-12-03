from __future__ import annotations

from app.processing.base import Inspection
from app.repositories.models import ChunkDoc
from app.services.embedding import EmbeddingService
from app.validation.detect import Detected


class StubPipeline:
    """Minimal pipeline used to test the generic upload path before real pipelines exist."""

    def __init__(
        self, modality: str = "text", chunks: int = 1, fail_after_embed: BaseException | None = None
    ) -> None:
        self.modality = modality
        self._chunks = chunks
        self._fail = fail_after_embed
        self.inspected = 0

    def inspect(self, data: bytes, detected: Detected) -> Inspection:
        self.inspected += 1
        return Inspection()

    def embed(
        self,
        embedding: EmbeddingService,
        filename: str,
        data: bytes,
        detected: Detected,
        inspection: Inspection,
    ) -> list[ChunkDoc]:
        out = [
            ChunkDoc(i, embedding.embed_text_document(filename, f"chunk {i}"), f"chunk {i}")
            for i in range(self._chunks)
        ]
        if self._fail:
            raise self._fail
        return out
