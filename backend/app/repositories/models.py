"""Plain data models for the ``files`` and ``chunks`` collections (see data-model.md)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.config import EMBEDDING_DIMENSIONS

FILE_STATUSES = ("processing", "ready", "failed")


@dataclass
class FileDoc:
    file_id: str
    filename: str
    modality: str
    mime_type: str
    size_bytes: int
    uploaded_at: datetime
    expires_at: datetime
    status: str = "processing"
    s3_key: str | None = None
    s3_url: str | None = None
    error_code: str | None = None
    chunk_count: int = 0
    duration_seconds: float | None = None
    page_count: int | None = None

    def to_doc(self) -> dict[str, Any]:
        return {
            "_id": self.file_id,
            "filename": self.filename,
            "modality": self.modality,
            "mime_type": self.mime_type,
            "size_bytes": self.size_bytes,
            "s3_key": self.s3_key,
            "s3_url": self.s3_url,
            "status": self.status,
            "error_code": self.error_code,
            "chunk_count": self.chunk_count,
            "duration_seconds": self.duration_seconds,
            "page_count": self.page_count,
            "uploaded_at": self.uploaded_at,
            "expires_at": self.expires_at,
        }

    @classmethod
    def from_doc(cls, doc: dict[str, Any]) -> FileDoc:
        return cls(
            file_id=str(doc["_id"]),
            filename=doc["filename"],
            modality=doc["modality"],
            mime_type=doc["mime_type"],
            size_bytes=int(doc["size_bytes"]),
            uploaded_at=doc["uploaded_at"],
            expires_at=doc["expires_at"],
            status=doc.get("status", "processing"),
            s3_key=doc.get("s3_key"),
            s3_url=doc.get("s3_url"),
            error_code=doc.get("error_code"),
            chunk_count=int(doc.get("chunk_count") or 0),
            duration_seconds=doc.get("duration_seconds"),
            page_count=doc.get("page_count"),
        )


@dataclass
class ChunkDoc:
    chunk_index: int
    embedding: list[float]
    text: str | None = None


@dataclass
class ChunkHit:
    file_id: str
    modality: str
    chunk_index: int
    text: str | None
    score: float
    extra: dict[str, Any] = field(default_factory=dict)


def chunk_id(file_id: str, chunk_index: int) -> str:
    """Deterministic chunk id so replays upsert instead of duplicating (chunks._id)."""
    return f"{file_id}:{chunk_index}"


def validate_embedding(vector: list[float]) -> None:
    if len(vector) != EMBEDDING_DIMENSIONS:
        raise ValueError(f"embedding must have {EMBEDDING_DIMENSIONS} dimensions, got {len(vector)}")
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in vector):
        raise ValueError("embedding contains non-finite values")
