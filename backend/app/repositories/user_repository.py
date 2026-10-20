"""User data access repository."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.care_connection import CareConnection
from app.models.doctor_verification import DoctorVerification
from app.models.profile import Profile
from app.models.user import User


class UserRepository:
    """Repository for user-related persistence operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, user_id: str) -> User | None:
        """Return a user by their database identifier."""
        return self.session.query(User).filter(User.id == user_id).first()

    def get_by_email(self, email: str) -> User | None:
        """Return a user by normalized email address."""
        return self.session.query(User).filter(User.email == email.lower()).first()

    def create(
        self,
        *,
        user_id: str,
        email: str,
        full_name: str | None,
        role: str,
        password_hash: str,
        mfa_secret_encrypted: str | None = None,
    ) -> User:
        """Persist a new user record."""
        user = User(
            id=user_id,
            email=email.lower(),
            full_name=full_name,
            role=role,
            password_hash=password_hash,
            mfa_secret_encrypted=mfa_secret_encrypted,
        )
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        return user

    def update_password_hash(self, user: User, password_hash: str) -> User:
        """Replace a legacy password hash after successful authentication."""
        user.password_hash = password_hash
        self.session.commit()
        self.session.refresh(user)
        return user

    def delete_all(self) -> None:
        """Delete all users. Primarily useful for test isolation."""
        self.session.query(CareConnection).delete()
        self.session.query(DoctorVerification).delete()
        self.session.query(Profile).delete()
        self.session.query(User).delete()
        self.session.commit()
