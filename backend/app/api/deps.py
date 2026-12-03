"""Dependency providers. Tests replace them via ``app.dependency_overrides``."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable

from fastapi import Request

from app.config import Settings
from app.container import Container
from app.errors import DatabaseFailedError, RateLimitedError


def get_settings_dep(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_db_ping(request: Request) -> Callable[[], None]:
    """Returns a callable that raises when the database is unreachable."""
    ping: Callable[[], None] | None = getattr(request.app.state, "db_ping", None)
    if ping is None:

        def _not_configured() -> None:
            raise DatabaseFailedError("Database is not configured.")

        return _not_configured
    return ping


def get_container(request: Request) -> Container:
    container: Container | None = getattr(request.app.state, "container", None)
    if container is None:
        raise DatabaseFailedError("Services are not configured.")
    return container


class RateLimiter:
    """In-memory sliding-window limiter, one window per client address (single-process demo scale)."""

    WINDOW_SECONDS = 60.0
    PRUNE_ABOVE = 10_000

    def __init__(self, limit_per_minute: int, clock: Callable[[], float] = time.monotonic) -> None:
        self._limit = limit_per_minute
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, client: str) -> int | None:
        """Record a request. Returns None when allowed, else the seconds until it may retry."""
        now = self._clock()
        with self._lock:
            if len(self._hits) > self.PRUNE_ABOVE:
                self._hits = {k: v for k, v in self._hits.items() if v and now - v[-1] < self.WINDOW_SECONDS}
            window = self._hits.setdefault(client, deque())
            while window and now - window[0] >= self.WINDOW_SECONDS:
                window.popleft()
            if len(window) >= self._limit:
                return max(1, math.ceil(self.WINDOW_SECONDS - (now - window[0])))
            window.append(now)
            return None


def client_address(request: Request, trust_proxy_headers: bool) -> str:
    """The caller's address. X-Forwarded-For is used only behind a trusted proxy.

    The right-most entry is the one appended by our own proxy; earlier entries can be forged by the
    client, so they are ignored.
    """
    if trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if parts:
            return parts[-1]
    return request.client.host if request.client else "unknown"


def rate_limit(request: Request) -> None:
    """Dependency for the endpoints that cost money (upload, chat, search)."""
    limiter: RateLimiter | None = getattr(request.app.state, "rate_limiter", None)
    if limiter is None:
        return
    settings: Settings = request.app.state.settings
    retry_after = limiter.check(client_address(request, settings.trust_proxy_headers))
    if retry_after is not None:
        raise RateLimitedError(
            "Too many requests. Please wait a moment and try again.", {"retry_after": retry_after}
        )
