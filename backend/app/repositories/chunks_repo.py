"""Repository for the ``chunks`` collection (data-model.md: chunks)."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Protocol

from app.repositories.db import Database, map_db_errors
from app.repositories.models import ChunkDoc, ChunkHit, chunk_id, validate_embedding

VECTOR_INDEX_NAME = "chunks_embedding"


class ChunksRepository(Protocol):
    def bulk_upsert(
        self,
        file_id: str,
        modality: str,
        chunks: list[ChunkDoc],
        uploaded_at: datetime,
        expires_at: datetime,
    ) -> None: ...
    def delete_by_file(self, file_id: str) -> None: ...
    def count_by_file(self, file_id: str) -> int: ...
    def vector_search(
        self,
        query_vector: list[float],
        limit: int,
        num_candidates: int,
        now: datetime,
        modality: str | None = None,
    ) -> list[ChunkHit]: ...


class InMemoryChunksRepository:
    """Test double that emulates Atlas cosine scoring: score = (1 + cosine) / 2."""

    def __init__(self) -> None:
        self.docs: dict[str, dict[str, Any]] = {}

    def bulk_upsert(
        self,
        file_id: str,
        modality: str,
        chunks: list[ChunkDoc],
        uploaded_at: datetime,
        expires_at: datetime,
    ) -> None:
        for c in chunks:
            validate_embedding(c.embedding)
        for c in chunks:
            self.docs[chunk_id(file_id, c.chunk_index)] = {
                "_id": chunk_id(file_id, c.chunk_index),
                "file_id": file_id,
                "modality": modality,
                "chunk_index": c.chunk_index,
                "text": c.text,
                "embedding": list(c.embedding),
                "uploaded_at": uploaded_at,
                "expires_at": expires_at,
            }

    def delete_by_file(self, file_id: str) -> None:
        for key in [k for k, d in self.docs.items() if d["file_id"] == file_id]:
            del self.docs[key]

    def count_by_file(self, file_id: str) -> int:
        return sum(1 for d in self.docs.values() if d["file_id"] == file_id)

    def vector_search(
        self,
        query_vector: list[float],
        limit: int,
        num_candidates: int,
        now: datetime,
        modality: str | None = None,
    ) -> list[ChunkHit]:
        def cosine(a: list[float], b: list[float]) -> float:
            na = math.sqrt(sum(x * x for x in a))
            nb = math.sqrt(sum(x * x for x in b))
            return sum(x * y for x, y in zip(a, b, strict=True)) / (na * nb) if na and nb else 0.0

        hits = [
            ChunkHit(
                d["file_id"],
                d["modality"],
                d["chunk_index"],
                d["text"],
                (1 + cosine(query_vector, d["embedding"])) / 2,
            )
            for d in self.docs.values()
            if d["expires_at"] > now and (modality is None or d["modality"] == modality)
        ]
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:limit]


class MongoChunksRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    @map_db_errors
    def bulk_upsert(
        self,
        file_id: str,
        modality: str,
        chunks: list[ChunkDoc],
        uploaded_at: datetime,
        expires_at: datetime,
    ) -> None:
        from pymongo import ReplaceOne

        for c in chunks:
            validate_embedding(c.embedding)
        ops = [
            ReplaceOne(
                {"_id": chunk_id(file_id, c.chunk_index)},
                {
                    "_id": chunk_id(file_id, c.chunk_index),
                    "file_id": file_id,
                    "modality": modality,
                    "chunk_index": c.chunk_index,
                    "text": c.text,
                    "embedding": list(c.embedding),
                    "uploaded_at": uploaded_at,
                    "expires_at": expires_at,
                },
                upsert=True,
            )
            for c in chunks
        ]
        if ops:
            self._db.chunks.bulk_write(ops, ordered=False)

    @map_db_errors
    def delete_by_file(self, file_id: str) -> None:
        self._db.chunks.delete_many({"file_id": file_id})

    @map_db_errors
    def count_by_file(self, file_id: str) -> int:
        return int(self._db.chunks.count_documents({"file_id": file_id}))

    @map_db_errors
    def vector_search(
        self,
        query_vector: list[float],
        limit: int,
        num_candidates: int,
        now: datetime,
        modality: str | None = None,
    ) -> list[ChunkHit]:
        clauses: list[dict[str, Any]] = [{"expires_at": {"$gt": now}}]
        if modality:
            clauses.append({"modality": {"$eq": modality}})
        pipeline: list[dict[str, Any]] = [
            {
                "$vectorSearch": {
                    "index": VECTOR_INDEX_NAME,
                    "path": "embedding",
                    "queryVector": query_vector,
                    "numCandidates": num_candidates,
                    "limit": limit,
                    "filter": {"$and": clauses},
                }
            },
            {
                "$project": {
                    "file_id": 1,
                    "modality": 1,
                    "chunk_index": 1,
                    "text": 1,
                    "score": {"$meta": "vectorSearchScore"},
                }
            },
        ]
        return [
            ChunkHit(r["file_id"], r["modality"], int(r["chunk_index"]), r.get("text"), float(r["score"]))
            for r in self._db.chunks.aggregate(pipeline)
        ]
