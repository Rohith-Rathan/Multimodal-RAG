"""Upload and library schemas (contracts/openapi.yaml)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.repositories.models import FileDoc


class FileRecord(BaseModel):
    file_id: str
    filename: str
    modality: str
    mime_type: str
    size_bytes: int
    s3_url: str | None
    status: str
    error_code: str | None = None
    chunk_count: int
    duration_seconds: float | None = None
    page_count: int | None = None
    uploaded_at: datetime
    expires_at: datetime

    @classmethod
    def from_doc(cls, doc: FileDoc) -> FileRecord:
        return cls(
            file_id=doc.file_id,
            filename=doc.filename,
            modality=doc.modality,
            mime_type=doc.mime_type,
            size_bytes=doc.size_bytes,
            s3_url=doc.s3_url,
            status=doc.status,
            error_code=doc.error_code,
            chunk_count=doc.chunk_count,
            duration_seconds=doc.duration_seconds,
            page_count=doc.page_count,
            uploaded_at=doc.uploaded_at,
            expires_at=doc.expires_at,
        )


class LibraryResponse(BaseModel):
    groups: dict[str, list[FileRecord]]
    limits: dict[str, dict[str, Any]]
