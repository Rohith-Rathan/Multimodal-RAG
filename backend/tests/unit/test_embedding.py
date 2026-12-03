from __future__ import annotations

import pytest

from app.errors import EmbeddingFailedError
from app.services.embedding import EmbeddingService
from tests.fakes import ApiLikeError, FakeGenaiClient, unit_vector


def _service(client: FakeGenaiClient) -> tuple[EmbeddingService, list[float]]:
    sleeps: list[float] = []
    return EmbeddingService(client, sleep=sleeps.append), sleeps  # type: ignore[return-value]


def test_text_document_prefix_and_dimensions() -> None:
    client = FakeGenaiClient()
    svc, _ = _service(client)
    vec = svc.embed_text_document("cats.txt", "hello world")
    assert len(vec) == 768
    call = client.calls[0]
    assert call["contents"] == "title: cats.txt | text: hello world"
    assert call["model"] == "gemini-embedding-2"
    assert call["config"].output_dimensionality == 768


def test_text_query_prefix() -> None:
    client = FakeGenaiClient()
    svc, _ = _service(client)
    svc.embed_text_query("Show me cats")
    assert client.calls[0]["contents"] == "task: search result | query: Show me cats"


def test_media_is_sent_raw_without_prefix() -> None:
    client = FakeGenaiClient()
    svc, _ = _service(client)
    svc.embed_media(b"\x89PNGdata", "image/png")
    part = client.calls[0]["contents"]
    assert part.inline_data.mime_type == "image/png"
    assert part.inline_data.data == b"\x89PNGdata"


def test_transient_errors_are_retried_with_backoff() -> None:
    client = FakeGenaiClient(failures=[ApiLikeError(503), TimeoutError()])
    svc, sleeps = _service(client)
    assert len(svc.embed_text_query("x")) == 768
    assert len(client.calls) == 3 and len(sleeps) == 2


def test_rate_limit_is_retried() -> None:
    client = FakeGenaiClient(failures=[ApiLikeError(429)])
    svc, _ = _service(client)
    svc.embed_text_query("x")
    assert len(client.calls) == 2


def test_client_error_is_not_retried() -> None:
    client = FakeGenaiClient(failures=[ApiLikeError(400)])
    svc, sleeps = _service(client)
    with pytest.raises(EmbeddingFailedError):
        svc.embed_text_query("x")
    assert len(client.calls) == 1 and sleeps == []


def test_gives_up_after_max_attempts() -> None:
    client = FakeGenaiClient(failures=[ApiLikeError(500)] * 5)
    svc, _ = _service(client)
    with pytest.raises(EmbeddingFailedError):
        svc.embed_text_query("x")
    assert len(client.calls) == 3


@pytest.mark.parametrize("bad", [unit_vector("a", 767), unit_vector("a", 3072), [], [float("nan")] * 768])
def test_wrong_vectors_rejected(bad: list[float]) -> None:
    svc, _ = _service(FakeGenaiClient(vector=bad))
    with pytest.raises(EmbeddingFailedError):
        svc.embed_text_query("x")
