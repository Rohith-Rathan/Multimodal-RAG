"""Which file types does a natural-language question ask for?

"Show me cat images" or "any audio about rain?" name a file type; the search should then be limited to
it instead of returning every type. This is plain keyword matching (no model call, so it is free,
instant and predictable). A question that names no type searches everything, as before.
"""

from __future__ import annotations

import re

# keyword (whole word, case-insensitive) -> the stored modalities it stands for
_KEYWORDS: dict[str, tuple[str, ...]] = {
    # images
    "image": ("image",),
    "images": ("image",),
    "photo": ("image",),
    "photos": ("image",),
    "photograph": ("image",),
    "photographs": ("image",),
    "picture": ("image",),
    "pictures": ("image",),
    "pic": ("image",),
    "pics": ("image",),
    "png": ("image",),
    "jpg": ("image",),
    "jpeg": ("image",),
    "webp": ("image",),
    # audio
    "audio": ("audio",),
    "audios": ("audio",),
    "sound": ("audio",),
    "sounds": ("audio",),
    "song": ("audio",),
    "songs": ("audio",),
    "music": ("audio",),
    "recording": ("audio",),
    "recordings": ("audio",),
    "voice": ("audio",),
    "mp3": ("audio",),
    "wav": ("audio",),
    # video
    "video": ("video",),
    "videos": ("video",),
    "clip": ("video",),
    "clips": ("video",),
    "movie": ("video",),
    "movies": ("video",),
    "footage": ("video",),
    "mp4": ("video",),
    # written content
    "pdf": ("pdf",),
    "pdfs": ("pdf",),
    "txt": ("text",),
    "text": ("text", "pdf"),
    "texts": ("text", "pdf"),
    "document": ("text", "pdf"),
    "documents": ("text", "pdf"),
    "doc": ("text", "pdf"),
    "docs": ("text", "pdf"),
    "article": ("text", "pdf"),
    "articles": ("text", "pdf"),
}
_WORD = re.compile(r"[a-z0-9]+")
TEXT_TYPES = ("text", "pdf")


def requested_modalities(question: str) -> tuple[str, ...] | None:
    """The stored modalities the question asks for, or None when it does not name any file type."""
    found: list[str] = []
    for word in _WORD.findall(question.lower()):
        for modality in _KEYWORDS.get(word, ()):
            if modality not in found:
                found.append(modality)
    return tuple(found) or None


def wants_text(modalities: tuple[str, ...] | None) -> bool:
    """Whether written content is part of what was asked for (always true when no type was named)."""
    return modalities is None or any(m in TEXT_TYPES for m in modalities)
