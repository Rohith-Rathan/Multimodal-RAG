from __future__ import annotations

from app.errors import AnswerFailedError
from app.services.answer import AnswerService, Source
from app.services.chat import (
    MAX_CONTEXT_CHARS,
    NO_TEXT_NOTICE,
    ChatService,
    find_unverified_citations,
    prepare_sources,
)
from app.services.vector_search import SearchHit
from tests.fakes import FakeAnthropicClient


def text_hit(name: str, text: str, score: float = 0.9) -> SearchHit:
    return SearchHit(f"id-{name}", name, "text", score, f"https://b/{name}", text[:50], 0, text)


def media_hit(name: str, modality: str = "image") -> SearchHit:
    return SearchHit(f"id-{name}", name, modality, 0.8, f"https://b/{name}", None, None, None)


def service(client: FakeAnthropicClient) -> ChatService:
    return ChatService(AnswerService(client, model="claude-haiku-5-5"))


def test_no_hits_skips_claude_with_notice() -> None:
    client = FakeAnthropicClient()
    r = service(client).respond("cats?", [])
    assert client.calls == [] and r.answer is None and r.notice == "No relevant content found."


def test_only_media_hits_return_media_and_skip_claude() -> None:
    client = FakeAnthropicClient()
    r = service(client).respond("show me cats", [media_hit("a.png"), media_hit("b.mp4", "video")])
    assert client.calls == [] and r.answer is None and r.notice == NO_TEXT_NOTICE
    assert [m.filename for m in r.media_results] == ["a.png", "b.mp4"] and r.text_results == []


def test_media_never_reaches_claude_and_sources_match_chunks_sent() -> None:
    client = FakeAnthropicClient(text="Cats purr [cats.txt].")
    r = service(client).respond("cats?", [text_hit("cats.txt", "cats purr"), media_hit("secret.png")])
    prompt = client.calls[0]["messages"][0]["content"]
    assert "cats purr" in prompt and "secret.png" not in prompt
    assert [s.filename for s in r.answer_sources] == ["cats.txt"]
    assert r.answer == "Cats purr [cats.txt]." and r.unverified_citations == []
    assert [m.filename for m in r.media_results] == ["secret.png"]


def test_answer_failure_keeps_results_and_sets_error() -> None:
    client = FakeAnthropicClient(error=RuntimeError("boom"))
    r = service(client).respond("cats?", [text_hit("cats.txt", "cats purr"), media_hit("a.png")])
    assert r.answer is None and r.answer_error == AnswerFailedError.code and r.answer_sources == []
    assert len(r.text_results) == 1 and len(r.media_results) == 1 and r.notice


def test_context_budget_enforced() -> None:
    big = "x" * (MAX_CONTEXT_CHARS // 2 + 10)
    sources = prepare_sources([text_hit("a.txt", big), text_hit("b.txt", big), text_hit("c.txt", "tiny")])
    assert [s.filename for s in sources] == ["a.txt", "c.txt"]
    assert sum(len(s.text) for s in sources) <= MAX_CONTEXT_CHARS


def test_unverified_citations_flagged() -> None:
    srcs = [Source("1", "cats.txt", 0, "t")]
    assert find_unverified_citations("Yes [cats.txt] and [dogs.txt], again [dogs.txt] [1]", srcs) == [
        "dogs.txt",
        "1",
    ]
    assert find_unverified_citations("Only [cats.txt].", srcs) == []


def test_fake_claude_citing_non_source_triggers_flag() -> None:
    client = FakeAnthropicClient(text="Per [made-up.pdf] cats fly.")
    r = service(client).respond("cats?", [text_hit("cats.txt", "cats purr")])
    assert r.unverified_citations == ["made-up.pdf"]


def test_attachment_only_has_no_answer() -> None:
    client = FakeAnthropicClient()
    r = service(client).respond(None, [text_hit("cats.txt", "cats purr")])
    assert client.calls == [] and r.answer is None and len(r.text_results) == 1
