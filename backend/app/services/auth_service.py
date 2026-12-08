"""Authentication use-case service."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError

from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.db.session import SessionLocal, init_db
from app.models.profile import Profile
from app.models.revoked_access_token import RevokedAccessToken
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, TokenResponse, UserCreate, UserResponse
from app.services.admin_mfa_service import AdminMFAService
from app.services.audit_service import AuditService


class AuthService:
    """Small authentication service backed by SQLAlchemy for the current milestone."""

    @classmethod
    def initialize(cls) -> None:
        """Create tables for the configured database and prepare the auth layer."""
        init_db()

    @classmethod
    def register(cls, payload: UserCreate) -> TokenResponse:
        """Register a new user and return an auth token."""
        cls.initialize()
        with SessionLocal() as session:
            repository = UserRepository(session)
            email = payload.email.lower()
            if repository.get_by_email(email):
                raise ValueError("A user with this email already exists.")

            full_name = payload.full_name or email.split("@")[0]
            user = User(
                id=str(uuid4()),
                email=email,
                full_name=full_name,
                role=payload.role,
                password_hash=hash_password(payload.password),
            )
            profile = Profile(
                id=f"profile-{user.id}",
                user_id=user.id,
                display_name=full_name,
            )
            try:
                session.add(user)
                session.flush()
                session.add(profile)
                session.commit()
                session.refresh(user)
            except IntegrityError as exc:
                session.rollback()
                if repository.get_by_email(email) is not None:
                    raise ValueError("A user with this email already exists.") from exc
                raise
            return cls._build_token_response(user)

    @classmethod
    def login(cls, payload: LoginRequest) -> TokenResponse:
        """Authenticate a user and issue an access token."""
        cls.initialize()
        with SessionLocal() as session:
            repository = UserRepository(session)
            email = payload.email.lower()
            user = repository.get_by_email(email)
            if (
                user is None
                or user.deleted_at is not None
                or not verify_password(payload.password, user.password_hash)
            ):
                raise ValueError("Invalid email or password.")

            changed = False
            if user.role == "admin":
                if not user.mfa_secret_encrypted:
                    raise ValueError("Administrator MFA is not configured. Contact an operator.")
                if payload.mfa_code is None:
                    raise ValueError("Invalid email, password, or verification code.")
                matched_step = AdminMFAService.matching_step(
                    user.mfa_secret_encrypted,
                    payload.mfa_code,
                )
                if matched_step is None:
                    raise ValueError("Invalid email, password, or verification code.")
                updated = session.execute(
                    update(User)
                    .where(
                        User.id == user.id,
                        or_(
                            User.mfa_last_totp_step.is_(None),
                            User.mfa_last_totp_step < matched_step,
                        ),
                    )
                    .values(mfa_last_totp_step=matched_step)
                )
                if updated.rowcount != 1:
                    session.rollback()
                    raise ValueError("Invalid email, password, or verification code.")
                user.mfa_last_totp_step = matched_step
                AuditService.record(
                    session,
                    actor_user_id=user.id,
                    action="auth.admin_mfa_authenticated",
                    resource_type="user",
                    resource_id=user.id,
                )
                changed = True

            if not user.password_hash.startswith("pbkdf2_sha256$"):
                user.password_hash = hash_password(payload.password)
                changed = True

            if changed:
                session.commit()

            return cls._build_token_response(user)

    @classmethod
    def logout(cls, user: User, token: str) -> None:
        """Revoke the current access token and audit the security action."""
        cls.initialize()
        payload = decode_access_token(token)
        if payload["sub"] != user.id:
            raise ValueError("Token subject does not match the signed-in user.")

        now = datetime.now(timezone.utc)
        expires_at = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        with SessionLocal() as session:
            session.query(RevokedAccessToken).filter(
                RevokedAccessToken.expires_at <= now
            ).delete(synchronize_session=False)
            if session.get(RevokedAccessToken, payload["jti"]) is not None:
                return

            session.add(
                RevokedAccessToken(
                    jti=payload["jti"],
                    user_id=user.id,
                    expires_at=expires_at,
                )
            )
            AuditService.record(
                session,
                actor_user_id=user.id,
                action="auth.logged_out",
                resource_type="session",
                resource_id=payload["jti"],
            )
            try:
                session.commit()
            except IntegrityError:
                # A concurrent logout can insert the same token ID first.
                session.rollback()
                if session.get(RevokedAccessToken, payload["jti"]) is None:
                    raise

    @classmethod
    def reset(cls) -> None:
        """Clear all users from the database; useful for test isolation."""
        cls.initialize()
        with SessionLocal() as session:
            UserRepository(session).delete_all()

    @classmethod
    def _build_token_response(cls, user) -> TokenResponse:
        token = create_access_token(
            user.id,
            auth_token_version=user.auth_token_version,
        )
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            user=UserResponse(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                role=user.role,
            ),
        )
