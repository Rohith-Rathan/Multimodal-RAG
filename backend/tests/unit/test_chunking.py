from __future__ import annotations

import pytest

from app.processing.chunking import chunk_words


def _words(n: int) -> str:
    return " ".join(f"w{i}" for i in range(n))


def test_1200_words_three_chunks_with_50_overlap() -> None:
    chunks = chunk_words(_words(1200))
    assert [len(c.split()) for c in chunks] == [500, 500, 300]
    for a, b in zip(chunks, chunks[1:], strict=False):
        assert a.split()[-50:] == b.split()[:50]


def test_exactly_one_chunk_at_500_words() -> None:
    assert len(chunk_words(_words(500))) == 1


def test_501_words_makes_a_second_overlapping_chunk() -> None:
    chunks = chunk_words(_words(501))
    assert len(chunks) == 2 and len(chunks[1].split()) == 51


def test_short_text_is_one_chunk() -> None:
    assert chunk_words("just a few words") == ["just a few words"]


@pytest.mark.parametrize("text", ["", "   \n\t  "])
def test_empty_or_whitespace_gives_no_chunks(text: str) -> None:
    assert chunk_words(text) == []


def test_all_words_covered_and_none_lost() -> None:
    words = _words(1234).split()
    seen: set[str] = set()
    for c in chunk_words(" ".join(words)):
        seen.update(c.split())
    assert seen == set(words)


def test_very_long_single_token() -> None:
    assert chunk_words("x" * 100_000) == ["x" * 100_000]


def test_invalid_sizes() -> None:
    with pytest.raises(ValueError):
        chunk_words("a b c", size=10, overlap=10)
