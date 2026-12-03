"""Writes the sample files the Playwright tests upload. Usage: python scripts/make_e2e_fixtures.py <dir>"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import fixture_factory as ff  # noqa: E402

CAT = (200, 120, 40)
OTHER = (30, 60, 200)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    files: dict[str, bytes] = {
        "cat.txt": b"Cats are small domestic felines. A cat sleeps most of the day and purrs when content.\n",
        "other.txt": b"Corporate tax filings are due quarterly and accountants reconcile the ledgers.\n",
        "cat.png": ff.image_bytes("PNG", color=CAT),
        "cat-query.png": ff.image_bytes("PNG", size=(80, 80), color=CAT),
        "other.png": ff.image_bytes("PNG", color=OTHER),
        "tone.wav": ff.wav_bytes(3),
        "clip.mp4": ff.mp4_bytes(3),
        "pages50.pdf": ff.pdf_bytes(50, 5),
        "pages51.pdf": ff.pdf_bytes(51, 5),
        "ok.pdf": ff.pdf_bytes(2, 40),
        "long.wav": ff.wav_bytes(61),
        "long.mp4": ff.mp4_bytes(31),
        "big.png": ff.oversized_png_bytes(),
        "notes.gif": b"GIF89a\x01\x00\x01\x00\x00\x00\x00;",
    }
    for name, data in files.items():
        (out / name).write_bytes(data)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
