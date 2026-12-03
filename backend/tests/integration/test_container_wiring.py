from __future__ import annotations

from tests.integration.conftest import Env


def test_services_can_be_replaced_with_fakes(env: Env) -> None:
    assert env.client.get("/api/health/ready").status_code == 200
    assert env.client.app.state.container is env.container  # type: ignore[attr-defined]
    assert env.container.clock() == env.now
