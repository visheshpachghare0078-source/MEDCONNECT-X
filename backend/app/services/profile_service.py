"""Profile service."""

from __future__ import annotations

from app.db.session import SessionLocal, init_db
from app.repositories.profile_repository import ProfileRepository
from app.schemas.profile import ProfileCreate, ProfileResponse


class ProfileService:
    """CRUD-style service for user profile management."""

    @classmethod
    def initialize(cls) -> None:
        init_db()

    @classmethod
    def get_profile(cls, user_id: str) -> ProfileResponse:
        cls.initialize()
        with SessionLocal() as session:
            profile = ProfileRepository(session).get_by_user_id(user_id)
            if profile is None:
                raise ValueError("Profile not found.")
            return ProfileResponse(
                id=profile.id,
                user_id=profile.user_id,
                display_name=profile.display_name,
                specialty=profile.specialty,
                bio=profile.bio,
                bio_public=profile.bio_public,
                phone_number=profile.phone_number,
            )

    @classmethod
    def save_profile(cls, user_id: str, payload: ProfileCreate) -> ProfileResponse:
        cls.initialize()
        with SessionLocal() as session:
            repository = ProfileRepository(session)
            profile = repository.save(
                profile_id=f"profile-{user_id}",
                user_id=user_id,
                display_name=payload.display_name,
                specialty=payload.specialty,
                bio=payload.bio,
                bio_public=payload.bio_public,
                phone_number=payload.phone_number,
            )
            return ProfileResponse(
                id=profile.id,
                user_id=profile.user_id,
                display_name=profile.display_name,
                specialty=profile.specialty,
                bio=profile.bio,
                bio_public=profile.bio_public,
                phone_number=profile.phone_number,
            )
