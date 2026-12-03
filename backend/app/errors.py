"""Typed application errors and the single error envelope."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("app.errors")


class AppError(Exception):
    """Base class. Subclasses fix the stable code and HTTP status."""

    code: str = "INTERNAL_ERROR"
    status_code: int = 500

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class UnsupportedTypeError(AppError):
    code = "UNSUPPORTED_TYPE"
    status_code = 400


class ContentMismatchError(AppError):
    code = "CONTENT_MISMATCH"
    status_code = 400


class EmptyFileError(AppError):
    code = "EMPTY_FILE"
    status_code = 400


class FileTooLargeError(AppError):
    code = "FILE_TOO_LARGE"
    status_code = 413


class DurationExceededError(AppError):
    code = "DURATION_EXCEEDED"
    status_code = 422


class PageCountExceededError(AppError):
    code = "PAGE_COUNT_EXCEEDED"
    status_code = 422


class UnsupportedCodecError(AppError):
    code = "UNSUPPORTED_CODEC"
    status_code = 422


class NoExtractableTextError(AppError):
    code = "NO_EXTRACTABLE_TEXT"
    status_code = 422


class CorruptFileError(AppError):
    code = "CORRUPT_FILE"
    status_code = 422


class FileCountExceededError(AppError):
    code = "FILE_COUNT_EXCEEDED"
    status_code = 409


class FileNotFoundAppError(AppError):
    code = "FILE_NOT_FOUND"
    status_code = 404


class EmptyQueryError(AppError):
    code = "EMPTY_QUERY"
    status_code = 400


class QueryTooLongError(AppError):
    code = "QUERY_TOO_LONG"
    status_code = 400


class InvalidRequestError(AppError):
    code = "INVALID_REQUEST"
    status_code = 400


class EmbeddingFailedError(AppError):
    code = "EMBEDDING_FAILED"
    status_code = 502


class AnswerFailedError(AppError):
    code = "ANSWER_FAILED"
    status_code = 502


class StorageFailedError(AppError):
    code = "STORAGE_FAILED"
    status_code = 503


class DatabaseFailedError(AppError):
    code = "DATABASE_FAILED"
    status_code = 503


class RateLimitedError(AppError):
    code = "RATE_LIMITED"
    status_code = 429


class NotReadyError(AppError):
    code = "NOT_READY"
    status_code = 503


ERROR_CODES = {
    cls.code: cls.status_code
    for cls in list(globals().values())
    if isinstance(cls, type) and issubclass(cls, AppError) and cls is not AppError
}


def envelope(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"code": code, "message": message}
    if details:
        body["details"] = details
    return {"error": body}


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


def install_error_handlers(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next: Callable[[Request], Awaitable[Any]]) -> Any:
        request.state.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        try:
            response = await call_next(request)
        except Exception:  # noqa: BLE001 - last-resort guard; details go to the log only
            logger.exception("Unhandled error (request_id=%s)", request.state.request_id)
            response = JSONResponse(
                status_code=500,
                content=envelope("INTERNAL_ERROR", "Something went wrong. Please try again."),
            )
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        headers = {}
        if isinstance(exc, RateLimitedError):
            headers["Retry-After"] = str(exc.details.get("retry_after", 60))
        logger.info("AppError %s (request_id=%s)", exc.code, _request_id(request))
        return JSONResponse(
            status_code=exc.status_code,
            content=envelope(exc.code, exc.message, exc.details),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        fields = sorted({".".join(str(p) for p in e["loc"][1:]) or str(e["loc"][0]) for e in exc.errors()})
        return JSONResponse(
            status_code=400,
            content=envelope(
                "INVALID_REQUEST", "The request is missing or has invalid fields.", {"fields": fields}
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
        return JSONResponse(status_code=exc.status_code, content=envelope(code, str(exc.detail)))

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error (request_id=%s)", _request_id(request))
        return JSONResponse(
            status_code=500, content=envelope("INTERNAL_ERROR", "Something went wrong. Please try again.")
        )
