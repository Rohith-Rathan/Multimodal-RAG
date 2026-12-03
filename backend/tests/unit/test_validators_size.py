from __future__ import annotations

import io

import pytest

from app.errors import FileTooLargeError
from app.limits import LIMITS, MB
from app.validation.validators import check_size, format_mb, read_capped

CASES = [("text", 1), ("pdf", 10), ("image", 5), ("audio", 10), ("video", 20)]


@pytest.mark.parametrize(("modality", "mb"), CASES)
def test_exact_limit_accepted_and_one_over_rejected(modality: str, mb: int) -> None:
    check_size(modality, mb * MB)  # type: ignore[arg-type]
    assert len(read_capped(io.BytesIO(b"x" * (mb * MB)), modality)) == mb * MB  # type: ignore[arg-type]
    with pytest.raises(FileTooLargeError):
        check_size(modality, mb * MB + 1)  # type: ignore[arg-type]
    with pytest.raises(FileTooLargeError):
        read_capped(io.BytesIO(b"x" * (mb * MB + 1)), modality)  # type: ignore[arg-type]


def test_message_names_limit_and_actual_size() -> None:
    with pytest.raises(FileTooLargeError) as err:
        check_size("image", int(6.2 * MB))
    assert err.value.message == "Image files must be 5 MB or smaller (this file is 6.2 MB)."
    assert err.value.details["max_bytes"] == LIMITS["image"].max_bytes


def test_streaming_read_stops_early() -> None:
    class Endless(io.RawIOBase):
        def __init__(self) -> None:
            self.served = 0

        def read(self, n: int = -1) -> bytes:
            self.served += n
            return b"x" * n

    stream = Endless()
    with pytest.raises(FileTooLargeError):
        read_capped(stream, "text")  # type: ignore[arg-type]
    assert stream.served <= 1 * MB + 64 * 1024  # never reads far past the limit


def test_format_mb() -> None:
    assert format_mb(5 * MB) == "5 MB" and format_mb(int(1.5 * MB)) == "1.5 MB"
