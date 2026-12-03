from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _client(settings: Settings, ping) -> TestClient:  # type: ignore[no-untyped-def]
    app = create_app(settings)
    app.state.db_ping = ping
    return TestClient(app)


def test_liveness_always_ok(settings: Settings) -> None:
    app = create_app(settings)  # no database configured at all
    assert TestClient(app).get("/api/health").json() == {"status": "ok"}


def test_readiness_ok(settings: Settings) -> None:
    r = _client(settings, lambda: None).get("/api/health/ready")
    assert r.status_code == 200 and r.json() == {"status": "ready"}


def test_readiness_503_when_ping_fails(settings: Settings) -> None:
    def failing() -> None:
        raise ConnectionError("mongodb+srv://user:dbpass-secret@host")

    r = _client(settings, failing).get("/api/health/ready")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "NOT_READY"
    assert "dbpass-secret" not in r.text


def test_readiness_503_when_not_configured(settings: Settings) -> None:
    r = TestClient(create_app(settings)).get("/api/health/ready")
    assert r.status_code == 503
