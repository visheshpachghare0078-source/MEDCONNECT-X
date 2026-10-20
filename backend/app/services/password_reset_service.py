"""One-time password recovery with hashed tokens and session invalidation."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select, update

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal, init_db
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.services.audit_service import AuditService


class PasswordResetService:
    """Issue, invalidate, and consume single-use password reset credentials."""

    @classmethod
    def issue(cls, email: str) -> tuple[str, str] | None:
        """Create a reset token for a known account, without returning account data."""
        if not settings.password_recovery_email_configured:
            raise RuntimeError("Password recovery email delivery is not configured.")

        init_db()
        normalized_email = email.strip().lower()
        now = datetime.now(timezone.utc)
        with SessionLocal() as session:
            session.execute(
                delete(PasswordResetToken).where(PasswordResetToken.expires_at <= now)
            )
            user = session.scalar(
                select(User).where(User.email == normalized_email).with_for_update()
            )
            if user is None:
                session.commit()
                return None

            session.execute(
                update(PasswordResetToken)
                .where(
                    PasswordResetToken.user_id == user.id,
                    PasswordResetToken.used_at.is_(None),
                )
                .values(used_at=now)
            )
            token = secrets.token_urlsafe(32)
            token_hash = cls._token_hash(token)
            session.add(
                PasswordResetToken(
                    token_hash=token_hash,
                    user_id=user.id,
                    expires_at=now + timedelta(minutes=settings.password_reset_token_ttl_minutes),
                )
            )
            session.commit()
            return user.email, token

    @classmethod
    def invalidate(cls, token: str) -> None:
        """Invalidate a reset token when delivery fails or must be cancelled."""
        init_db()
        with SessionLocal() as session:
            session.execute(
                update(PasswordResetToken)
                .where(
                    PasswordResetToken.token_hash == cls._token_hash(token),
                    PasswordResetToken.used_at.is_(None),
                )
                .values(used_at=datetime.now(timezone.utc))
            )
            session.commit()

    @classmethod
    def confirm(cls, token: str, new_password: str) -> None:
        """Atomically consume a token, replace the password, and revoke sessions."""
        init_db()
        token_hash = cls._token_hash(token)
        now = datetime.now(timezone.utc)
        with SessionLocal() as session:
            user_id = session.scalar(
                select(PasswordResetToken.user_id).where(
                    PasswordResetToken.token_hash == token_hash,
                    PasswordResetToken.used_at.is_(None),
                    PasswordResetToken.expires_at > now,
                )
            )
            if user_id is None:
                raise ValueError("Invalid or expired reset code.")

            # Serialize different reset codes for the same account on PostgreSQL.
            user = session.scalar(select(User).where(User.id == user_id).with_for_update())
            if user is None:
                raise ValueError("Invalid or expired reset code.")

            consumed = session.execute(
                update(PasswordResetToken)
                .where(
                    PasswordResetToken.token_hash == token_hash,
                    PasswordResetToken.user_id == user.id,
                    PasswordResetToken.used_at.is_(None),
                    PasswordResetToken.expires_at > now,
                )
                .values(used_at=now)
            )
            if consumed.rowcount != 1:
                session.rollback()
                raise ValueError("Invalid or expired reset code.")

            session.execute(
                update(PasswordResetToken)
                .where(
                    PasswordResetToken.user_id == user.id,
                    PasswordResetToken.token_hash != token_hash,
                    PasswordResetToken.used_at.is_(None),
                )
                .values(used_at=now)
            )
            user.password_hash = hash_password(new_password)
            user.auth_token_version += 1
            AuditService.record(
                session,
                actor_user_id=user.id,
                action="auth.password_reset_completed",
                resource_type="user",
                resource_id=user.id,
            )
            session.commit()

    @staticmethod
    def _token_hash(token: str) -> str:
        secret = settings.jwt_secret
        if not secret:
            raise RuntimeError("JWT_SECRET is required to protect password reset tokens.")
        return hmac.new(
            secret.encode("utf-8"), token.encode("utf-8"), hashlib.sha256
        ).hexdigest()
