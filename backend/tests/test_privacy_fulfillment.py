"""Tests for privacy request fulfilment: export generation, deletion, and correction."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.audit_event import AuditEvent
from app.models.privacy_request import PrivacyRequest
from app.models.profile import Profile
from app.models.rate_limit_bucket import RateLimitBucket
from app.models.user import User


client = TestClient(app)


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        session.query(PrivacyRequest).delete(synchronize_session=False)
        session.query(AuditEvent).delete(synchronize_session=False)
        session.query(RateLimitBucket).delete(synchronize_session=False)
        session.commit()


def _create_user(role: str) -> tuple[str, dict[str, str]]:
    user_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=user_id,
                email=f"{user_id}@example.test",
                full_name=f"Test {role.title()}",
                role=role,
                password_hash="unused-test-password-hash",
                mfa_secret_encrypted="test-only-encrypted-secret" if role == "admin" else None,
            )
        )
        session.commit()
    token = create_access_token(user_id)
    return user_id, {"Authorization": f"Bearer {token}"}


def _submit_and_advance(patient_headers: dict, admin_headers: dict, request_type: str) -> str:
    """Create a request and move it to in_review; return the request ID."""
    created = client.post(
        "/api/v1/privacy/requests",
        headers=patient_headers,
        json={"request_type": request_type},
    )
    assert created.status_code == 201
    request_id = created.json()["id"]
    advanced = client.patch(
        f"/api/v1/admin/privacy-requests/{request_id}",
        headers=admin_headers,
        json={"status": "in_review"},
    )
    assert advanced.status_code == 200
    return request_id


# ---------------------------------------------------------------------------
# Export generation
# ---------------------------------------------------------------------------

def test_generate_export_marks_request_completed_and_sets_export_timestamp() -> None:
    patient_id, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient_headers, admin_headers, "access")

    response = client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=admin_headers,
        json={"action": "generate_export"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["export_completed_at"] is not None
    assert body["resolved_at"] is not None


def test_generate_export_wrong_request_type_returns_409() -> None:
    _, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient_headers, admin_headers, "deletion")

    response = client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=admin_headers,
        json={"action": "generate_export"},
    )
    assert response.status_code == 409


def test_user_can_download_export_after_fulfilment() -> None:
    patient_id, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient_headers, admin_headers, "access")

    client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=admin_headers,
        json={"action": "generate_export"},
    )

    export = client.get(
        f"/api/v1/privacy/requests/{request_id}/export",
        headers=patient_headers,
    )
    assert export.status_code == 200
    body = export.json()
    assert body["user_id"] == patient_id
    assert "profile" in body
    assert "medical_records" in body
    assert "prescriptions" in body
    assert "appointments" in body
    assert "connections" in body
    assert "generated_at" in body


def test_user_cannot_download_export_before_fulfilment() -> None:
    _, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient_headers, admin_headers, "access")

    # Not yet fulfilled
    response = client.get(
        f"/api/v1/privacy/requests/{request_id}/export",
        headers=patient_headers,
    )
    assert response.status_code == 404


def test_user_cannot_download_another_users_export() -> None:
    _, patient1_headers = _create_user("patient")
    patient2_id, patient2_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient1_headers, admin_headers, "access")

    client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=admin_headers,
        json={"action": "generate_export"},
    )

    # patient2 tries to download patient1's export
    response = client.get(
        f"/api/v1/privacy/requests/{request_id}/export",
        headers=patient2_headers,
    )
    assert response.status_code == 403


# ---------------------------------------------------------------------------
# Account deletion
# ---------------------------------------------------------------------------

def test_fulfil_deletion_anonymises_user_and_invalidates_session() -> None:
    patient_id, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient_headers, admin_headers, "deletion")

    response = client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=admin_headers,
        json={"action": "fulfil_deletion", "admin_notes": "Operator confirmed."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["admin_notes"] == "Operator confirmed."

    # The old token should now be invalid because auth_token_version was bumped.
    protected = client.get("/api/v1/privacy/requests", headers=patient_headers)
    assert protected.status_code == 401

    # The user row should be anonymised.
    with SessionLocal() as session:
        user = session.get(User, patient_id)
        assert user is not None
        assert "@deleted.invalid" in user.email
        assert user.full_name is None
        assert user.password_hash == "!deleted"
        assert user.deleted_at is not None
        assert user.anonymized_at is not None


def test_fulfil_deletion_wrong_request_type_returns_409() -> None:
    _, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient_headers, admin_headers, "correction")

    response = client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=admin_headers,
        json={"action": "fulfil_deletion"},
    )
    assert response.status_code == 409


# ---------------------------------------------------------------------------
# Correction fulfilment
# ---------------------------------------------------------------------------

def test_fulfil_correction_marks_request_completed_with_notes() -> None:
    _, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient_headers, admin_headers, "correction")

    response = client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=admin_headers,
        json={"action": "fulfil_correction", "admin_notes": "Name typo corrected in profile."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["admin_notes"] == "Name typo corrected in profile."
    assert body["resolved_at"] is not None


def test_fulfil_correction_wrong_request_type_returns_409() -> None:
    _, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient_headers, admin_headers, "access")

    response = client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=admin_headers,
        json={"action": "fulfil_correction"},
    )
    assert response.status_code == 409


# ---------------------------------------------------------------------------
# Common guard: fulfilment requires in_review status
# ---------------------------------------------------------------------------

def test_fulfil_requires_in_review_status() -> None:
    _, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")

    # Create request but do NOT advance to in_review
    created = client.post(
        "/api/v1/privacy/requests",
        headers=patient_headers,
        json={"request_type": "correction"},
    )
    request_id = created.json()["id"]

    response = client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=admin_headers,
        json={"action": "fulfil_correction"},
    )
    assert response.status_code == 409


def test_fulfil_non_admin_is_forbidden() -> None:
    _, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient_headers, admin_headers, "deletion")

    response = client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=patient_headers,
        json={"action": "fulfil_deletion"},
    )
    assert response.status_code == 403


def test_fulfil_unknown_request_id_returns_404() -> None:
    _, admin_headers = _create_user("admin")

    response = client.post(
        "/api/v1/admin/privacy-requests/does-not-exist/fulfil",
        headers=admin_headers,
        json={"action": "fulfil_correction"},
    )
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------

def test_fulfil_deletion_emits_audit_events() -> None:
    patient_id, patient_headers = _create_user("patient")
    admin_id, admin_headers = _create_user("admin")
    request_id = _submit_and_advance(patient_headers, admin_headers, "deletion")

    client.post(
        f"/api/v1/admin/privacy-requests/{request_id}/fulfil",
        headers=admin_headers,
        json={"action": "fulfil_deletion"},
    )

    with SessionLocal() as session:
        events = (
            session.query(AuditEvent)
            .filter(AuditEvent.actor_user_id == admin_id)
            .all()
        )
    actions = {e.action for e in events}
    assert "privacy_request.fulfilled" in actions
    assert "privacy_request.account_anonymized" in actions
