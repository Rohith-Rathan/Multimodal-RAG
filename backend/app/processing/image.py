from __future__ import annotations

import io

from app.processing.base import Inspection
from app.repositories.models import ChunkDoc
from app.services.embedding import EmbeddingService
from app.validation.detect import Detected
from app.validation.inspect import image_check


def to_embedding_bytes(data: bytes, mime_type: str) -> tuple[bytes, str]:
    """WebP is converted to PNG in memory for embedding only (research.md D-05).

    The original bytes are what gets stored in S3.
    """
    if mime_type != "image/webp":
        return data, mime_type
    from PIL import Image

    out = io.BytesIO()
    with Image.open(io.BytesIO(data)) as img:
        img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB").save(out, format="PNG")
    return out.getvalue(), "image/png"


class ImagePipeline:
    modality = "image"

    def inspect(self, data: bytes, detected: Detected) -> Inspection:
        image_check(data)
        return Inspection()

    def embed(
        self,
        embedding: EmbeddingService,
        filename: str,
        data: bytes,
        detected: Detected,
        inspection: Inspection,
    ) -> list[ChunkDoc]:
        payload, mime = to_embedding_bytes(data, detected.mime_type)
        return [ChunkDoc(0, embedding.embed_media(payload, mime), None)]
