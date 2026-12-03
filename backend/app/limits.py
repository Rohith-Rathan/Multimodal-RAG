"""Single source of truth for file limits (spec FR-002 / FR-003)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Modality = Literal["text", "pdf", "image", "audio", "video"]

MB = 1024 * 1024
MAX_FILES_PER_MODALITY = 20
STALE_PROCESSING_MINUTES = 15
ALLOWED_VIDEO_CODECS = frozenset({"h264", "hevc", "av1", "vp9"})


@dataclass(frozen=True)
class ModalityLimit:
    modality: Modality
    max_bytes: int
    extensions: tuple[str, ...]
    mime_types: tuple[str, ...]
    max_duration_seconds: float | None = None
    max_pages: int | None = None


LIMITS: dict[Modality, ModalityLimit] = {
    "text": ModalityLimit("text", 1 * MB, (".txt",), ("text/plain",)),
    "pdf": ModalityLimit("pdf", 10 * MB, (".pdf",), ("application/pdf",), max_pages=50),
    "image": ModalityLimit(
        "image",
        5 * MB,
        (".png", ".jpg", ".jpeg", ".webp"),
        ("image/png", "image/jpeg", "image/webp"),
    ),
    "audio": ModalityLimit(
        "audio", 10 * MB, (".mp3", ".wav"), ("audio/mpeg", "audio/wav"), max_duration_seconds=60
    ),
    "video": ModalityLimit("video", 20 * MB, (".mp4",), ("video/mp4",), max_duration_seconds=30),
}

# Canonical extension written to storage for each detected MIME type.
EXTENSION_FOR_MIME: dict[str, str] = {
    "text/plain": "txt",
    "application/pdf": "pdf",
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
    "video/mp4": "mp4",
}

# The MIME type each extension must sniff as (extension, content and whitelist must agree).
MIME_FOR_EXTENSION: dict[str, str] = {
    ".txt": "text/plain",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".mp4": "video/mp4",
}

MIME_ALIASES: dict[str, str] = {
    "audio/x-wav": "audio/wav",
    "audio/wave": "audio/wav",
    "audio/vnd.wave": "audio/wav",
    "audio/mp3": "audio/mpeg",
}


def public_view() -> dict[str, dict[str, object]]:
    """Limits as sent to the frontend (and used for the frontend parity test)."""
    view: dict[str, dict[str, object]] = {}
    for modality, lim in LIMITS.items():
        view[modality] = {
            "max_files": MAX_FILES_PER_MODALITY,
            "max_size_bytes": lim.max_bytes,
            "max_duration_seconds": lim.max_duration_seconds,
            "max_pages": lim.max_pages,
            "extensions": list(lim.extensions),
        }
    return view
