"""Unified LLM client interface supporting OpenAI, Gemini, and local compatible endpoints."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

TRANSIENT_STATUS_CODES = frozenset({502, 503, 504})


class LLMClient:
    """Manages structured inference calls with bounded transient retries and fail-safe fallbacks."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        enabled: bool | None = None,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.5,
    ) -> None:
        self.api_key = api_key or getattr(settings, "llm_api_key", None)
        self.base_url = base_url or getattr(settings, "llm_base_url", None)
        self.model = getattr(settings, "llm_model_name", "gpt-4o-mini")
        self.enabled = (
            bool(getattr(settings, "ai_features_enabled", False))
            if enabled is None
            else enabled
        )
        self.timeout_seconds = float(getattr(settings, "llm_timeout_seconds", 30))
        self.max_input_chars = getattr(settings, "llm_max_input_chars", 12000)
        self.max_retries = max(0, max_retries)
        self.backoff_base_seconds = max(0.0, backoff_base_seconds)

    def is_configured(self) -> bool:
        return self.enabled and bool(self.api_key)

    async def generate_structured_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any] | None = None,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        """Request structured JSON with bounded retries on transient 502/503/504 errors."""
        if not self.is_configured():
            logger.info("LLM API key not configured; falling back to offline heuristic processor.")
            return {}
        if len(system_prompt) + len(user_prompt) > self.max_input_chars:
            raise ValueError("LLM input exceeds the configured character limit.")

        from openai import APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        max_attempts = 1 + self.max_retries
        deadline = time.monotonic() + self.timeout_seconds

        client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=self.timeout_seconds,
            max_retries=0,
        )

        for attempt in range(1, max_attempts + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logger.error(
                    "LLM request timed out before attempt %d/%d (model=%s).",
                    attempt,
                    max_attempts,
                    self.model,
                )
                return {}

            try:
                response = await client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    response_format={"type": "json_object"},
                    timeout=remaining,
                )
                content = response.choices[0].message.content or "{}"
                return json.loads(content)
            except APIStatusError as exc:
                status_code = exc.status_code
                is_transient = status_code in TRANSIENT_STATUS_CODES
                if is_transient and attempt < max_attempts:
                    delay = min(
                        self.backoff_base_seconds * (2 ** (attempt - 1)),
                        max(0.0, deadline - time.monotonic()),
                    )
                    logger.warning(
                        "LLM transient HTTP %s on attempt %d/%d (model=%s); retrying in %.2fs.",
                        status_code,
                        attempt,
                        max_attempts,
                        self.model,
                        delay,
                    )
                    if delay > 0:
                        await asyncio.sleep(delay)
                    continue
                logger.error(
                    "LLM request failed with HTTP %s (%s) on attempt %d/%d (model=%s).",
                    status_code,
                    type(exc).__name__,
                    attempt,
                    max_attempts,
                    self.model,
                )
                return {}
            except (APITimeoutError, APIConnectionError) as exc:
                if attempt < max_attempts:
                    delay = min(
                        self.backoff_base_seconds * (2 ** (attempt - 1)),
                        max(0.0, deadline - time.monotonic()),
                    )
                    logger.warning(
                        "LLM transient %s on attempt %d/%d (model=%s); retrying in %.2fs.",
                        type(exc).__name__,
                        attempt,
                        max_attempts,
                        self.model,
                        delay,
                    )
                    if delay > 0:
                        await asyncio.sleep(delay)
                    continue
                logger.error(
                    "LLM request failed with %s after %d attempts (model=%s).",
                    type(exc).__name__,
                    attempt,
                    self.model,
                )
                return {}
            except Exception as exc:
                logger.error(
                    "LLM generation failed with %s on attempt %d/%d (model=%s).",
                    type(exc).__name__,
                    attempt,
                    max_attempts,
                    self.model,
                )
                return {}

        return {}
