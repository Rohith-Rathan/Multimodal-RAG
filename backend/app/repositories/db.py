"""MongoDB connection (the only module that creates the client)."""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import Any

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from app.config import Settings
from app.errors import DatabaseFailedError


def map_db_errors[F: Callable[..., Any]](func: F) -> F:
    """Convert driver errors into DATABASE_FAILED without leaking driver messages."""

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except PyMongoError as exc:
            raise DatabaseFailedError("The database is temporarily unavailable. Please try again.") from exc

    return wrapper  # type: ignore[return-value]


class Database:
    def __init__(self, client: MongoClient[Any], db_name: str) -> None:
        self._client = client
        self._db = client[db_name]

    @property
    def files(self) -> Any:
        return self._db["files"]

    @property
    def chunks(self) -> Any:
        return self._db["chunks"]

    @map_db_errors
    def ping(self) -> None:
        self._client.admin.command("ping")


def build_database(settings: Settings) -> Database:
    client: MongoClient[Any] = MongoClient(
        settings.mongodb_uri.get_secret_value(),
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
        socketTimeoutMS=20000,
        retryWrites=True,
        retryReads=True,
        tz_aware=True,
    )
    return Database(client, settings.mongodb_db)
