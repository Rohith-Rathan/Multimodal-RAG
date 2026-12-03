from __future__ import annotations

import pytest

from app.config import ConfigError, Settings, load_settings


@pytest.fixture(scope="session")
def live_settings() -> Settings:
    """Real settings from backend/.env. Live tests are skipped when it is not configured."""
    try:
        return load_settings()
    except ConfigError as exc:
        pytest.skip(f"live configuration missing: {exc}")
