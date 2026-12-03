"""Gemini embedding service: the only module that calls the embedding provider."""

from __future__ import annotations

import logging
import math
import random
import time
from collections.abc import Callable
from typing import Any

from app.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL, Settings
from app.errors import EmbeddingFailedError

logger = logging.getLogger("app.embedding")

REQUEST_TIMEOUT_MS = 60_000


def build_gemini_client(settings: Settings) -> Any:
    from google import genai
    from google.genai import types

    return genai.Client(
        api_key=settings.gemini_api_key.get_secret_value(),
        http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
    )


def is_transient(exc: BaseException) -> bool:
    """Timeouts, connection problems, 429 and 5xx are retried; everything else fails fast."""
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    try:
        import httpx

        if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
            return True
    except ImportError:  # pragma: no cover
        pass
    code = getattr(exc, "code", None)
    if isinstance(code, int) and (code == 429 or code >= 500):
        return True
    return False


class EmbeddingService:
    """Builds the three kinds of inputs (text document, text query, raw media) for Gemini Embedding 2.

    ``gemini-embedding-2`` has no ``task_type``: the task is expressed as a text prefix
    (research.md section 1.5). Media inputs carry no prefix.
    """

    def __init__(
        self,
        client: Any,
        *,
        model: str = EMBEDDING_MODEL,
        dimensions: int = EMBEDDING_DIMENSIONS,
        max_attempts: int = 3,
        backoff_base: float = 0.5,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._model = model
        self._dimensions = dimensions
        self._max_attempts = max_attempts
        self._backoff_base = backoff_base
        self._sleep = sleep

    # --- public builders -------------------------------------------------
    def embed_text_document(self, filename: str, chunk: str) -> list[float]:
        return self._embed(f"title: {filename} | text: {chunk}")

    def embed_text_query(self, text: str) -> list[float]:
        return self._embed(f"task: search result | query: {text}")

    def embed_media(self, data: bytes, mime_type: str) -> list[float]:
        from google.genai import types

        return self._embed(types.Part.from_bytes(data=data, mime_type=mime_type))

    # --- internals -------------------------------------------------------
    def _embed(self, content: Any) -> list[float]:
        from google.genai import types

        config = types.EmbedContentConfig(output_dimensionality=self._dimensions)
        last: BaseException | None = None
        for attempt in range(1, self._max_attempts + 1):
            try:
                result = self._client.models.embed_content(model=self._model, contents=content, config=config)
                return self._extract(result)
            except EmbeddingFailedError:
                raise
            except Exception as exc:  # noqa: BLE001 - classified below
                last = exc
                if not is_transient(exc) or attempt == self._max_attempts:
                    break
                delay = self._backoff_base * (2 ** (attempt - 1)) * (0.5 + random.random())
                logger.warning("Embedding attempt %d failed (%s); retrying", attempt, type(exc).__name__)
                self._sleep(delay)
        logger.error("Embedding failed: %s", type(last).__name__ if last else "unknown")
        raise EmbeddingFailedError(
            "The embedding service is unavailable or rejected the input. Please try again."
        ) from last

    def _extract(self, result: Any) -> list[float]:
        embeddings = getattr(result, "embeddings", None) or []
        if len(embeddings) != 1:
            raise EmbeddingFailedError(f"Expected exactly one embedding, got {len(embeddings)}.")
        values = list(embeddings[0].values or [])
        if len(values) != self._dimensions:
            raise EmbeddingFailedError(
                f"Embedding has {len(values)} dimensions; expected {self._dimensions}."
            )
        if not all(math.isfinite(v) for v in values):
            raise EmbeddingFailedError("Embedding contains non-finite values.")
        return values
