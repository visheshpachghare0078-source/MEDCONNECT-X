from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.audit_event import AuditEvent
from app.models.privacy_request import PrivacyRequest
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


def test_users_can_create_structured_requests_and_only_list_their_own() -> None:
    patient_id, patient_headers = _create_user("patient")
    doctor_id, doctor_headers = _create_user("doctor")

    created = []
    for request_type in ("access", "correction", "deletion"):
        response = client.post(
            "/api/v1/privacy/requests",
            headers=patient_headers,
            json={"request_type": request_type},
        )
        assert response.status_code == 201
        payload = response.json()
        assert payload["request_type"] == request_type
        assert payload["status"] == "received"
        assert set(payload) == {
            "id", "request_type", "status", "created_at", "updated_at", "resolved_at",
            "export_completed_at", "description", "admin_notes",
        }
        created.append(payload)

    doctor_request = client.post(
        "/api/v1/privacy/requests",
        headers=doctor_headers,
        json={"request_type": "access", "details": "must not be persisted"},
    )
    assert doctor_request.status_code == 201
    assert "details" not in doctor_request.json()

    patient_list = client.get("/api/v1/privacy/requests", headers=patient_headers)
    doctor_list = client.get("/api/v1/privacy/requests", headers=doctor_headers)
    assert patient_list.status_code == 200
    assert {item["id"] for item in patient_list.json()} == {
        item["id"] for item in created
    }
    assert doctor_list.status_code == 200
    assert [item["id"] for item in doctor_list.json()] == [doctor_request.json()["id"]]
    assert patient_id != doctor_id


def test_privacy_request_routes_require_patient_or_doctor_role() -> None:
    _, admin_headers = _create_user("admin")

    create_response = client.post(
        "/api/v1/privacy/requests",
        headers=admin_headers,
        json={"request_type": "deletion"},
    )
    list_response = client.get("/api/v1/privacy/requests", headers=admin_headers)

    assert create_response.status_code == 403
    assert list_response.status_code == 403


def test_privacy_request_creation_is_rate_limited() -> None:
    _, headers = _create_user("patient")

    responses = [
        client.post(
            "/api/v1/privacy/requests",
            headers=headers,
            json={"request_type": "access"},
        )
        for _ in range(6)
    ]

    assert [response.status_code for response in responses] == [
        201, 201, 201, 201, 201, 429
    ]


def test_admin_review_enforces_status_transitions_and_audits_them() -> None:
    patient_id, patient_headers = _create_user("patient")
    admin_id, admin_headers = _create_user("admin")
    created = client.post(
        "/api/v1/privacy/requests",
        headers=patient_headers,
        json={"request_type": "correction"},
    )
    request_id = created.json()["id"]

    started = client.patch(
        f"/api/v1/admin/privacy-requests/{request_id}",
        headers=admin_headers,
        json={"status": "in_review"},
    )
    completed = client.patch(
        f"/api/v1/admin/privacy-requests/{request_id}",
        headers=admin_headers,
        json={"status": "completed"},
    )
    invalid_transition = client.patch(
        f"/api/v1/admin/privacy-requests/{request_id}",
        headers=admin_headers,
        json={"status": "in_review"},
    )
    assert started.status_code == 200
    assert started.json()["status"] == "in_review"
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["resolved_at"] is not None
    assert invalid_transition.status_code == 409

    with SessionLocal() as session:
        events = session.query(AuditEvent).filter_by(
            resource_type="privacy_request",
            resource_id=request_id,
        ).all()
    assert {event.action for event in events} == {
        "privacy_request.created",
        "privacy_request.in_review",
        "privacy_request.completed",
    }
    actors_by_action = {event.action: event.actor_user_id for event in events}
    assert actors_by_action == {
        "privacy_request.created": patient_id,
        "privacy_request.in_review": admin_id,
        "privacy_request.completed": admin_id,
    }


def test_admin_privacy_queue_uses_stable_cursor_pagination() -> None:
    _, patient_headers = _create_user("patient")
    _, admin_headers = _create_user("admin")
    for request_type in ("access", "correction", "deletion"):
        response = client.post(
            "/api/v1/privacy/requests",
            headers=patient_headers,
            json={"request_type": request_type},
        )
        assert response.status_code == 201

    first_page = client.get(
        "/api/v1/admin/privacy-requests?limit=2", headers=admin_headers
    )
    assert first_page.status_code == 200
    assert len(first_page.json()) == 2
    last = first_page.json()[-1]

    second_page = client.get(
        "/api/v1/admin/privacy-requests",
        params={
            "limit": 2,
            "after_created_at": last["created_at"],
            "after_request_id": last["id"],
        },
        headers=admin_headers,
    )
    assert second_page.status_code == 200
    assert len(second_page.json()) == 1
    assert first_page.json()[-1]["id"] != second_page.json()[0]["id"]

    incomplete_cursor = client.get(
        "/api/v1/admin/privacy-requests?after_created_at=2026-10-25T10:00:00Z",
        headers=admin_headers,
    )
    assert incomplete_cursor.status_code == 422
