"""Backend for the Playwright end-to-end tests. Run from backend/: python scripts/e2e_server.py

Uses the real FastAPI app and real pipelines but fake external services (in-memory Mongo repositories,
an in-memory S3, topic-based fake embeddings, a canned Claude), so the browser tests are deterministic
and never touch real accounts. Embeddings are topic based: text containing "cat"/"kitten" and orange
images share a vector, everything else gets its own.
"""

from __future__ import annotations

import hashlib
import io
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn  # noqa: E402
from fastapi import Response  # noqa: E402
from PIL import Image  # noqa: E402

from app.config import load_settings  # noqa: E402
from app.container import Container  # noqa: E402
from app.main import create_app  # noqa: E402
from app.processing.registry import default_pipelines  # noqa: E402
from app.repositories.chunks_repo import InMemoryChunksRepository  # noqa: E402
from app.repositories.files_repo import InMemoryFilesRepository  # noqa: E402
from app.services.answer import AnswerService  # noqa: E402
from app.services.embedding import EmbeddingService  # noqa: E402
from app.services.storage import StorageService  # noqa: E402
from tests.fakes import FakeAnthropicClient, unit_vector  # noqa: E402

PORT = 8010
STORE: dict[str, tuple[bytes, str]] = {}


def topic_of_text(text: str) -> str:
    body = text.split("| text: ", 1)[-1].split("| query: ", 1)[-1].lower()
    return (
        "cats" if ("cat" in body or "kitten" in body) else "other:" + hashlib.sha1(body.encode()).hexdigest()
    )


def topic_of_media(data: bytes, mime: str) -> str:
    if mime.startswith("image/"):
        pixel = Image.open(io.BytesIO(data)).convert("RGB").getpixel((0, 0))
        r = pixel[0] if isinstance(pixel, tuple) else 0
        return "cats" if r > 150 else "other-image"
    return "media:" + hashlib.sha1(data).hexdigest()


class TopicGenai:
    def __init__(self) -> None:
        self.models = SimpleNamespace(embed_content=self._embed)

    def _embed(self, *, model: str, contents: Any, config: Any) -> Any:
        if isinstance(contents, str):
            topic = topic_of_text(contents)
        else:
            topic = topic_of_media(contents.inline_data.data, contents.inline_data.mime_type)
        return SimpleNamespace(embeddings=[SimpleNamespace(values=unit_vector(topic))])


class MemoryS3:
    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:  # noqa: N803
        STORE[Key] = (Body, ContentType)


class LocalUrlStorage(StorageService):
    def build_url(self, key: str) -> str:
        return f"http://localhost:{PORT}/e2e-media/{key}"


class CannedClaude(FakeAnthropicClient):
    def __init__(self) -> None:
        super().__init__(text="Cats are described in the notes [cat.txt].")


def build() -> Any:
    settings = load_settings(
        gemini_api_key="e2e-gemini-key",
        anthropic_api_key="e2e-anthropic-key",
        mongodb_uri="mongodb://e2e:e2e-pass@localhost/e2e",
        aws_access_key_id="e2e-access-key",
        aws_secret_access_key="e2e-secret-key",
        s3_key_prefix="rag-demo/e2e/",
        cors_allowed_origins="http://localhost:5180",
        rate_limit_per_minute=10_000,
        _env_file=None,
    )
    container = Container(
        settings=settings,
        embedding=EmbeddingService(TopicGenai(), sleep=lambda _s: None),
        storage=LocalUrlStorage(
            MemoryS3(), bucket=settings.s3_bucket, region=settings.aws_region, prefix=settings.s3_key_prefix
        ),
        answer=AnswerService(CannedClaude(), model=settings.claude_model),
        files=InMemoryFilesRepository(),
        chunks=InMemoryChunksRepository(),
        db_ping=lambda: None,
        pipelines=default_pipelines(),
    )
    app = create_app(settings, container)

    @app.get("/e2e-media/{key:path}")
    def media(key: str) -> Response:
        body, content_type = STORE[key]
        return Response(content=body, media_type=content_type)

    @app.post("/e2e-reset")
    def reset() -> dict[str, bool]:
        container.files.docs.clear()  # type: ignore[attr-defined]
        container.chunks.docs.clear()  # type: ignore[attr-defined]
        STORE.clear()
        return {"ok": True}

    return app


if __name__ == "__main__":
    uvicorn.run(build(), host="127.0.0.1", port=PORT, log_level="warning")
