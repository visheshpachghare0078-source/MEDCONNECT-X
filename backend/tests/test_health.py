from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app, create_app


client = TestClient(app)


def test_health_check() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "medconnect-x-api"}


def test_readiness_check() -> None:
    response = client.get("/api/v1/ready")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "medconnect-x-api"
    assert payload["environment"] == "development"
    assert payload["database_configured"] is bool(settings.database_url)


def test_service_info() -> None:
    response = client.get("/api/v1/info")

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "MEDCONNECT X API"
    assert payload["version"] == "0.1.0"
    assert payload["environment"] == "development"
    assert payload["docs_available"] is True


def test_development_docs_are_available() -> None:
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_non_development_docs_are_disabled(monkeypatch) -> None:
    monkeypatch.setattr(settings, "environment", "staging")
    staging_app = create_app()
    inner_app = staging_app.app

    assert inner_app.docs_url is None
    assert inner_app.redoc_url is None
    assert inner_app.openapi_url is None
