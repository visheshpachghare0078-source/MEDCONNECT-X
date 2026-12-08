"""Profile service."""

from __future__ import annotations

from io import BytesIO
from uuid import uuid4

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal, init_db
from app.core.config import settings
from app.models.profile import Profile
from app.models.user import User
from app.repositories.profile_repository import ProfileRepository
from app.schemas.profile import ProfileCreate, ProfileResponse
from app.services.errors import MedicalDocumentStorageError
from app.services.profile_photo_storage import ProfilePhotoStorage


class InvalidProfilePhotoError(ValueError):
    pass


class ProfilePhotoTooLargeError(InvalidProfilePhotoError):
    pass


class ProfileService:
    """CRUD-style service for user profile management."""

    @classmethod
    def initialize(cls) -> None:
        init_db()

    @classmethod
    def get_profile(cls, user_id: str) -> ProfileResponse:
        cls.initialize()
        with SessionLocal() as session:
            repository = ProfileRepository(session)
            profile = repository.get_by_user_id(user_id)
            if profile is None:
                user = session.get(User, user_id)
                if user is None:
                    raise ValueError("Profile not found.")
                profile = Profile(
                    id=f"profile-{user_id}",
                    user_id=user_id,
                    display_name=user.full_name,
                )
                session.add(profile)
                try:
                    session.commit()
                    session.refresh(profile)
                except IntegrityError:
                    # A concurrent request may have initialized this profile first.
                    session.rollback()
                    profile = repository.get_by_user_id(user_id)
                    if profile is None:
                        raise
            return cls._response(profile)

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
            return cls._response(profile)

    @classmethod
    def upload_photo(cls, user_id: str, content: bytes) -> ProfileResponse:
        cls.initialize()
        normalized = cls._normalize_photo(content)
        storage_key = f"avatars/{user_id}/{uuid4().hex}.jpg"
        ProfilePhotoStorage.upload(storage_key=storage_key, content=normalized)
        previous_key = None
        try:
            with SessionLocal() as session:
                profile = ProfileRepository(session).get_by_user_id(user_id)
                if profile is None:
                    profile = Profile(id=f"profile-{user_id}", user_id=user_id)
                    session.add(profile)
                previous_key = profile.photo_storage_key
                profile.photo_storage_key = storage_key
                session.commit()
                session.refresh(profile)
                result = cls._response(profile)
        except Exception:
            ProfilePhotoStorage.remove(storage_key=storage_key)
            raise
        if previous_key and previous_key != storage_key:
            try:
                ProfilePhotoStorage.remove(storage_key=previous_key)
            except MedicalDocumentStorageError:
                # The new photo is active; a stale private object can be cleaned up later.
                pass
        return result

    @classmethod
    def remove_photo(cls, user_id: str) -> None:
        cls.initialize()
        with SessionLocal() as session:
            profile = ProfileRepository(session).get_by_user_id(user_id)
            if profile is None or not profile.photo_storage_key:
                return
            storage_key = profile.photo_storage_key
            profile.photo_storage_key = None
            session.commit()
        ProfilePhotoStorage.remove(storage_key=storage_key)

    @staticmethod
    def _normalize_photo(content: bytes) -> bytes:
        if not content:
            raise InvalidProfilePhotoError("Choose an image file first.")
        if len(content) > settings.profile_photo_max_bytes:
            raise ProfilePhotoTooLargeError("Profile photos must be 5 MB or smaller.")
        try:
            with Image.open(BytesIO(content)) as image:
                if image.format not in {"JPEG", "PNG", "WEBP"}:
                    raise InvalidProfilePhotoError("Choose a JPEG, PNG, or WebP image.")
                if image.width * image.height > 20_000_000:
                    raise ProfilePhotoTooLargeError("This image is too large to process.")
                image = ImageOps.exif_transpose(image).convert("RGB")
                image.thumbnail((512, 512))
                output = BytesIO()
                image.save(output, format="JPEG", quality=86, optimize=True)
                return output.getvalue()
        except InvalidProfilePhotoError:
            raise
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise InvalidProfilePhotoError("The selected file is not a valid image.") from exc

    @staticmethod
    def _response(profile: Profile) -> ProfileResponse:
        photo_url = None
        if profile.photo_storage_key:
            try:
                photo_url = ProfilePhotoStorage.create_view_url(
                    storage_key=profile.photo_storage_key
                )
            except MedicalDocumentStorageError:
                photo_url = None
        return ProfileResponse(
            id=profile.id,
            user_id=profile.user_id,
            display_name=profile.display_name,
            specialty=profile.specialty,
            bio=profile.bio,
            bio_public=profile.bio_public,
            phone_number=profile.phone_number,
            photo_url=photo_url,
        )
