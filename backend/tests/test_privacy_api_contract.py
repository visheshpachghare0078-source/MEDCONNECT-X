import json
from pathlib import Path

from app.main import app


def test_privacy_request_contract_matches_checked_openapi_snapshot() -> None:
    snapshot_path = Path(__file__).parents[1] / "openapi.json"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    runtime = app.openapi()
    path = "/api/v1/privacy/requests"
    request_schema = "#/components/schemas/PrivacyRequestCreate"
    response_schema = "#/components/schemas/PrivacyRequestResponse"

    assert set(runtime["paths"][path]) == {"get", "post"}
    assert runtime["paths"][path] == snapshot["paths"][path]
    assert runtime["components"]["schemas"]["PrivacyRequestCreate"] == snapshot[
        "components"
    ]["schemas"]["PrivacyRequestCreate"]
    assert runtime["components"]["schemas"]["PrivacyRequestResponse"] == snapshot[
        "components"
    ]["schemas"]["PrivacyRequestResponse"]
    assert (
        runtime["paths"][path]["post"]["requestBody"]["content"]["application/json"][
            "schema"
        ]["$ref"]
        == request_schema
    )
    assert (
        runtime["paths"][path]["post"]["responses"]["201"]["content"][
            "application/json"
        ]["schema"]["$ref"]
        == response_schema
    )
