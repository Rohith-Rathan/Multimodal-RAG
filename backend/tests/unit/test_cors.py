from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_allowed_origin_gets_cors_headers(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    r = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_disallowed_origin_gets_none(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    r = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers
