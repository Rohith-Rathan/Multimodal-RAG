from __future__ import annotations

import io

import pytest
from PIL import Image

from app.errors import CorruptFileError, DurationExceededError, UnsupportedCodecError
from app.processing.image import to_embedding_bytes
from app.validation.inspect import audio_duration, image_check, video_info
from tests import fixture_factory as ff


def test_image_check_accepts_valid_and_rejects_corrupt() -> None:
    for fmt in ("PNG", "JPEG", "WEBP"):
        image_check(ff.image_bytes(fmt))  # type: ignore[arg-type]
    with pytest.raises(CorruptFileError):
        image_check(ff.truncated_png_bytes())


def test_webp_converted_to_png_and_others_untouched() -> None:
    webp = ff.image_bytes("WEBP")
    data, mime = to_embedding_bytes(webp, "image/webp")
    assert mime == "image/png" and Image.open(io.BytesIO(data)).format == "PNG"
    png = ff.image_bytes("PNG")
    assert to_embedding_bytes(png, "image/png") == (png, "image/png")
    jpg = ff.image_bytes("JPEG")
    assert to_embedding_bytes(jpg, "image/jpeg") == (jpg, "image/jpeg")


def test_audio_duration_boundaries() -> None:
    assert audio_duration(ff.wav_bytes(60.0)) == pytest.approx(60.0, abs=0.01)
    with pytest.raises(DurationExceededError) as err:
        audio_duration(ff.wav_bytes(60.5))
    assert err.value.details["max_duration_seconds"] == 60
    with pytest.raises(DurationExceededError):
        audio_duration(ff.wav_bytes(90))


def test_audio_mp3_duration_read() -> None:
    assert 1.5 < audio_duration(ff.mp3_bytes(2.0)) < 2.6


def test_corrupt_audio() -> None:
    with pytest.raises(CorruptFileError):
        audio_duration(b"RIFF....not a wav at all")


def test_video_duration_boundaries_and_codec() -> None:
    seconds, codec = video_info(ff.mp4_bytes(30.0))
    assert codec == "h264" and seconds == pytest.approx(30.0, abs=0.3)
    with pytest.raises(DurationExceededError):
        video_info(ff.mp4_bytes(31.0))
    with pytest.raises(DurationExceededError):
        video_info(ff.mp4_bytes(40.0))


def test_disallowed_codec_names_the_codec() -> None:
    with pytest.raises(UnsupportedCodecError) as err:
        video_info(ff.mp4_bytes(2.0, codec="mpeg4"))
    assert "mpeg4" in err.value.message and err.value.details == {"codec": "mpeg4"}


def test_corrupt_video() -> None:
    with pytest.raises(CorruptFileError):
        video_info(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 50)
