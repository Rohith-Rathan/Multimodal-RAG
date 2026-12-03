from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from pymongo.errors import ServerSelectionTimeoutError

from app.errors import DatabaseFailedError
from app.repositories.db import Database


def test_ping_maps_driver_errors() -> None:
    client = MagicMock()
    client.admin.command.side_effect = ServerSelectionTimeoutError("mongodb+srv://u:pw@host unreachable")
    with pytest.raises(DatabaseFailedError) as err:
        Database(client, "db").ping()
    assert "pw@" not in err.value.message


def test_ping_ok() -> None:
    client = MagicMock()
    Database(client, "db").ping()
    client.admin.command.assert_called_once_with("ping")
