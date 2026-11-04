import asyncio

import pytest

from app.ai.llm_client import LLMClient


def test_llm_client_is_disabled_by_default(monkeypatch):
    monkeypatch.setattr("app.ai.llm_client.settings.ai_features_enabled", False)

    client = LLMClient(api_key="test-key")

    assert client.is_configured() is False
    assert asyncio.run(
        client.generate_structured_json("system", "user")
    ) == {}


def test_llm_client_rejects_oversized_input(monkeypatch):
    monkeypatch.setattr("app.ai.llm_client.settings.ai_features_enabled", True)
    monkeypatch.setattr("app.ai.llm_client.settings.llm_max_input_chars", 10)

    client = LLMClient(api_key="test-key")

    with pytest.raises(ValueError, match="character limit"):
        asyncio.run(client.generate_structured_json("system", "input is too long"))
