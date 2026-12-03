"""Turns an attached query file into an embedding. Validate, embed, discard.

Deliberately has no dependency on storage or repositories: a query file is never stored.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, BinaryIO

from app.errors import UnsupportedTypeError
from app.processing.chunking import chunk_words
from app.services.embedding import EmbeddingService
from app.validation.detect import detect, modality_from_filename, sanitize_filename
from app.validation.validators import read_capped

TEXT_LIKE = ("text", "pdf")


@dataclass(frozen=True)
class QueryVector:
    vector: list[float]
    modality: str
    filename: str


def same_modality_group(modality: str) -> tuple[str, ...]:
    return TEXT_LIKE if modality in TEXT_LIKE else (modality,)


class QueryFileService:
    def __init__(self, embedding: EmbeddingService, pipelines: dict[str, Any]) -> None:
        self._embedding = embedding
        self._pipelines = pipelines

    def embed_upload(self, raw_filename: str, stream: BinaryIO) -> QueryVector:
        filename = sanitize_filename(raw_filename)
        modality = modality_from_filename(filename)
        data = read_capped(stream, modality)  # same size limits as uploads
        detected = detect(filename, data)
        pipeline = self._pipelines.get(detected.modality)
        if pipeline is None:
            raise UnsupportedTypeError(f"{detected.modality} files are not supported yet.")
        inspection = pipeline.inspect(data, detected)  # pages, duration, codec, text checks
        if detected.modality in TEXT_LIKE:
            first_chunk = chunk_words(str(inspection.payload))[0]  # a query needs one vector, not all chunks
            vector = self._embedding.embed_text_document(filename, first_chunk)
        else:
            vector = pipeline.embed(self._embedding, filename, data, detected, inspection)[0].embedding
        return QueryVector(vector, detected.modality, filename)
