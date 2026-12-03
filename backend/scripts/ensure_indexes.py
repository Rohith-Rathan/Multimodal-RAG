"""Create standard + TTL indexes (and optionally the Atlas vector index). Idempotent.

Run from backend/:  python scripts/ensure_indexes.py [--vector]
Reads configuration from the environment / backend/.env.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import load_settings  # noqa: E402
from app.repositories.db import build_database  # noqa: E402
from app.repositories.indexes import ensure_standard_indexes, ensure_vector_index  # noqa: E402


def main() -> None:
    database = build_database(load_settings())
    for name in ensure_standard_indexes(database):
        print(f"ensured index {name}")
    if "--vector" in sys.argv:
        created = ensure_vector_index(database)
        print("created vector index chunks_embedding" if created else "vector index already exists")


if __name__ == "__main__":
    main()
