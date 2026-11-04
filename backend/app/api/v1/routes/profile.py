"""User profile endpoints."""

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status

from app.core.deps import get_current_user
from app.core.config import settings
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.profile import ProfileCreate, ProfileResponse
from app.schemas.preferences import UserPreferencesResponse, UserPreferencesUpdate
from app.services.errors import MedicalDocumentStorageError
from app.services.profile_service import (
    InvalidProfilePhotoError,
    ProfilePhotoTooLargeError,
    ProfileService,
)
from app.services.user_preference_service import UserPreferenceService

router = APIRouter()


@router.get("/profile", response_model=ProfileResponse)
def get_profile(current_user: User = Depends(get_current_user)) -> ProfileResponse:
    """Fetch the authenticated user's profile."""
    try:
        return ProfileService.get_profile(current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/profile", response_model=ProfileResponse, status_code=status.HTTP_201_CREATED)
def upsert_profile(
    payload: ProfileCreate, current_user: User = Depends(get_current_user)
) -> ProfileResponse:
    """Create or update the authenticated user's profile."""
    return ProfileService.save_profile(current_user.id, payload)


@router.post("/profile/photo", response_model=ProfileResponse, tags=["profile"])
def upload_profile_photo(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
) -> ProfileResponse:
    enforce_user_rate_limit(
        current_user.id,
        scope="profile.photo_upload",
        max_requests=settings.profile_photo_upload_user_rate_limit,
        window_seconds=settings.profile_photo_upload_user_rate_window_seconds,
    )
    try:
        content = file.file.read(settings.profile_photo_max_bytes + 1)
        return ProfileService.upload_photo(current_user.id, content)
    except ProfilePhotoTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except InvalidProfilePhotoError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)
        ) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Profile photo storage is temporarily unavailable.",
        ) from exc
    finally:
        file.file.close()


@router.delete("/profile/photo", status_code=status.HTTP_204_NO_CONTENT, tags=["profile"])
def remove_profile_photo(
    response: Response,
    current_user: User = Depends(get_current_user),
) -> None:
    response.headers["Cache-Control"] = "no-store, private"
    try:
        ProfileService.remove_photo(current_user.id)
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Profile photo storage is temporarily unavailable.",
        ) from exc


@router.get("/preferences", response_model=UserPreferencesResponse)
def get_preferences(current_user: User = Depends(get_current_user)) -> UserPreferencesResponse:
    return UserPreferenceService.get(current_user.id)


@router.put("/preferences", response_model=UserPreferencesResponse)
def update_preferences(
    payload: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
) -> UserPreferencesResponse:
    return UserPreferenceService.update(current_user.id, payload)
