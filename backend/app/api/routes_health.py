from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Depends

from app.api.deps import get_db_ping
from app.errors import AppError, NotReadyError

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
def readiness(ping: Callable[[], None] = Depends(get_db_ping)) -> dict[str, str]:
    try:
        ping()
    except AppError as exc:
        raise NotReadyError("Service is not ready: database unreachable.") from exc
    except Exception as exc:  # noqa: BLE001
        raise NotReadyError("Service is not ready: database unreachable.") from exc
    return {"status": "ready"}
