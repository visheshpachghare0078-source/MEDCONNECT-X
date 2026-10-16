"""Authentication use-case service."""

from __future__ import annotations

from uuid import uuid4

from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import SessionLocal, init_db
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, TokenResponse, UserCreate, UserResponse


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

            user = repository.create(
                user_id=str(uuid4()),
                email=email,
                full_name=payload.full_name or email.split("@")[0],
                role=payload.role,
                password_hash=hash_password(payload.password),
            )
            return cls._build_token_response(user)

    @classmethod
    def login(cls, payload: LoginRequest) -> TokenResponse:
        """Authenticate a user and issue an access token."""
        cls.initialize()
        with SessionLocal() as session:
            repository = UserRepository(session)
            email = payload.email.lower()
            user = repository.get_by_email(email)
            if user is None or not verify_password(payload.password, user.password_hash):
                raise ValueError("Invalid email or password.")

            if not user.password_hash.startswith("pbkdf2_sha256$"):
                user = repository.update_password_hash(user, hash_password(payload.password))

            return cls._build_token_response(user)

    @classmethod
    def reset(cls) -> None:
        """Clear all users from the database; useful for test isolation."""
        cls.initialize()
        with SessionLocal() as session:
            UserRepository(session).delete_all()

    @classmethod
    def _build_token_response(cls, user) -> TokenResponse:
        token = create_access_token(user.id)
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
