"""Short-lived, signed proof of a model suggestion for correction metrics."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from app.core.config import settings
from app.ml.request_category_classifier import MODEL_VERSION
from app.ml.request_category_data import REQUEST_CATEGORIES

TOKEN_LIFETIME_SECONDS = 15 * 60


def _key() -> bytes:
    return hmac.new(
        settings.jwt_secret.encode("utf-8"),
        b"medconnect-x:request-category-feedback:v1",
        hashlib.sha256,
    ).digest()


def issue_suggestion_token(*, user_id: str, category: str | None) -> str:
    payload = {
        "sub": user_id,
        "category": category,
        "model_version": MODEL_VERSION,
        "iat": int(time.time()),
    }
    encoded = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ).decode("ascii").rstrip("=")
    signature = hmac.new(_key(), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


def read_suggestion_token(token: str, *, user_id: str) -> dict[str, Any] | None:
    if len(token) > 2048 or "." not in token:
        return None
    encoded, supplied_signature = token.rsplit(".", 1)
    expected_signature = hmac.new(
        _key(), encoded.encode("ascii", errors="ignore"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(supplied_signature, expected_signature):
        return None
    try:
        padded = encoded + "=" * (-len(encoded) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        issued_at = int(payload["iat"])
        category = payload["category"]
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None
    now = int(time.time())
    if (
        payload.get("sub") != user_id
        or payload.get("model_version") != MODEL_VERSION
        or issued_at > now + 60
        or now - issued_at > TOKEN_LIFETIME_SECONDS
        or (category is not None and category not in REQUEST_CATEGORIES)
    ):
        return None
    return payload
