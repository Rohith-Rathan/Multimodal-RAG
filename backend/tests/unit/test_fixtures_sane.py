from __future__ import annotations

import io

import av
import mutagen
from PIL import Image
from pypdf import PdfReader

from tests import fixture_factory as ff


def test_txt_and_pdf() -> None:
    assert len(ff.txt_bytes(120).decode().split()) == 120
    reader = PdfReader(io.BytesIO(ff.pdf_bytes(3)))
    assert len(reader.pages) == 3
    assert "page2word0" in (reader.pages[1].extract_text() or "")
    assert len(PdfReader(io.BytesIO(ff.pdf_bytes(51))).pages) == 51
    assert PdfReader(io.BytesIO(ff.encrypted_pdf_bytes())).is_encrypted
    text = "".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(ff.image_only_pdf_bytes())).pages)
    assert text.strip() == ""


def test_images() -> None:
    for fmt in ("PNG", "JPEG", "WEBP"):
        assert Image.open(io.BytesIO(ff.image_bytes(fmt))).format == fmt  # type: ignore[arg-type]
    assert len(ff.oversized_png_bytes()) > 5 * 1024 * 1024
    assert ff.executable_disguised_as_image().startswith(b"MZ")


def test_audio_duration() -> None:
    wav = mutagen.File(io.BytesIO(ff.wav_bytes(2.0)))
    assert wav is not None and abs(wav.info.length - 2.0) < 0.05
    mp3 = mutagen.File(io.BytesIO(ff.mp3_bytes(2.0)))
    assert mp3 is not None and 1.5 < mp3.info.length < 2.6


def test_video_duration_and_codec() -> None:
    with av.open(io.BytesIO(ff.mp4_bytes(2.0))) as c:
        assert c.streams.video[0].codec_context.name == "h264"
        assert 1.5 < float(c.duration / av.time_base) < 2.6
    with av.open(io.BytesIO(ff.mp4_bytes(2.0, codec="mpeg4"))) as c:
        assert c.streams.video[0].codec_context.name == "mpeg4"
