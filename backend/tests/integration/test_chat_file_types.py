"""A question that names a file type must return only that type (every combination)."""

from __future__ import annotations

import pytest

from tests.integration.conftest import Env
from tests.integration.test_chat_route import seed, setup

ALL = {
    "t1": ("notes.txt", "text", "Cats nap a lot in the sun."),
    "p1": ("guide.pdf", "pdf", "Cats groom themselves often."),
    "i1": ("cat.png", "image", None),
    "a1": ("meow.mp3", "audio", None),
    "v1": ("cat.mp4", "video", None),
}


def seed_all(env: Env) -> None:
    for fid, (name, modality, text) in ALL.items():
        seed(env, fid, name, modality, text)


def returned(body: dict[str, object]) -> set[str]:
    results = [*body["text_results"], *body["media_results"]]  # type: ignore[misc]
    return {r["filename"] for r in results}


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("show me cat images", {"cat.png"}),
        ("any photos of cats?", {"cat.png"}),
        ("cat pictures please", {"cat.png"}),
        ("play the cat audio", {"meow.mp3"}),
        ("cat sounds", {"meow.mp3"}),
        ("show me cat videos", {"cat.mp4"}),
        ("a clip of a cat", {"cat.mp4"}),
        ("cat pdf", {"guide.pdf"}),
        ("cat txt files", {"notes.txt"}),
        ("cat documents", {"notes.txt", "guide.pdf"}),
        ("cat images and videos", {"cat.png", "cat.mp4"}),
        ("cat audio and video", {"meow.mp3", "cat.mp4"}),
        ("cat images, audio and documents", {"cat.png", "meow.mp3", "notes.txt", "guide.pdf"}),
        ("Show me CAT IMAGES", {"cat.png"}),
        ("show me cats", {"notes.txt", "guide.pdf", "cat.png", "meow.mp3", "cat.mp4"}),
    ],
)
def test_named_file_types_limit_the_results(env: Env, message: str, expected: set[str]) -> None:
    setup(env, text="Cats nap [notes.txt].")
    seed_all(env)
    body = env.client.post("/api/chat", json={"message": message}).json()
    assert returned(body) == expected


def test_media_only_question_has_no_answer_and_no_no_text_notice(env: Env) -> None:
    setup(env, text="should not be used")
    seed_all(env)
    body = env.client.post("/api/chat", json={"message": "show me cat images"}).json()
    assert body["text_results"] == [] and body["answer"] is None and body["answer_sources"] == []
    assert body["notice"] is None
    assert env.container.answer._client.calls == []  # type: ignore[attr-defined]


def test_text_only_question_returns_no_media_and_still_answers(env: Env) -> None:
    setup(env, text="Cats nap a lot [notes.txt].")
    seed_all(env)
    body = env.client.post("/api/chat", json={"message": "cat documents"}).json()
    assert body["media_results"] == [] and body["answer"]


def test_asked_type_with_nothing_indexed_returns_the_empty_notice(env: Env) -> None:
    setup(env)
    seed(env, "t1", "notes.txt", "text", "Cats nap.")
    body = env.client.post("/api/chat", json={"message": "cat videos"}).json()
    assert returned(body) == set() and body["notice"]


def test_search_endpoint_follows_the_same_rule_and_explicit_filter_wins(env: Env) -> None:
    setup(env)
    seed_all(env)
    r = env.client.post("/api/search", json={"query": "cat videos"}).json()
    assert {x["filename"] for x in r["results"]} == {"cat.mp4"}
    r = env.client.post("/api/search", json={"query": "cat videos", "modality": "audio"}).json()
    assert {x["filename"] for x in r["results"]} == {"meow.mp3"}
