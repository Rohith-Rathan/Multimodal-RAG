from __future__ import annotations

from app.processing.base import Inspection
from app.repositories.models import ChunkDoc
from app.services.embedding import EmbeddingService
from app.validation.detect import Detected
from app.validation.inspect import audio_duration


class AudioPipeline:
    modality = "audio"

    def inspect(self, data: bytes, detected: Detected) -> Inspection:
        return Inspection(duration_seconds=audio_duration(data))

    def embed(
        self,
        embedding: EmbeddingService,
        filename: str,
        data: bytes,
        detected: Detected,
        inspection: Inspection,
    ) -> list[ChunkDoc]:
        return [ChunkDoc(0, embedding.embed_media(data, detected.mime_type), None)]
