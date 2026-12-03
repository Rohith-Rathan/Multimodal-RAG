from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.repositories.models import ChunkDoc, FileDoc
from tests import fixture_factory as ff
from tests.fakes import FakeAnthropicClient, FakeGenaiClient, unit_vector
from tests.integration.conftest import Env

Q = unit_vector("file-query")


def seed(env: Env, fid: str, name: str, modality: str, text: str | None = None) -> None:
    exp = env.now + timedelta(days=5)
    env.files.insert(
        FileDoc(fid, name, modality, "x/y", 1, env.now, exp, "ready", f"k/{fid}", f"https://b/{fid}")
    )
    env.chunks.bulk_upsert(fid, modality, [ChunkDoc(0, Q, text)], env.now, exp)


def prep(env: Env, **claude: Any) -> None:
    env.container.embedding._client = FakeGenaiClient(vector=Q)  # type: ignore[attr-defined]
    env.container.answer._client = FakeAnthropicClient(**claude)  # type: ignore[attr-defined]


def post(env: Env, url: str, name: str, data: bytes, **form: str) -> Any:
    return env.client.post(url, files={"file": (name, data, "application/octet-stream")}, data=form)


def snapshot(env: Env) -> tuple[int, int, list[Any]]:
    objs = env.s3.list_objects_v2(Bucket=env.settings.s3_bucket).get("Contents", [])
    return len(env.files.docs), len(env.chunks.docs), objs


def test_image_query_returns_similar_images_and_stores_nothing(env: Env) -> None:
    prep(env)
    seed(env, "i1", "cat1.png", "image")
    seed(env, "i2", "cat2.png", "image")
    before = snapshot(env)
    r = post(env, "/api/search/file", "query.png", ff.image_bytes("PNG"))
    assert r.status_code == 200
    body = r.json()
    assert {x["file_id"] for x in body["results"]} == {"i1", "i2"} and body["notice"] is None
    assert snapshot(env) == before  # library, vectors and S3 unchanged
    listed = env.client.get("/api/files").json()["groups"]["image"]
    assert sorted(x["file_id"] for x in listed) == ["i1", "i2"]  # the query file was not added


def test_cross_modal_image_to_video_and_audio(env: Env) -> None:
    prep(env)
    seed(env, "v1", "clip.mp4", "video")
    seed(env, "a1", "meow.mp3", "audio")
    body = post(env, "/api/search/file", "q.png", ff.image_bytes("PNG")).json()
    assert {x["modality"] for x in body["results"]} == {"video", "audio"}


def test_cross_modal_disabled_restricts_and_says_so(env: Env) -> None:
    prep(env)
    env.settings.cross_modal_enabled = False
    seed(env, "i1", "cat.png", "image")
    seed(env, "v1", "clip.mp4", "video")
    body = post(env, "/api/search/file", "q.png", ff.image_bytes("PNG")).json()
    assert [x["file_id"] for x in body["results"]] == ["i1"]
    assert "same type" in body["notice"]
    env.settings.cross_modal_enabled = True
    body = post(env, "/api/search/file", "q.png", ff.image_bytes("PNG")).json()
    assert {x["file_id"] for x in body["results"]} == {"i1", "v1"}


def test_rejections_use_upload_error_codes(env: Env) -> None:
    prep(env)
    for name, data, status, code in [
        ("big.png", ff.oversized_png_bytes(), 413, "FILE_TOO_LARGE"),
        ("x.gif", b"GIF89a", 400, "UNSUPPORTED_TYPE"),
        ("long.wav", ff.wav_bytes(90), 422, "DURATION_EXCEEDED"),
        ("bad.png", ff.truncated_png_bytes(), 422, "CORRUPT_FILE"),
    ]:
        for url in ("/api/search/file", "/api/chat/file"):
            r = post(env, url, name, data)
            assert r.status_code == status and r.json()["error"]["code"] == code, (url, name, r.text)
    assert env.gemini.calls == []


def test_file_only_chat_skips_claude(env: Env) -> None:
    prep(env)
    seed(env, "t1", "cats.txt", "text", "Cats nap.")
    seed(env, "i1", "cat.png", "image")
    body = post(env, "/api/chat/file", "q.png", ff.image_bytes("PNG")).json()
    assert body["answer"] is None and env.container.answer._client.calls == []  # type: ignore[attr-defined]
    assert len(body["text_results"]) == 1 and len(body["media_results"]) == 1


def test_file_plus_message_calls_claude(env: Env) -> None:
    prep(env, text="Cats nap [cats.txt].")
    seed(env, "t1", "cats.txt", "text", "Cats nap.")
    body = post(env, "/api/chat/file", "q.png", ff.image_bytes("PNG"), message="What do these do?").json()
    assert body["answer"] == "Cats nap [cats.txt]."
    assert len(env.container.answer._client.calls) == 1  # type: ignore[attr-defined]
    r = post(env, "/api/chat/file", "q.png", ff.image_bytes("PNG"), message="x" * 1001)
    assert r.status_code == 400 and r.json()["error"]["code"] == "QUERY_TOO_LONG"


def test_text_file_query_and_no_match(env: Env) -> None:
    prep(env)
    seed(env, "t1", "cats.txt", "text", "Cats nap.")
    body = post(env, "/api/search/file", "q.txt", ff.txt_bytes(100)).json()
    assert [x["file_id"] for x in body["results"]] == ["t1"] and body["results"][0]["excerpt"]
    env.container.embedding._client = FakeGenaiClient(vector=unit_vector("nothing alike"))  # type: ignore[attr-defined]
    body = post(env, "/api/search/file", "q.png", ff.image_bytes("PNG")).json()
    assert body["results"] == [] and body["notice"]
