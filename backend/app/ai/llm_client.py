"""Unified LLM client interface supporting OpenAI, Gemini, and local compatible endpoints."""

from __future__ import annotations

import json
import logging
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Manages structured inference calls with fail-safe fallbacks."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        enabled: bool | None = None,
    ) -> None:
        self.api_key = api_key or getattr(settings, "llm_api_key", None)
        self.base_url = base_url or getattr(settings, "llm_base_url", None)
        self.model = getattr(settings, "llm_model_name", "gpt-4o-mini")
        self.enabled = (
            bool(getattr(settings, "ai_features_enabled", False))
            if enabled is None
            else enabled
        )
        self.timeout_seconds = getattr(settings, "llm_timeout_seconds", 30)
        self.max_input_chars = getattr(settings, "llm_max_input_chars", 12000)

    def is_configured(self) -> bool:
        return self.enabled and bool(self.api_key)

    async def generate_structured_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any] | None = None,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        """Request structured JSON with failover to heuristic rule engines when unconfigured."""
        if not self.is_configured():
            logger.info("LLM API key not configured; falling back to offline heuristic processor.")
            return {}
        if len(system_prompt) + len(user_prompt) > self.max_input_chars:
            raise ValueError("LLM input exceeds the configured character limit.")

        try:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=self.timeout_seconds,
            )
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]

            response = await client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or "{}"
            return json.loads(content)
        except Exception as exc:
            logger.error("LLM generation encountered an error: %s", exc)
            return {}
