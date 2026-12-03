"""Dependency providers. Tests replace them via ``app.dependency_overrides``."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Request

from app.config import Settings
from app.container import Container
from app.errors import DatabaseFailedError


def get_settings_dep(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_db_ping(request: Request) -> Callable[[], None]:
    """Returns a callable that raises when the database is unreachable."""
    ping: Callable[[], None] | None = getattr(request.app.state, "db_ping", None)
    if ping is None:

        def _not_configured() -> None:
            raise DatabaseFailedError("Database is not configured.")

        return _not_configured
    return ping


def get_container(request: Request) -> Container:
    container: Container | None = getattr(request.app.state, "container", None)
    if container is None:
        raise DatabaseFailedError("Services are not configured.")
    return container
