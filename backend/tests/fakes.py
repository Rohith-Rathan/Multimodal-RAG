"""Test doubles for external services."""

from __future__ import annotations

import hashlib
import math
from types import SimpleNamespace
from typing import Any

from app.config import EMBEDDING_DIMENSIONS


def unit_vector(seed: str, dims: int = EMBEDDING_DIMENSIONS) -> list[float]:
    """Deterministic pseudo-random unit vector derived from a string."""
    values: list[float] = []
    counter = 0
    while len(values) < dims:
        digest = hashlib.sha256(f"{seed}:{counter}".encode()).digest()
        values.extend((b - 127.5) / 127.5 for b in digest)
        counter += 1
    values = values[:dims]
    norm = math.sqrt(sum(v * v for v in values))
    return [v / norm for v in values]


class ApiLikeError(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(f"api error {code}")
        self.code = code


class FakeGenaiClient:
    """Mimics ``client.models.embed_content`` and records every call."""

    def __init__(
        self, failures: list[BaseException] | None = None, vector: list[float] | None = None
    ) -> None:
        self.calls: list[dict[str, Any]] = []
        self._failures = list(failures or [])
        self._vector = vector
        self.models = SimpleNamespace(embed_content=self._embed)

    def _embed(self, *, model: str, contents: Any, config: Any) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        if self._failures:
            raise self._failures.pop(0)
        vec = self._vector if self._vector is not None else unit_vector(repr(contents)[:200])
        return SimpleNamespace(embeddings=[SimpleNamespace(values=vec)])


class FakeAnthropicClient:
    def __init__(
        self, text: str = "Cats are mentioned [cats.txt].", error: BaseException | None = None
    ) -> None:
        self.calls: list[dict[str, Any]] = []
        self._text = text
        self._error = error
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self._text)])
