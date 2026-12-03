from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta

import pytest

from app.errors import FileCountExceededError
from app.repositories.files_repo import InMemoryFilesRepository
from app.repositories.models import FileDoc
from app.services.library import LibraryService

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


def _doc(fid: str, modality: str = "image", status: str = "ready", age_min: int = 0, ttl: int = 7) -> FileDoc:
    up = NOW - timedelta(minutes=age_min)
    return FileDoc(fid, f"{fid}.png", modality, "image/png", 1, up, up + timedelta(days=ttl), status=status)


def _svc() -> tuple[LibraryService, InMemoryFilesRepository]:
    repo = InMemoryFilesRepository()
    return LibraryService(repo, lambda: NOW), repo


def test_twentieth_accepted_twenty_first_rejected() -> None:
    svc, repo = _svc()
    for i in range(19):
        repo.insert(_doc(f"e{i}"))
    svc.reserve(_doc("20th", status="processing"))
    with pytest.raises(FileCountExceededError) as err:
        svc.reserve(_doc("21st", status="processing"))
    assert err.value.status_code == 409 and "20" in err.value.message
    assert repo.get("21st") is None  # reservation rolled back
    assert repo.get("20th") is not None


def test_other_modalities_unaffected() -> None:
    svc, repo = _svc()
    for i in range(20):
        repo.insert(_doc(f"i{i}"))
    svc.reserve(_doc("a1", modality="audio", status="processing"))


def test_expired_failed_and_stale_free_their_slot() -> None:
    svc, repo = _svc()
    for i in range(17):
        repo.insert(_doc(f"e{i}"))
    repo.insert(_doc("expired", ttl=-1))
    repo.insert(_doc("failed", status="failed"))
    repo.insert(_doc("stale", status="processing", age_min=30))
    svc.reserve(_doc("n1", status="processing"))
    svc.reserve(_doc("n2", status="processing"))
    svc.reserve(_doc("n3", status="processing"))
    with pytest.raises(FileCountExceededError):
        svc.reserve(_doc("n4", status="processing"))


def test_concurrent_reservations_never_exceed_cap() -> None:
    svc, repo = _svc()
    for i in range(18):
        repo.insert(_doc(f"e{i}"))
    results: list[str] = []
    lock = threading.Lock()

    def attempt(i: int) -> None:
        try:
            svc.reserve(_doc(f"c{i}", status="processing"))
            outcome = "ok"
        except FileCountExceededError:
            outcome = "rejected"
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=attempt, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert repo.count_active("image", NOW) <= 20
    assert results.count("ok") <= 2
