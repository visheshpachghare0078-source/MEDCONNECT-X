from urllib.error import URLError

import pytest

from app.core.config import settings
from app.services.errors import (
    MedicalDocumentMalwareDetectedError,
    MedicalDocumentScanUnavailableError,
)
from app.services import medical_document_scanner as scanner_module
from app.services.medical_document_scanner import MedicalDocumentScanner


def _configure_http_scanner(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "medical_document_scanner_url", "https://scanner.example.test")
    monkeypatch.setattr(settings, "medical_document_scanner_token", "t" * 40)
    monkeypatch.setattr(settings, "medical_document_scanner_host", None)


def test_http_scanner_sends_binary_document_with_bearer_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_http_scanner(monkeypatch)
    captured: dict[str, object] = {}

    class Response:
        status = 204

        def __enter__(self) -> "Response":
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    def fake_urlopen(request: object, timeout: int) -> Response:
        captured["url"] = request.full_url  # type: ignore[attr-defined]
        captured["auth"] = request.get_header("Authorization")  # type: ignore[attr-defined]
        captured["body"] = request.data  # type: ignore[attr-defined]
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr(scanner_module, "urlopen", fake_urlopen)
    MedicalDocumentScanner.scan(b"synthetic test bytes")

    assert captured == {
        "url": "https://scanner.example.test/scan",
        "auth": f"Bearer {'t' * 40}",
        "body": b"synthetic test bytes",
        "timeout": settings.medical_document_scanner_timeout_seconds,
    }


def test_http_scanner_rejects_infected_document(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure_http_scanner(monkeypatch)
    monkeypatch.setattr(MedicalDocumentScanner, "_http_request", lambda *_args: 422)

    with pytest.raises(MedicalDocumentMalwareDetectedError):
        MedicalDocumentScanner.scan(b"synthetic test bytes")


def test_http_scanner_fails_closed_when_gateway_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_http_scanner(monkeypatch)

    def unavailable(*_args: object) -> int:
        raise MedicalDocumentScanUnavailableError("unavailable")

    monkeypatch.setattr(MedicalDocumentScanner, "_http_request", unavailable)
    with pytest.raises(MedicalDocumentScanUnavailableError):
        MedicalDocumentScanner.scan(b"synthetic test bytes")
    assert MedicalDocumentScanner.is_available() is False


def test_http_scanner_wraps_network_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure_http_scanner(monkeypatch)

    def fake_urlopen(*_args: object, **_kwargs: object) -> None:
        raise URLError("offline")

    monkeypatch.setattr(scanner_module, "urlopen", fake_urlopen)
    with pytest.raises(MedicalDocumentScanUnavailableError):
        MedicalDocumentScanner.scan(b"synthetic test bytes")


def test_upload_bypasses_scan_only_when_staging_disables_it(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace
    from app.services import medical_document_service as doc_svc_mod
    from app.services.medical_document_service import MedicalDocumentService

    class _DummySession:
        def __enter__(self):
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def get(self, *_args: object) -> object:
            return SimpleNamespace(id="rec-1", patient_id="pat-1")

        def add(self, *_args: object) -> None:
            return None

        def commit(self) -> None:
            return None

        def refresh(self, *_args: object) -> None:
            return None

    monkeypatch.setattr(doc_svc_mod, "init_db", lambda: None)
    monkeypatch.setattr(doc_svc_mod, "SessionLocal", lambda: _DummySession())
    monkeypatch.setattr(MedicalDocumentService, "_authorized_record", classmethod(lambda *_a: None))
    monkeypatch.setattr(doc_svc_mod.AuditService, "record", lambda *_a, **_kw: None)
    monkeypatch.setattr(settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(settings, "supabase_service_role_key", "service-role-test")
    monkeypatch.setattr(settings, "medical_document_scan_enabled", False)

    scan_called = {"count": 0}
    monkeypatch.setattr(
        doc_svc_mod.MedicalDocumentScanner,
        "scan",
        staticmethod(lambda _b: scan_called.__setitem__("count", scan_called["count"] + 1)),
    )
    monkeypatch.setattr(
        doc_svc_mod.MedicalDocumentStorage,
        "upload",
        staticmethod(lambda **_kw: None),
    )

    monkeypatch.setattr(settings, "environment", "staging")
    patient = SimpleNamespace(id="pat-1", role="patient")
    MedicalDocumentService.upload(
        patient,  # type: ignore[arg-type]
        medical_record_id="rec-1",
        content_type="image/png",
        content=b"\x89PNG\r\n\x1a\nsynthetic",
    )
    assert scan_called["count"] == 0

    monkeypatch.setattr(settings, "environment", "production")
    MedicalDocumentService.upload(
        patient,  # type: ignore[arg-type]
        medical_record_id="rec-1",
        content_type="image/png",
        content=b"\x89PNG\r\n\x1a\nsynthetic",
    )
    assert scan_called["count"] == 1

    # Also verify production fails closed when scanner is unavailable
    monkeypatch.undo()
    monkeypatch.setattr(doc_svc_mod, "init_db", lambda: None)
    monkeypatch.setattr(doc_svc_mod, "SessionLocal", lambda: _DummySession())
    monkeypatch.setattr(MedicalDocumentService, "_authorized_record", classmethod(lambda *_a: None))
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(settings, "supabase_service_role_key", "service-role-test")
    monkeypatch.setattr(settings, "medical_document_scan_enabled", False)
    monkeypatch.setattr(settings, "medical_document_scanner_url", None)
    monkeypatch.setattr(settings, "medical_document_scanner_host", None)
    with pytest.raises(MedicalDocumentScanUnavailableError):
        MedicalDocumentService.upload(
            patient,  # type: ignore[arg-type]
            medical_record_id="rec-1",
            content_type="image/png",
            content=b"\x89PNG\r\n\x1a\nsynthetic",
        )
