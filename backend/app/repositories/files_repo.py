"""Repository for the ``files`` collection (data-model.md: files)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Protocol

from app.limits import STALE_PROCESSING_MINUTES
from app.repositories.db import Database, map_db_errors
from app.repositories.models import FileDoc


class FilesRepository(Protocol):
    def insert(self, doc: FileDoc) -> None: ...
    def get(self, file_id: str) -> FileDoc | None: ...
    def get_many(self, file_ids: list[str]) -> dict[str, FileDoc]: ...
    def mark_ready(
        self,
        file_id: str,
        *,
        s3_key: str,
        s3_url: str,
        chunk_count: int,
        duration_seconds: float | None = None,
        page_count: int | None = None,
    ) -> None: ...
    def mark_failed(self, file_id: str, error_code: str) -> None: ...
    def delete(self, file_id: str) -> None: ...
    def list_ready(self, now: datetime, modality: str | None = None) -> list[FileDoc]: ...
    def count_active(self, modality: str, now: datetime) -> int: ...


def _stale_before(now: datetime) -> datetime:
    return now - timedelta(minutes=STALE_PROCESSING_MINUTES)


class InMemoryFilesRepository:
    def __init__(self) -> None:
        self.docs: dict[str, FileDoc] = {}

    def insert(self, doc: FileDoc) -> None:
        self.docs[doc.file_id] = doc

    def get(self, file_id: str) -> FileDoc | None:
        return self.docs.get(file_id)

    def get_many(self, file_ids: list[str]) -> dict[str, FileDoc]:
        return {i: self.docs[i] for i in file_ids if i in self.docs}

    def mark_ready(
        self,
        file_id: str,
        *,
        s3_key: str,
        s3_url: str,
        chunk_count: int,
        duration_seconds: float | None = None,
        page_count: int | None = None,
    ) -> None:
        doc = self.docs[file_id]
        doc.status = "ready"
        doc.s3_key, doc.s3_url, doc.chunk_count = s3_key, s3_url, chunk_count
        doc.duration_seconds, doc.page_count, doc.error_code = duration_seconds, page_count, None

    def mark_failed(self, file_id: str, error_code: str) -> None:
        if file_id in self.docs:
            self.docs[file_id].status = "failed"
            self.docs[file_id].error_code = error_code

    def delete(self, file_id: str) -> None:
        self.docs.pop(file_id, None)

    def list_ready(self, now: datetime, modality: str | None = None) -> list[FileDoc]:
        out = [
            d
            for d in self.docs.values()
            if d.status == "ready" and d.expires_at > now and (modality is None or d.modality == modality)
        ]
        return sorted(out, key=lambda d: (d.modality, -d.uploaded_at.timestamp()))

    def count_active(self, modality: str, now: datetime) -> int:
        cutoff = _stale_before(now)
        return sum(
            1
            for d in self.docs.values()
            if d.modality == modality
            and d.expires_at > now
            and (d.status == "ready" or (d.status == "processing" and d.uploaded_at >= cutoff))
        )


class MongoFilesRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    @map_db_errors
    def insert(self, doc: FileDoc) -> None:
        self._db.files.replace_one({"_id": doc.file_id}, doc.to_doc(), upsert=True)

    @map_db_errors
    def get(self, file_id: str) -> FileDoc | None:
        raw = self._db.files.find_one({"_id": file_id})
        return FileDoc.from_doc(raw) if raw else None

    @map_db_errors
    def get_many(self, file_ids: list[str]) -> dict[str, FileDoc]:
        if not file_ids:
            return {}
        return {str(r["_id"]): FileDoc.from_doc(r) for r in self._db.files.find({"_id": {"$in": file_ids}})}

    @map_db_errors
    def mark_ready(
        self,
        file_id: str,
        *,
        s3_key: str,
        s3_url: str,
        chunk_count: int,
        duration_seconds: float | None = None,
        page_count: int | None = None,
    ) -> None:
        self._db.files.update_one(
            {"_id": file_id},
            {
                "$set": {
                    "status": "ready",
                    "s3_key": s3_key,
                    "s3_url": s3_url,
                    "chunk_count": chunk_count,
                    "duration_seconds": duration_seconds,
                    "page_count": page_count,
                    "error_code": None,
                }
            },
        )

    @map_db_errors
    def mark_failed(self, file_id: str, error_code: str) -> None:
        self._db.files.update_one({"_id": file_id}, {"$set": {"status": "failed", "error_code": error_code}})

    @map_db_errors
    def delete(self, file_id: str) -> None:
        self._db.files.delete_one({"_id": file_id})

    @map_db_errors
    def list_ready(self, now: datetime, modality: str | None = None) -> list[FileDoc]:
        query: dict[str, Any] = {"status": "ready", "expires_at": {"$gt": now}}
        if modality:
            query["modality"] = modality
        cursor = self._db.files.find(query).sort([("modality", 1), ("uploaded_at", -1)])
        return [FileDoc.from_doc(r) for r in cursor]

    @map_db_errors
    def count_active(self, modality: str, now: datetime) -> int:
        cutoff = _stale_before(now)
        query = {
            "modality": modality,
            "expires_at": {"$gt": now},
            "$or": [
                {"status": "ready"},
                {"status": "processing", "uploaded_at": {"$gte": cutoff}},
            ],
        }
        return int(self._db.files.count_documents(query))
