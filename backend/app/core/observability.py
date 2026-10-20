"""Optional privacy-filtered error reporting initialization."""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

from app.core.config import settings


def _sanitize_error_event(event: dict, hint: dict) -> dict | None:
    """Strip request payloads and breadcrumbs before forwarding error events."""
    del hint
    event.pop("breadcrumbs", None)
    request = event.get("request")
    if isinstance(request, dict):
        request.pop("data", None)
        request.pop("cookies", None)
        request.pop("query_string", None)
        request.pop("headers", None)
        request.pop("env", None)
        url = request.get("url")
        if isinstance(url, str):
            parsed = urlsplit(url)
            request["url"] = urlunsplit(
                (parsed.scheme, parsed.netloc, parsed.path, "", "")
            )
    event.pop("user", None)
    return event


def initialize_error_reporting() -> None:
    """Enable Sentry only when an operator configures a DSN."""
    if not settings.sentry_dsn:
        return

    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment,
        send_default_pii=False,
        include_local_variables=False,
        traces_sample_rate=settings.sentry_traces_sample_rate,
        before_send=_sanitize_error_event,
        integrations=[FastApiIntegration(transaction_style="endpoint")],
    )
