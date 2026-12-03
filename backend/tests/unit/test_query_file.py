from __future__ import annotations

import inspect
import io
from typing import Any

import pytest

import app.services.query_file as qf
from app.errors import (
    CorruptFileError,
    DurationExceededError,
    FileTooLargeError,
    PageCountExceededError,
    UnsupportedTypeError,
)
from app.limits import MB
from app.processing.registry import default_pipelines
from app.services.embedding import EmbeddingService
from tests import fixture_factory as ff
from tests.fakes import FakeGenaiClient


def make() -> tuple[qf.QueryFileService, FakeGenaiClient]:
    fake = FakeGenaiClient()
    return qf.QueryFileService(EmbeddingService(fake, sleep=lambda _s: None), default_pipelines()), fake


def run(name: str, data: bytes) -> tuple[qf.QueryVector, FakeGenaiClient]:
    svc, fake = make()
    return svc.embed_upload(name, io.BytesIO(data)), fake


def sent(fake: FakeGenaiClient) -> Any:
    assert len(fake.calls) == 1
    return fake.calls[0]["contents"]


def test_image_sent_raw_and_webp_converted() -> None:
    q, fake = run("a.png", ff.image_bytes("PNG"))
    assert q.modality == "image" and len(q.vector) == 768 and sent(fake).inline_data.mime_type == "image/png"
    _, fake = run("a.webp", ff.image_bytes("WEBP"))
    assert sent(fake).inline_data.mime_type == "image/png"


def test_audio_and_video_sent_raw() -> None:
    _, fake = run("a.wav", ff.wav_bytes(2))
    assert sent(fake).inline_data.mime_type == "audio/wav"
    _, fake = run("v.mp4", ff.mp4_bytes(2))
    assert sent(fake).inline_data.mime_type == "video/mp4"


def test_text_and_pdf_embed_only_first_chunk_as_document() -> None:
    q, fake = run("n.txt", ff.txt_bytes(1500))
    assert q.modality == "text" and sent(fake).startswith("title: n.txt | text: ")
    q, fake = run("d.pdf", ff.pdf_bytes(5, 400))  # many chunks, still one call
    assert q.modality == "pdf" and sent(fake).startswith("title: d.pdf | text: ")


def test_limits_enforced_like_uploads() -> None:
    cases: list[tuple[str, bytes, type[Exception]]] = [
        ("big.png", ff.oversized_png_bytes(), FileTooLargeError),
        ("bad.png", ff.truncated_png_bytes(), CorruptFileError),
        ("long.wav", ff.wav_bytes(90), DurationExceededError),
        ("long.mp4", ff.mp4_bytes(40), DurationExceededError),
        ("huge.pdf", ff.pdf_bytes(51, 5), PageCountExceededError),
        ("x.gif", b"GIF89a", UnsupportedTypeError),
        ("big.mp4", b"x" * (21 * MB), FileTooLargeError),
    ]
    for name, data, exc in cases:
        svc, fake = make()
        with pytest.raises(exc):
            svc.embed_upload(name, io.BytesIO(data))
        assert fake.calls == [], name


def test_service_has_no_storage_or_repository_dependency() -> None:
    imports = [line for line in inspect.getsource(qf).splitlines() if line.startswith(("import ", "from "))]
    for line in imports:
        for banned in ("storage", "repositories", "boto3", "pymongo"):
            assert banned not in line, line


def test_same_modality_group() -> None:
    assert qf.same_modality_group("pdf") == qf.same_modality_group("text") == ("text", "pdf")
    assert qf.same_modality_group("image") == ("image",)
