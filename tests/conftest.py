import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings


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
