from __future__ import annotations

from app.processing.base import Inspection
from app.processing.text_extract import decode_text, ensure_has_words
from app.processing.text_pipeline import TextChunkPipeline
from app.validation.detect import Detected


class TxtPipeline(TextChunkPipeline):
    modality = "text"

    def inspect(self, data: bytes, detected: Detected) -> Inspection:
        text = ensure_has_words(decode_text(data), "The text file")
        return Inspection(payload=text)
