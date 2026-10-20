"""Structured request logs that avoid health data and credentials."""

from __future__ import annotations

import json
import logging
import sys
import time
from datetime import datetime, timezone
from uuid import uuid4

from app.core.config import settings
from app.services.request_metrics import request_metrics


class _JsonFormatter(logging.Formatter):
    """Serialize only explicitly approved, non-sensitive log fields."""

    _extra_fields = (
        "request_id",
        "method",
        "route",
        "status_code",
        "duration_ms",
        "error_type",
        "security_scope",
        "identity_hash",
        "threshold",
        "window_seconds",
        "retry_after_seconds",
    )

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname.lower(),
            "event": record.getMessage(),
        }
        for field in self._extra_fields:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        return json.dumps(payload, separators=(",", ":"), ensure_ascii=True)


def configure_request_logger() -> logging.Logger:
    """Configure one JSON stream for application request events."""
    logger = logging.getLogger("medconnect.request")
    if not getattr(logger, "_medconnect_configured", False):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(_JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        logger._medconnect_configured = True  # type: ignore[attr-defined]
    return logger


def configure_security_logger() -> logging.Logger:
    """Configure structured abuse-signal events with a strict field allowlist."""
    logger = logging.getLogger("medconnect.security")
    if not getattr(logger, "_medconnect_configured", False):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(_JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.WARNING)
        logger.propagate = False
        logger._medconnect_configured = True  # type: ignore[attr-defined]
    return logger


class PrivacyRequestLoggingMiddleware:
    """Attach a correlation ID and emit a minimal structured completion event."""

    def __init__(self, app) -> None:
        self.app = app
        self.logger = configure_request_logger()

    def __getattr__(self, name: str):
        """Preserve access to FastAPI's router and test/dependency attributes."""
        return getattr(self.app, name)

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        started_at = time.perf_counter()
        status_code = 500
        error_type: str | None = None

        async def send_with_request_id(message) -> None:
            nonlocal status_code
            if message.get("type") == "http.response.start":
                status_code = int(message.get("status", 500))
                headers = [
                    (key, value)
                    for key, value in message.get("headers", [])
                    if key.lower() != b"x-request-id"
                ]
                headers.append((b"x-request-id", request_id.encode("ascii")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception as exc:
            error_type = type(exc).__name__
            raise
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            duration_seconds = time.perf_counter() - started_at
            if settings.metrics_enabled:
                request_metrics.observe(
                    scope.get("method", ""), route, status_code, duration_seconds
                )
            fields = {
                "request_id": request_id,
                "method": scope.get("method", ""),
                "route": route,
                "status_code": status_code,
                "duration_ms": round(duration_seconds * 1000, 2),
            }
            if error_type is not None:
                fields["error_type"] = error_type
                self.logger.error("http.request.failed", extra=fields)
            elif status_code >= 500:
                self.logger.error("http.request.completed", extra=fields)
            else:
                self.logger.info("http.request.completed", extra=fields)
