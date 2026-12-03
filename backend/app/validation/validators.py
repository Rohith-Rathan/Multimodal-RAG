"""Size and per-type limits enforced on the server (authoritative)."""

from __future__ import annotations

from typing import BinaryIO

from app.errors import FileTooLargeError
from app.limits import LIMITS, MB, Modality

LABELS: dict[Modality, str] = {
    "text": "Text",
    "pdf": "PDF",
    "image": "Image",
    "audio": "Audio",
    "video": "Video",
}
READ_CHUNK = 64 * 1024


def format_mb(num_bytes: int) -> str:
    value = num_bytes / MB
    return f"{value:g} MB" if value == int(value) else f"{value:.1f} MB"


def _too_large(modality: Modality, actual: int | None) -> FileTooLargeError:
    limit = LIMITS[modality].max_bytes
    suffix = f" (this file is {format_mb(actual)})" if actual is not None else ""
    return FileTooLargeError(
        f"{LABELS[modality]} files must be {format_mb(limit)} or smaller{suffix}.",
        {"modality": modality, "max_bytes": limit, **({"actual_bytes": actual} if actual else {})},
    )


def check_size(modality: Modality, size: int) -> None:
    if size > LIMITS[modality].max_bytes:
        raise _too_large(modality, size)


def read_capped(stream: BinaryIO, modality: Modality) -> bytes:
    """Read an upload, stopping as soon as the modality's byte limit is exceeded."""
    limit = LIMITS[modality].max_bytes
    parts: list[bytes] = []
    total = 0
    while True:
        block = stream.read(READ_CHUNK)
        if not block:
            break
        total += len(block)
        if total > limit:
            raise _too_large(modality, None)
        parts.append(block)
    return b"".join(parts)
