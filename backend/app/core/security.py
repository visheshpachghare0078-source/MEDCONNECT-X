"""Security helpers for hashing and signed auth tokens."""

from __future__ import annotations

import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from app.core.config import settings

PASSWORD_HASH_ITERATIONS = 600_000
LEGACY_DEV_JWT_SECRET = "medconnect-dev-secret-change-me-12345"


def hash_password(password: str) -> str:
    """Hash a password with a unique random salt and a versioned PBKDF2 format."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_HASH_ITERATIONS,
    )
    return f"pbkdf2_sha256${PASSWORD_HASH_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    """Validate a raw password against a stored hash."""
    if password_hash.startswith("pbkdf2_sha256$"):
        try:
            algorithm, iteration_text, salt_hex, digest_hex = password_hash.split("$", 3)
            iterations = int(iteration_text)
            salt = bytes.fromhex(salt_hex)
            expected_digest = bytes.fromhex(digest_hex)
        except (ValueError, TypeError):
            return False

        if (
            algorithm != "pbkdf2_sha256"
            or not 100_000 <= iterations <= 1_000_000
            or len(salt) != 16
            or len(expected_digest) != 32
        ):
            return False

        actual_digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, iterations
        )
        return hmac.compare_digest(actual_digest, expected_digest)

    # Accept hashes created by the previous development scaffold, then upgrade
    # them after a successful login.
    if len(password_hash) == 64:
        legacy_secrets = {LEGACY_DEV_JWT_SECRET}
        if settings.jwt_secret:
            legacy_secrets.add(settings.jwt_secret)
        for secret in legacy_secrets:
            salt = hashlib.sha256(secret.encode("utf-8")).hexdigest()[:16]
            legacy_digest = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
            ).hex()
            if hmac.compare_digest(legacy_digest, password_hash):
                return True
    return False


def create_access_token(
    subject: str, expires_minutes: int = 60, auth_token_version: int = 0
) -> str:
    """Create a JWT access token for an authenticated user."""
    if not settings.jwt_secret:
        raise ValueError("JWT_SECRET is not configured.")

    issued_at = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "jti": str(uuid4()),
        "ver": auth_token_version,
        "iat": int(issued_at.timestamp()),
        "exp": int((issued_at + timedelta(minutes=expires_minutes)).timestamp()),
        "type": "access",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    """Decode and validate an access token."""
    if not settings.jwt_secret:
        raise ValueError("JWT_SECRET is not configured.")
    payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    token_version = payload.get("ver", 0)
    if (
        payload.get("type") != "access"
        or not isinstance(payload.get("sub"), str)
        or not payload["sub"]
        or not isinstance(payload.get("jti"), str)
        or not payload["jti"]
        or not isinstance(payload.get("exp"), int)
        or type(token_version) is not int
        or token_version < 0
    ):
        raise ValueError("Invalid access token claims.")
    return payload
