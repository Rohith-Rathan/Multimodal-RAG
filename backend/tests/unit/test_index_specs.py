from __future__ import annotations

from app.repositories.indexes import STANDARD_INDEXES, load_vector_index_definition


def test_ttl_indexes_on_both_collections() -> None:
    ttl = {c: o for c, k, o in STANDARD_INDEXES if "expireAfterSeconds" in o}
    assert set(ttl) == {"files", "chunks"}
    assert all(o["expireAfterSeconds"] == 0 for o in ttl.values())
    for c, keys, o in STANDARD_INDEXES:
        if "expireAfterSeconds" in o:
            assert keys == [("expires_at", 1)]  # TTL requires a single-field index


def test_standard_index_keys() -> None:
    specs = {o["name"]: k for _, k, o in STANDARD_INDEXES}
    assert specs["files_modality_status_uploaded"] == [("modality", 1), ("status", 1), ("uploaded_at", -1)]
    assert specs["chunks_file_chunk"] == [("file_id", 1), ("chunk_index", 1)]


def test_vector_index_definition() -> None:
    d = load_vector_index_definition()
    assert d["name"] == "chunks_embedding" and d["type"] == "vectorSearch"
    fields = d["definition"]["fields"]
    vector = next(f for f in fields if f["type"] == "vector")
    assert vector == {"type": "vector", "path": "embedding", "numDimensions": 768, "similarity": "cosine"}
    assert {f["path"] for f in fields if f["type"] == "filter"} == {"modality", "expires_at"}
