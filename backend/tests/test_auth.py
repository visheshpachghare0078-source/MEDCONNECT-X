from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal
from app.main import app
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService


client = TestClient(app)


def setup_function() -> None:
    AuthService.reset()


def test_register_and_login_flow() -> None:
    response = client.post(
        "/api/v1/register",
        json={
            "email": "doctor@example.com",
            "password": "strongpassword123",
            "full_name": "Dr. Ada",
            "role": "doctor",
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["user"]["email"] == "doctor@example.com"
    assert payload["user"]["role"] == "doctor"
    assert payload["access_token"]

    login_response = client.post(
        "/api/v1/login",
        json={
            "email": "doctor@example.com",
            "password": "strongpassword123",
        },
    )

    assert login_response.status_code == 200
    assert login_response.json()["user"]["email"] == "doctor@example.com"


def test_login_rejects_bad_credentials() -> None:
    response = client.post(
        "/api/v1/login",
        json={
            "email": "missing@example.com",
            "password": "doesnotmatter",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_registration_maps_concurrent_duplicate_email_to_conflict(monkeypatch) -> None:
    email = "race@example.test"
    with SessionLocal() as session:
        session.add(
            User(
                id="existing-race-user",
                email=email,
                full_name="Synthetic User",
                role="patient",
                password_hash="test-only-hash",
            )
        )
        session.commit()

    original_get_by_email = UserRepository.get_by_email
    calls = 0

    def miss_once(repository, value):
        nonlocal calls
        calls += 1
        if calls == 1:
            return None
        return original_get_by_email(repository, value)

    def unique_violation(*args, **kwargs):
        raise IntegrityError("insert user", {}, RuntimeError("unique constraint"))

    monkeypatch.setattr(UserRepository, "get_by_email", miss_once)
    monkeypatch.setattr(UserRepository, "create", unique_violation)

    response = client.post(
        "/api/v1/register",
        json={"email": email, "password": "synthetic-password", "role": "patient"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "A user with this email already exists."
    assert calls == 2


def test_deleted_user_cannot_log_in() -> None:
    from datetime import datetime, timezone

    from app.core.security import hash_password

    with SessionLocal() as session:
        session.add(
            User(
                id="deleted-test-user",
                email="deleted@example.test",
                full_name=None,
                role="patient",
                password_hash=hash_password("synthetic-password"),
                deleted_at=datetime.now(timezone.utc),
            )
        )
        session.commit()

    response = client.post(
        "/api/v1/login",
        json={"email": "deleted@example.test", "password": "synthetic-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_profile_flow() -> None:
    register_response = client.post(
        "/api/v1/register",
        json={
            "email": "patient@example.com",
            "password": "strongpassword123",
            "full_name": "Jane Doe",
            "role": "patient",
        },
    )

    assert register_response.status_code == 201
    token = register_response.json()["access_token"]

    create_response = client.post(
        "/api/v1/profile",
        json={
            "display_name": "Jane Doe",
            "specialty": "Primary Care",
            "bio": "Interested in preventive care.",
            "phone_number": "+15550000000",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert create_response.status_code == 201
    payload = create_response.json()
    assert payload["display_name"] == "Jane Doe"
    assert payload["specialty"] == "Primary Care"

    get_response = client.get(
        "/api/v1/profile",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert get_response.status_code == 200
    assert get_response.json()["phone_number"] == "+15550000000"
