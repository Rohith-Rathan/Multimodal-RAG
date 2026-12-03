from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.config import Settings
from app.container import Container
from app.main import create_app
from app.processing.registry import default_pipelines
from app.repositories.chunks_repo import InMemoryChunksRepository
from app.repositories.files_repo import InMemoryFilesRepository
from app.services.answer import AnswerService
from app.services.embedding import EmbeddingService
from app.services.storage import StorageService
from tests.fakes import FakeAnthropicClient, FakeGenaiClient

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


class Env:
    """Everything an integration test may want to inspect or tweak."""

    def __init__(self, settings: Settings, s3: Any) -> None:
        self.settings = settings
        self.s3 = s3
        self.gemini = FakeGenaiClient()
        self.anthropic = FakeAnthropicClient()
        self.files = InMemoryFilesRepository()
        self.chunks = InMemoryChunksRepository()
        self.now = NOW
        self.container = Container(
            settings=settings,
            embedding=EmbeddingService(self.gemini, sleep=lambda _s: None),
            storage=StorageService(
                s3, bucket=settings.s3_bucket, region=settings.aws_region, prefix=settings.s3_key_prefix
            ),
            answer=AnswerService(self.anthropic, model=settings.claude_model),
            files=self.files,
            chunks=self.chunks,
            db_ping=lambda: None,
            clock=lambda: self.now,
            pipelines=default_pipelines(),
        )
        self.client = TestClient(create_app(settings, self.container), raise_server_exceptions=False)


@pytest.fixture
def env(settings: Settings) -> Iterator[Env]:
    with mock_aws():
        s3 = boto3.client(
            "s3", region_name=settings.aws_region, aws_access_key_id="x", aws_secret_access_key="y"
        )
        s3.create_bucket(
            Bucket=settings.s3_bucket, CreateBucketConfiguration={"LocationConstraint": settings.aws_region}
        )
        yield Env(settings, s3)
