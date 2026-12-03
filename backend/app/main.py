"""FastAPI application factory."""

from __future__ import annotations

import logging
import re
import traceback
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import routes_chat, routes_files, routes_health, routes_search
from app.api.deps import RateLimiter
from app.config import Settings
from app.container import Container
from app.errors import envelope, install_error_handlers
from app.limits import MB

MAX_REQUEST_BYTES = 21 * MB  # largest file (20 MB) plus multipart overhead


class RedactingFilter(logging.Filter):
    """Replaces known secret values and URI passwords in log records."""

    _URI_PASSWORD = re.compile(r"(://[^:/\s]+:)([^@\s]+)(@)")

    def __init__(self, secrets: list[str]) -> None:
        super().__init__()
        self._secrets = [s for s in secrets if len(s) >= 4]

    def redact(self, text: str) -> str:
        for secret in self._secrets:
            text = text.replace(secret, "***")
        return self._URI_PASSWORD.sub(r"\1***\3", text)

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = self.redact(record.getMessage())
        record.args = None
        if record.exc_info and record.exc_info[0] is not None:
            # Tracebacks (including chained "from" causes) can quote driver or SDK messages that hold
            # secrets such as a database URI, so they are redacted too.
            text = "".join(traceback.format_exception(*record.exc_info)).rstrip()
            record.exc_text = self.redact(text)
            record.exc_info = None
        return True


def install_log_redaction(settings: Settings) -> None:
    flt = RedactingFilter(settings.secret_values())
    root = logging.getLogger()
    if not root.handlers:
        # Without a root handler Python falls back to an unfiltered stderr handler.
        logging.basicConfig(level=logging.INFO)
    for handler in root.handlers:
        handler.addFilter(flt)
    root.addFilter(flt)


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    """Build the app. With no arguments (production, ``uvicorn --factory``) real services are wired."""
    if settings is None:
        from app.config import get_settings
        from app.container import build_container

        settings = get_settings()
        container = build_container(settings)

    install_log_redaction(settings)
    app = FastAPI(title="Multimodal RAG API", version="1.0.0")
    app.state.settings = settings
    app.state.rate_limiter = RateLimiter(settings.rate_limit_per_minute)
    if container is not None:
        app.state.container = container
        app.state.db_ping = container.db_ping

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
        allow_credentials=False,
        expose_headers=["X-Request-ID", "Retry-After"],
    )
    install_error_handlers(app)

    @app.middleware("http")
    async def limit_request_size(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        length = request.headers.get("content-length", "")
        if length.isdigit() and int(length) > MAX_REQUEST_BYTES:
            return JSONResponse(
                status_code=413,
                content=envelope(
                    "FILE_TOO_LARGE", "The upload is larger than the largest allowed file (20 MB)."
                ),
            )
        return await call_next(request)

    app.include_router(routes_health.router, prefix="/api")
    app.include_router(routes_files.router, prefix="/api")
    app.include_router(routes_search.router, prefix="/api")
    app.include_router(routes_chat.router, prefix="/api")
    return app
