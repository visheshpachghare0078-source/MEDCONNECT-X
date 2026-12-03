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


def test_staging_readiness_allows_disabled_scanner_when_storage_configured(monkeypatch) -> None:
    monkeypatch.setattr(settings, "environment", "staging")
    monkeypatch.setattr(settings, "database_url", "sqlite:///./test.db")
    monkeypatch.setattr(settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(settings, "supabase_service_role_key", "service-role-test")
    monkeypatch.setattr(settings, "medical_document_scan_enabled", False)

    response = client.get("/api/v1/ready")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["medical_document_storage_configured"] is True
    assert payload["medical_document_scanner_required"] is False
    assert payload["medical_document_scanner_connected"] is None


def test_staging_readiness_requires_scanner_when_scan_enabled(monkeypatch) -> None:
    monkeypatch.setattr(settings, "environment", "staging")
    monkeypatch.setattr(settings, "database_url", "sqlite:///./test.db")
    monkeypatch.setattr(settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(settings, "supabase_service_role_key", "service-role-test")
    monkeypatch.setattr(settings, "medical_document_scan_enabled", True)
    monkeypatch.setattr(
        "app.api.v1.routes.system.MedicalDocumentScanner.is_available",
        staticmethod(lambda: False),
    )

    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "not_ready"
    assert payload["medical_document_scanner_required"] is True
    assert payload["medical_document_scanner_connected"] is False


def test_production_readiness_always_requires_scanner_when_storage_configured(monkeypatch) -> None:
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "database_url", "sqlite:///./test.db")
    monkeypatch.setattr(settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(settings, "supabase_service_role_key", "service-role-test")
    monkeypatch.setattr(settings, "medical_document_scan_enabled", False)
    monkeypatch.setattr(
        "app.api.v1.routes.system.MedicalDocumentScanner.is_available",
        staticmethod(lambda: False),
    )

    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "not_ready"
    assert payload["medical_document_scanner_required"] is True
    assert payload["medical_document_scanner_connected"] is False
