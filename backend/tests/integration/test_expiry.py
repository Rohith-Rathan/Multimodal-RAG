from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.repositories.indexes import STANDARD_INDEXES
from tests import fixture_factory as ff
from tests.fakes import FakeGenaiClient, unit_vector
from tests.integration.conftest import Env


def upload(env: Env, name: str = "cat.txt") -> dict[str, Any]:
    r = env.client.post("/api/files", files={"file": (name, ff.txt_bytes(100), "text/plain")})
    assert r.status_code == 201
    return r.json()


def test_expiry_is_upload_time_plus_ttl_on_files_and_chunks(env: Env) -> None:
    body = upload(env)
    expected = env.now + timedelta(days=env.settings.file_ttl_days)
    assert env.settings.file_ttl_days == 7
    assert env.files.docs[body["file_id"]].expires_at == expected
    assert all(c["expires_at"] == expected for c in env.chunks.docs.values())
    assert env.files.docs[body["file_id"]].uploaded_at == env.now


def test_custom_ttl_is_honoured(env: Env) -> None:
    env.settings.file_ttl_days = 2
    body = upload(env)
    assert env.files.docs[body["file_id"]].expires_at == env.now + timedelta(days=2)


def test_expired_records_vanish_from_list_details_and_search_before_physical_deletion(env: Env) -> None:
    body = upload(env)
    env.container.embedding._client = FakeGenaiClient(  # type: ignore[attr-defined]
        vector=next(iter(env.chunks.docs.values()))["embedding"]
    )
    fid = body["file_id"]
    assert env.client.get("/api/files").json()["groups"]["text"][0]["file_id"] == fid
    assert env.client.get(f"/api/files/{fid}").status_code == 200
    assert len(env.client.post("/api/search", json={"query": "cats"}).json()["results"]) == 1

    env.now += timedelta(days=7, seconds=1)  # TTL monitor has not run yet: the rows still exist
    assert fid in env.files.docs and env.chunks.docs
    assert env.client.get("/api/files").json()["groups"]["text"] == []
    r = env.client.get(f"/api/files/{fid}")
    assert r.status_code == 404 and r.json()["error"]["code"] == "FILE_NOT_FOUND"
    assert env.client.post("/api/search", json={"query": "cats"}).json()["results"] == []
    assert env.client.post("/api/chat", json={"message": "cats"}).json()["text_results"] == []


def test_expired_files_do_not_count_toward_the_cap(env: Env) -> None:
    for i in range(20):
        upload(env, f"n{i}.txt")
    assert (
        env.client.post("/api/files", files={"file": ("x.txt", ff.txt_bytes(50), "text/plain")}).status_code
        == 409
    )
    env.now += timedelta(days=8)
    assert (
        env.client.post("/api/files", files={"file": ("y.txt", ff.txt_bytes(50), "text/plain")}).status_code
        == 201
    )


def test_ttl_indexes_are_defined_on_expires_at_with_zero_delay() -> None:
    for collection in ("files", "chunks"):
        ttl = [(k, o) for c, k, o in STANDARD_INDEXES if c == collection and o.get("expireAfterSeconds") == 0]
        assert len(ttl) == 1 and ttl[0][0] == [("expires_at", 1)]


def test_unit_vector_helper_is_deterministic() -> None:
    assert unit_vector("a") == unit_vector("a")
