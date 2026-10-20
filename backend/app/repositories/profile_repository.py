"""Profile repository."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.profile import Profile


class ProfileRepository:
    """Repository for profile persistence."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_user_id(self, user_id: str) -> Profile | None:
        """Get the profile associated with a user."""
        return self.session.query(Profile).filter(Profile.user_id == user_id).first()

    def save(
        self,
        *,
        profile_id: str,
        user_id: str,
        display_name: str | None,
        specialty: str | None,
        bio: str | None,
        bio_public: bool,
        phone_number: str | None,
    ) -> Profile:
        """Create or update a profile for a user."""
        profile = self.get_by_user_id(user_id)
        if profile is None:
            profile = Profile(
                id=profile_id,
                user_id=user_id,
                display_name=display_name,
                specialty=specialty,
                bio=bio,
                bio_public=bio_public,
                phone_number=phone_number,
            )
            self.session.add(profile)
        else:
            profile.display_name = display_name
            profile.specialty = specialty
            profile.bio = bio
            profile.bio_public = bio_public
            profile.phone_number = phone_number

        self.session.commit()
        self.session.refresh(profile)
        return profile
