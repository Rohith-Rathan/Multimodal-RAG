"""Service container: wires settings, clients, services and repositories."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.config import Settings
from app.processing.registry import default_pipelines
from app.repositories.chunks_repo import ChunksRepository, MongoChunksRepository
from app.repositories.db import build_database
from app.repositories.files_repo import FilesRepository, MongoFilesRepository
from app.services.answer import AnswerService
from app.services.answer import build_client as build_anthropic_client
from app.services.embedding import EmbeddingService, build_gemini_client
from app.services.storage import StorageService, build_s3_client


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class Container:
    settings: Settings
    embedding: EmbeddingService
    storage: StorageService
    answer: AnswerService
    files: FilesRepository
    chunks: ChunksRepository
    db_ping: Callable[[], None]
    clock: Callable[[], datetime] = field(default=utcnow)
    pipelines: dict[str, Any] = field(default_factory=dict)


def build_container(settings: Settings) -> Container:
    database = build_database(settings)
    return Container(
        settings=settings,
        embedding=EmbeddingService(build_gemini_client(settings)),
        storage=StorageService(
            build_s3_client(settings),
            bucket=settings.s3_bucket,
            region=settings.aws_region,
            prefix=settings.s3_key_prefix,
        ),
        answer=AnswerService(build_anthropic_client(settings), model=settings.claude_model),
        files=MongoFilesRepository(database),
        chunks=MongoChunksRepository(database),
        db_ping=database.ping,
        pipelines=default_pipelines(),
    )
