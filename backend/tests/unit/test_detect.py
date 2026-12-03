from __future__ import annotations

import pytest

from app.errors import ContentMismatchError, EmptyFileError, UnsupportedTypeError
from app.validation.detect import detect, modality_from_filename, sanitize_filename
from tests import fixture_factory as ff


@pytest.mark.parametrize(
    ("filename", "data", "modality", "mime", "ext"),
    [
        ("notes.txt", ff.txt_bytes(), "text", "text/plain", "txt"),
        ("doc.pdf", ff.pdf_bytes(2), "pdf", "application/pdf", "pdf"),
        ("cat.png", ff.image_bytes("PNG"), "image", "image/png", "png"),
        ("cat.jpg", ff.image_bytes("JPEG"), "image", "image/jpeg", "jpg"),
        ("CAT.JPEG", ff.image_bytes("JPEG"), "image", "image/jpeg", "jpg"),
        ("cat.webp", ff.image_bytes("WEBP"), "image", "image/webp", "webp"),
        ("sound.wav", ff.wav_bytes(1), "audio", "audio/wav", "wav"),
        ("sound.MP3", ff.mp3_bytes(1), "audio", "audio/mpeg", "mp3"),
        ("clip.mp4", ff.mp4_bytes(1), "video", "video/mp4", "mp4"),
    ],
)
def test_valid_files(filename: str, data: bytes, modality: str, mime: str, ext: str) -> None:
    d = detect(filename, data)
    assert (d.modality, d.mime_type, d.extension) == (modality, mime, ext)


def test_empty_file() -> None:
    with pytest.raises(EmptyFileError):
        detect("a.txt", b"")


@pytest.mark.parametrize("name", ["virus.exe", "page.html", "image.svg", "noext", "archive.zip", "photo.gif"])
def test_unsupported_extension(name: str) -> None:
    with pytest.raises(UnsupportedTypeError) as err:
        detect(name, b"data")
    assert ".png" in err.value.message


@pytest.mark.parametrize(
    ("filename", "data"),
    [
        ("fake.png", ff.executable_disguised_as_image()),
        ("photo.png", ff.image_bytes("JPEG")),
        ("pic.jpg", ff.image_bytes("PNG")),
        ("song.mp3", ff.wav_bytes(1)),
        ("song.wav", ff.mp3_bytes(1)),
        ("clip.mp4", ff.image_bytes("PNG")),
        ("notes.txt", ff.image_bytes("PNG")),
        ("notes.txt", b"text with a \x00 null byte"),
        ("notes.txt", "caf\xe9 in latin-1".encode("latin-1")),
        ("doc.pdf", b"not really a pdf"),
        ("doc.pdf", ff.txt_bytes()),
    ],
)
def test_content_mismatch(filename: str, data: bytes) -> None:
    with pytest.raises(ContentMismatchError):
        detect(filename, data)


def test_bom_text_accepted() -> None:
    assert detect("a.txt", b"\xef\xbb\xbfhello").modality == "text"


def test_modality_from_filename() -> None:
    assert modality_from_filename("A.WEBP") == "image"
    assert modality_from_filename("weird.name.mp4") == "video"


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\x\\cat.png", "cat.png"),
        ("cat\x00.png", "cat.png"),
        ("", "unnamed"),
        ("...", "unnamed"),
        ("a" * 300 + ".png", ("a" * 300 + ".png")[:200]),
    ],
)
def test_sanitize_filename(raw: str, clean: str) -> None:
    assert sanitize_filename(raw) == clean
