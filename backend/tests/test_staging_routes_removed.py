from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_staging_debug_and_auto_approval_routes_are_not_exposed() -> None:
    debug = client.get("/api/v1/staging/debug-doctor/test@example.test")
    approve = client.post("/api/v1/staging/approve-doctor/test@example.test")

    assert debug.status_code == 404
    assert approve.status_code == 404
