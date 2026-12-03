from __future__ import annotations

from app.limits import ALLOWED_VIDEO_CODECS, LIMITS, MAX_FILES_PER_MODALITY, MB, public_view


def test_size_limits() -> None:
    assert LIMITS["text"].max_bytes == 1 * MB
    assert LIMITS["pdf"].max_bytes == 10 * MB
    assert LIMITS["image"].max_bytes == 5 * MB
    assert LIMITS["audio"].max_bytes == 10 * MB
    assert LIMITS["video"].max_bytes == 20 * MB


def test_duration_and_page_limits() -> None:
    assert LIMITS["pdf"].max_pages == 50
    assert LIMITS["audio"].max_duration_seconds == 60
    assert LIMITS["video"].max_duration_seconds == 30
    assert LIMITS["text"].max_pages is None and LIMITS["image"].max_duration_seconds is None


def test_counts_and_types() -> None:
    assert MAX_FILES_PER_MODALITY == 20
    assert set(LIMITS) == {"text", "pdf", "image", "audio", "video"}
    assert LIMITS["image"].extensions == (".png", ".jpg", ".jpeg", ".webp")
    assert LIMITS["audio"].extensions == (".mp3", ".wav")
    assert LIMITS["video"].extensions == (".mp4",)
    assert ALLOWED_VIDEO_CODECS == {"h264", "hevc", "av1", "vp9"}


def test_public_view_shape() -> None:
    view = public_view()
    assert view["video"]["max_duration_seconds"] == 30
    assert view["image"]["max_size_bytes"] == 5 * MB
