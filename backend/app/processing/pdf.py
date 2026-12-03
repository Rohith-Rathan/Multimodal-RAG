from __future__ import annotations

from app.processing.base import Inspection
from app.processing.text_extract import ensure_has_words, extract_pdf_text
from app.processing.text_pipeline import TextChunkPipeline
from app.validation.detect import Detected
from app.validation.inspect import pdf_page_count


class PdfPipeline(TextChunkPipeline):
    modality = "pdf"

    def inspect(self, data: bytes, detected: Detected) -> Inspection:
        pages = pdf_page_count(data)  # page limit is checked before any text work or embedding
        text = ensure_has_words(extract_pdf_text(data), "The PDF")
        return Inspection(page_count=pages, payload=text)
