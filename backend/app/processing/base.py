"""Shared ingestion order and failure handling for every modality."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Protocol

from app.errors import AppError, DatabaseFailedError
from app.repositories.models import ChunkDoc, FileDoc
from app.services.embedding import EmbeddingService
from app.validation.detect import Detected

if TYPE_CHECKING:
    from app.container import Container

logger = logging.getLogger("app.ingest")


@dataclass
class Inspection:
    """Result of the cheap, pre-embedding validation step."""

    page_count: int | None = None
    duration_seconds: float | None = None
    payload: Any = field(default=None, repr=False)  # e.g. extracted text, reused by embed()


class Pipeline(Protocol):
    modality: str

    def inspect(self, data: bytes, detected: Detected) -> Inspection:
        """Validate the content (pages, duration, codec, text). Raise AppError subclasses."""
        ...

    def embed(
        self,
        embedding: EmbeddingService,
        filename: str,
        data: bytes,
        detected: Detected,
        inspection: Inspection,
    ) -> list[ChunkDoc]:
        """Create the chunk records (vectors) for this file."""
        ...


def run_ingest(
    container: Container, pipeline: Pipeline, filename: str, data: bytes, detected: Detected
) -> FileDoc:
    """validate -> reserve -> embed -> store original -> persist chunks -> mark ready."""
    inspection = pipeline.inspect(data, detected)

    now = container.clock()
    file_id = str(uuid.uuid4())
    doc = FileDoc(
        file_id=file_id,
        filename=filename,
        modality=detected.modality,
        mime_type=detected.mime_type,
        size_bytes=len(data),
        uploaded_at=now,
        expires_at=now + timedelta(days=container.settings.file_ttl_days),
        status="processing",
        duration_seconds=inspection.duration_seconds,
        page_count=inspection.page_count,
    )
    from app.services.library import LibraryService

    LibraryService(container.files, container.clock).reserve(doc)

    try:
        chunks = pipeline.embed(container.embedding, filename, data, detected, inspection)
        stored = container.storage.put_original(file_id, detected.extension, data, detected.mime_type)
        container.chunks.bulk_upsert(file_id, detected.modality, chunks, doc.uploaded_at, doc.expires_at)
        container.files.mark_ready(
            file_id,
            s3_key=stored.key,
            s3_url=stored.url,
            chunk_count=len(chunks),
            duration_seconds=inspection.duration_seconds,
            page_count=inspection.page_count,
        )
    except Exception as exc:
        _cleanup_failed(container, file_id, exc)
        raise

    ready = container.files.get(file_id)
    return ready if ready is not None else doc


def _safely(step: Callable[[], None], file_id: str) -> None:
    try:
        step()
    except Exception:  # noqa: BLE001 - cleanup must never mask the original error
        logger.exception("Cleanup step failed for %s", file_id)


def _cleanup_failed(container: Container, file_id: str, exc: Exception) -> None:
    """Leave no searchable partial record: drop chunks, mark the file failed.

    The S3 object (if already written) cannot be deleted with the supplied credentials; it is
    left to the bucket lifecycle rule (plan section 3.3).
    """
    code = exc.code if isinstance(exc, AppError) else "INTERNAL_ERROR"
    _safely(lambda: container.chunks.delete_by_file(file_id), file_id)
    _safely(lambda: container.files.mark_failed(file_id, code), file_id)
    if not isinstance(exc, AppError):
        logger.error("Unexpected ingest failure for %s: %s", file_id, type(exc).__name__)
        raise DatabaseFailedError("Could not finish processing the file. Please try again.") from exc
