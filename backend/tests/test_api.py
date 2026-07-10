"""API smoke tests. Skipped automatically when API deps aren't installed
(unit environments); CI installs the full requirements and runs them."""
import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("strawberry")
pytest.importorskip("asyncpg")

from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="module")
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_openapi_includes_spec_endpoints(client):
    spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    for expected in ("/campaigns", "/campaigns/{campaign_id}", "/platforms",
                     "/platforms/{platform_id}", "/search", "/stats", "/feedback"):
        assert expected in paths, f"missing {expected}"
