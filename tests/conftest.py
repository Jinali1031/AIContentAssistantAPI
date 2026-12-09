import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings
from app.core.rate_limit import reset_rate_limit_store


@pytest.fixture
def client():
    with TestClient(
        app,
        headers={"X-API-Key": settings.API_ACCESS_KEY},
    ) as test_client:
        yield test_client


@pytest.fixture
def unauthenticated_client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def reset_rate_limits():
    reset_rate_limit_store()
    yield
    reset_rate_limit_store()


@pytest.fixture(autouse=True)
def isolate_usage_db(tmp_path, monkeypatch):
    monkeypatch.setattr(
        settings,
        "USAGE_DB_PATH",
        str(tmp_path / "usage_test.db"),
    )
