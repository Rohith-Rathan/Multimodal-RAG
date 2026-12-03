from __future__ import annotations

from typing import Any

from app.api.deps import RateLimiter
from tests import fixture_factory as ff
from tests.integration.conftest import Env


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def limit(env: Env, per_minute: int) -> Clock:
    clock = Clock()
    env.client.app.state.rate_limiter = RateLimiter(per_minute, clock=clock)  # type: ignore[attr-defined]
    return clock


def search(env: Env, **headers: str) -> Any:
    return env.client.post("/api/search", json={"query": "cats"}, headers=headers)


def test_exceeding_the_limit_returns_429_with_retry_after(env: Env) -> None:
    clock = limit(env, 3)
    assert [search(env).status_code for _ in range(3)] == [200, 200, 200]
    r = search(env)
    assert r.status_code == 429 and r.json()["error"]["code"] == "RATE_LIMITED"
    assert 1 <= int(r.headers["Retry-After"]) <= 60
    clock.now += 61  # the window slides
    assert search(env).status_code == 200


def test_every_cost_endpoint_is_limited_but_reads_and_health_are_not(env: Env) -> None:
    png = ff.image_bytes("PNG")
    calls = {
        "/api/files": lambda: env.client.post("/api/files", files={"file": ("a.png", png, "image/png")}),
        "/api/chat": lambda: env.client.post("/api/chat", json={"message": "hi"}),
        "/api/chat/file": lambda: env.client.post(
            "/api/chat/file", files={"file": ("q.png", png, "image/png")}
        ),
        "/api/search": lambda: env.client.post("/api/search", json={"query": "hi"}),
        "/api/search/file": lambda: env.client.post(
            "/api/search/file", files={"file": ("q.png", png, "image/png")}
        ),
    }
    for path, call in calls.items():
        limit(env, 1)  # fresh window per endpoint; the window itself is shared per client address
        assert call().status_code in (200, 201), path
        assert call().status_code == 429, path
    for _ in range(5):
        assert env.client.get("/api/health").status_code == 200
        assert env.client.get("/api/files").status_code == 200


def test_forwarded_header_ignored_unless_proxy_is_trusted(env: Env) -> None:
    limit(env, 1)
    assert search(env, **{"X-Forwarded-For": "1.1.1.1"}).status_code == 200
    # Untrusted: a different header value does not buy a fresh window.
    assert search(env, **{"X-Forwarded-For": "2.2.2.2"}).status_code == 429


def test_trusted_proxy_separates_users_and_ignores_forged_left_entries(env: Env) -> None:
    env.settings.trust_proxy_headers = True
    limit(env, 1)
    assert search(env, **{"X-Forwarded-For": "9.9.9.9, 10.0.0.1"}).status_code == 200
    assert search(env, **{"X-Forwarded-For": "8.8.8.8, 10.0.0.2"}).status_code == 200  # other user
    # Same real client (right-most entry) forging a new left-most entry is still limited.
    assert search(env, **{"X-Forwarded-For": "7.7.7.7, 10.0.0.1"}).status_code == 429


def test_limiter_prunes_idle_clients() -> None:
    clock = Clock()
    limiter = RateLimiter(5, clock=clock)
    limiter.PRUNE_ABOVE = 2  # type: ignore[misc]
    for i in range(4):
        assert limiter.check(f"ip{i}") is None
    clock.now += 120
    assert limiter.check("new") is None
    assert len(limiter._hits) == 1  # type: ignore[attr-defined]
