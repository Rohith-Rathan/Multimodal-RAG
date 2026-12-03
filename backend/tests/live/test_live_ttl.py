"""T080: MongoDB TTL really deletes expired documents. Run: pytest -m live tests/live/test_live_ttl.py

Uses a throwaway collection (dropped afterwards) so real data is never touched. The TTL monitor runs
about once a minute, so this test takes one to three minutes.
"""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.config import Settings
from app.repositories.db import build_database

pytestmark = pytest.mark.live


def test_expired_document_is_deleted_by_the_ttl_index(live_settings: Settings) -> None:
    db = build_database(live_settings)
    scratch = db._db[f"ttl_scratch_{uuid.uuid4().hex[:8]}"]
    try:
        scratch.create_index([("expires_at", 1)], expireAfterSeconds=0, name="scratch_ttl")
        now = datetime.now(UTC)
        scratch.insert_one({"_id": "expiring", "expires_at": now + timedelta(seconds=20)})
        scratch.insert_one({"_id": "keeper", "expires_at": now + timedelta(days=1)})
        assert scratch.count_documents({"_id": "expiring"}) == 1  # present before expiry

        deadline = time.monotonic() + 240
        while time.monotonic() < deadline and scratch.count_documents({"_id": "expiring"}) > 0:
            time.sleep(10)
        assert scratch.count_documents({"_id": "expiring"}) == 0, "TTL monitor did not delete the document"
        assert scratch.count_documents({"_id": "keeper"}) == 1  # unexpired documents are untouched
    finally:
        scratch.drop()
