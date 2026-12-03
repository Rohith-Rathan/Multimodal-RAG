"""Content detection: extension, sniffed bytes and the whitelist must all agree."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath

import filetype

from app.errors import ContentMismatchError, EmptyFileError, UnsupportedTypeError
from app.limits import EXTENSION_FOR_MIME, LIMITS, MIME_ALIASES, MIME_FOR_EXTENSION, Modality

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
MAX_FILENAME_LENGTH = 200


@dataclass(frozen=True)
class Detected:
    modality: Modality
    mime_type: str
    extension: str  # canonical, no dot (e.g. "jpg")


def sanitize_filename(raw: str) -> str:
    """Display-safe filename: no path parts or control characters. Never used to build keys."""
    name = PureWindowsPath(PurePosixPath(raw or "").name).name
    name = _CONTROL.sub("", name).strip().strip(".")
    return name[:MAX_FILENAME_LENGTH] or "unnamed"


def allowed_extensions_text() -> str:
    exts = sorted({e for lim in LIMITS.values() for e in lim.extensions})
    return ", ".join(exts)


def modality_from_filename(filename: str) -> Modality:
    ext = PurePosixPath(filename.lower()).suffix
    for modality, lim in LIMITS.items():
        if ext in lim.extensions:
            return modality
    raise UnsupportedTypeError(
        f"'{filename}' is not a supported file type. Allowed types: {allowed_extensions_text()}.",
        {"allowed_extensions": sorted({e for lim in LIMITS.values() for e in lim.extensions})},
    )


def _sniff_mime(modality: Modality, data: bytes) -> str | None:
    if modality == "text":
        try:
            data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return None
        return None if b"\x00" in data else "text/plain"
    if modality == "pdf":
        return "application/pdf" if data.lstrip()[:5] == b"%PDF-" else None
    guess = filetype.guess(data)
    if guess is None:
        return None
    mime: str = guess.mime
    return MIME_ALIASES.get(mime, mime)


def detect(filename: str, data: bytes) -> Detected:
    if not data:
        raise EmptyFileError(f"'{filename}' is empty.")
    modality = modality_from_filename(filename)
    mime = _sniff_mime(modality, data)
    expected = MIME_FOR_EXTENSION[PurePosixPath(filename.lower()).suffix]
    if mime is None or mime != expected or mime not in LIMITS[modality].mime_types:
        raise ContentMismatchError(
            f"The contents of '{filename}' do not match its file type. "
            "The file may be corrupt or renamed from another format."
        )
    return Detected(modality=modality, mime_type=mime, extension=EXTENSION_FOR_MIME[mime])
