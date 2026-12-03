"""Index definitions shared by the bootstrap script and tests (data-model.md)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

VECTOR_INDEX_PATH = Path(__file__).resolve().parents[2] / "scripts" / "vector_index.json"

# (collection, keys, options)
STANDARD_INDEXES: list[tuple[str, list[tuple[str, int]], dict[str, Any]]] = [
    ("files", [("expires_at", 1)], {"name": "files_expires_at_ttl", "expireAfterSeconds": 0}),
    (
        "files",
        [("modality", 1), ("status", 1), ("uploaded_at", -1)],
        {"name": "files_modality_status_uploaded"},
    ),
    ("chunks", [("expires_at", 1)], {"name": "chunks_expires_at_ttl", "expireAfterSeconds": 0}),
    ("chunks", [("file_id", 1), ("chunk_index", 1)], {"name": "chunks_file_chunk"}),
]


def load_vector_index_definition() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(VECTOR_INDEX_PATH.read_text(encoding="utf-8"))
    return data


def ensure_standard_indexes(database: Any) -> list[str]:
    """Create standard and TTL indexes (idempotent). Returns the index names ensured."""
    names: list[str] = []
    for collection, keys, options in STANDARD_INDEXES:
        database._db[collection].create_index(keys, **options)
        names.append(options["name"])
    return names


def ensure_vector_index(database: Any) -> bool:
    """Create the Atlas vector index if it does not exist. Returns True when created."""
    from pymongo.operations import SearchIndexModel

    definition = load_vector_index_definition()
    existing = {idx["name"] for idx in database.chunks.list_search_indexes()}
    if definition["name"] in existing:
        return False
    database.chunks.create_search_index(
        SearchIndexModel(definition=definition["definition"], name=definition["name"], type="vectorSearch")
    )
    return True
