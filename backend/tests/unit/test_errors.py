from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.errors import (
    ERROR_CODES,
    FileTooLargeError,
    RateLimitedError,
    install_error_handlers,
)


def _client() -> TestClient:
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/too-large")
    def too_large() -> None:
        raise FileTooLargeError("Image files must be 5 MB or smaller.", {"max_bytes": 5})

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret-internal-detail")

    @app.get("/limited")
    def limited() -> None:
        raise RateLimitedError("Slow down.", {"retry_after": 12})

    @app.get("/need/{n}")
    def need(n: int) -> int:
        return n

    return TestClient(app, raise_server_exceptions=False)


def test_code_status_mapping() -> None:
    assert ERROR_CODES["FILE_TOO_LARGE"] == 413
    assert ERROR_CODES["FILE_COUNT_EXCEEDED"] == 409
    assert ERROR_CODES["EMBEDDING_FAILED"] == 502
    assert ERROR_CODES["DATABASE_FAILED"] == 503
    assert ERROR_CODES["DURATION_EXCEEDED"] == 422


def test_app_error_envelope() -> None:
    r = _client().get("/too-large")
    assert r.status_code == 413
    assert r.json() == {
        "error": {
            "code": "FILE_TOO_LARGE",
            "message": "Image files must be 5 MB or smaller.",
            "details": {"max_bytes": 5},
        }
    }
    assert r.headers["X-Request-ID"]


def test_unknown_exception_is_generic() -> None:
    r = _client().get("/boom")
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "secret-internal-detail" not in r.text
    assert "Traceback" not in r.text


def test_validation_error_uses_envelope() -> None:
    r = _client().get("/need/abc")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_REQUEST"


def test_rate_limit_header() -> None:
    r = _client().get("/limited")
    assert r.status_code == 429 and r.headers["Retry-After"] == "12"


def test_request_id_echoed() -> None:
    r = _client().get("/too-large", headers={"X-Request-ID": "abc123"})
    assert r.headers["X-Request-ID"] == "abc123"
