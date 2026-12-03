from __future__ import annotations

from tests import fixture_factory as ff
from tests.integration.conftest import Env


def _post(env: Env, name: str, data: bytes):  # type: ignore[no-untyped-def]
    return env.client.post("/api/files", files={"file": (name, data, "application/pdf")})


def test_pdf_end_to_end(env: Env) -> None:
    r = _post(env, "report.pdf", ff.pdf_bytes(3, 400))  # 1200 words over 3 pages
    assert r.status_code == 201
    body = r.json()
    assert body["modality"] == "pdf" and body["page_count"] == 3 and body["chunk_count"] >= 2
    assert env.chunks.count_by_file(body["file_id"]) == body["chunk_count"]
    listing = env.client.get("/api/files").json()["groups"]["pdf"]
    assert len(listing) == 1  # one sidebar entry despite several chunks
    obj = env.s3.get_object(Bucket=env.settings.s3_bucket, Key=f"rag-demo/tester/{body['file_id']}.pdf")
    assert obj["ContentType"] == "application/pdf"


def test_over_50_pages_rejected_before_any_embedding(env: Env) -> None:
    r = _post(env, "big.pdf", ff.pdf_bytes(51, 5))
    assert r.status_code == 422 and r.json()["error"]["code"] == "PAGE_COUNT_EXCEEDED"
    assert env.gemini.calls == [] and env.files.docs == {}


def test_exactly_50_pages_accepted(env: Env) -> None:
    assert _post(env, "fifty.pdf", ff.pdf_bytes(50, 5)).status_code == 201


def test_image_only_pdf_rejected(env: Env) -> None:
    r = _post(env, "scan.pdf", ff.image_only_pdf_bytes())
    assert r.status_code == 422 and r.json()["error"]["code"] == "NO_EXTRACTABLE_TEXT"


def test_encrypted_pdf_rejected(env: Env) -> None:
    r = _post(env, "locked.pdf", ff.encrypted_pdf_bytes())
    assert r.status_code == 422 and r.json()["error"]["code"] == "CORRUPT_FILE"


def test_failure_at_third_chunk_leaves_no_chunks(env: Env) -> None:
    from tests.fakes import ApiLikeError

    env.gemini._failures = [ApiLikeError(400)]
    r = _post(env, "report.pdf", ff.pdf_bytes(3, 400))
    assert r.status_code == 502
    assert env.chunks.docs == {} and env.files.list_ready(env.now) == []
