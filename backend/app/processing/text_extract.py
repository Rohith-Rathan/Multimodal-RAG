"""Text extraction for TXT and PDF files."""

from __future__ import annotations

import io
import logging

from pypdf import PdfReader

from app.errors import CorruptFileError, NoExtractableTextError

logger = logging.getLogger("app.extract")


def decode_text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CorruptFileError(
            "The text file is not valid UTF-8. Please save it as UTF-8 and upload it again."
        ) from exc


def ensure_has_words(text: str, filename_hint: str = "The file") -> str:
    if not text.split():
        raise NoExtractableTextError(
            f"{filename_hint} contains no extractable text (scanned or image-only files are not supported)."
        )
    return text


def extract_pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
    except Exception as exc:  # noqa: BLE001 - pypdf raises many types for damaged files
        logger.warning("PDF text extraction failed: %s", type(exc).__name__)
        raise CorruptFileError("The PDF could not be read. It may be damaged.") from exc
    return "\n".join(pages)
