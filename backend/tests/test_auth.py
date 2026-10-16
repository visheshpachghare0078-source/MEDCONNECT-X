from fastapi.testclient import TestClient

from app.main import app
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
