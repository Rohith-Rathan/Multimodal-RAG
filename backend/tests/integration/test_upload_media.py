from __future__ import annotations

from typing import Any

import pytest

from app.limits import MB
from tests import fixture_factory as ff
from tests.integration.conftest import Env


def _post(env: Env, name: str, data: bytes) -> Any:
    return env.client.post("/api/files", files={"file": (name, data, "application/octet-stream")})


# ---- images ----------------------------------------------------------------
@pytest.mark.parametrize(
    ("name", "fmt", "mime", "ext"),
    [
        ("cat.png", "PNG", "image/png", "png"),
        ("cat.jpg", "JPEG", "image/jpeg", "jpg"),
        ("cat.webp", "WEBP", "image/webp", "webp"),
    ],
)
def test_image_formats_ready(env: Env, name: str, fmt: str, mime: str, ext: str) -> None:
    r = _post(env, name, ff.image_bytes(fmt))  # type: ignore[arg-type]
    assert r.status_code == 201
    body = r.json()
    assert body["modality"] == "image" and body["chunk_count"] == 1 and body["mime_type"] == mime
    chunk = next(iter(env.chunks.docs.values()))
    assert chunk["text"] is None and chunk["chunk_index"] == 0 and len(chunk["embedding"]) == 768
    # embedding input: raw media part, WebP converted to PNG; stored original keeps its own type
    sent = env.gemini.calls[0]["contents"]
    assert sent.inline_data.mime_type == ("image/png" if fmt == "WEBP" else mime)
    obj = env.s3.get_object(Bucket=env.settings.s3_bucket, Key=f"rag-demo/tester/{body['file_id']}.{ext}")
    assert obj["ContentType"] == mime


def test_image_over_5mb_and_corrupt_rejected(env: Env) -> None:
    r = _post(env, "big.png", ff.oversized_png_bytes())
    assert r.status_code == 413 and "5 MB" in r.json()["error"]["message"]
    r = _post(env, "broken.png", ff.truncated_png_bytes())
    assert r.status_code == 422 and r.json()["error"]["code"] == "CORRUPT_FILE"
    assert env.gemini.calls == [] and env.files.docs == {}


# ---- audio -----------------------------------------------------------------
@pytest.mark.parametrize(
    ("name", "data", "mime"),
    [("a.wav", ff.wav_bytes(3), "audio/wav"), ("a.mp3", ff.mp3_bytes(3), "audio/mpeg")],
)
def test_audio_ready(env: Env, name: str, data: bytes, mime: str) -> None:
    r = _post(env, name, data)
    assert r.status_code == 201
    body = r.json()
    assert body["modality"] == "audio" and body["chunk_count"] == 1 and 2 < body["duration_seconds"] < 4
    assert env.gemini.calls[0]["contents"].inline_data.mime_type == mime


def test_audio_too_long_rejected_before_embedding(env: Env) -> None:
    r = _post(env, "long.wav", ff.wav_bytes(90))
    assert r.status_code == 422 and r.json()["error"]["code"] == "DURATION_EXCEEDED"
    assert env.gemini.calls == [] and env.files.docs == {}


def test_audio_over_10mb_rejected(env: Env) -> None:
    r = _post(env, "huge.wav", b"RIFF" + b"\x00" * (10 * MB + 10))
    assert r.status_code == 413


# ---- video -----------------------------------------------------------------
def test_video_ready(env: Env) -> None:
    r = _post(env, "clip.mp4", ff.mp4_bytes(3))
    assert r.status_code == 201
    body = r.json()
    assert body["modality"] == "video" and body["chunk_count"] == 1 and 2 < body["duration_seconds"] < 4
    assert env.gemini.calls[0]["contents"].inline_data.mime_type == "video/mp4"
    assert (
        env.s3.get_object(Bucket=env.settings.s3_bucket, Key=f"rag-demo/tester/{body['file_id']}.mp4")[
            "ContentType"
        ]
        == "video/mp4"
    )


def test_video_rejections(env: Env) -> None:
    assert _post(env, "long.mp4", ff.mp4_bytes(40)).json()["error"]["code"] == "DURATION_EXCEEDED"
    assert (
        _post(env, "old.mp4", ff.mp4_bytes(2, codec="mpeg4")).json()["error"]["code"] == "UNSUPPORTED_CODEC"
    )
    assert _post(env, "big.mp4", b"x" * (21 * MB)).status_code == 413
    assert env.gemini.calls == [] and env.files.docs == {}


# ---- all five modalities ------------------------------------------------------
def test_one_file_of_each_modality_and_count_cap_is_per_type(env: Env) -> None:
    uploads = [
        ("n.txt", ff.txt_bytes(600)),
        ("d.pdf", ff.pdf_bytes(2, 300)),
        ("i.png", ff.image_bytes("PNG")),
        ("a.wav", ff.wav_bytes(2)),
        ("v.mp4", ff.mp4_bytes(2)),
    ]
    ids = {}
    for name, data in uploads:
        r = _post(env, name, data)
        assert r.status_code == 201, (name, r.text)
        ids[r.json()["modality"]] = r.json()
    assert set(ids) == {"text", "pdf", "image", "audio", "video"}
    for body in ids.values():
        assert (
            body["status"] == "ready"
            and env.chunks.count_by_file(body["file_id"]) == body["chunk_count"] >= 1
        )
        key = f"rag-demo/tester/{body['file_id']}.{ {'text': 'txt', 'pdf': 'pdf', 'image': 'png', 'audio': 'wav', 'video': 'mp4'}[body['modality']] }"
        assert env.s3.head_object(Bucket=env.settings.s3_bucket, Key=key)["ContentType"]
    groups = env.client.get("/api/files").json()["groups"]
    assert all(len(groups[m]) == 1 for m in ids)  # each original exactly once
    # fill one type to the cap; the others are unaffected
    for i in range(19):
        assert _post(env, f"more{i}.png", ff.image_bytes("PNG")).status_code == 201
    assert _post(env, "over.png", ff.image_bytes("PNG")).status_code == 409
    assert _post(env, "second.wav", ff.wav_bytes(2)).status_code == 201
