from __future__ import annotations

from datetime import timedelta

from app.repositories.models import FileDoc
from tests import fixture_factory as ff
from tests.integration.conftest import Env
from tests.stubs import StubPipeline


def _add(env: Env, fid: str, modality: str = "text", status: str = "ready", ttl: int = 7) -> None:
    env.files.insert(
        FileDoc(
            fid,
            f"{fid}.txt",
            modality,
            "text/plain",
            1,
            env.now,
            env.now + timedelta(days=ttl),
            status=status,
            s3_url=f"https://x/{fid}",
            chunk_count=1,
        )
    )


def test_many_chunks_one_listing_entry(env: Env) -> None:
    env.container.pipelines["text"] = StubPipeline("text", chunks=12)
    r = env.client.post("/api/files", files={"file": ("big.txt", ff.txt_bytes(50), "text/plain")})
    assert r.status_code == 201 and r.json()["chunk_count"] == 12
    listing = env.client.get("/api/files").json()
    assert [f["filename"] for f in listing["groups"]["text"]] == ["big.txt"]
    assert env.chunks.count_by_file(r.json()["file_id"]) == 12


def test_grouped_by_modality_and_excludes_non_ready(env: Env) -> None:
    _add(env, "a")
    _add(env, "b", "image")
    _add(env, "p", status="processing")
    _add(env, "f", status="failed")
    _add(env, "old", ttl=-1)
    groups = env.client.get("/api/files").json()["groups"]
    assert [f["file_id"] for f in groups["text"]] == ["a"]
    assert [f["file_id"] for f in groups["image"]] == ["b"]
    assert groups["audio"] == [] and groups["video"] == [] and groups["pdf"] == []


def test_modality_filter_and_limits(env: Env) -> None:
    _add(env, "a")
    _add(env, "b", "image")
    body = env.client.get("/api/files", params={"modality": "image"}).json()
    assert list(body["groups"]) == ["image"]
    assert body["limits"]["video"]["max_duration_seconds"] == 30


def test_details_and_404(env: Env) -> None:
    _add(env, "a")
    _add(env, "old", ttl=-1)
    assert env.client.get("/api/files/a").json()["file_id"] == "a"
    for missing in ("nope", "old"):
        r = env.client.get(f"/api/files/{missing}")
        assert r.status_code == 404 and r.json()["error"]["code"] == "FILE_NOT_FOUND"


def test_database_outage_is_503_envelope(env: Env) -> None:
    from app.errors import DatabaseFailedError

    def boom(*a, **k):  # type: ignore[no-untyped-def]
        raise DatabaseFailedError("db down")

    env.files.list_ready = boom  # type: ignore[method-assign]
    r = env.client.get("/api/files")
    assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_FAILED"
