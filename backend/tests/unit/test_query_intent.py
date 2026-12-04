from __future__ import annotations

import pytest

from app.services.query_intent import requested_modalities, wants_text


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Show me cats", None),
        ("what do cats eat?", None),
        ("cat images", ("image",)),
        ("PHOTOS of cats", ("image",)),
        ("a .jpg of a cat", ("image",)),
        ("cat audio", ("audio",)),
        ("songs about rain", ("audio",)),
        ("cat videos", ("video",)),
        ("a movie clip", ("video",)),
        ("cat pdf", ("pdf",)),
        ("cat txt", ("text",)),
        ("cat documents", ("text", "pdf")),
        ("images and videos of cats", ("image", "video")),
        ("images, images, images", ("image",)),
        # whole words only: "imaged", "videotape", "context" must not trigger anything
        ("an imaged scan", None),
        ("videotape", None),
        ("context", None),
    ],
)
def test_requested_modalities(question: str, expected: tuple[str, ...] | None) -> None:
    assert requested_modalities(question) == expected


def test_wants_text() -> None:
    assert wants_text(None)
    assert wants_text(("text", "pdf"))
    assert wants_text(("image", "pdf"))
    assert not wants_text(("image",))
    assert not wants_text(("audio", "video"))
