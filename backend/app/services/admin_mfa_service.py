"""Encrypted TOTP enrollment and verification for administrator accounts."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


class AdminMFAService:
    """Create encrypted RFC 6238 secrets and verify six-digit time codes."""

    PERIOD_SECONDS = 30
    CODE_DIGITS = 6
    CLOCK_SKEW_STEPS = 1

    @classmethod
    def generate_secret(cls) -> str:
        """Generate a random Base32 secret for manual authenticator enrollment."""
        return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")

    @classmethod
    def encrypt_secret(cls, secret: str) -> str:
        """Encrypt an authenticator secret before it is written to the database."""
        return cls._cipher().encrypt(secret.encode("ascii")).decode("ascii")

    @classmethod
    def matching_step(cls, encrypted_secret: str, code: str, now: float | None = None) -> int | None:
        """Return the matched TOTP time step, allowing one step of clock skew."""
        if len(code) != cls.CODE_DIGITS or not code.isascii() or not code.isdigit():
            return None

        try:
            secret = cls._cipher().decrypt(encrypted_secret.encode("ascii")).decode("ascii")
            key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
        except (InvalidToken, UnicodeDecodeError, ValueError) as exc:
            raise RuntimeError("Stored administrator MFA secret cannot be decrypted.") from exc

        current_step = int((time.time() if now is None else now) // cls.PERIOD_SECONDS)
        for step in range(current_step - cls.CLOCK_SKEW_STEPS, current_step + cls.CLOCK_SKEW_STEPS + 1):
            expected = cls._code_for_step(key, step)
            if hmac.compare_digest(expected, code):
                return step
        return None

    @classmethod
    def _code_for_step(cls, key: bytes, step: int) -> str:
        digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
        offset = digest[-1] & 0x0F
        binary = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
        return f"{binary % (10**cls.CODE_DIGITS):0{cls.CODE_DIGITS}d}"

    @staticmethod
    def _cipher() -> Fernet:
        key = settings.mfa_encryption_key
        if not key:
            raise RuntimeError("MFA_ENCRYPTION_KEY must be configured to provision administrators.")
        try:
            return Fernet(key.encode("ascii"))
        except (UnicodeEncodeError, TypeError, ValueError) as exc:
            raise RuntimeError("MFA_ENCRYPTION_KEY is not a valid Fernet key.") from exc
