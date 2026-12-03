"""Content inspection: page counts, durations and codecs read from the file itself."""

from __future__ import annotations

import io
import logging
from typing import Any

from pypdf import PdfReader

from app.errors import (
    CorruptFileError,
    DurationExceededError,
    PageCountExceededError,
    UnsupportedCodecError,
)
from app.limits import ALLOWED_VIDEO_CODECS, LIMITS

logger = logging.getLogger("app.inspect")


def pdf_page_count(data: bytes) -> int:
    """Return the page count; reject damaged, encrypted or over-limit PDFs."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise CorruptFileError("The PDF is password-protected. Remove the password and upload it again.")
        pages = len(reader.pages)
    except CorruptFileError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("PDF inspection failed: %s", type(exc).__name__)
        raise CorruptFileError("The PDF could not be read. It may be damaged.") from exc
    max_pages = LIMITS["pdf"].max_pages or 0
    if pages > max_pages:
        raise PageCountExceededError(
            f"PDF files can have at most {max_pages} pages (this file has {pages}).",
            {"max_pages": max_pages, "pages": pages},
        )
    return pages


def image_check(data: bytes) -> None:
    """Confirm the image decodes (catches truncated or corrupt files)."""
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            img.load()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise CorruptFileError("The image could not be read. It may be damaged or truncated.") from exc


def _check_duration(kind: str, seconds: float, max_seconds: float) -> float:
    if seconds > max_seconds + 1e-6:
        raise DurationExceededError(
            f"{kind} files can be at most {max_seconds:g} seconds long (this file is {seconds:.0f} s).",
            {"max_duration_seconds": max_seconds, "duration_seconds": round(seconds, 2)},
        )
    return seconds


def audio_duration(data: bytes) -> float:
    """Duration in seconds from the container metadata; enforces the audio limit."""
    import mutagen

    try:
        parsed = mutagen.File(io.BytesIO(data))
        length = float(parsed.info.length) if parsed is not None and parsed.info is not None else 0.0
    except Exception as exc:  # noqa: BLE001 - mutagen raises many parser-specific errors
        raise CorruptFileError("The audio file could not be read. It may be damaged.") from exc
    if length <= 0:
        raise CorruptFileError("The audio duration could not be determined. The file may be damaged.")
    return _check_duration("Audio", length, LIMITS["audio"].max_duration_seconds or 0)


def video_info(data: bytes) -> tuple[float, str]:
    """(duration seconds, codec name); enforces the video duration limit and codec allow-list."""
    import av

    try:
        with av.open(io.BytesIO(data)) as opened:
            container: Any = opened
            streams = container.streams.video
            if not streams:
                raise CorruptFileError("The video file has no video track.")
            codec = str(streams[0].codec_context.name).lower()
            if container.duration is not None:
                seconds = float(container.duration) / av.time_base
            elif streams[0].duration is not None and streams[0].time_base is not None:
                seconds = float(streams[0].duration * streams[0].time_base)
            else:
                seconds = 0.0
    except CorruptFileError:
        raise
    except Exception as exc:  # noqa: BLE001 - PyAV raises many error types for bad containers
        logger.warning("Video inspection failed: %s", type(exc).__name__)
        raise CorruptFileError("The video file could not be read. It may be damaged.") from exc
    if seconds <= 0:
        raise CorruptFileError("The video duration could not be determined. The file may be damaged.")
    if codec not in ALLOWED_VIDEO_CODECS:
        raise UnsupportedCodecError(
            f"The video codec '{codec}' is not supported. Use H.264, H.265, AV1 or VP9 (MP4).",
            {"codec": codec},
        )
    return _check_duration("Video", seconds, LIMITS["video"].max_duration_seconds or 0), codec
