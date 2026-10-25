from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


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
