"""Focused tests for Gemini 503 retries, local guide fallback, and non-retryable 4xx errors."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import httpx
import openai
from fastapi.testclient import TestClient

from app.ai.llm_client import LLMClient
from app.api.v1.routes import clinical_intelligence
from app.core.security import create_access_token
from app.db.session import SessionLocal, init_db
from app.main import app
from app.models.rate_limit_bucket import RateLimitBucket
from app.models.user import User

client = TestClient(app)


def setup_function() -> None:
    init_db()
    with SessionLocal() as session:
        session.query(RateLimitBucket).delete(synchronize_session=False)
        session.commit()


def _patient_headers() -> dict[str, str]:
    patient_id = str(uuid4())
    with SessionLocal() as session:
        session.add(
            User(
                id=patient_id,
                email=f"nav-{patient_id}@example.test",
                full_name="Navigator Patient",
                role="patient",
                password_hash="test-only-hash",
            )
        )
        session.commit()
    return {"Authorization": f"Bearer {create_access_token(patient_id)}"}


def _api_status_error(status_code: int, message: str = "Upstream error") -> openai.APIStatusError:
    request = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
    response = httpx.Response(status_code=status_code, request=request)
    return openai.APIStatusError(message=message, response=response, body=None)


def _fake_completion(content: str) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


def test_transient_503_retries_and_succeeds(monkeypatch) -> None:
    attempts = 0

    class FakeCompletions:
        async def create(self, **kwargs):
            nonlocal attempts
            attempts += 1
            if attempts < 3:
                raise _api_status_error(503, "Service Unavailable")
            return _fake_completion('{"answer": "Open the Visits tab to book an appointment."}')

    class FakeAsyncOpenAI:
        def __init__(self, **kwargs) -> None:
            assert kwargs.get("max_retries") == 0
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr(openai, "AsyncOpenAI", FakeAsyncOpenAI)

    llm = LLMClient(
        api_key="secret-gemini-key",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        enabled=True,
        max_retries=2,
        backoff_base_seconds=0.0,
    )
    result = asyncio.run(llm.generate_structured_json("system", "how do I book an appointment?"))

    assert attempts == 3
    assert result == {"answer": "Open the Visits tab to book an appointment."}


def test_persistent_503_on_primary_recovers_with_gemini_fallback_model(monkeypatch) -> None:
    models_called: list[str] = []

    class FakeCompletions:
        async def create(self, **kwargs):
            models_called.append(kwargs["model"])
            if kwargs["model"] != "gemini-2.5-flash":
                raise _api_status_error(503, "Primary model overloaded")
            return _fake_completion('{"answer": "Go to Find care to search for a doctor."}')

    class FakeAsyncOpenAI:
        def __init__(self, **kwargs) -> None:
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr(openai, "AsyncOpenAI", FakeAsyncOpenAI)
    monkeypatch.setattr(clinical_intelligence.settings, "care_navigator_enabled", True)

    test_llm = LLMClient(
        api_key="secret-gemini-key",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        enabled=True,
        max_retries=2,
        backoff_base_seconds=0.0,
    )
    monkeypatch.setattr(clinical_intelligence, "care_navigator_llm_client", test_llm)

    res = client.post(
        "/api/v1/ai/care-navigator/chat",
        headers=_patient_headers(),
        json={"message": "How do I find a doctor?", "history": []},
    )

    assert res.status_code == 200, res.text
    assert models_called == [
        test_llm.model,
        test_llm.model,
        test_llm.model,
        "gemini-2.5-flash",
    ]
    assert res.json()["answer"] == "Go to Find care to search for a doctor."


def test_persistent_503_returns_local_guide_fallback_instead_of_502(monkeypatch) -> None:
    attempts = 0

    class FakeCompletions:
        async def create(self, **kwargs):
            nonlocal attempts
            attempts += 1
            raise _api_status_error(503, "Service Unavailable")

    class FakeAsyncOpenAI:
        def __init__(self, **kwargs) -> None:
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr(openai, "AsyncOpenAI", FakeAsyncOpenAI)
    monkeypatch.setattr(clinical_intelligence.settings, "care_navigator_enabled", True)

    test_llm = LLMClient(
        api_key="secret-gemini-key",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        enabled=True,
        max_retries=2,
        backoff_base_seconds=0.0,
    )
    monkeypatch.setattr(clinical_intelligence, "care_navigator_llm_client", test_llm)

    res = client.post(
        "/api/v1/ai/care-navigator/chat",
        headers=_patient_headers(),
        json={"message": "How do I book an appointment?", "history": []},
    )

    assert res.status_code == 200, res.text
    assert attempts == 4
    body = res.json()
    assert "find care" in body["answer"].lower() or "appointment" in body["answer"].lower()
    assert "temporarily unavailable" not in body["answer"].lower()
    assert len(body["sources"]) >= 1
    assert body["sources"][0]["title"]
    assert body["sources"][0]["action_tab"] is not None
    assert body["sources"][0]["action_label"] is not None


def test_permanent_4xx_error_does_not_retry_and_never_logs_secrets(monkeypatch, caplog) -> None:
    attempts = 0

    class FakeCompletions:
        async def create(self, **kwargs):
            nonlocal attempts
            attempts += 1
            raise _api_status_error(401, "Invalid API key")

    class FakeAsyncOpenAI:
        def __init__(self, **kwargs) -> None:
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr(openai, "AsyncOpenAI", FakeAsyncOpenAI)
    monkeypatch.setattr(clinical_intelligence.settings, "care_navigator_enabled", True)

    secret_key = "super-secret-gemini-api-key-123"
    prompt_marker = "CONFIDENTIAL_PROMPT_MARKER"
    test_llm = LLMClient(
        api_key=secret_key,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        enabled=True,
        max_retries=2,
        backoff_base_seconds=0.0,
    )
    monkeypatch.setattr(clinical_intelligence, "care_navigator_llm_client", test_llm)

    with caplog.at_level("WARNING"):
        res = client.post(
            "/api/v1/ai/care-navigator/chat",
            headers=_patient_headers(),
            json={"message": f"How do I book an appointment? {prompt_marker}", "history": []},
        )

    assert attempts == 1
    assert res.status_code == 200, res.text
    assert len(res.json()["sources"]) >= 1
    assert secret_key not in caplog.text
    assert prompt_marker not in caplog.text


def test_care_navigator_preserves_clinical_safety_redirect(monkeypatch) -> None:
    monkeypatch.setattr(clinical_intelligence.settings, "care_navigator_enabled", True)

    res = client.post(
        "/api/v1/ai/care-navigator/chat",
        headers=_patient_headers(),
        json={"message": "I have chest pain and fever, what medicine should I take?", "history": []},
    )
    assert res.status_code == 200, res.text
    assert "can’t assess symptoms" in res.json()["answer"]
    assert res.json()["sources"] == []


def test_care_navigator_answers_general_questions_when_llm_configured(monkeypatch) -> None:
    class FakeCompletions:
        async def create(self, **kwargs):
            return _fake_completion(
                '{"answer": "I cannot check live weather directly, try a weather app."}'
            )

    class FakeAsyncOpenAI:
        def __init__(self, **kwargs) -> None:
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr(openai, "AsyncOpenAI", FakeAsyncOpenAI)
    monkeypatch.setattr(clinical_intelligence.settings, "care_navigator_enabled", True)

    test_llm = LLMClient(
        api_key="secret-gemini-key",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        enabled=True,
        max_retries=0,
        backoff_base_seconds=0.0,
    )
    monkeypatch.setattr(clinical_intelligence, "care_navigator_llm_client", test_llm)

    res = client.post(
        "/api/v1/ai/care-navigator/chat",
        headers=_patient_headers(),
        json={"message": "what is the weather today", "history": []},
    )
    assert res.status_code == 200, res.text
    assert "cannot check live weather" in res.json()["answer"].lower()
    assert res.json()["sources"] == []
